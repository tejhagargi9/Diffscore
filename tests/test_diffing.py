"""The diff engine end to end: two runs from a fake model, then the verdict."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.orm import Session

from diffscore.diffing import (
    DiffError,
    adopt_if_no_baseline,
    baseline_ids,
    diff_runs,
    previous_run,
    set_baseline,
    suite_baseline,
)
from diffscore.llm import CompleteFn, Completion, Message
from diffscore.runner import run_suite
from diffscore.suite import SuiteFile


def suite(n: int, prompt: str = "v1", extra: list[dict[str, Any]] | None = None) -> SuiteFile:
    cases: list[dict[str, Any]] = [
        {"id": f"c{i:02d}", "input": f"q{i}", "graders": [{"contains": "good"}]} for i in range(n)
    ]
    return SuiteFile.model_validate({"name": "s", "prompt": prompt, "cases": cases + (extra or [])})


def model_where(bad: set[str], broken: frozenset[str] = frozenset()) -> CompleteFn:
    """A fake model that answers 'good' except for the questions listed as bad."""

    def fn(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        q = messages[-1]["content"]
        if q in broken:
            raise RuntimeError("boom")
        return Completion("bad" if q in bad else "good", model, 1, 1, 10, None)

    return fn


def run(session: Session, spec: SuiteFile, fn: CompleteFn) -> int:
    return run_suite(session, spec, fn, model="fake", max_tokens_per_run=10**9).run_id


def test_a_real_regression_is_significant_and_fails_ci(session: Session) -> None:
    a = run(session, suite(60), model_where(set()))
    b = run(session, suite(60, "v2"), model_where({f"q{i}" for i in range(8)}))

    d = diff_runs(session, a, b)
    assert (d.regressed, d.improved, d.counts["unchanged"]) == (8, 0, 52)
    assert d.verdict == "regression"
    assert d.headline == "regression on 8 cases (p = 0.008)"
    assert d.exit_code == 1
    assert d.what_changed == "prompt changed"
    assert d.interval is not None
    assert d.interval.high < 0
    regressed = [c for c in d.cases if c.change == "regressed"]
    assert regressed[0].why == ["contains: missing 'good'"]


def test_a_two_case_wobble_is_not_called_a_regression(session: Session) -> None:
    a = run(session, suite(60), model_where({"q50"}))
    b = run(session, suite(60, "v2"), model_where({"q1", "q2", "q3"}))

    d = diff_runs(session, a, b)
    assert (d.regressed, d.improved) == (3, 1)
    assert d.verdict == "no_change"
    assert d.headline == "no significant change (p = 0.62)"
    assert d.exit_code == 0


def test_a_significant_improvement_exits_zero(session: Session) -> None:
    a = run(session, suite(30), model_where({f"q{i}" for i in range(10)}))
    b = run(session, suite(30, "v2"), model_where(set()))
    d = diff_runs(session, a, b)
    assert d.verdict == "improvement"
    assert d.headline.startswith("improvement on 10 cases (p = 0.002")
    assert d.exit_code == 0
    assert d.cases[0].why == ["was: contains: missing 'good'"]


def test_new_removed_and_errored_cases_stay_out_of_the_test(session: Session) -> None:
    old_only = [{"id": "gone", "input": "q-gone", "graders": ["equals"], "expect": "good"}]
    new_only = [{"id": "fresh", "input": "q-fresh", "graders": [{"contains": "good"}]}]
    a = run(session, suite(5, extra=old_only), model_where(set()))
    b = run(session, suite(5, "v2", extra=new_only), model_where(set(), broken=frozenset({"q0"})))

    d = diff_runs(session, a, b)
    by_key = {c.key: c.change for c in d.cases}
    assert by_key["c00"] == "excluded"
    assert by_key["fresh"] == "new"
    assert by_key["gone"] == "removed"
    assert d.paired == 4
    assert d.verdict == "no_change"


def test_same_prompt_same_model_is_reported_as_such(session: Session) -> None:
    a = run(session, suite(3), model_where(set()))
    b = run(session, suite(3), model_where(set()))
    d = diff_runs(session, a, b)
    assert d.what_changed == "same prompt, model and graders"
    assert d.headline == "no significant change (p = 1.00)"


def test_refuses_nonsense_comparisons(session: Session) -> None:
    a = run(session, suite(3), model_where(set()))
    other = SuiteFile.model_validate(
        {"name": "other", "prompt": "p", "cases": [{"id": "x", "input": "y"}]}
    )
    b = run(session, other, model_where(set()))
    with pytest.raises(DiffError, match="same suite"):
        diff_runs(session, a, b)
    with pytest.raises(DiffError, match="itself"):
        diff_runs(session, a, a)
    with pytest.raises(DiffError, match="no run"):
        diff_runs(session, a, 999)


def test_baseline_lifecycle(session: Session) -> None:
    first = run(session, suite(3), model_where(set()))
    assert suite_baseline(session, first) is None
    assert adopt_if_no_baseline(session, first) is True

    second = run(session, suite(3, "v2"), model_where(set()))
    assert adopt_if_no_baseline(session, second) is False  # already has one
    assert suite_baseline(session, second) == first
    assert suite_baseline(session, first) is None  # never itself
    assert previous_run(session, second) == first

    set_baseline(session, second)
    assert baseline_ids(session) == {second}


def test_only_completed_runs_can_be_baselines(session: Session) -> None:
    stopped = run_suite(session, suite(10), model_where(set()), model="f", max_tokens_per_run=2)
    assert stopped.status == "failed"
    with pytest.raises(DiffError, match="only a completed run"):
        set_baseline(session, stopped.run_id)
    assert adopt_if_no_baseline(session, stopped.run_id) is False


def test_min_flips_for_significance() -> None:
    from diffscore.diffing import min_flips_for_significance

    assert min_flips_for_significance(0.05) == 6  # 2 * 0.5**6 = 0.031; 5 gives 0.0625
    assert min_flips_for_significance(0.01) == 8


def test_a_suite_too_small_to_ever_be_significant_says_so(session: Session) -> None:
    a = run(session, suite(5), model_where(set()))
    b = run(session, suite(5, "v2"), model_where({"q0", "q1"}))
    d = diff_runs(session, a, b)
    assert d.verdict == "no_change"
    assert d.too_small_note is not None
    assert "only 5 comparable cases: at least 6 must flip" in d.too_small_note


def test_no_size_note_when_the_suite_is_big_enough(session: Session) -> None:
    a = run(session, suite(30), model_where(set()))
    b = run(session, suite(30, "v2"), model_where({"q0", "q1"}))
    assert diff_runs(session, a, b).too_small_note is None


def test_a_change_in_graders_is_named_not_blamed_on_the_prompt(session: Session) -> None:
    a = run(session, suite(4), model_where(set()))
    stricter = SuiteFile.model_validate(
        {**suite(4).model_dump(), "graders": [{"not_contains": "good"}]}
    )
    b = run(session, stricter, model_where(set()))
    d = diff_runs(session, a, b)
    assert d.regressed == 4  # every case now fails the new check ...
    assert d.what_changed == "graders changed (+not_contains)"  # ... and the header says why

    back = run(session, suite(4), model_where(set()))
    assert diff_runs(session, b, back).what_changed == "graders changed (-not_contains)"


def test_a_rewritten_judge_rubric_counts_as_a_grader_change() -> None:
    from diffscore.diffing import Diff, RunInfo

    info = RunInfo(1, 1, "s", "m", 1, "completed")
    d = Diff(
        a=info, b=info, cases=[], alpha=0.05, p_value=1.0, method="m", interval=None,
        graders_a=frozenset({("judge", "1-aaaa"), ("contains", "1")}),
        graders_b=frozenset({("judge", "1-bbbb"), ("contains", "1")}),
    )  # fmt: skip
    assert d.what_changed == "graders changed (judge rubric/version)"
