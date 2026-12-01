"""`diffscore` command line. A thin layer: every command calls a service function
(`runner`, `queries`) and only formats what comes back."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import typer
from rich.console import Console
from rich.markup import escape
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeElapsedColumn
from rich.table import Table
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from diffscore import __version__
from diffscore.config import get_settings
from diffscore.llm import describe_error

if TYPE_CHECKING:
    from diffscore.llm import CompleteFn
    from diffscore.suite import LoadedSuite, SuiteFile

app = typer.Typer(no_args_is_help=True, add_completion=False)
console = Console()

STYLE = {"pass": "green", "fail": "red", "error": "yellow", "ungraded": "dim"}


@contextmanager
def _db() -> Iterator[Session]:
    """A session, with the two setup mistakes turned into instructions."""
    from diffscore.db.session import make_session

    session: Session | None = None
    try:
        session = make_session()  # on SQLite this also creates or upgrades the schema
        yield session
    except OperationalError as exc:
        hint = (
            "Check that the folder is writable, or set DATABASE_URL."
            if get_settings().database_url.startswith("sqlite")
            else "Start it with [bold]docker compose up -d[/bold] and check DATABASE_URL."
        )
        console.print(
            f"[red]database not reachable.[/red] {hint}\n"
            f"[dim]{escape(describe_error(exc.orig or exc))}[/dim]"
        )
        raise typer.Exit(2) from exc
    except ModuleNotFoundError as exc:
        if exc.name != "psycopg":
            raise
        console.print(
            "[red]DATABASE_URL points at Postgres, but its driver isn't installed.[/red] "
            'Run [bold]pip install "diffscore\\[postgres]"[/bold], or unset DATABASE_URL '
            "to use the local SQLite file."
        )
        raise typer.Exit(2) from exc
    except ProgrammingError as exc:
        if "does not exist" not in str(exc):
            raise
        console.print(
            "[red]database schema missing or out of date.[/red] Run [bold]diffscore migrate[/bold]."
        )
        raise typer.Exit(2) from exc
    finally:
        if session is not None:
            session.close()


def _load(path: Path) -> LoadedSuite:
    from diffscore.suite import SuiteError, load_suite

    try:
        return load_suite(path)
    except SuiteError as exc:
        console.print(f"[red]{escape(exc.path)} is not a valid suite:[/red]")
        for line in exc.problems:
            console.print(f"  - {escape(line)}")
        raise typer.Exit(2) from exc


def _paced(spec: SuiteFile, rpm: float | None, judge_rpm: float | None) -> CompleteFn:
    """The real model function, paced per model: answers at RPM, judges at JUDGE_RPM."""
    from diffscore.judge import parse_config
    from diffscore.llm import complete, throttled

    settings = get_settings()
    answers = rpm if rpm is not None else settings.model_rpm
    judges = judge_rpm if judge_rpm is not None else settings.judge_rpm
    per_model: dict[str, float | None] = {
        parse_config(g.arg).judge_model(): judges or answers
        for g in spec.all_graders()
        if g.name == "judge"
    }
    return throttled(complete, answers, per_model=per_model)


JUDGE_RPM_HELP = "Max judge calls per minute (default: JUDGE_RPM, else --rpm)."


def _short(text: str, width: int = 90) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= width else flat[: width - 3] + "..."


def _money(value: Decimal | float) -> str:
    return f"${float(value):.6f}"


# ------------------------------------------------------------------ commands


@app.command()
def version() -> None:
    """Print the installed version."""
    console.print(f"diffscore {__version__}")


@app.command()
def validate(suite: Annotated[Path, typer.Argument(help="Suite YAML file.")]) -> None:
    """Check a suite file without running it."""
    loaded = _load(suite)
    spec = loaded.spec
    graders = sum(len(spec.graders_for(c)) for c in spec.cases)
    console.print(
        f"[green]ok[/green] {escape(spec.name)}: {len(spec.cases)} cases, "
        f"{graders} grader checks, model {escape(spec.model or get_settings().default_model)}"
    )


@app.command()
def run(
    suite: Annotated[Path, typer.Argument(help="Suite YAML file.")],
    model: Annotated[
        str | None,
        typer.Option(help="Override the suite's model, e.g. openai/gpt-..."),
    ] = None,
    rpm: Annotated[
        float | None,
        typer.Option(help="Max model calls per minute (default: MODEL_RPM). Cache hits are free."),
    ] = None,
    judge_rpm: Annotated[float | None, typer.Option(help=JUDGE_RPM_HELP)] = None,
    baseline: Annotated[
        str | None,
        typer.Option(
            help="Compare against this run id, or 'previous' for the last completed run of "
            "the suite. Default: the suite's baseline."
        ),
    ] = None,
    no_diff: Annotated[
        bool, typer.Option("--no-diff", help="Don't compare against a baseline.")
    ] = False,
    alpha: Annotated[float, typer.Option(help="Significance level for the verdict.")] = 0.05,
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Only print the summary.")] = False,
) -> None:
    """Run a suite, print per-case pass/fail, then diff against the baseline.

    Exits 1 on a statistically significant regression (or a run that stopped
    early), 0 otherwise, so it can gate CI.
    """
    from diffscore.runner import CaseOutcome, run_suite

    loaded = _load(suite)
    settings = get_settings()
    chosen = model or loaded.spec.model or settings.default_model

    with (
        _db() as session,
        Progress(
            TextColumn("[bold]{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            TimeElapsedColumn(),
            TextColumn("[dim]{task.fields[last]}"),
            console=console,
            transient=True,
        ) as progress,
    ):
        task = progress.add_task(loaded.spec.name, total=len(loaded.spec.cases), last="")

        def tick(o: CaseOutcome) -> None:
            progress.update(task, advance=1, last=f"{o.key}: {o.outcome}")

        from diffscore.graders import GraderConfigError

        try:
            summary = run_suite(
                session,
                loaded.spec,
                _paced(loaded.spec, rpm, judge_rpm),
                model=chosen,
                max_tokens_per_run=settings.max_tokens_per_run,
                on_case=tick,
            )
        except GraderConfigError as exc:
            progress.stop()
            console.print(f"[red]cannot run:[/red] {escape(str(exc))}")
            raise typer.Exit(2) from exc

    if not quiet:
        table = Table(title=f"run #{summary.run_id} | {loaded.spec.name} | {chosen}")
        table.add_column("case")
        table.add_column("result")
        table.add_column("why", overflow="fold")
        for o in summary.cases:
            mark = " [dim](cached)[/dim]" if o.cache_hit else ""
            table.add_row(
                escape(o.key),
                f"[{STYLE[o.outcome]}]{o.outcome}[/]{mark}",
                escape("; ".join(o.failures)),
            )
        console.print(table)

    counts = summary.outcomes
    parts = [f"[green]{counts['pass']} passed[/green]", f"[red]{counts['fail']} failed[/red]"]
    if counts["error"]:
        parts.append(f"[yellow]{counts['error']} errors[/yellow]")
    if counts["ungraded"]:
        parts.append(f"{counts['ungraded']} ungraded")
    console.print(
        f"{' | '.join(parts)} of {summary.total}  |  "
        f"{summary.api_calls} API calls, {summary.cache_hits} cache hits  |  "
        f"{summary.tokens_spent:,} tokens, {_money(summary.cost_spent)} spent  |  "
        f"run #{summary.run_id}"
    )
    if summary.stopped_reason:
        console.print(f"[yellow]stopped early:[/yellow] {escape(summary.stopped_reason)}")
        raise typer.Exit(1)
    if no_diff:
        return

    from diffscore.diffing import adopt_if_no_baseline, previous_run, suite_baseline

    with _db() as session:
        if baseline is None:
            base_id = suite_baseline(session, summary.run_id)
        elif baseline == "previous":
            base_id = previous_run(session, summary.run_id)
            if base_id is None:
                console.print("[yellow]no earlier completed run to compare against.[/yellow]")
                return
        else:
            base_id = _run_id(baseline)

        if base_id is None:
            if adopt_if_no_baseline(session, summary.run_id):
                console.print(
                    f"\nrun #{summary.run_id} is now the baseline for "
                    f"[bold]{escape(loaded.spec.name)}[/bold]; later runs are diffed against it. "
                    "Move it with [bold]diffscore baseline <run>[/bold]."
                )
            return
        _diff_and_exit(session, base_id, summary.run_id, alpha=alpha, show_all=False)


def _run_id(text: str) -> int:
    try:
        return int(text.removeprefix("#"))
    except ValueError:
        console.print(f"[red]{escape(text)!r} is not a run id[/red] (or use 'previous')")
        raise typer.Exit(2) from None


CHANGE_STYLE = {
    "regressed": "red",
    "improved": "green",
    "unchanged": "dim",
    "new": "cyan",
    "removed": "magenta",
    "excluded": "yellow",
}
VERDICT_STYLE = {
    "regression": "bold white on red",
    "improvement": "bold white on green",
    "no_change": "bold",
    "nothing_to_compare": "bold yellow",
}


def _diff_and_exit(session: Session, a_id: int, b_id: int, *, alpha: float, show_all: bool) -> None:
    """Print the verdict first, then the detail, and exit with the verdict's code."""
    from diffscore.diffing import DiffError, diff_runs

    try:
        d = diff_runs(session, a_id, b_id, alpha=alpha)
    except DiffError as exc:
        console.print(f"[red]{escape(str(exc))}[/red]")
        raise typer.Exit(2) from exc

    console.print()
    console.print(f" {d.headline} ", style=VERDICT_STYLE[d.verdict])
    console.print(
        f"run #{d.a.id} (baseline) -> run #{d.b.id}  |  {escape(d.what_changed)}  |  "
        f"{escape(d.a.suite)}"
    )
    c = d.counts
    detail = [
        f"[red]{c['regressed']} regressed[/red]",
        f"[green]{c['improved']} improved[/green]",
        f"{c['unchanged']} unchanged",
    ]
    detail += [f"{c[k]} {k}" for k in ("new", "removed", "excluded") if c[k]]
    console.print(f"{', '.join(detail)}  |  {d.method}, alpha {d.alpha:g}")
    if d.interval is not None:
        i = d.interval
        note = "" if i.excludes_zero else ", includes 0"
        console.print(
            f"mean score change {i.mean:+.3f} "
            f"({i.level:.0%} CI {i.low:+.3f} to {i.high:+.3f}{note})"
        )
    if d.too_small_note:
        console.print(f"[yellow]note:[/yellow] {escape(d.too_small_note)}")

    shown = [x for x in d.cases if show_all or x.change != "unchanged"]
    if shown:
        table = Table()
        table.add_column("case")
        table.add_column("change")
        table.add_column("before -> after")
        table.add_column("why", overflow="fold")
        for x in shown:
            table.add_row(
                escape(x.key),
                f"[{CHANGE_STYLE[x.change]}]{x.change}[/]",
                f"{x.before or '-'} -> {x.after or '-'}",
                escape("; ".join(x.why)),
            )
        console.print(table)
    raise typer.Exit(d.exit_code)


@app.command()
def diff(
    runs: Annotated[
        list[str],
        typer.Argument(
            help="BASELINE CANDIDATE, or just CANDIDATE to compare with its suite's baseline."
        ),
    ],
    alpha: Annotated[float, typer.Option(help="Significance level for the verdict.")] = 0.05,
    show_all: Annotated[bool, typer.Option("--all", help="Also list unchanged cases.")] = False,
) -> None:
    """Compare two runs: the verdict with a p-value, then the cases that changed.

    Exits 1 on a statistically significant regression, 0 otherwise.
    """
    from diffscore.diffing import DiffError, suite_baseline

    if not 1 <= len(runs) <= 2:
        console.print("[red]give one run id (diffed against its baseline) or two.[/red]")
        raise typer.Exit(2)
    ids = [_run_id(r) for r in runs]
    with _db() as session:
        if len(ids) == 1:
            try:
                base = suite_baseline(session, ids[0])
            except DiffError as exc:
                console.print(f"[red]{escape(str(exc))}[/red]")
                raise typer.Exit(2) from exc
            if base is None:
                console.print(
                    f"[red]run #{ids[0]}'s suite has no other baseline.[/red] Set one with "
                    "[bold]diffscore baseline <run>[/bold] or pass two run ids."
                )
                raise typer.Exit(2)
            ids.insert(0, base)
        _diff_and_exit(session, ids[0], ids[1], alpha=alpha, show_all=show_all)


@app.command(name="baseline")
def baseline_cmd(
    run_id: Annotated[str, typer.Argument(help="Run to make its suite's baseline.")],
) -> None:
    """Make a run the baseline that later runs of its suite are diffed against."""
    from diffscore.diffing import DiffError, set_baseline

    with _db() as session:
        try:
            suite_name = set_baseline(session, _run_id(run_id))
        except DiffError as exc:
            console.print(f"[red]{escape(str(exc))}[/red]")
            raise typer.Exit(2) from exc
    console.print(
        f"run #{_run_id(run_id)} is now the baseline for [bold]{escape(suite_name)}[/bold]"
    )


@app.command()
def runs(
    suite: Annotated[str | None, typer.Option(help="Only runs of this suite.")] = None,
    limit: Annotated[int, typer.Option(help="How many to show.")] = 20,
) -> None:
    """List recent runs, newest first."""
    from diffscore.diffing import baseline_ids
    from diffscore.queries import list_runs

    with _db() as session:
        rows = list_runs(session, suite=suite, limit=limit)
        baselines = baseline_ids(session)
    if not rows:
        console.print("no runs yet. Try [bold]diffscore run examples/support.yaml[/bold]")
        return

    table = Table()
    for col in (
        "run",
        "suite",
        "model",
        "status",
        "pass",
        "fail",
        "err",
        "cached",
        "spent",
        "when",
    ):
        table.add_column(
            col, justify="right" if col in {"pass", "fail", "err", "cached"} else "left"
        )
    for r in rows:
        table.add_row(
            f"#{r.id}" + (" [bold cyan]base[/]" if r.id in baselines else ""),
            escape(r.suite),
            escape(r.model),
            r.status,
            f"[green]{r.outcomes['pass']}[/green]",
            f"[red]{r.outcomes['fail']}[/red]",
            str(r.outcomes["error"]),
            f"{r.cache_hits}/{r.total}",
            _money(r.cost),
            r.created_at.strftime("%Y-%m-%d %H:%M"),
        )
    console.print(table)


@app.command()
def show(
    run_id: Annotated[int, typer.Argument(help="Run id, from `diffscore runs`.")],
    failed: Annotated[
        bool, typer.Option("--failed", help="Only failing and errored cases.")
    ] = False,
    outputs: Annotated[bool, typer.Option("--outputs", help="Include model outputs.")] = False,
) -> None:
    """Show one run case by case."""
    from diffscore.queries import run_detail

    with _db() as session:
        try:
            run_row, cases = run_detail(session, run_id)
        except LookupError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(1) from exc

    table = Table(title=f"run #{run_row.id} | {run_row.suite} | {run_row.model} | {run_row.status}")
    table.add_column("case")
    table.add_column("result")
    table.add_column("ms", justify="right")
    table.add_column("tokens", justify="right")
    table.add_column("why", overflow="fold")
    if outputs:
        table.add_column("output", overflow="fold")
    for c in cases:
        if failed and c.outcome in {"pass", "ungraded"}:
            continue
        row = [
            escape(c.key),
            f"[{STYLE[c.outcome]}]{c.outcome}[/]" + (" [dim](cached)[/dim]" if c.cache_hit else ""),
            "" if c.latency_ms is None else str(c.latency_ms),
            "" if c.tokens is None else str(c.tokens),
            escape("; ".join(c.failures)),
        ]
        if outputs:
            row.append(escape(_short(c.output or "", 200)))
        table.add_row(*row)
    console.print(table)

    o = run_row.outcomes
    console.print(
        f"[green]{o['pass']} passed[/green] | [red]{o['fail']} failed[/red] | "
        f"{o['error']} errors of {run_row.total}  |  {run_row.cache_hits} cached  |  "
        f"{run_row.tokens:,} tokens, {_money(run_row.cost)} spent"
    )
    if run_row.error:
        console.print(f"[yellow]stopped early:[/yellow] {escape(run_row.error)}")


@app.command()
def label(
    run_id: Annotated[str, typer.Argument(help="Run whose outputs you want to label.")],
    grader: Annotated[
        str | None,
        typer.Option(
            help="Judge these labels calibrate, e.g. 'judge' or 'judge:tone'. Default: the "
            "run's only judge, or an overall label if it has none."
        ),
    ] = None,
    relabel: Annotated[
        bool, typer.Option("--relabel", help="Also show outputs you've already labelled.")
    ] = False,
) -> None:
    """Label a run's outputs pass/fail yourself: the gold set the judge is measured against.

    You see the input and the output, never the judge's verdict, so it can't anchor
    you. One label covers that exact output in every run that reuses it.
    """
    from rich.panel import Panel

    from diffscore.labeling import LabelError, judges_in_run, label_queue, rubric_lines, save_label

    rid = _run_id(run_id)
    with _db() as session:
        if grader is None:
            judges = judges_in_run(session, rid)
            if len(judges) > 1:
                console.print(f"[red]run #{rid} has several judges[/red]; pick one with --grader")
                raise typer.Exit(2)
            grader = judges[0] if judges else None
        try:
            queue = label_queue(session, rid, grader, relabel=relabel)
        except LabelError as exc:
            console.print(f"[red]{escape(str(exc))}[/red]")
            raise typer.Exit(2) from exc
        if not queue:
            console.print(f"nothing left to label in run #{rid} for {grader or 'overall'}.")
            return

        rubric = rubric_lines(session, rid, grader) if grader else []
        console.print(
            f"Labelling run #{rid} for [bold]{escape(grader or 'overall quality')}[/bold]: "
            f"{len(queue)} outputs. Keys: [bold]p[/bold]ass  [bold]f[/bold]ail  "
            "[bold]s[/bold]kip  [bold]q[/bold]uit"
        )
        if rubric:
            console.print("Judge as the rubric does. Pass only if every point holds:")
            for line in rubric:
                console.print(f"  - {escape(line)}")

        done = 0
        for i, item in enumerate(queue, 1):
            console.print()
            console.print(
                Panel(
                    escape(item.input), title=f"[{i}/{len(queue)}] {escape(item.case_key)}: input"
                )
            )
            console.print(Panel(escape(item.output), title="output", border_style="cyan"))
            while True:
                key = console.input("[bold]p / f / s / q[/bold] > ").strip().lower()[:1]
                if key in {"p", "f", "s", "q"}:
                    break
            if key == "q":
                break
            if key == "s":
                continue
            note = console.input("why it fails (optional) > ").strip() if key == "f" else None
            save_label(session, item.result_id, grader, "pass" if key == "p" else "fail", note)
            done += 1
    console.print(
        f"\nsaved {done} label(s). Check the judge with [bold]diffscore calibrate[/bold]."
    )


def _flag(ok: bool) -> str:
    return "[green]ok[/green]" if ok else "[red]FLAG[/red]"


@app.command()
def calibrate(
    suite: Annotated[Path, typer.Argument(help="Suite YAML whose judge to calibrate.")],
    grader: Annotated[
        str | None, typer.Option(help="Which judge, if the suite has several.")
    ] = None,
    judge_rpm: Annotated[float | None, typer.Option(help=JUDGE_RPM_HELP)] = None,
    bias_checks: Annotated[
        bool,
        typer.Option(
            "--bias-checks/--no-bias-checks",
            help="Run the position and variance checks (extra judge calls).",
        ),
    ] = True,
    disagreements: Annotated[
        bool,
        typer.Option(
            "--disagreements",
            help="List every output where you and the judge disagree, with its evidence.",
        ),
    ] = False,
) -> None:
    """Measure the judge against your labels: Cohen's kappa plus its known biases.

    Re-judges your labelled outputs with the rubric as the suite file defines it
    now, so after rewriting a rubric you calibrate again without regenerating
    anything. Exits 1 if kappa is below 0.6.
    """
    from diffscore.calibration import (
        KAPPA_OK,
        MIN_LABELS_ADVISED,
        VERBOSITY_FLAG,
        CalibrationError,
        save_report,
    )
    from diffscore.calibration import calibrate as run_calibration
    from diffscore.runner import cached_ask

    loaded = _load(suite)
    fn = _paced(loaded.spec, None, judge_rpm)

    with _db() as session, console.status("calibrating ...") as status:
        try:
            r = run_calibration(
                session,
                loaded.spec,
                cached_ask(session, fn),
                grader=grader,
                position_pairs=10 if bias_checks else 0,
                variance_cases=20 if bias_checks else 0,
                progress=lambda msg: status.update(msg),
            )
        except CalibrationError as exc:
            console.print(f"[red]{escape(str(exc))}[/red]")
            raise typer.Exit(2) from exc
        save_report(session, r)

    a = r.agreement
    console.print()
    console.print(
        f"[bold]{escape(r.grader)}[/bold] (version {r.version}, judged by {escape(r.judge_model)})"
    )
    console.print(f"{a.n} labelled outputs, using {escape(r.label_source)}")
    if r.skipped or r.errors:
        console.print(
            f"[dim]{r.skipped} skipped (case no longer in the suite), "
            f"{r.errors} the judge failed to grade[/dim]"
        )
    if a.kappa is None:
        console.print(f"[yellow]kappa n/a:[/yellow] {escape(a.note or '')}")
    else:
        verdict = (
            "[green]trustworthy[/green]"
            if a.ok
            else f"[red]below {KAPPA_OK}: the judge is close to guessing; rewrite the rubric[/red]"
        )
        console.print(
            f"\n [bold]kappa {a.kappa:.2f}[/bold]  {verdict}   (raw agreement {a.observed:.0%})"
        )
    console.print(
        f"  judge passed what you failed: {a.judge_pass_human_fail}   "
        f"judge failed what you passed: {a.judge_fail_human_pass}"
    )
    if a.n and a.n < MIN_LABELS_ADVISED:
        console.print(
            f"  [yellow]only {a.n} labels; about {MIN_LABELS_ADVISED}-100 "
            "make kappa stable[/yellow]"
        )

    console.print("\nbias checks")
    v = r.verbosity
    console.print(
        "  verbosity        "
        + (
            f"r = {v.r:+.2f} (score vs length, flag > {VERBOSITY_FLAG})  {_flag(not v.flagged)}"
            if v.r is not None
            else "n/a (scores or lengths don't vary)"
        )
    )
    sp = r.self_preference
    console.print(
        f"  self-preference  judge {escape(sp.judge_model)} vs outputs from "
        f"{escape(', '.join(sp.output_models))}  {_flag(sp.ok)}"
    )
    if r.position is not None:
        p = r.position
        console.print(
            "  position         "
            + (
                f"{p.consistent}/{p.pairs} pairwise verdicts survive swapping the order "
                f"({p.rate:.0%})  {_flag(not p.flagged)}"
                if p.rate is not None
                else "n/a (needs two different labelled outputs for a case: label a second run)"
            )
        )
    if r.variance is not None and r.variance.cases:
        va = r.variance
        console.print(
            f"  variance         {va.flipped}/{va.cases} verdicts flipped across {va.repeats} "
            f"repeats, mean score spread {va.mean_spread:.2f}  {_flag(not va.flagged)}"
        )
    if r.evidence_total:
        console.print(
            f"  evidence         {r.evidence_found}/{r.evidence_total} quotes found verbatim in "
            "the output"
        )
    if disagreements and r.disagreements:
        table = Table(title="where you and the judge disagree")
        table.add_column("case")
        table.add_column("you")
        table.add_column("judge")
        table.add_column("judge's reason and quote", overflow="fold")
        table.add_column("output", overflow="fold")
        for d in r.disagreements:
            reason = f"{d.failed_criterion}: " if d.failed_criterion else ""
            table.add_row(
                escape(d.case_key),
                d.human,
                d.judge,
                escape(f'{reason}"{d.evidence}"'),
                escape(_short(d.output, 160)),
            )
        console.print()
        console.print(table)
        console.print(
            "[dim]Judge too strict where you passed it, too lenient where you failed it. "
            "Tighten the rubric wording for those criteria and calibrate again.[/dim]"
        )
    elif r.disagreements:
        console.print(
            f"{len(r.disagreements)} disagreements: see them with [bold]--disagreements[/bold]"
        )
    if a.kappa is not None and not a.ok:
        raise typer.Exit(1)


@app.command()
def smoke(
    model: Annotated[
        str | None,
        typer.Option(help="e.g. openai/gpt-.... Defaults to DEFAULT_MODEL."),
    ] = None,
    prompt: Annotated[str, typer.Option(help="What to send.")] = "Reply with exactly: pong",
) -> None:
    """Make one model call and print the reply."""
    from diffscore.llm import complete

    chosen = model or get_settings().default_model
    console.print(f"[dim]calling {escape(chosen)} ...[/dim]")
    try:
        result = complete(chosen, [{"role": "user", "content": prompt}], {"max_tokens": 256})
    except Exception as exc:
        console.print(f"[red]model call failed:[/red] {type(exc).__name__}: {describe_error(exc)}")
        raise typer.Exit(1) from exc

    console.print(escape(result.text.strip()))
    cost = "n/a" if result.cost_usd is None else _money(result.cost_usd)
    console.print(
        f"[dim]{result.input_tokens} in | {result.output_tokens} out | "
        f"{result.latency_ms} ms | {cost}[/dim]"
    )


def _needs_server_extra(*modules: str) -> None:
    from importlib.util import find_spec

    missing = [m for m in modules if find_spec(m) is None]
    if missing:
        console.print(
            f"[red]this needs the server extras[/red] (missing: {', '.join(missing)}). "
            'Install them with [bold]pip install "diffscore\\[server]"[/bold].'
        )
        raise typer.Exit(2)


@app.command()
def init(
    directory: Annotated[
        Path, typer.Argument(help="Project folder to set up (default: here).")
    ] = Path("."),
    force: Annotated[
        bool, typer.Option("--force", help="Overwrite files that already exist.")
    ] = False,
) -> None:
    """Create a starter suite, its prompt and a .env, ready for `diffscore run`."""
    from importlib.resources import files

    templates = files("diffscore") / "templates"
    plan = [
        (
            "example.yaml",
            directory / "evals" / "example.yaml",
            "10 test cases for a small support bot",
        ),
        (
            "example-prompt.md",
            directory / "evals" / "prompts" / "example.md",
            "the prompt under test",
        ),
        ("env.example", directory / ".env", "add your provider key here"),
    ]
    for template, target, what in plan:
        if target.exists() and not force:
            console.print(
                f"  [dim]kept[/dim]    {target.as_posix()}  [dim](exists; --force replaces)[/dim]"
            )
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((templates / template).read_text(encoding="utf-8"), encoding="utf-8")
        console.print(f"  [green]created[/green] {target.as_posix()}  [dim]{what}[/dim]")

    suite = (directory / "evals" / "example.yaml").as_posix()
    console.print(
        "\nNext:\n"
        f"  1. Put your key in [bold]{(directory / '.env').as_posix()}[/bold] "
        "(GEMINI_API_KEY has a free tier).\n"
        f"  2. [bold]diffscore run {suite}[/bold]   the first run becomes the baseline\n"
        "  3. Edit the prompt, run again, and read the verdict.\n\n"
        "[dim]Add .env and .diffscore/ to your .gitignore: the first holds your key, "
        "the second your results and response cache.[/dim]"
    )


@app.command()
def genkey() -> None:
    """Print a new FERNET_KEY for encrypting stored provider keys."""
    _needs_server_extra("cryptography")
    from cryptography.fernet import Fernet

    console.print(Fernet.generate_key().decode())


@app.command()
def serve(
    host: Annotated[str, typer.Option(help="Interface to listen on.")] = "127.0.0.1",
    port: Annotated[int, typer.Option(help="Port.")] = 8000,
    reload: Annotated[bool, typer.Option("--reload", help="Restart on code changes.")] = False,
) -> None:
    """Run the HTTP API for the web app (the queue worker runs separately)."""
    _needs_server_extra("uvicorn", "fastapi", "rq")
    import uvicorn

    uvicorn.run("diffscore.api:app", host=host, port=port, reload=reload)


@app.command()
def migrate() -> None:
    """Create or upgrade the database schema at DATABASE_URL.

    Only needed for Postgres: the default SQLite file sets itself up. Works from
    a pip install as well as from the repo, since the migrations ship inside the
    package.
    """
    from diffscore.db.migrate import upgrade

    try:
        upgrade(get_settings().database_url)
    except OperationalError as exc:
        console.print(
            "[red]database not reachable.[/red] Check DATABASE_URL "
            f"[dim]({escape(describe_error(exc.orig or exc))})[/dim]"
        )
        raise typer.Exit(2) from exc
    console.print("[green]database schema is up to date[/green]")


@app.command()
def dbcheck() -> None:
    """Connect to DATABASE_URL and report the current migration revision."""
    from sqlalchemy import text

    with _db() as session:
        rev = session.execute(text("SELECT version_num FROM alembic_version")).scalar()
    console.print(f"database reachable | alembic revision [bold]{rev}[/bold]")


if __name__ == "__main__":
    app()
