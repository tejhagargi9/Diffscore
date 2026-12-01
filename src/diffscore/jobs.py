"""Queue jobs for runs started from the API: one job per case, then a final one.

One job per case, not per run: a 500-case suite that dies at case 400 resumes
from 400 (a case that already has a result is skipped), and the progress bar is
real. A final job, which runs even if some case jobs failed, closes the run.

Workers run on Linux (RQ forks): `docker compose up worker`. With
QUEUE_SYNC=true jobs run inline in the API process instead, for development
without a worker and for tests.
"""

from __future__ import annotations

from decimal import Decimal
from functools import lru_cache
from typing import Any

from redis import Redis
from rq import Queue
from rq.job import Dependency, Job, Retry
from sqlalchemy import select, update

from diffscore.config import get_settings
from diffscore.db import Case, Result, Run
from diffscore.db.session import make_session
from diffscore.diffing import adopt_if_no_baseline
from diffscore.graders import GraderDeps
from diffscore.llm import CompleteFn, Completion, Message, complete, throttled
from diffscore.runner import SKIPPED, RunSummary, cached_ask, finalize_run, run_case, spec_for_run
from diffscore.secrets import decrypt_keys, install_log_redaction, provider_for

QUEUE_NAME = "diffscore"


@lru_cache
def redis_connection() -> Redis:
    return Redis.from_url(get_settings().redis_url)


def get_queue(connection: Redis | None = None) -> Queue:
    settings = get_settings()
    return Queue(
        QUEUE_NAME,
        connection=connection or redis_connection(),
        is_async=not settings.queue_sync,
    )


def enqueue_run(queue: Queue, run_id: int, case_keys: list[str]) -> list[Job]:
    """Queue every case of a run, then a job that closes it once all have finished."""
    jobs = [
        queue.enqueue(case_job, run_id, key, job_timeout=600, retry=Retry(max=2))
        for key in case_keys
    ]
    final = queue.enqueue(
        finalize_job, run_id, depends_on=Dependency(jobs=jobs, allow_failure=True)
    )
    return [*jobs, final]


# ------------------------------------------------------------------ model access


@lru_cache
def _paced() -> CompleteFn:
    """The real model call, paced per model, shared by every job in this worker."""
    settings = get_settings()
    return throttled(
        complete,
        settings.model_rpm,
        per_model={settings.judge_model: settings.judge_rpm or settings.model_rpm},
    )


def model_fn(provider_keys: dict[str, str]) -> CompleteFn:
    """Call models with the project's own keys where it has them.

    The key is added after the cache layer, so it never enters a cache key, a
    stored row or a log line. Without a project key the server's env key is used.
    """
    paced = _paced()

    def call(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        provider = provider_for(model)
        if provider and provider in provider_keys:
            params = {**params, "api_key": provider_keys[provider]}
        return paced(model, messages, params)

    return call


# ------------------------------------------------------------------ jobs


def case_job(run_id: int, case_key: str) -> str:
    install_log_redaction()
    session = make_session()
    try:
        run = session.get(Run, run_id)
        if run is None or run.status != "running":
            return "run not running"
        case_row = session.scalar(
            select(Case).where(Case.suite_id == run.suite_id, Case.key == case_key)
        )
        if case_row is None:
            return "case not found"
        done = session.scalar(
            select(Result.id).where(Result.run_id == run_id, Result.case_id == case_row.id)
        )
        if done is not None:
            return "already done"  # a retried or resumed job

        settings = get_settings()
        if (run.tokens_spent or 0) >= settings.max_tokens_per_run:
            session.add(Result(run=run, case=case_row, error=f"{SKIPPED}token budget reached"))
            session.commit()
            return "skipped"

        spec = spec_for_run(session, run)
        cs = next(c for c in spec.cases if c.id == case_key)
        summary = RunSummary(run_id=run_id, status=run.status, total=len(spec.cases))

        def spent(c: Completion) -> None:
            summary.tokens_spent += c.input_tokens + c.output_tokens
            summary.cost_spent += Decimal(str(c.cost_usd or 0))

        # A visitor's per-run keys win over the project's stored ones.
        keys = decrypt_keys(run.suite.project.provider_keys_encrypted)
        keys |= decrypt_keys(run.provider_keys_encrypted)
        ask = cached_ask(session, model_fn(keys), on_spend=spent)
        outcome = run_case(
            session, spec, cs, case_row, run, ask, GraderDeps(ask, run.model), summary
        )
        # Atomic, so concurrent workers can't lose each other's spend.
        session.execute(
            update(Run)
            .where(Run.id == run_id)
            .values(
                tokens_spent=Run.tokens_spent + summary.tokens_spent,
                cost_spent=Run.cost_spent + summary.cost_spent,
            )
        )
        session.commit()
        return outcome.outcome
    finally:
        session.close()


def finalize_job(run_id: int) -> str:
    session = make_session()
    try:
        run = session.get(Run, run_id)
        if run is None:
            return "no run"
        if run.status == "running":
            run.provider_keys_encrypted = None  # a visitor's keys live only as long as the run
            finalize_run(session, run)
            adopt_if_no_baseline(session, run_id)
        return run.status
    finally:
        session.close()
