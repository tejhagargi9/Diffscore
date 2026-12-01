"""Labels and calibration with a fake judge whose agreement and biases are known."""

from __future__ import annotations

import json
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from diffscore.calibration import CalibrationError, calibrate, kappa, pearson
from diffscore.db import HumanLabel
from diffscore.labeling import judges_in_run, label_queue, labeled_outputs, save_label
from diffscore.llm import Completion, Message
from diffscore.runner import cached_ask, run_suite
from diffscore.suite import SuiteFile

JUDGE = {
    "model": "fake/judge",
    "rubric": [{"name": "correct", "description": "The answer is the word 'yes'."}],
}


def make_suite(n: int) -> SuiteFile:
    return SuiteFile.model_validate(
        {
            "name": "cal",
            "prompt": "p",
            "graders": [{"judge": JUDGE}],
            "cases": [{"id": f"c{i:02d}", "input": f"q{i}"} for i in range(n)],
        }
    )


class World:
    """Candidate says 'yes' or 'no'. The judge passes 'yes', plus whatever `lenient` lists."""

    def __init__(self, no: set[str], lenient: frozenset[str] = frozenset(), wordy: bool = False,
                 flaky: bool = False, position_biased: bool = False) -> None:  # fmt: skip
        self.no, self.lenient, self.wordy = no, lenient, wordy
        self.flaky, self.position_biased = flaky, position_biased
        self.asked: dict[str, int] = {}

    def __call__(self, model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        user = messages[-1]["content"]
        if model != "fake/judge":
            q = user
            text = "no" if q in self.no else "yes"
            if self.wordy and text == "yes":
                text = "yes, " + "certainly " * 30
            return Completion(text, model, 1, 1, 1, None)
        if "<response_1>" in user:
            better = "1" if self.position_biased else "tie"
            return Completion(json.dumps({"better": better}), model, 1, 1, 1, None)
        response = user.split("<response>\n")[1].split("\n</response>")[0]
        ok = response.startswith("yes") or response in self.lenient
        self.asked[user] = self.asked.get(user, 0) + 1
        if self.flaky and self.asked[user] > 1:  # a fresh sample disagrees with the first
            ok = not ok
        reply = {"criteria": {"correct": "pass" if ok else "fail"}, "evidence": response[:3]}
        return Completion(json.dumps(reply), model, 1, 1, 1, None)


def run(session: Session, spec: SuiteFile, world: World) -> int:
    return run_suite(session, spec, world, model="cand", max_tokens_per_run=10**9).run_id


def label_all(session: Session, run_id: int, wrong: frozenset[str] = frozenset()) -> None:
    """Label as a careful human would: 'yes' passes. Cases in `wrong` get the opposite."""
    for item in label_queue(session, run_id, "judge"):
        good = item.output.startswith("yes")
        if item.case_key in wrong:
            good = not good
        save_label(session, item.result_id, "judge", "pass" if good else "fail")


# ------------------------------------------------------------------ statistics


def test_kappa_matches_the_textbook_value() -> None:
    human = [True, True, False, False, True]
    judge = [True, False, False, False, True]
    value, note = kappa(human, judge)
    # p_o = 0.8, p_e = 0.6*0.4 + 0.4*0.6 = 0.48, kappa = (0.8-0.48)/0.52
    assert value == pytest.approx(0.32 / 0.52)
    assert note is None
    assert kappa([True, True], [True, True]) == (
        None,
        "every label and verdict is the same class, so kappa is undefined",
    )


def test_pearson_needs_variation() -> None:
    assert pearson([1, 2, 3, 4, 5], [2, 4, 6, 8, 10]) == pytest.approx(1.0)
    assert pearson([1, 1, 1, 1, 1], [1, 2, 3, 4, 5]) is None
    assert pearson([1, 2], [1, 2]) is None


# ------------------------------------------------------------------ labels


def test_labels_attach_to_outputs_not_runs(session: Session) -> None:
    spec = make_suite(4)
    world = World(no={"q0"})
    first = run(session, spec, world)
    assert judges_in_run(session, first) == ["judge"]
    assert len(label_queue(session, first, "judge")) == 4
    label_all(session, first)

    second = run(session, spec, world)  # same outputs, from the cache
    assert label_queue(session, second, "judge") == []  # already labelled
    assert len(label_queue(session, second, "judge", relabel=True)) == 4
    assert len(labeled_outputs(session, 1, "judge")) == 4


def test_relabelling_updates_instead_of_duplicating(session: Session) -> None:
    rid = run(session, make_suite(1), World(no=set()))
    item = label_queue(session, rid, "judge")[0]
    save_label(session, item.result_id, "judge", "pass")
    save_label(session, item.result_id, "judge", "fail", "changed my mind")
    assert session.scalar(select(func.count()).select_from(HumanLabel)) == 1
    assert labeled_outputs(session, 1, "judge")[0].verdict == "fail"


# ------------------------------------------------------------------ calibrate


def test_a_judge_that_agrees_with_you_is_trustworthy(session: Session) -> None:
    spec = make_suite(20)
    rid = run(session, spec, World(no={f"q{i}" for i in range(8)}))
    label_all(session, rid)

    r = calibrate(session, spec, cached_ask(session, World(no=set())), variance_cases=0)
    a = r.agreement
    assert (a.n, a.kappa, a.observed) == (20, 1.0, 1.0)
    assert a.ok
    assert r.self_preference.ok
    assert r.evidence_found == r.evidence_total == 20


def test_a_lenient_judge_is_caught(session: Session) -> None:
    spec = make_suite(20)
    # The judge passes 'no' as well: it agrees with you only on the 10 'yes' answers.
    lenient = World(no={f"q{i}" for i in range(10)}, lenient=frozenset({"no"}))
    rid = run(session, spec, lenient)
    label_all(session, rid)

    r = calibrate(session, spec, cached_ask(session, lenient), variance_cases=0)
    assert r.agreement.kappa == pytest.approx(0.0)
    assert r.agreement.judge_pass_human_fail == 10
    assert not r.agreement.ok


def test_rewriting_the_rubric_recalibrates_without_regenerating(session: Session) -> None:
    spec = make_suite(6)
    world = World(no={"q0", "q1"})
    rid = run(session, spec, world)
    label_all(session, rid)

    calls: list[str] = []

    def counting(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        calls.append(model)
        return world(model, messages, params)

    calibrate(session, spec, cached_ask(session, counting), variance_cases=0)
    assert calls == []  # same rubric: every verdict is already cached

    new_rubric = {**JUDGE, "rubric": [{"name": "correct", "description": "Says yes, clearly."}]}
    spec2 = SuiteFile.model_validate({**spec.model_dump(), "graders": [{"judge": new_rubric}]})
    calibrate(session, spec2, cached_ask(session, counting), variance_cases=0)
    assert calls == ["fake/judge"] * 6  # only the judge is asked again; nothing regenerated


def test_verbosity_bias_is_flagged(session: Session) -> None:
    spec = make_suite(12)
    rid = run(session, spec, World(no={f"q{i}" for i in range(6)}, wordy=True))
    label_all(session, rid)
    r = calibrate(session, spec, cached_ask(session, World(no=set())), variance_cases=0)
    assert r.verbosity.r is not None and r.verbosity.r > 0.9
    assert r.verbosity.flagged


def test_position_bias_and_variance_are_measured(session: Session) -> None:
    spec = make_suite(6)
    a = run(session, spec, World(no=set()))
    label_all(session, a)
    b = run(session, SuiteFile.model_validate({**spec.model_dump(), "prompt": "p2"}),
            World(no={"q0", "q1", "q2"}))  # fmt: skip
    label_all(session, b)

    biased_world = World(no=set(), position_biased=True)
    biased = calibrate(session, spec, cached_ask(session, biased_world), variance_cases=0)
    assert biased.position is not None
    assert (biased.position.pairs, biased.position.consistent) == (3, 0)
    assert biased.position.flagged

    flaky_world = World(no=set(), flaky=True)
    flaky = calibrate(session, spec, cached_ask(session, flaky_world))
    assert flaky.variance is not None
    assert flaky.variance.flipped == flaky.variance.cases > 0
    assert flaky.variance.flagged


def test_self_preference_is_reported(session: Session) -> None:
    spec = make_suite(3)
    rid = run(session, spec, World(no=set()))
    label_all(session, rid)
    same = {**JUDGE, "model": "other/cand"}
    spec2 = SuiteFile.model_validate({**spec.model_dump(), "graders": [{"judge": same}]})
    r = calibrate(session, spec2, cached_ask(session, World(no=set())), variance_cases=0)
    assert not r.self_preference.ok


def test_calibrate_explains_what_is_missing(session: Session) -> None:
    spec = make_suite(2)
    with pytest.raises(CalibrationError, match="never been run"):
        calibrate(session, spec, cached_ask(session, World(no=set())))
    run(session, spec, World(no=set()))
    with pytest.raises(CalibrationError, match="no labels yet"):
        calibrate(session, spec, cached_ask(session, World(no=set())))
    plain = SuiteFile.model_validate(
        {"name": "cal", "prompt": "p", "cases": [{"id": "a", "input": "b"}]}
    )
    with pytest.raises(CalibrationError, match="no `judge` grader"):
        calibrate(session, plain, cached_ask(session, World(no=set())))


def test_disagreements_are_listed_and_reports_are_saved(session: Session) -> None:
    from diffscore.calibration import save_report
    from diffscore.db import JudgeCalibration

    spec = make_suite(6)
    lenient = World(no={"q0", "q1"}, lenient=frozenset({"no"}))
    rid = run(session, spec, lenient)
    label_all(session, rid)

    r = calibrate(session, spec, cached_ask(session, lenient), variance_cases=0)
    assert [(d.case_key, d.human, d.judge) for d in r.disagreements] == [
        ("c00", "fail", "pass"),
        ("c01", "fail", "pass"),
    ]
    assert r.disagreements[0].output == "no"

    row = save_report(session, r)
    stored = session.get(JudgeCalibration, row.id)
    assert stored is not None
    assert (stored.grader_name, stored.labels, stored.judge_pass_human_fail) == ("judge", 6, 2)
    assert stored.kappa == r.agreement.kappa
