"""Run a suite: for each case, cache lookup -> model call -> store result -> grade.

This is a service function: the CLI calls it now and the API will call the same
function in Phase 5, so no business logic lives in either front end.

Sequential on purpose. The token ceiling is checked before every uncached call,
which is why it exists before any parallelism does.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from diffscore.db import Cache, Case, Grade, Project, PromptVersion, Result, Run, Suite
from diffscore.graders import Output, build
from diffscore.llm import CompleteFn, Message, describe_error
from diffscore.suite import CaseSpec, SuiteFile

Outcome = Literal["pass", "fail", "error", "ungraded"]

# A bad key, a retired model or a missing dependency fails every call the same
# way. Stop instead of burning through the whole suite (and its rate limit).
MAX_CONSECUTIVE_ERRORS = 5


def cache_key(model: str, messages: list[Message], params: dict[str, Any]) -> str:
    """sha256 over the rendered prompt + input (the messages), model and params."""
    blob = json.dumps(
        {"model": model, "messages": messages, "params": params},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(blob.encode()).hexdigest()


def prompt_hash(spec: SuiteFile) -> str:
    blob = json.dumps(
        {"template": spec.prompt, "user_template": spec.user_template},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(blob.encode()).hexdigest()


def outcome_of(result: Result) -> Outcome:
    if result.error is not None:
        return "error"
    if not result.grades:
        return "ungraded"
    return "pass" if all(g.verdict == "pass" for g in result.grades) else "fail"


@dataclass
class CaseOutcome:
    key: str
    outcome: Outcome
    cache_hit: bool
    failures: list[str]  # "grader: reason" for each failing grade, or the error


@dataclass
class RunSummary:
    run_id: int
    status: str
    total: int
    outcomes: dict[Outcome, int] = field(
        default_factory=lambda: {"pass": 0, "fail": 0, "error": 0, "ungraded": 0}
    )
    api_calls: int = 0
    cache_hits: int = 0
    tokens_spent: int = 0
    cost_spent: Decimal = Decimal(0)
    stopped_reason: str | None = None
    cases: list[CaseOutcome] = field(default_factory=list)


ProgressFn = Callable[[CaseOutcome], None]


def _get_or_create[T](session: Session, model: type[T], defaults: dict[str, Any], **keys: Any) -> T:
    found = session.scalars(select(model).filter_by(**keys)).first()
    if found is None:
        found = model(**keys, **defaults)
        session.add(found)
        session.flush()
    return found


def _sync_cases(session: Session, suite: Suite, spec: SuiteFile) -> dict[str, Case]:
    """Upsert cases by key. Cases dropped from the file stay in the DB for old runs."""
    existing = {c.key: c for c in session.scalars(select(Case).where(Case.suite_id == suite.id))}
    rows: dict[str, Case] = {}
    for cs in spec.cases:
        graders = [{"name": g.name, "arg": g.arg} for g in spec.graders_for(cs)]
        row = existing.get(cs.id)
        if row is None:
            row = Case(suite=suite, key=cs.id)
            session.add(row)
        row.input = cs.input if isinstance(cs.input, dict) else {"input": cs.input}
        row.reference_output = cs.expect
        row.graders = graders
        rows[cs.id] = row
    session.flush()
    return rows


def run_suite(
    session: Session,
    spec: SuiteFile,
    complete_fn: CompleteFn,
    *,
    model: str,
    max_tokens_per_run: int,
    on_case: ProgressFn | None = None,
) -> RunSummary:
    project = _get_or_create(session, Project, {"default_model": model}, name=spec.project)
    version = _get_or_create(
        session,
        PromptVersion,
        {"template": spec.prompt, "params": {"user_template": spec.user_template}},
        project_id=project.id,
        content_hash=prompt_hash(spec),
    )
    suite = _get_or_create(session, Suite, {}, project_id=project.id, name=spec.name)
    case_rows = _sync_cases(session, suite, spec)

    run = Run(suite=suite, prompt_version=version, model=model, params=spec.params)
    run.status = "running"
    session.add(run)
    session.commit()

    summary = RunSummary(run_id=run.id, status=run.status, total=len(spec.cases))
    consecutive_errors = 0
    for cs in spec.cases:
        if summary.tokens_spent >= max_tokens_per_run:
            summary.stopped_reason = (
                f"token budget reached ({summary.tokens_spent:,} of "
                f"MAX_TOKENS_PER_RUN={max_tokens_per_run:,}); "
                f"{summary.total - len(summary.cases)} case(s) not run"
            )
            break
        outcome = _run_case(session, spec, cs, case_rows[cs.id], run, complete_fn, summary)
        summary.cases.append(outcome)
        summary.outcomes[outcome.outcome] += 1
        if on_case:
            on_case(outcome)

        consecutive_errors = consecutive_errors + 1 if outcome.outcome == "error" else 0
        if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
            summary.stopped_reason = (
                f"{consecutive_errors} model calls in a row failed, so the problem is "
                f"probably not the cases ({outcome.failures[0]}); "
                f"{summary.total - len(summary.cases)} case(s) not run"
            )
            break

    run.status = "failed" if summary.stopped_reason else "completed"
    run.error = summary.stopped_reason
    run.finished_at = datetime.now(UTC)
    session.commit()
    summary.status = run.status
    return summary


def _run_case(
    session: Session,
    spec: SuiteFile,
    cs: CaseSpec,
    case_row: Case,
    run: Run,
    complete_fn: CompleteFn,
    summary: RunSummary,
) -> CaseOutcome:
    messages = spec.messages_for(cs)
    key = cache_key(run.model, messages, run.params)
    result = Result(run=run, case=case_row)
    session.add(result)  # SQLAlchemy 2.0 no longer cascades this through the backref

    cached = session.get(Cache, key)
    if cached is not None:
        cached.hit_count += 1
        summary.cache_hits += 1
        result.cache_hit = True
        result.output = cached.output
        result.input_tokens = cached.input_tokens
        result.output_tokens = cached.output_tokens
        result.latency_ms = cached.latency_ms
        result.cost_usd = cached.cost_usd
    else:
        summary.api_calls += 1
        try:
            done = complete_fn(run.model, messages, run.params)
        except Exception as exc:
            result.error = describe_error(exc)
        else:
            cost = None if done.cost_usd is None else Decimal(str(done.cost_usd))
            result.output = done.text
            result.input_tokens = done.input_tokens
            result.output_tokens = done.output_tokens
            result.latency_ms = done.latency_ms
            result.cost_usd = cost
            summary.tokens_spent += done.input_tokens + done.output_tokens
            summary.cost_spent += cost or 0
            session.add(
                Cache(
                    key=key,
                    model=run.model,
                    output=done.text,
                    input_tokens=done.input_tokens,
                    output_tokens=done.output_tokens,
                    latency_ms=done.latency_ms,
                    cost_usd=cost,
                )
            )

    failures: list[str] = []
    if result.error is None:
        seen = Output(
            text=result.output or "",
            expect=cs.expect,
            latency_ms=result.latency_ms,
            cost_usd=None if result.cost_usd is None else float(result.cost_usd),
        )
        for g in spec.graders_for(cs):
            verdict = build(g.name, g.arg)(seen)
            result.grades.append(
                Grade(
                    grader_name=g.name,
                    grader_version=g.version,
                    score=verdict.score,
                    verdict=verdict.verdict,
                    reason=verdict.reason,
                    details={"arg": g.arg},
                )
            )
            if verdict.verdict == "fail":
                failures.append(f"{g.name}: {verdict.reason}")
    else:
        failures.append(f"model call failed: {result.error}")

    session.commit()  # per case, so a crash keeps everything done so far
    return CaseOutcome(cs.id, outcome_of(result), result.cache_hit, failures)
