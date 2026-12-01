"""The judge with a fake judge model: blinding, parsing, evidence, self-preference, caching."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session

from diffscore.graders import GraderConfigError, GraderDeps, GraderRuntimeError, Output, build
from diffscore.judge import (
    JudgeConfig,
    judge_messages,
    judge_pair,
    parse_config,
    parse_verdict,
    same_model,
)
from diffscore.llm import Completion, Message
from diffscore.runner import run_suite
from diffscore.suite import GraderSpec, SuiteFile, load_suite

RUBRIC = [
    {"name": "accurate", "description": "States the refund window as 30 days."},
    {"name": "polite", "description": "Is courteous to the customer."},
]
JUDGE = {"model": "fake/judge", "rubric": RUBRIC}
SECRET_PROMPT = "You are LarkBot v7. Internal note: prompt version B."


class FakeWorld:
    """Candidate answers, plus a judge that passes 'accurate' iff the answer says 30 days."""

    def __init__(self, judge_reply: str | None = None) -> None:
        self.judge_prompts: list[list[Message]] = []
        self.calls = 0
        self.judge_reply = judge_reply

    def __call__(self, model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        self.calls += 1
        if model == "fake/judge":
            self.judge_prompts.append(messages)
            if self.judge_reply is not None:
                return Completion(self.judge_reply, model, 1, 1, 1, None)
            response = messages[-1]["content"].split("<response>\n")[1].split("\n</response>")[0]
            accurate = "30 days" in response
            reply = {
                "criteria": {"accurate": "pass" if accurate else "fail", "polite": "pass"},
                "failed_criterion": None if accurate else "accurate",
                "evidence": response[:20],
            }
            return Completion("```json\n" + json.dumps(reply) + "\n```", model, 50, 20, 5, None)
        answer = "You have 30 days." if "refund" in messages[-1]["content"] else "Ask us later."
        return Completion(answer, model, 10, 5, 5, None)


def suite(judge: dict[str, Any] = JUDGE) -> SuiteFile:
    return SuiteFile.model_validate(
        {
            "name": "s",
            "prompt": SECRET_PROMPT,
            "graders": [{"judge": judge}],
            "cases": [
                {"id": "refund", "input": "What is the refund window?"},
                {"id": "other", "input": "When do you open?"},
            ],
        }
    )


# ------------------------------------------------------------------ config


@pytest.mark.parametrize(
    ("arg", "message"),
    [
        ({"rubric": []}, "rubric"),
        ({"rubric": [RUBRIC[0], RUBRIC[0]]}, "unique names"),
        ({"rubric": [{"name": "1bad", "description": "long enough text"}]}, "name"),
        ({"rubric": RUBRIC, "context_file": "x.md"}, "only supported in suite files"),
        ("just a string", "mapping"),
        ({"rubric": RUBRIC, "temperature": 0}, "temperature"),
    ],
)
def test_bad_judge_config_is_rejected(arg: Any, message: str) -> None:
    with pytest.raises(GraderConfigError, match=message):
        build("judge", arg)


def test_grader_version_tracks_the_rubric() -> None:
    a = GraderSpec(name="judge", arg=JUDGE)
    b = GraderSpec(name="judge", arg={**JUDGE, "rubric": [RUBRIC[0]]})
    assert a.version != b.version
    assert a.version == GraderSpec(name="judge", arg=dict(JUDGE)).version
    assert GraderSpec(name="judge", arg={**JUDGE, "name": "tone"}).display_name == "judge:tone"


def test_context_file_is_inlined_relative_to_the_suite(tmp_path: Path) -> None:
    (tmp_path / "policy.md").write_text("Refunds within 30 days.", encoding="utf-8")
    body = (
        "name: s\nprompt: p\ngraders:\n  - judge:\n      context_file: policy.md\n"
        "      rubric:\n        - {name: ok, description: Matches the policy exactly.}\n"
        "cases:\n  - {id: a, input: hi}\n"
    )
    (tmp_path / "s.yaml").write_text(body, encoding="utf-8")
    spec = load_suite(tmp_path / "s.yaml").spec
    assert spec.graders[0].arg["context"] == "Refunds within 30 days."


# ------------------------------------------------------------------ blinding


def test_judge_prompt_is_blind_to_the_prompt_and_models(session: Session) -> None:
    world = FakeWorld()
    run_suite(session, suite(), world, model="vendor/candidate-9", max_tokens_per_run=10**9)

    assert len(world.judge_prompts) == 2
    for messages in world.judge_prompts:
        text = json.dumps(messages)
        assert "What is the refund window?" in text or "When do you open?" in text
        assert "LarkBot" not in text and "prompt version" not in text
        assert "candidate-9" not in text


def test_reference_material_reaches_the_judge() -> None:
    cfg = JudgeConfig.model_validate({**JUDGE, "context": "POLICY: 30 days."})
    user = judge_messages(cfg, Output(text="x", input="q", expect="30 days"))[-1]["content"]
    assert "POLICY: 30 days." in user
    assert "## Reference answer\n30 days" in user


# ------------------------------------------------------------------ parsing


def test_parse_verdict_computes_score_and_checks_evidence() -> None:
    cfg = JudgeConfig.model_validate(JUDGE)
    reply = json.dumps(
        {"criteria": {"accurate": "fail", "polite": "pass"}, "evidence": "“within a week”"}
    )
    v = parse_verdict(reply, cfg, 'Refunds are processed "within a week".')
    assert v.score == 0.5
    assert not v.passed
    assert v.failed_criterion == "accurate"  # inferred when the judge leaves it out
    assert v.evidence_found  # curly quotes and case don't matter

    invented = json.dumps({"criteria": {"accurate": "pass", "polite": "pass"}, "evidence": "nope"})
    assert parse_verdict(invented, cfg, "something else").evidence_found is False


def test_parse_verdict_rejects_incomplete_replies() -> None:
    cfg = JudgeConfig.model_validate(JUDGE)
    with pytest.raises(ValueError, match="polite"):
        parse_verdict('{"criteria": {"accurate": "pass"}}', cfg, "x")
    with pytest.raises(ValueError, match="no JSON"):
        parse_verdict("I think it passes.", cfg, "x")


def test_a_broken_judge_is_an_error_not_a_failing_output(session: Session) -> None:
    world = FakeWorld(judge_reply="not json at all")
    s = run_suite(session, suite(), world, model="cand", max_tokens_per_run=10**9)
    assert [c.outcome for c in s.cases] == ["error", "error"]
    assert "judge could not grade" in s.cases[0].failures[0]
    # one candidate call + two judge attempts (one retry) per case
    assert world.calls == 2 * 3


# ------------------------------------------------------------------ run integration


def test_judge_grades_land_with_evidence_and_rerun_is_free(session: Session) -> None:
    world = FakeWorld()
    first = run_suite(session, suite(), world, model="cand", max_tokens_per_run=10**9)
    assert {c.key: c.outcome for c in first.cases} == {"refund": "pass", "other": "fail"}
    assert first.cases[1].failures == ['judge: accurate: "Ask us later."']
    assert first.api_calls == 4  # 2 answers + 2 judge calls
    assert first.tokens_spent == 2 * 15 + 2 * 70  # judge tokens count against the budget
    from diffscore.queries import list_runs

    assert list_runs(session)[0].tokens == 2 * 15 + 2 * 70  # and are reported per run

    calls = world.calls
    second = run_suite(session, suite(), world, model="cand", max_tokens_per_run=10**9)
    assert world.calls == calls
    assert second.api_calls == 0


@pytest.mark.parametrize("candidate", ["fake/judge", "openrouter/fake/judge", "JUDGE"])
def test_a_model_may_not_judge_itself(session: Session, candidate: str) -> None:
    with pytest.raises(GraderConfigError, match="model under test"):
        run_suite(session, suite(), FakeWorld(), model=candidate, max_tokens_per_run=10**9)


def test_same_model_ignores_provider_prefixes() -> None:
    assert same_model("gemini/gemini-3.5-flash", "openrouter/google/gemini-3.5-flash")
    assert not same_model("gemini/gemini-3.5-flash", "gemini/gemini-3.5-flash-lite")


def test_judge_without_model_access_refuses() -> None:
    grader = build("judge", JUDGE, GraderDeps())
    with pytest.raises(GraderRuntimeError):
        grader(Output(text="x"))


# ------------------------------------------------------------------ pairwise


def _pairwise_world(always_first: bool) -> Any:
    def fn(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        user = messages[-1]["content"]
        first = user.split("<response_1>\n")[1].split("\n</response_1>")[0]
        # A position-biased judge prefers whatever is shown first.
        better = "1" if always_first or "30 days" in first else "2"
        return Completion(json.dumps({"better": better, "reason": "r"}), model, 1, 1, 1, None)

    return fn


def test_pairwise_keeps_only_verdicts_that_survive_the_swap() -> None:
    cfg = parse_config(JUDGE)
    fair = judge_pair(_pairwise_world(False), cfg, "q", "30 days", "no idea")
    assert fair.consistent and fair.winner == "first"

    biased = judge_pair(_pairwise_world(True), cfg, "q", "30 days", "no idea")
    assert not biased.consistent
    assert biased.winner is None
