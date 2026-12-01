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
    from diffscore.suite import LoadedSuite

app = typer.Typer(no_args_is_help=True, add_completion=False)
console = Console()

STYLE = {"pass": "green", "fail": "red", "error": "yellow", "ungraded": "dim"}


@contextmanager
def _db() -> Iterator[Session]:
    """A session, with the two setup mistakes turned into instructions."""
    from diffscore.db.session import make_session

    session = make_session()
    try:
        yield session
    except OperationalError as exc:
        console.print(
            "[red]database not reachable.[/red] Start it with "
            "[bold]docker compose up -d[/bold] and check DATABASE_URL.\n"
            f"[dim]{escape(describe_error(exc.orig or exc))}[/dim]"
        )
        raise typer.Exit(2) from exc
    except ProgrammingError as exc:
        if "does not exist" not in str(exc):
            raise
        console.print(
            "[red]database schema missing or out of date.[/red] "
            "Run [bold]uv run alembic upgrade head[/bold]."
        )
        raise typer.Exit(2) from exc
    finally:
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
        str | None, typer.Option(help="Override the suite's model (any LiteLLM model string).")
    ] = None,
    rpm: Annotated[
        float | None,
        typer.Option(help="Max model calls per minute (default: MODEL_RPM). Cache hits are free."),
    ] = None,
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
    from diffscore.llm import complete, throttled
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

        summary = run_suite(
            session,
            loaded.spec,
            throttled(complete, rpm if rpm is not None else settings.model_rpm),
            model=chosen,
            max_tokens_per_run=settings.max_tokens_per_run,
            on_case=tick,
        )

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
def smoke(
    model: Annotated[
        str | None, typer.Option(help="Any LiteLLM model string. Defaults to DEFAULT_MODEL.")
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


@app.command()
def migrate() -> None:
    """Create or upgrade the database schema at DATABASE_URL.

    Works from a pip install as well as from the repo: the migrations ship
    inside the package, so no alembic.ini is needed.
    """
    from alembic import command
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    try:
        command.upgrade(cfg, "head")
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
