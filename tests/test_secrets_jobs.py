"""Key handling and queue-job behaviour (resume, budget), without the HTTP layer."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from diffscore import jobs
from diffscore.config import get_settings
from diffscore.db import Run
from diffscore.llm import Completion, Message
from diffscore.runner import prepare_run
from diffscore.secrets import (
    Redactor,
    SecretsError,
    decrypt_keys,
    encrypt_keys,
    provider_for,
    redact,
    scrub_event,
)
from diffscore.suite import SuiteFile

KEY = "AIzaSyD-not-a-real-key-123456789012"


@pytest.fixture
def fernet(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("FERNET_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_keys_round_trip_and_are_ciphertext(fernet: None) -> None:
    blob = encrypt_keys({"gemini": KEY})
    assert KEY.encode() not in blob
    assert decrypt_keys(blob) == {"gemini": KEY}
    assert decrypt_keys(None) == {}
    with pytest.raises(SecretsError, match="unknown provider"):
        encrypt_keys({"aol": "x"})


def test_no_fernet_key_means_no_storage(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FERNET_KEY", "")
    get_settings.cache_clear()
    with pytest.raises(SecretsError, match="FERNET_KEY is not set"):
        encrypt_keys({"gemini": KEY})
    get_settings.cache_clear()


def test_redaction_catches_key_shapes_everywhere() -> None:
    assert redact(f"calling with {KEY} now") == "calling with [redacted] now"
    assert redact("sk-proj-abcdefghijklmnop1234") == "[redacted]"
    event = {"extra": {"headers": [f"x-goog-api-key: {KEY}"]}, "n": 3}
    assert scrub_event(event) == {"extra": {"headers": ["x-goog-api-key: [redacted]"]}, "n": 3}

    record = logging.LogRecord("x", logging.INFO, __file__, 1, "key=%s", (KEY,), None)
    Redactor().filter(record)
    assert KEY not in record.getMessage()


def test_provider_for() -> None:
    assert provider_for("gemini/gemini-3.5-flash-lite") == "gemini"
    assert provider_for("groq/llama-3.3-70b-versatile") == "groq"
    assert provider_for("ollama/llama3") is None


# ------------------------------------------------------------------ jobs


def fake(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
    return Completion("good", model, 50, 50, 1, None)


@pytest.fixture
def job_env(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> Session:
    monkeypatch.setattr(jobs, "make_session", lambda: Session(engine, expire_on_commit=False))
    monkeypatch.setattr(jobs, "_paced", lambda: fake)
    return Session(engine, expire_on_commit=False)


def spec(n: int) -> SuiteFile:
    return SuiteFile.model_validate(
        {"name": "j", "prompt": "p", "cases": [{"id": f"c{i}", "input": f"q{i}"} for i in range(n)]}
    )


def test_case_jobs_resume_and_finalize(job_env: Session) -> None:
    run = prepare_run(job_env, spec(3), model="m")
    assert jobs.case_job(run.id, "c0") == "ungraded"
    assert jobs.case_job(run.id, "c0") == "already done"  # a retried job does nothing twice
    for key in ("c1", "c2"):
        jobs.case_job(run.id, key)
    assert jobs.finalize_job(run.id) == "completed"
    job_env.expire_all()
    done = job_env.get(Run, run.id)
    assert done is not None and done.tokens_spent == 300


def test_budget_skips_cases_and_fails_the_run(
    job_env: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MAX_TOKENS_PER_RUN", "150")
    get_settings.cache_clear()
    run = prepare_run(job_env, spec(3), model="m")
    results = [jobs.case_job(run.id, k) for k in ("c0", "c1", "c2")]
    assert results == ["ungraded", "ungraded", "skipped"]  # 100 tokens each; stop past 150
    assert jobs.finalize_job(run.id) == "failed"
    job_env.expire_all()
    failed = job_env.get(Run, run.id)
    assert failed is not None and "token budget" in (failed.error or "")
    get_settings.cache_clear()
