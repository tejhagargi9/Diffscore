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

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from diffscore.db import Cache, Case, Grade, Project, PromptVersion, Result, Run, Suite
from diffscore.graders import GraderDeps, GraderRuntimeError, Output, build
from diffscore.judge import check_not_self_judging, parse_config
from diffscore.llm import CompleteFn, Completion, Message, describe_error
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


def _store_cache(session: Session, **values: Any) -> None:
    """Insert a cache row, tolerating a concurrent worker that stored it first."""
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        session.execute(pg_insert(Cache).values(**values).on_conflict_do_nothing())
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert

        session.execute(sqlite_insert(Cache).values(**values).on_conflict_do_nothing())
    else:  # pragma: no cover
        session.add(Cache(**values))
    session.flush()


def cached_ask(
    session: Session,
    fn: CompleteFn,
    *,
    on_call: Callable[[], None] | None = None,
    on_spend: Callable[[Completion], None] | None = None,
) -> CompleteFn:
    """Wrap a model function with the content-hash cache.

    Used for generation and for the judge alike, so re-grading stored outputs
    with an unchanged rubric is free too. Params starting with `_` shape the
    cache key only (e.g. `_repeat` asks for a fresh sample) and are not sent.
    Failed calls are never cached.
    """

    def ask(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        key = cache_key(model, messages, params)
        hit = session.get(Cache, key)
        if hit is not None:
            hit.hit_count += 1
            return Completion(
                text=hit.output,
                model=model,
                input_tokens=hit.input_tokens or 0,
                output_tokens=hit.output_tokens or 0,
                latency_ms=hit.latency_ms or 0,
                cost_usd=None if hit.cost_usd is None else float(hit.cost_usd),
                cached=True,
            )
        if on_call:
            on_call()
        done = fn(model, messages, {k: v for k, v in params.items() if not k.startswith("_")})
        _store_cache(
            session,
            key=key,
            model=model,
            output=done.text,
            input_tokens=done.input_tokens,
            output_tokens=done.output_tokens,
            latency_ms=done.latency_ms,
            cost_usd=None if done.cost_usd is None else Decimal(str(done.cost_usd)),
        )
        if on_spend:
            on_spend(done)
        return done

    return ask


def check_judges(spec: SuiteFile, candidate_model: str) -> None:
    """Refuse to start a run whose judge would grade its own model's outputs."""
    for g in spec.all_graders():
        if g.name == "judge":
            check_not_self_judging(parse_config(g.arg), candidate_model)


def prepare_run(session: Session, spec: SuiteFile, *, model: str) -> Run:
    """Record the suite, prompt version and cases, and open a run. Executes nothing.

    Everything a case needs later is stored here, so a worker can execute any
    case from the database alone, without the suite file.
    """
    check_judges(spec, model)  # raises GraderConfigError before anything is written

    project = _get_or_create(session, Project, {"default_model": model}, name=spec.project)
    version = _get_or_create(
        session,
        PromptVersion,
        {"template": spec.prompt, "params": {"user_template": spec.user_template}},
        project_id=project.id,
        content_hash=prompt_hash(spec),
    )
    suite = _get_or_create(session, Suite, {}, project_id=project.id, name=spec.name)
    _sync_cases(session, suite, spec)

    run = Run(suite=suite, prompt_version=version, model=model, params=spec.params)
    run.status = "running"
    run.case_keys = [c.id for c in spec.cases]
    run.tokens_spent = 0
    run.cost_spent = Decimal(0)
    session.add(run)
    session.commit()
    return run


def spec_for_run(session: Session, run: Run) -> SuiteFile:
    """Rebuild the suite exactly as it was when the run was prepared."""
    cases = {
        c.key: c
        for c in session.scalars(
            select(Case).where(Case.suite_id == run.suite_id, Case.key.in_(run.case_keys))
        )
    }
    version = run.prompt_version
    return SuiteFile.model_validate(
        {
            "name": run.suite.name,
            "project": run.suite.project.name,
            "model": run.model,
            "prompt": version.template,
            "user_template": version.params.get("user_template", "{{input}}"),
            "params": run.params,
            "cases": [
                {
                    "id": key,
                    "input": _stored_input(cases[key].input),
                    "expect": cases[key].reference_output,
                    "graders": cases[key].graders,
                }
                for key in run.case_keys
            ],
        }
    )


def _stored_input(data: dict[str, Any]) -> str | dict[str, Any]:
    if set(data) == {"input"} and isinstance(data["input"], str):
        return data["input"]
    return data


def finalize_run(session: Session, run: Run, stopped_reason: str | None = None) -> None:
    """Close a run. A run with skipped cases (budget) is marked failed."""
    if stopped_reason is None:
        skipped = session.scalar(
            select(func.count())
            .select_from(Result)
            .where(Result.run_id == run.id, Result.error.like(f"{SKIPPED}%"))
        )
        if skipped:
            stopped_reason = f"{skipped} case(s) skipped: token budget reached"
    run.status = "failed" if stopped_reason else "completed"
    run.error = stopped_reason
    run.finished_at = datetime.now(UTC)
    session.commit()


SKIPPED = "skipped: "


def run_suite(
    session: Session,
    spec: SuiteFile,
    complete_fn: CompleteFn,
    *,
    model: str,
    max_tokens_per_run: int,
    on_case: ProgressFn | None = None,
) -> RunSummary:
    """Run every case in this process, in order. The CLI path; the API uses jobs."""
    run = prepare_run(session, spec, model=model)
    case_rows = {c.key: c for c in run.suite.cases}

    summary = RunSummary(run_id=run.id, status=run.status, total=len(spec.cases))

    def counted() -> None:
        summary.api_calls += 1

    def spent(done: Completion) -> None:
        summary.tokens_spent += done.input_tokens + done.output_tokens
        summary.cost_spent += Decimal(str(done.cost_usd or 0))

    ask = cached_ask(session, complete_fn, on_call=counted, on_spend=spent)
    deps = GraderDeps(ask=ask, candidate_model=model)

    consecutive_errors = 0
    stopped: str | None = None
    for cs in spec.cases:
        if summary.tokens_spent >= max_tokens_per_run:
            stopped = (
                f"token budget reached ({summary.tokens_spent:,} of "
                f"MAX_TOKENS_PER_RUN={max_tokens_per_run:,}); "
                f"{summary.total - len(summary.cases)} case(s) not run"
            )
            break
        outcome = run_case(session, spec, cs, case_rows[cs.id], run, ask, deps, summary)
        summary.cases.append(outcome)
        summary.outcomes[outcome.outcome] += 1
        if on_case:
            on_case(outcome)

        consecutive_errors = consecutive_errors + 1 if outcome.outcome == "error" else 0
        if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
            stopped = (
                f"{consecutive_errors} cases in a row errored, so the problem is "
                f"probably not the cases ({outcome.failures[0]}); "
                f"{summary.total - len(summary.cases)} case(s) not run"
            )
            break

    run.tokens_spent = summary.tokens_spent
    run.cost_spent = summary.cost_spent
    finalize_run(session, run, stopped)
    summary.stopped_reason = stopped
    summary.status = run.status
    return summary


def run_case(
    session: Session,
    spec: SuiteFile,
    cs: CaseSpec,
    case_row: Case,
    run: Run,
    ask: CompleteFn,
    deps: GraderDeps,
    summary: RunSummary,
) -> CaseOutcome:
    messages = spec.messages_for(cs)
    result = Result(run=run, case=case_row)
    session.add(result)  # SQLAlchemy 2.0 no longer cascades this through the backref

    try:
        done = ask(run.model, messages, run.params)
    except Exception as exc:
        result.error = describe_error(exc)
    else:
        result.cache_hit = done.cached
        if done.cached:
            summary.cache_hits += 1
        result.output = done.text
        result.input_tokens = done.input_tokens
        result.output_tokens = done.output_tokens
        result.latency_ms = done.latency_ms
        result.cost_usd = None if done.cost_usd is None else Decimal(str(done.cost_usd))

    failures: list[str] = []
    if result.error is None:
        seen = Output(
            text=result.output or "",
            expect=cs.expect,
            latency_ms=result.latency_ms,
            cost_usd=None if result.cost_usd is None else float(result.cost_usd),
            input=messages[-1]["content"],  # the case input only: the judge never sees the prompt
        )
        for g in spec.graders_for(cs):
            try:
                verdict = build(g.name, g.arg, deps)(seen)
            except GraderRuntimeError as exc:
                # The output is not at fault: report an error and keep it out of the verdict.
                result.error = f"{g.display_name} could not grade: {describe_error(exc)}"
                failures = [result.error]
                break
            result.grades.append(
                Grade(
                    grader_name=g.display_name,
                    grader_version=g.version,
                    score=verdict.score,
                    verdict=verdict.verdict,
                    reason=verdict.reason,
                    details=verdict.details,
                )
            )
            if verdict.verdict == "fail":
                failures.append(f"{g.display_name}: {verdict.reason}")
    else:
        failures.append(f"model call failed: {result.error}")

    session.commit()  # per case, so a crash keeps everything done so far
    return CaseOutcome(cs.id, outcome_of(result), result.cache_hit, failures)
