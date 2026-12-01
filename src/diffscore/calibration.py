"""How far to trust a judge: agreement with your labels, and its known biases.

`calibrate` re-judges every output you have labelled with the judge exactly as
the suite file defines it now. Rewrite the rubric and calibrate again: only
the judge is re-asked, no output is regenerated, and an unchanged rubric is
answered from the cache for free.

Reported per judge:

- **Cohen's kappa** against your labels. Below 0.6 the judge is close to
  guessing and the rubric needs rewriting.
- **Verbosity:** correlation of the judge's score with output length. Above
  0.3, length is buying score.
- **Self-preference:** whether any labelled output came from the judge's own model.
- **Position:** pairwise comparisons in both orders; how often the verdict
  survives the swap.
- **Variance:** the same output judged several times; how often the verdict
  flips. Temperature zero is not determinism.
- **Evidence:** how often the judge's quote really appears in the output.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session

from diffscore.db import JudgeCalibration, Project, Suite
from diffscore.graders import GraderRuntimeError, Output
from diffscore.judge import (
    JudgeConfig,
    JudgeVerdict,
    judge_pair,
    parse_config,
    run_judge,
    same_model,
)
from diffscore.labeling import LabeledOutput, LabelVerdict, labeled_outputs
from diffscore.llm import CompleteFn

if TYPE_CHECKING:
    from diffscore.suite import CaseSpec, SuiteFile

KAPPA_OK = 0.6
VERBOSITY_FLAG = 0.3
POSITION_OK = 0.8
VARIANCE_FLAG = 0.1
MIN_LABELS_ADVISED = 50


class CalibrationError(ValueError):
    pass


@dataclass(frozen=True)
class Agreement:
    n: int
    kappa: float | None
    observed: float  # raw agreement rate
    both_pass: int
    both_fail: int
    judge_pass_human_fail: int  # the judge is too lenient here
    judge_fail_human_pass: int  # the judge is too strict here
    note: str | None = None

    @property
    def ok(self) -> bool:
        return self.kappa is not None and self.kappa >= KAPPA_OK


@dataclass(frozen=True)
class Verbosity:
    n: int
    r: float | None

    @property
    def flagged(self) -> bool:
        return self.r is not None and self.r > VERBOSITY_FLAG


@dataclass(frozen=True)
class SelfPreference:
    judge_model: str
    output_models: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not any(same_model(self.judge_model, m) for m in self.output_models)


@dataclass(frozen=True)
class Position:
    pairs: int
    consistent: int

    @property
    def rate(self) -> float | None:
        return self.consistent / self.pairs if self.pairs else None

    @property
    def flagged(self) -> bool:
        return self.rate is not None and self.rate < POSITION_OK


@dataclass(frozen=True)
class Variance:
    cases: int
    repeats: int
    flipped: int
    mean_spread: float

    @property
    def flip_rate(self) -> float | None:
        return self.flipped / self.cases if self.cases else None

    @property
    def flagged(self) -> bool:
        return self.flip_rate is not None and self.flip_rate > VARIANCE_FLAG


@dataclass(frozen=True)
class Disagreement:
    case_key: str
    output: str
    human: LabelVerdict
    judge: LabelVerdict
    failed_criterion: str | None
    evidence: str


@dataclass(frozen=True)
class Report:
    suite_id: int
    grader: str
    version: str
    judge_model: str
    label_source: str  # which labels were used
    skipped: int  # labelled outputs whose case is no longer in the suite file
    errors: int  # outputs the judge failed to grade
    agreement: Agreement
    verbosity: Verbosity
    self_preference: SelfPreference
    position: Position | None
    variance: Variance | None
    evidence_found: int
    evidence_total: int
    disagreements: tuple[Disagreement, ...] = ()


Progress = Callable[[str], None]


def kappa(human: list[bool], judge: list[bool]) -> tuple[float | None, str | None]:
    if len(human) < 2:
        return None, "need at least 2 labelled outputs"
    if len(set(human) | set(judge)) < 2:
        return None, "every label and verdict is the same class, so kappa is undefined"
    # Cohen's kappa: agreement beyond what the two raters' base rates give by chance.
    n = len(human)
    observed = sum(h == j for h, j in zip(human, judge, strict=True)) / n
    human_pass, judge_pass = sum(human) / n, sum(judge) / n
    chance = human_pass * judge_pass + (1 - human_pass) * (1 - judge_pass)
    if chance >= 1:
        return None, "kappa is undefined for these labels (one class only)"
    return (observed - chance) / (1 - chance), None


def pearson(x: list[float], y: list[float]) -> float | None:
    if len(x) < 5 or len(set(x)) < 2 or len(set(y)) < 2:
        return None
    return statistics.correlation(x, y)


def _suite_id(session: Session, spec: SuiteFile) -> int:
    suite_id = session.scalar(
        select(Suite.id)
        .join(Project, Suite.project_id == Project.id)
        .where(Project.name == spec.project, Suite.name == spec.name)
    )
    if suite_id is None:
        raise CalibrationError(f"suite {spec.name!r} has never been run, so nothing is labelled")
    return suite_id


def _judge_config(spec: SuiteFile, grader: str | None) -> tuple[str, str, JudgeConfig]:
    judges = [g for g in spec.all_graders() if g.name == "judge"]
    if not judges:
        raise CalibrationError("this suite has no `judge` grader to calibrate")
    if grader is None:
        if len(judges) > 1:
            names = ", ".join(g.display_name for g in judges)
            raise CalibrationError(
                f"several judges in this suite ({names}); pick one with --grader"
            )
        chosen = judges[0]
    else:
        matches = [g for g in judges if g.display_name == grader]
        if not matches:
            raise CalibrationError(f"no judge named {grader!r} in this suite")
        chosen = matches[0]
    return chosen.display_name, chosen.version, parse_config(chosen.arg)


def calibrate(
    session: Session,
    spec: SuiteFile,
    ask: CompleteFn,
    *,
    grader: str | None = None,
    position_pairs: int = 10,
    variance_cases: int = 20,
    repeats: int = 3,
    progress: Progress | None = None,
) -> Report:
    name, version, cfg = _judge_config(spec, grader)
    suite_id = _suite_id(session, spec)

    labels = labeled_outputs(session, suite_id, name)
    source = f"labels for {name}"
    if not labels:
        labels = labeled_outputs(session, suite_id, None)
        source = "overall labels (none recorded for this judge yet)"
    if not labels:
        raise CalibrationError(
            f"no labels yet. Label outputs with `diffscore label <run> --grader {name}`"
        )

    cases: dict[str, CaseSpec] = {c.id: c for c in spec.cases}
    usable = [lab for lab in labels if lab.case_key in cases]
    skipped = len(labels) - len(usable)

    def output_for(lab: LabeledOutput) -> Output:
        case = cases[lab.case_key]
        return Output(
            text=lab.output, expect=case.expect, input=spec.messages_for(case)[-1]["content"]
        )

    # ---- agreement (and evidence, verbosity from the same verdicts)
    human: list[bool] = []
    judged: list[bool] = []
    scores: list[float] = []
    lengths: list[float] = []
    evidence = 0
    errors = 0
    verdicts: dict[int, JudgeVerdict] = {}
    disagreements: list[Disagreement] = []
    for i, lab in enumerate(usable, 1):
        if progress:
            progress(f"judging labelled output {i}/{len(usable)}")
        try:
            v = run_judge(ask, cfg, output_for(lab))
        except GraderRuntimeError:
            errors += 1
            continue
        verdicts[id(lab)] = v
        if v.passed != (lab.verdict == "pass"):
            disagreements.append(
                Disagreement(
                    case_key=lab.case_key,
                    output=lab.output,
                    human=lab.verdict,
                    judge="pass" if v.passed else "fail",
                    failed_criterion=v.failed_criterion,
                    evidence=v.evidence,
                )
            )
        human.append(lab.verdict == "pass")
        judged.append(v.passed)
        scores.append(v.score)
        lengths.append(float(len(lab.output)))
        evidence += v.evidence_found

    k, note = kappa(human, judged)
    pairs = list(zip(human, judged, strict=True))
    agreement = Agreement(
        n=len(pairs),
        kappa=k,
        observed=sum(h == j for h, j in pairs) / len(pairs) if pairs else 0.0,
        both_pass=sum(h and j for h, j in pairs),
        both_fail=sum(not h and not j for h, j in pairs),
        judge_pass_human_fail=sum(j and not h for h, j in pairs),
        judge_fail_human_pass=sum(h and not j for h, j in pairs),
        note=note,
    )

    # ---- position: two different outputs for the same case, judged in both orders
    position = None
    if position_pairs > 0:
        by_case: dict[str, list[LabeledOutput]] = defaultdict(list)
        for lab in usable:
            if all(lab.output != other.output for other in by_case[lab.case_key]):
                by_case[lab.case_key].append(lab)
        candidates = [outs[:2] for outs in by_case.values() if len(outs) >= 2][:position_pairs]
        consistent = done = 0
        for i, (a, b) in enumerate(candidates, 1):
            if progress:
                progress(f"position check {i}/{len(candidates)}")
            try:
                pv = judge_pair(ask, cfg, output_for(a).input, a.output, b.output)
            except GraderRuntimeError:
                continue
            done += 1
            consistent += pv.consistent
        position = Position(done, consistent)

    # ---- variance: re-judge a sample with fresh (uncached) samples
    variance = None
    if variance_cases > 0 and repeats > 1:
        sample = [lab for lab in usable if id(lab) in verdicts][:variance_cases]
        flipped = 0
        spreads: list[float] = []
        for i, lab in enumerate(sample, 1):
            if progress:
                progress(f"variance check {i}/{len(sample)}")
            runs = [verdicts[id(lab)]]
            try:
                runs += [run_judge(ask, cfg, output_for(lab), repeat=r) for r in range(1, repeats)]
            except GraderRuntimeError:
                continue
            flipped += len({v.passed for v in runs}) > 1
            spreads.append(max(v.score for v in runs) - min(v.score for v in runs))
        variance = Variance(
            len(spreads), repeats, flipped, statistics.fmean(spreads) if spreads else 0.0
        )

    return Report(
        suite_id=suite_id,
        grader=name,
        version=version,
        judge_model=cfg.judge_model(),
        label_source=source,
        skipped=skipped,
        errors=errors,
        agreement=agreement,
        verbosity=Verbosity(len(scores), pearson(scores, lengths)),
        self_preference=SelfPreference(
            cfg.judge_model(), tuple(sorted({lab.model for lab in usable}))
        ),
        position=position,
        variance=variance,
        evidence_found=evidence,
        evidence_total=len(scores),
        disagreements=tuple(disagreements),
    )


def save_report(session: Session, report: Report) -> JudgeCalibration:
    """Keep the result, so screens can show each judge's kappa without re-judging."""
    a, p, va = report.agreement, report.position, report.variance
    row = JudgeCalibration(
        suite_id=report.suite_id,
        grader_name=report.grader,
        grader_version=report.version,
        judge_model=report.judge_model,
        labels=a.n,
        kappa=a.kappa,
        agreement=a.observed,
        judge_pass_human_fail=a.judge_pass_human_fail,
        judge_fail_human_pass=a.judge_fail_human_pass,
        verbosity_r=report.verbosity.r,
        self_preference_ok=report.self_preference.ok,
        position_pairs=p.pairs if p else None,
        position_consistent=p.consistent if p else None,
        variance_cases=va.cases if va else None,
        variance_flipped=va.flipped if va else None,
        evidence_found=report.evidence_found,
        evidence_total=report.evidence_total,
    )
    session.add(row)
    session.commit()
    return row
