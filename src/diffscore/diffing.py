"""Compare two runs of the same suite and decide whether anything really changed.

Runs are immutable snapshots, so a diff is a join on the case key, not a
recomputation. The verdict comes from McNemar's test on the pass/fail flips;
raw counts are the detail, never the headline.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from diffscore.db import Result, Run, Suite
from diffscore.queries import failures_of, with_results
from diffscore.runner import Outcome, outcome_of
from diffscore.stats import Interval, bootstrap_mean_ci, format_p, mcnemar_test

Change = Literal["regressed", "improved", "unchanged", "new", "removed", "excluded"]
Verdict = Literal["regression", "improvement", "no_change", "nothing_to_compare"]

DEFAULT_ALPHA = 0.05


class DiffError(ValueError):
    """Two runs that cannot be compared, or a baseline that cannot be found."""


@dataclass(frozen=True)
class RunInfo:
    id: int
    suite_id: int
    suite: str
    model: str
    prompt_version_id: int
    status: str


@dataclass(frozen=True)
class CaseDiff:
    key: str
    change: Change
    before: Outcome | None
    after: Outcome | None
    score_before: float | None
    score_after: float | None
    why: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Diff:
    a: RunInfo
    b: RunInfo
    cases: list[CaseDiff]
    alpha: float
    p_value: float
    method: str
    interval: Interval | None
    # (grader name, version) pairs each run graded with. If they differ, a
    # pass/fail flip may come from the checks changing, not the prompt.
    graders_a: frozenset[tuple[str, str]] = frozenset()
    graders_b: frozenset[tuple[str, str]] = frozenset()

    @property
    def counts(self) -> Counter[Change]:
        return Counter(c.change for c in self.cases)

    @property
    def regressed(self) -> int:
        return self.counts["regressed"]

    @property
    def improved(self) -> int:
        return self.counts["improved"]

    @property
    def paired(self) -> int:
        c = self.counts
        return c["regressed"] + c["improved"] + c["unchanged"]

    @property
    def verdict(self) -> Verdict:
        if self.paired == 0:
            return "nothing_to_compare"
        if self.p_value >= self.alpha:
            return "no_change"
        return "regression" if self.regressed > self.improved else "improvement"

    @property
    def headline(self) -> str:
        p = format_p(self.p_value)
        match self.verdict:
            case "regression":
                return f"regression on {_cases(self.regressed)} ({p})"
            case "improvement":
                return f"improvement on {_cases(self.improved)} ({p})"
            case "no_change":
                return f"no significant change ({p})"
            case "nothing_to_compare":
                return "nothing to compare: the runs share no graded cases"

    @property
    def exit_code(self) -> int:
        """1 only for a significant regression, so CI fails on real breakage alone."""
        return 1 if self.verdict == "regression" else 0

    @property
    def too_small_note(self) -> str | None:
        """Why a lopsided result still isn't significant, when the suite is the reason.

        The most lopsided outcome possible is every comparable case flipping the
        same way. If even that can't get under alpha, no prompt change on this
        suite ever could, and the user should hear that rather than "no change".
        """
        if self.verdict != "no_change" or self.regressed + self.improved == 0:
            return None
        needed = min_flips_for_significance(self.alpha)
        if self.paired >= needed:
            return None
        return (
            f"only {self.paired} comparable cases: at least {needed} must flip the same way "
            f"before any change can be significant at alpha {self.alpha:g}. Add more cases."
        )

    @property
    def what_changed(self) -> str:
        parts = []
        if self.a.prompt_version_id != self.b.prompt_version_id:
            parts.append("prompt changed")
        if self.a.model != self.b.model:
            parts.append(f"model {self.a.model} -> {self.b.model}")
        if self.graders_changed:
            parts.append(f"graders changed ({self.graders_changed})")
        return ", ".join(parts) or "same prompt, model and graders"

    @property
    def graders_changed(self) -> str | None:
        """What differs in how the two runs were graded, or None if nothing."""
        names_a = {n for n, _ in self.graders_a}
        names_b = {n for n, _ in self.graders_b}
        bits = [f"+{n}" for n in sorted(names_b - names_a)]
        bits += [f"-{n}" for n in sorted(names_a - names_b)]
        bits += [
            f"{n} rubric/version"
            for n in sorted(names_a & names_b)
            if {v for m, v in self.graders_a if m == n} != {v for m, v in self.graders_b if m == n}
        ]
        return ", ".join(bits) or None


def _cases(n: int) -> str:
    return f"{n} case" if n == 1 else f"{n} cases"


def min_flips_for_significance(alpha: float) -> int:
    """Smallest n where n flips in one direction and none in the other give p < alpha."""
    n = 1
    while mcnemar_test(n, 0).p_value >= alpha:
        n += 1
    return n


# ------------------------------------------------------------------ loading


def _load(session: Session, run_id: int) -> Run:
    run = session.scalars(select(Run).options(*with_results()).where(Run.id == run_id)).first()
    if run is None:
        raise DiffError(f"no run with id {run_id}")
    return run


def _info(run: Run) -> RunInfo:
    return RunInfo(
        run.id, run.suite_id, run.suite.name, run.model, run.prompt_version_id, run.status
    )


def _score(result: Result) -> float | None:
    if result.error is not None or not result.grades:
        return None
    return sum(g.score for g in result.grades) / len(result.grades)


def _failures(result: Result) -> list[str]:
    return failures_of(result)


# ------------------------------------------------------------------ diff


def diff_runs(
    session: Session,
    a_id: int,
    b_id: int,
    *,
    alpha: float = DEFAULT_ALPHA,
    seed: int = 0,
) -> Diff:
    """Compare run `a_id` (the baseline) with run `b_id` (the candidate)."""
    if a_id == b_id:
        raise DiffError("cannot diff a run against itself")
    if not 0 < alpha < 1:
        raise DiffError("alpha must be between 0 and 1")
    run_a, run_b = _load(session, a_id), _load(session, b_id)
    if run_a.suite_id != run_b.suite_id:
        raise DiffError(
            f"run #{a_id} is suite {run_a.suite.name!r} but run #{b_id} is "
            f"{run_b.suite.name!r}; only runs of the same suite can be compared"
        )

    before = {r.case.key: r for r in run_a.results}
    after = {r.case.key: r for r in run_b.results}
    order = [r.case.key for r in sorted(run_b.results, key=lambda r: r.id)]
    order += [k for k in sorted(before) if k not in after]

    cases: list[CaseDiff] = []
    deltas: list[float] = []
    for key in order:
        ra, rb = before.get(key), after.get(key)
        oa = outcome_of(ra) if ra else None
        ob = outcome_of(rb) if rb else None
        sa = _score(ra) if ra else None
        sb = _score(rb) if rb else None

        change: Change
        why: list[str] = []
        if ra is None:
            change = "new"
        elif rb is None:
            change = "removed"
        elif oa in {"error", "ungraded"} or ob in {"error", "ungraded"}:
            change = "excluded"
            why = [f"{side} run: {o}" for side, o in (("baseline", oa), ("new", ob))
                   if o in {"error", "ungraded"}]  # fmt: skip
        elif oa == "pass" and ob == "fail":
            change, why = "regressed", _failures(rb)
        elif oa == "fail" and ob == "pass":
            change, why = "improved", [f"was: {w}" for w in _failures(ra)]
        else:
            change = "unchanged"
            if ob == "fail":
                why = _failures(rb)

        if change in {"regressed", "improved", "unchanged"} and sa is not None and sb is not None:
            deltas.append(sb - sa)
        cases.append(CaseDiff(key, change, oa, ob, sa, sb, why))

    counts = Counter(c.change for c in cases)
    test = mcnemar_test(counts["regressed"], counts["improved"])
    return Diff(
        a=_info(run_a),
        b=_info(run_b),
        cases=cases,
        alpha=alpha,
        p_value=test.p_value,
        method=test.method,
        interval=bootstrap_mean_ci(deltas, seed=seed),
        graders_a=_graders(run_a),
        graders_b=_graders(run_b),
    )


def _graders(run: Run) -> frozenset[tuple[str, str]]:
    return frozenset((g.grader_name, g.grader_version) for r in run.results for g in r.grades)


# ------------------------------------------------------------------ baselines


def suite_baseline(session: Session, run_id: int) -> int | None:
    """The baseline of `run_id`'s suite, unless that baseline is the run itself."""
    run = session.get(Run, run_id)
    if run is None:
        raise DiffError(f"no run with id {run_id}")
    base = run.suite.baseline_run_id
    return base if base != run_id else None


def previous_run(session: Session, run_id: int) -> int | None:
    """The most recent completed run of the same suite before `run_id`."""
    run = session.get(Run, run_id)
    if run is None:
        raise DiffError(f"no run with id {run_id}")
    return session.scalar(
        select(Run.id)
        .where(Run.suite_id == run.suite_id, Run.id < run_id, Run.status == "completed")
        .order_by(Run.id.desc())
        .limit(1)
    )


def set_baseline(session: Session, run_id: int) -> str:
    """Make `run_id` its suite's baseline. Returns the suite name."""
    run = session.get(Run, run_id)
    if run is None:
        raise DiffError(f"no run with id {run_id}")
    if run.status != "completed":
        raise DiffError(f"run #{run_id} is {run.status}; only a completed run can be a baseline")
    run.suite.baseline_run_id = run_id
    session.commit()
    return run.suite.name


def adopt_if_no_baseline(session: Session, run_id: int) -> bool:
    """The first completed run of a suite becomes its baseline. True if it did."""
    run = session.get(Run, run_id)
    if run is None or run.status != "completed" or run.suite.baseline_run_id is not None:
        return False
    set_baseline(session, run_id)
    return True


def baseline_ids(session: Session) -> set[int]:
    return {b for b in session.scalars(select(Suite.baseline_run_id)).all() if b is not None}
