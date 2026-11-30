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
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Only print the summary.")] = False,
) -> None:
    """Run a suite against its prompt and model, then print per-case pass/fail."""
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


@app.command()
def runs(
    suite: Annotated[str | None, typer.Option(help="Only runs of this suite.")] = None,
    limit: Annotated[int, typer.Option(help="How many to show.")] = 20,
) -> None:
    """List recent runs, newest first."""
    from diffscore.queries import list_runs

    with _db() as session:
        rows = list_runs(session, suite=suite, limit=limit)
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
            f"#{r.id}",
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
def dbcheck() -> None:
    """Connect to DATABASE_URL and report the current migration revision."""
    from sqlalchemy import text

    with _db() as session:
        rev = session.execute(text("SELECT version_num FROM alembic_version")).scalar()
    console.print(f"database reachable | alembic revision [bold]{rev}[/bold]")


if __name__ == "__main__":
    app()
