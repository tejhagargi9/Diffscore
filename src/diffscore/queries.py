"""Read side: what `diffscore runs` and `diffscore show` print, and what the API serves."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from diffscore.db import Case, Project, Result, Run, Suite
from diffscore.labeling import input_text
from diffscore.runner import Outcome, outcome_of


@dataclass
class RunRow:
    id: int
    suite: str
    suite_id: int
    project: str
    model: str
    status: str
    created_at: datetime
    finished_at: datetime | None
    error: str | None
    outcomes: Counter[Outcome]
    cache_hits: int
    tokens: int  # tokens actually spent, answers and judge (cache hits excluded)
    cost: Decimal  # dollars actually spent (cache hits excluded)
    case_count: int  # cases the run was started with
    prompt_version_id: int = 0

    @property
    def total(self) -> int:
        return sum(self.outcomes.values())

    @property
    def done(self) -> int:
        return self.total


@dataclass
class GradeRow:
    grader: str
    verdict: str
    score: float
    reason: str | None
    details: dict[str, Any]


@dataclass
class CaseRow:
    key: str
    outcome: Outcome
    failures: list[str]
    output: str | None
    latency_ms: int | None
    tokens: int | None
    cache_hit: bool
    input: str = ""
    expect: str | None = None
    grades: list[GradeRow] = field(default_factory=list)


def _summarise(run: Run) -> RunRow:
    spent = [r for r in run.results if not r.cache_hit]
    return RunRow(
        id=run.id,
        suite=run.suite.name,
        suite_id=run.suite_id,
        project=run.suite.project.name,
        model=run.model,
        status=run.status,
        created_at=run.created_at,
        finished_at=run.finished_at,
        error=run.error,
        outcomes=Counter(outcome_of(r) for r in run.results),
        cache_hits=len(run.results) - len(spent),
        # Runs record their own spend (including judge calls); older runs predate that.
        tokens=run.tokens_spent
        if run.tokens_spent is not None
        else sum((r.input_tokens or 0) + (r.output_tokens or 0) for r in spent),
        cost=run.cost_spent
        if run.cost_spent is not None
        else sum((r.cost_usd or Decimal(0) for r in spent), Decimal(0)),
        case_count=len(run.case_keys) or len(run.results),
        prompt_version_id=run.prompt_version_id,
    )


def failures_of(result: Result) -> list[str]:
    if result.error is not None:
        # Grader and budget errors carry their own wording; a bare one is the model's.
        own_words = "could not grade" in result.error or result.error.startswith("skipped:")
        return [result.error if own_words else f"model call failed: {result.error}"]
    return [f"{g.grader_name}: {g.reason}" for g in result.grades if g.verdict == "fail"]


def with_results() -> list[Any]:
    """Eager-load what summaries and diffs read: suite, project, results, grades, cases."""
    return [
        selectinload(Run.suite).selectinload(Suite.project),
        selectinload(Run.results).selectinload(Result.grades),
        selectinload(Run.results).selectinload(Result.case),
    ]


def list_runs(
    session: Session,
    suite: str | None = None,
    limit: int = 20,
    *,
    projects: set[str] | None = None,
    suite_id: int | None = None,
    run_id: int | None = None,
) -> list[RunRow]:
    """Newest first. `projects` limits what a visitor may see; None means everything."""
    stmt = select(Run).options(*with_results()).order_by(Run.id.desc()).limit(limit)
    if suite or projects is not None or suite_id is not None:
        stmt = stmt.join(Run.suite).join(Suite.project)
    if suite:
        stmt = stmt.where(Suite.name == suite)
    if suite_id is not None:
        stmt = stmt.where(Suite.id == suite_id)
    if run_id is not None:
        stmt = stmt.where(Run.id == run_id)
    if projects is not None:
        stmt = stmt.where(Project.name.in_(projects))
    return [_summarise(r) for r in session.scalars(stmt)]


def load_run(session: Session, run_id: int) -> Run:
    run = session.scalars(select(Run).options(*with_results()).where(Run.id == run_id)).first()
    if run is None:
        raise LookupError(f"no run with id {run_id}")
    return run


def run_detail(session: Session, run_id: int) -> tuple[RunRow, list[CaseRow]]:
    run = load_run(session, run_id)
    rows: list[CaseRow] = []
    for r in sorted(run.results, key=lambda r: r.id):
        case: Case = r.case
        rows.append(
            CaseRow(
                key=case.key,
                outcome=outcome_of(r),
                failures=failures_of(r),
                output=r.output,
                latency_ms=r.latency_ms,
                tokens=None if r.input_tokens is None else r.input_tokens + (r.output_tokens or 0),
                cache_hit=r.cache_hit,
                input=input_text(case),
                expect=case.reference_output,
                grades=[
                    GradeRow(g.grader_name, g.verdict, g.score, g.reason, g.details)
                    for g in sorted(r.grades, key=lambda g: g.id)
                ],
            )
        )
    return _summarise(run), rows
