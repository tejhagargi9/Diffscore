"""The runner against a fake model: offline, deterministic, no API key."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from diffscore.db import Cache, Case, PromptVersion, Result
from diffscore.llm import Completion, Message
from diffscore.queries import list_runs, run_detail
from diffscore.runner import RunSummary, cache_key, run_suite
from diffscore.suite import SuiteFile

SUITE = {
    "name": "support",
    "prompt": "You are a support bot.",
    "params": {"temperature": 0},
    "graders": [{"not_contains": "**"}],
    "cases": [
        {"id": "refund", "input": "refund window?", "graders": [{"contains": "30 days"}]},
        {"id": "ship", "input": "ship to Canada?", "graders": [{"regex": "(?i)yes"}]},
        {"id": "boom", "input": "explode", "graders": [{"contains": "x"}]},
        {"id": "nograders", "input": "hello"},
    ],
}

ANSWERS = {
    "refund window?": "You have 30 days.",
    "ship to Canada?": "**Yes**, we do.",  # fails not_contains "**"
    "hello": "Hi there",
}


class FakeModel:
    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        self.calls += 1
        question = messages[-1]["content"]
        if question not in ANSWERS:
            raise RuntimeError('Provider said {"message": "model exploded"}')
        return Completion(ANSWERS[question], model, 10, 5, 120, 0.0001)


def run(
    session: Session, fake: FakeModel, spec: dict[str, Any] = SUITE, budget: int = 10**6
) -> RunSummary:
    return run_suite(
        session, SuiteFile.model_validate(spec), fake, model="fake/m", max_tokens_per_run=budget
    )


def test_first_run_grades_every_case(session: Session) -> None:
    fake = FakeModel()
    s = run(session, fake)

    assert s.status == "completed"
    assert fake.calls == 4
    assert {c.key: c.outcome for c in s.cases} == {
        "refund": "pass",
        "ship": "fail",
        "boom": "error",
        "nograders": "pass",  # no graders of its own, but the suite-level one applies
    }
    ship = next(c for c in s.cases if c.key == "ship")
    assert ship.failures == ["not_contains: found forbidden '**'"]
    boom = next(c for c in s.cases if c.key == "boom")
    assert boom.failures == ["model call failed: model exploded"]
    assert s.tokens_spent == 3 * 15


def test_second_run_makes_zero_api_calls(session: Session) -> None:
    fake = FakeModel()
    first = run(session, fake)
    calls_after_first = fake.calls

    second = run(session, fake)

    # Only the errored case is retried; errors are never cached.
    assert fake.calls - calls_after_first == 1
    assert second.cache_hits == 3
    assert [c.outcome for c in second.cases] == [c.outcome for c in first.cases]
    assert session.scalar(select(func.sum(Cache.hit_count))) == 3


def test_cache_hits_keep_original_latency_and_cost(session: Session) -> None:
    fake = FakeModel()
    run(session, fake)
    second = run(session, fake)
    _, rows = run_detail(session, second.run_id)
    refund = next(r for r in rows if r.key == "refund")
    assert refund.cache_hit
    assert refund.latency_ms == 120
    assert second.cost_spent == 0  # nothing new was paid for


def test_prompt_versions_and_cases_are_reused_across_runs(session: Session) -> None:
    fake = FakeModel()
    run(session, fake)
    run(session, fake)
    assert session.scalar(select(func.count()).select_from(PromptVersion)) == 1
    assert session.scalar(select(func.count()).select_from(Case)) == 4
    assert session.scalar(select(func.count()).select_from(Result)) == 8


def test_changing_the_prompt_misses_the_cache(session: Session) -> None:
    fake = FakeModel()
    run(session, fake)
    before = fake.calls
    run(session, fake, {**SUITE, "prompt": "You are a terse support bot."})
    assert fake.calls - before == 4
    assert session.scalar(select(func.count()).select_from(PromptVersion)) == 2


def test_token_budget_stops_the_run(session: Session) -> None:
    fake = FakeModel()
    s = run(session, fake, budget=20)  # one call costs 15 tokens
    assert s.status == "failed"
    assert fake.calls == 2
    assert s.stopped_reason is not None
    assert "2 case(s) not run" in s.stopped_reason


def test_cache_key_is_order_independent_for_params() -> None:
    msgs: list[Message] = [{"role": "user", "content": "hi"}]
    assert cache_key("m", msgs, {"a": 1, "b": 2}) == cache_key("m", msgs, {"b": 2, "a": 1})
    assert cache_key("m", msgs, {"a": 1}) != cache_key("m2", msgs, {"a": 1})


def test_queries_summarise_runs(session: Session) -> None:
    fake = FakeModel()
    run(session, fake)
    second = run(session, fake)
    rows = list_runs(session)
    assert [r.id for r in rows] == [second.run_id, second.run_id - 1]
    newest = rows[0]
    assert newest.total == 4
    assert newest.cache_hits == 3
    assert newest.outcomes["pass"] == 2
    assert list_runs(session, suite="other") == []


def test_a_case_with_no_graders_at_all_is_ungraded_not_passed(session: Session) -> None:
    spec = {**SUITE, "graders": [], "cases": [{"id": "nograders", "input": "hello"}]}
    s = run(session, FakeModel(), spec)
    assert [c.outcome for c in s.cases] == ["ungraded"]


def test_a_systemic_failure_stops_the_run_early(session: Session) -> None:
    def always_fails(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        raise RuntimeError("Invalid API key")

    cases = [{"id": f"c{i}", "input": f"q{i}"} for i in range(20)]
    s = run_suite(
        session,
        SuiteFile.model_validate({**SUITE, "cases": cases}),
        always_fails,
        model="fake/m",
        max_tokens_per_run=10**6,
    )
    assert s.status == "failed"
    assert len(s.cases) == 5
    assert s.stopped_reason is not None
    assert "Invalid API key" in s.stopped_reason
    assert "15 case(s) not run" in s.stopped_reason
