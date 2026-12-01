"""Your own pass/fail on outputs: the gold set the judge is measured against.

A label belongs to an *output*, not to a run. The same answer to the same case
reappears in every later run that hits the cache, so labels are matched on
(case, output text) and one label covers all of those runs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from diffscore.db import Case, HumanLabel, Result, Run

LabelVerdict = Literal["pass", "fail"]


class LabelError(ValueError):
    pass


def input_text(case: Case) -> str:
    """The case input as the user wrote it in the suite file."""
    data = case.input
    if set(data) == {"input"} and isinstance(data["input"], str):
        return data["input"]
    return json.dumps(data, ensure_ascii=False, indent=2)


@dataclass(frozen=True)
class LabelItem:
    result_id: int
    case_key: str
    input: str
    output: str


@dataclass(frozen=True)
class LabeledOutput:
    case_id: int
    case_key: str
    output: str
    verdict: LabelVerdict
    model: str  # the model that produced the output (for the self-preference check)


def _existing(
    session: Session, suite_id: int, grader: str | None
) -> dict[tuple[int, str], HumanLabel]:
    """(case_id, output) -> the newest label for it, from any run of the suite."""
    stmt = (
        select(HumanLabel)
        .join(HumanLabel.result)
        .join(Result.run)
        .where(Run.suite_id == suite_id)
        .options(selectinload(HumanLabel.result))
        .order_by(HumanLabel.id)
    )
    stmt = stmt.where(
        HumanLabel.grader_name.is_(None) if grader is None else HumanLabel.grader_name == grader
    )
    index: dict[tuple[int, str], HumanLabel] = {}
    for label in session.scalars(stmt):
        index[(label.result.case_id, label.result.output or "")] = label
    return index


def label_queue(
    session: Session, run_id: int, grader: str | None, *, relabel: bool = False
) -> list[LabelItem]:
    """Outputs of a run still waiting for your verdict, in case order."""
    run = session.scalars(
        select(Run)
        .options(selectinload(Run.results).selectinload(Result.case))
        .where(Run.id == run_id)
    ).first()
    if run is None:
        raise LabelError(f"no run with id {run_id}")
    done = {} if relabel else _existing(session, run.suite_id, grader)
    items = []
    for r in sorted(run.results, key=lambda r: r.id):
        if r.output is None or (r.case_id, r.output) in done:
            continue
        items.append(LabelItem(r.id, r.case.key, input_text(r.case), r.output))
    return items


def save_label(
    session: Session,
    result_id: int,
    grader: str | None,
    verdict: LabelVerdict,
    note: str | None = None,
) -> None:
    if verdict not in ("pass", "fail"):
        raise LabelError(f"a label is pass or fail, not {verdict!r}")
    label = session.scalars(
        select(HumanLabel).where(
            HumanLabel.result_id == result_id,
            HumanLabel.grader_name.is_(None)
            if grader is None
            else HumanLabel.grader_name == grader,
        )
    ).first()
    if label is None:
        label = HumanLabel(result_id=result_id, grader_name=grader)
        session.add(label)
    label.verdict = verdict
    label.note = note or None
    session.commit()


def labeled_outputs(session: Session, suite_id: int, grader: str | None) -> list[LabeledOutput]:
    """Every distinct labelled output of the suite, newest label winning."""
    index = _existing(session, suite_id, grader)
    if not index:
        return []
    result_ids = [label.result_id for label in index.values()]
    results = {
        r.id: r
        for r in session.scalars(
            select(Result)
            .options(selectinload(Result.case), selectinload(Result.run))
            .where(Result.id.in_(result_ids))
        )
    }
    out = []
    for (case_id, output), label in sorted(index.items(), key=lambda kv: kv[1].id):
        r = results[label.result_id]
        verdict: LabelVerdict = "pass" if label.verdict == "pass" else "fail"
        out.append(LabeledOutput(case_id, r.case.key, output, verdict, r.run.model))
    return out


def judges_in_run(session: Session, run_id: int) -> list[str]:
    """Display names of the judge graders a run's cases were configured with."""
    from diffscore.suite import GraderSpec

    names: list[str] = []
    cases = session.scalars(
        select(Case).join(Result, Result.case_id == Case.id).where(Result.run_id == run_id)
    )
    for case in cases:
        for g in case.graders:
            if g.get("name") == "judge":
                name = GraderSpec(name="judge", arg=g.get("arg")).display_name
                if name not in names:
                    names.append(name)
    return names


def rubric_lines(session: Session, run_id: int, grader: str) -> list[str]:
    """The rubric a labeller should judge against, so both judge the same thing."""
    from diffscore.suite import GraderSpec

    case = session.scalars(
        select(Case).join(Result, Result.case_id == Case.id).where(Result.run_id == run_id)
    ).first()
    for g in case.graders if case else []:
        spec = GraderSpec(name=g["name"], arg=g.get("arg"))
        if spec.display_name == grader and isinstance(spec.arg, dict):
            return [f"{c['name']}: {c['description']}" for c in spec.arg.get("rubric", [])]
    return []
