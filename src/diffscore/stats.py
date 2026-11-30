"""The two statistical tests behind a verdict. Neither is hand-rolled.

Both runs grade the same cases, so the comparison is *paired*:

- **McNemar's test** on the pass/fail flips. Only discordant cases carry
  information: pass->fail (regressed) and fail->pass (improved). With fewer
  than 25 of them the exact binomial version is used; the chi-square
  approximation is unreliable at small counts.
- **A paired bootstrap** of the mean score delta, for graders whose scores are
  not just 0/1 (partial `contains` matches today, the LLM judge in Phase 4).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

EXACT_BELOW = 25


@dataclass(frozen=True)
class McNemar:
    p_value: float
    method: str


def mcnemar_test(regressed: int, improved: int) -> McNemar:
    """Two-sided McNemar test on the discordant pair counts."""
    if regressed < 0 or improved < 0:
        raise ValueError("counts must be non-negative")
    discordant = regressed + improved
    if discordant == 0:
        return McNemar(1.0, "no cases changed")

    from statsmodels.stats.contingency_tables import mcnemar  # slow import

    exact = discordant < EXACT_BELOW
    # Only the off-diagonal cells enter the statistic; the diagonal is irrelevant.
    result = mcnemar([[0, regressed], [improved, 0]], exact=exact, correction=True)
    method = "McNemar exact" if exact else "McNemar chi-square, continuity-corrected"
    return McNemar(float(min(1.0, result.pvalue)), method)


@dataclass(frozen=True)
class Interval:
    mean: float
    low: float
    high: float
    level: float

    @property
    def excludes_zero(self) -> bool:
        return self.low > 0 or self.high < 0


def bootstrap_mean_ci(
    deltas: Sequence[float],
    *,
    level: float = 0.95,
    resamples: int = 10_000,
    seed: int = 0,
) -> Interval | None:
    """Percentile bootstrap CI for the mean of paired score deltas.

    Seeded, so the same two runs always print the same interval.
    """
    if not deltas:
        return None
    values = np.asarray(deltas, dtype=float)
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(values), size=(resamples, len(values)))
    means = values[picks].mean(axis=1)
    tail = (1 - level) / 2
    low, high = np.quantile(means, [tail, 1 - tail])
    return Interval(float(values.mean()), float(low), float(high), level)


def format_p(p: float) -> str:
    if p < 0.001:
        return "p < 0.001"
    return f"p = {p:.3f}" if p < 0.01 else f"p = {p:.2f}"
