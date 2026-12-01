"""Schema tests on in-memory SQLite — no Docker, no API key needed."""

from __future__ import annotations

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from diffscore.db import (
    Base,
    Cache,
    Case,
    Grade,
    HumanLabel,
    Project,
    PromptVersion,
    Result,
    Run,
    Suite,
)


def _seed(s: Session) -> Result:
    project = Project(name="support-bot")
    prompt = PromptVersion(project=project, template="Be helpful.", content_hash="a" * 64)
    suite = Suite(project=project, name="refunds")
    case = Case(suite=suite, key="refund-01", input={"question": "Can I get a refund?"})
    run = Run(suite=suite, prompt_version=prompt, model="gemini/gemini-3.5-flash-lite")
    result = Result(run=run, case=case, output="Yes, within 30 days.", input_tokens=12)
    s.add(result)
    s.flush()
    return result


def test_all_tables_exist() -> None:
    assert set(Base.metadata.tables) == {
        "project",
        "prompt_version",
        "suite",
        "case",
        "run",
        "result",
        "grade",
        "human_label",
        "cache",
        "judge_calibration",
    }


def test_full_chain_and_defaults(session: Session) -> None:
    result = _seed(session)
    session.add(
        Grade(result=result, grader_name="contains", grader_version="1", score=1.0, verdict="pass")
    )
    session.add(HumanLabel(result=result, verdict="pass"))
    session.add(Cache(key="b" * 64, model="m", output="o"))
    session.commit()

    assert result.run.status == "pending"
    assert result.cache_hit is False
    assert result.grades[0].details == {}
    assert result.run.created_at is not None


def test_suite_can_point_at_a_baseline_run(session: Session) -> None:
    result = _seed(session)
    result.run.suite.baseline_run_id = result.run.id
    session.commit()
    assert result.run.suite.baseline_run_id == result.run.id


@pytest.mark.parametrize(
    ("score", "verdict"),
    [(1.5, "pass"), (-0.1, "fail"), (0.5, "maybe")],
)
def test_grade_rejects_bad_score_or_verdict(session: Session, score: float, verdict: str) -> None:
    result = _seed(session)
    session.add(
        Grade(result=result, grader_name="g", grader_version="1", score=score, verdict=verdict)
    )
    with pytest.raises(IntegrityError):
        session.flush()


def test_one_result_per_case_per_run(session: Session) -> None:
    result = _seed(session)
    session.add(Result(run=result.run, case=result.case, output="dup"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_run_status_is_constrained(session: Session) -> None:
    result = _seed(session)
    result.run.status = "exploded"
    with pytest.raises(IntegrityError):
        session.flush()
