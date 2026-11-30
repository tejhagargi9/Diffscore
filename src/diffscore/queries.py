"""Read side: what `diffscore runs` and `diffscore show` print, and later the API."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from diffscore.db import Case, Result, Run, Suite
from diffscore.runner import Outcome, outcome_of


@dataclass
class RunRow:
    id: int
    suite: str
    model: str
    status: str
    created_at: datetime
    error: str | None
    outcomes: Counter[Outcome]
    cache_hits: int
    tokens: int  # tokens actually spent (cache hits excluded)
    cost: Decimal  # dollars actually spent (cache hits excluded)

    @property
    def total(self) -> int:
        return sum(self.outcomes.values())


@dataclass
class CaseRow:
    key: str
    outcome: Outcome
    failures: list[str]
    output: str | None
    latency_ms: int | None
    tokens: int | None
    cache_hit: bool


def _summarise(run: Run) -> RunRow:
    spent = [r for r in run.results if not r.cache_hit]
    return RunRow(
        id=run.id,
        suite=run.suite.name,
        model=run.model,
        status=run.status,
        created_at=run.created_at,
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
    )


def with_results() -> list[Any]:
    """Eager-load what summaries and diffs read: suite, results, grades, cases."""
    return [
        selectinload(Run.suite),
        selectinload(Run.results).selectinload(Result.grades),
        selectinload(Run.results).selectinload(Result.case),
    ]


def list_runs(session: Session, suite: str | None = None, limit: int = 20) -> list[RunRow]:
    stmt = select(Run).options(*with_results()).order_by(Run.id.desc()).limit(limit)
    if suite:
        stmt = stmt.join(Run.suite).where(Suite.name == suite)
    return [_summarise(r) for r in session.scalars(stmt)]


def run_detail(session: Session, run_id: int) -> tuple[RunRow, list[CaseRow]]:
    run = session.scalars(select(Run).options(*with_results()).where(Run.id == run_id)).first()
    if run is None:
        raise LookupError(f"no run with id {run_id}")

    rows: list[CaseRow] = []
    for r in sorted(run.results, key=lambda r: r.id):
        case: Case = r.case
        failures = (
            [f"model call failed: {r.error}"]
            if r.error
            else [f"{g.grader_name}: {g.reason}" for g in r.grades if g.verdict == "fail"]
        )
        rows.append(
            CaseRow(
                key=case.key,
                outcome=outcome_of(r),
                failures=failures,
                output=r.output,
                latency_ms=r.latency_ms,
                tokens=None if r.input_tokens is None else r.input_tokens + (r.output_tokens or 0),
                cache_hit=r.cache_hit,
            )
        )
    return _summarise(run), rows
