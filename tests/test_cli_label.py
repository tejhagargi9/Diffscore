"""The interactive `diffscore label` loop, driven with typed keystrokes."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from typer.testing import CliRunner

from diffscore import cli
from diffscore.db import HumanLabel
from diffscore.llm import Completion, Message
from diffscore.runner import run_suite
from diffscore.suite import SuiteFile

JUDGE = {"model": "fake/judge", "rubric": [{"name": "kind", "description": "Answer is kind."}]}


def world(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
    if model == "fake/judge":
        return Completion('{"criteria": {"kind": "pass"}, "evidence": "Hi"}', model, 1, 1, 1, None)
    return Completion(f"Hi, about {messages[-1]['content']}", model, 1, 1, 1, None)


@pytest.fixture
def labelled_run(session: Session, monkeypatch: pytest.MonkeyPatch) -> int:
    import diffscore.db.session as db_session

    monkeypatch.setattr(db_session, "make_session", lambda: session)
    monkeypatch.setattr(session, "close", lambda: None)  # the CLI closes; the test still needs it
    spec = SuiteFile.model_validate(
        {
            "name": "s",
            "prompt": "SECRET SYSTEM PROMPT",
            "graders": [{"judge": JUDGE}],
            "cases": [{"id": f"c{i}", "input": f"topic {i}"} for i in range(3)],
        }
    )
    return run_suite(session, spec, world, model="cand", max_tokens_per_run=10**9).run_id


def test_label_loop_saves_verdicts_and_hides_the_judge(session: Session, labelled_run: int) -> None:
    result = CliRunner().invoke(
        cli.app, ["label", str(labelled_run)], input="x\np\nf\ntoo curt\nq\n"
    )
    assert result.exit_code == 0, result.output
    assert "Labelling run" in result.output and "kind: Answer is kind." in result.output
    assert "topic 0" in result.output  # the input is shown ...
    assert "SECRET SYSTEM PROMPT" not in result.output  # ... the prompt under test is not
    assert "meets every criterion" not in result.output  # nor the judge's verdict
    assert "saved 2 label(s)" in result.output

    labels = session.scalars(select(HumanLabel).order_by(HumanLabel.id)).all()
    assert [(lab.grader_name, lab.verdict, lab.note) for lab in labels] == [
        ("judge", "pass", None),
        ("judge", "fail", "too curt"),
    ]

    again = CliRunner().invoke(cli.app, ["label", str(labelled_run)], input="q\n")
    assert "1/1" in again.output  # only the unlabelled output is left
