"""The nine tables from the build spec.

The rule the whole schema serves: generation (`result`) and grading (`grade`)
are separate rows, so stored outputs can be re-graded without paying for
another model call. `prompt_version` and `run` are immutable snapshots, so a
diff between two runs is a join, not a recomputation.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from diffscore.db.base import Base

VERDICTS = ("pass", "fail")
RUN_STATUSES = ("pending", "running", "completed", "failed", "cancelled")


def _in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({quoted})"


class _Timestamped:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Project(_Timestamped, Base):
    """A user's app under test. Owns provider keys and the default model."""

    __tablename__ = "project"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    default_model: Mapped[str | None] = mapped_column(String(200))
    # Fernet ciphertext of a JSON {provider: key} map. Never returned by the API.
    provider_keys_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)

    prompt_versions: Mapped[list[PromptVersion]] = relationship(back_populates="project")
    suites: Mapped[list[Suite]] = relationship(back_populates="project")


class PromptVersion(_Timestamped, Base):
    """Prompt template text and params. Immutable — a change is a new row."""

    __tablename__ = "prompt_version"
    __table_args__ = (UniqueConstraint("project_id", "content_hash"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"))
    template: Mapped[str] = mapped_column(Text)
    params: Mapped[dict[str, Any]] = mapped_column(default=dict)
    content_hash: Mapped[str] = mapped_column(String(64))  # sha256 hex of template + params
    label: Mapped[str | None] = mapped_column(String(200))

    project: Mapped[Project] = relationship(back_populates="prompt_versions")


class Suite(_Timestamped, Base):
    """A named set of cases. Points at the run new runs are diffed against."""

    __tablename__ = "suite"
    __table_args__ = (UniqueConstraint("project_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(200))
    # suite -> run -> suite is a cycle; use_alter adds this FK after both tables exist.
    baseline_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("run.id", ondelete="SET NULL", use_alter=True)
    )

    project: Mapped[Project] = relationship(back_populates="suites")
    cases: Mapped[list[Case]] = relationship(back_populates="suite")
    runs: Mapped[list[Run]] = relationship(back_populates="suite", foreign_keys="Run.suite_id")


class Case(_Timestamped, Base):
    """One test input, an optional reference output, and per-case graders.

    `key` is the stable id from the suite file. Runs are diffed by joining on it.
    """

    __tablename__ = "case"
    __table_args__ = (UniqueConstraint("suite_id", "key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("suite.id", ondelete="CASCADE"))
    key: Mapped[str] = mapped_column(String(200))
    input: Mapped[dict[str, Any]] = mapped_column()
    reference_output: Mapped[str | None] = mapped_column(Text)
    graders: Mapped[list[Any]] = mapped_column(default=list)

    suite: Mapped[Suite] = relationship(back_populates="cases")


class Run(_Timestamped, Base):
    """One execution of suite x prompt_version x model. The unit you diff."""

    __tablename__ = "run"
    __table_args__ = (CheckConstraint(_in("status", RUN_STATUSES), name="status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("suite.id", ondelete="CASCADE"), index=True)
    prompt_version_id: Mapped[int] = mapped_column(ForeignKey("prompt_version.id"))
    model: Mapped[str] = mapped_column(String(200))
    params: Mapped[dict[str, Any]] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    error: Mapped[str | None] = mapped_column(Text)  # why a run stopped early
    # The case ids in this run, in order: the suite as it was when the run started.
    case_keys: Mapped[list[Any]] = mapped_column(default=list)
    # A visitor's own provider keys for this run only (Fernet ciphertext); wiped
    # when the run finishes. Never returned by the API.
    provider_keys_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    # Everything this run paid for: answers and judge calls, cache hits excluded.
    tokens_spent: Mapped[int | None] = mapped_column(Integer)
    cost_spent: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    suite: Mapped[Suite] = relationship(back_populates="runs", foreign_keys=[suite_id])
    prompt_version: Mapped[PromptVersion] = relationship()
    results: Mapped[list[Result]] = relationship(back_populates="run")


class Result(_Timestamped, Base):
    """Raw model output for one case in one run. No score here — that's the point."""

    __tablename__ = "result"
    __table_args__ = (UniqueConstraint("run_id", "case_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("run.id", ondelete="CASCADE"))
    case_id: Mapped[int] = mapped_column(ForeignKey("case.id", ondelete="CASCADE"))
    output: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    cache_hit: Mapped[bool] = mapped_column(default=False)

    run: Mapped[Run] = relationship(back_populates="results")
    case: Mapped[Case] = relationship()
    grades: Mapped[list[Grade]] = relationship(back_populates="result")
    human_labels: Mapped[list[HumanLabel]] = relationship(back_populates="result")


class Grade(_Timestamped, Base):
    """One grader's verdict on one result. Many per result; re-runnable.

    Carrying `grader_version` is what lets you show a score moving because the
    rubric changed, not just because the prompt did. `details` holds judge
    output such as `failed_criterion` and `evidence`.
    """

    __tablename__ = "grade"
    __table_args__ = (
        CheckConstraint(_in("verdict", VERDICTS), name="verdict"),
        CheckConstraint("score >= 0 AND score <= 1", name="score_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int] = mapped_column(ForeignKey("result.id", ondelete="CASCADE"), index=True)
    grader_name: Mapped[str] = mapped_column(String(100))
    grader_version: Mapped[str] = mapped_column(String(50))
    score: Mapped[float] = mapped_column(Float)
    verdict: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict[str, Any]] = mapped_column(default=dict)

    result: Mapped[Result] = relationship(back_populates="grades")


class HumanLabel(_Timestamped, Base):
    """Your own pass/fail on a result — the gold set the judge is measured against.

    `grader_name` scopes the label to one grader's criterion for per-grader
    kappa; NULL means an overall verdict on the output.
    """

    __tablename__ = "human_label"
    __table_args__ = (
        CheckConstraint(_in("verdict", VERDICTS), name="verdict"),
        UniqueConstraint("result_id", "grader_name", postgresql_nulls_not_distinct=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int] = mapped_column(ForeignKey("result.id", ondelete="CASCADE"))
    grader_name: Mapped[str | None] = mapped_column(String(100))
    verdict: Mapped[str] = mapped_column(String(10))
    note: Mapped[str | None] = mapped_column(Text)

    result: Mapped[Result] = relationship(back_populates="human_labels")


class Cache(_Timestamped, Base):
    """sha256(prompt + input + model + params) -> output. Makes reruns free."""

    __tablename__ = "cache"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    model: Mapped[str] = mapped_column(String(200))
    output: Mapped[str] = mapped_column(Text)
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    # The original call's latency, so latency graders give the same verdict on a rerun.
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    hit_count: Mapped[int] = mapped_column(Integer, default=0)


class JudgeCalibration(_Timestamped, Base):
    """One `diffscore calibrate` result: how far a judge agreed with your labels.

    Kept so every screen can show a judge's kappa beside its verdicts, and so
    you can see kappa move as the rubric is rewritten (grader_version).
    """

    __tablename__ = "judge_calibration"

    id: Mapped[int] = mapped_column(primary_key=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("suite.id", ondelete="CASCADE"), index=True)
    grader_name: Mapped[str] = mapped_column(String(100))
    grader_version: Mapped[str] = mapped_column(String(50))
    judge_model: Mapped[str] = mapped_column(String(200))
    labels: Mapped[int] = mapped_column(Integer)
    kappa: Mapped[float | None] = mapped_column(Float)
    agreement: Mapped[float] = mapped_column(Float)
    judge_pass_human_fail: Mapped[int] = mapped_column(Integer)
    judge_fail_human_pass: Mapped[int] = mapped_column(Integer)
    verbosity_r: Mapped[float | None] = mapped_column(Float)
    self_preference_ok: Mapped[bool] = mapped_column()
    position_pairs: Mapped[int | None] = mapped_column(Integer)
    position_consistent: Mapped[int | None] = mapped_column(Integer)
    variance_cases: Mapped[int | None] = mapped_column(Integer)
    variance_flipped: Mapped[int | None] = mapped_column(Integer)
    evidence_found: Mapped[int] = mapped_column(Integer)
    evidence_total: Mapped[int] = mapped_column(Integer)
