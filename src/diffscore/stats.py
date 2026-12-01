"""The statistics behind a verdict, in plain Python.

Both runs grade the same cases, so the comparison is *paired*:

- **McNemar's test** on the pass/fail flips. Only discordant cases carry
  information: pass->fail (regressed) and fail->pass (improved). Under "no
  change" each flip is a fair coin, so with fewer than 25 flips the p-value is
  the exact two-sided binomial tail; from 25 up, the continuity-corrected
  chi-square approximation is used, as statsmodels does.
- **A paired bootstrap** of the mean score delta, for graders whose scores are
  not just 0/1 (partial `contains` matches, the LLM judge).

No numpy, scipy or statsmodels: these are a few lines of textbook maths, and
pulling ~80 MB of scientific Python into every install to compute them was
the wrong trade. tests/test_stats.py checks every function against statsmodels
and numpy (development-only dependencies) so a mistake here can't hide.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

EXACT_BELOW = 25


@dataclass(frozen=True)
class McNemar:
    p_value: float
    method: str


def binomial_two_sided(k: int, n: int) -> float:
    """P(X <= min(k, n-k)) doubled, for X ~ Binomial(n, 1/2). Exact, no floats until the end."""
    low = min(k, n - k)
    tail = sum(math.comb(n, i) for i in range(low + 1))
    return min(1.0, 2 * tail / (1 << n))


def chi2_sf_1dof(x: float) -> float:
    """Survival function of the chi-square distribution with one degree of freedom."""
    return math.erfc(math.sqrt(x / 2)) if x > 0 else 1.0


def mcnemar_test(regressed: int, improved: int) -> McNemar:
    """Two-sided McNemar test on the discordant pair counts."""
    if regressed < 0 or improved < 0:
        raise ValueError("counts must be non-negative")
    discordant = regressed + improved
    if discordant == 0:
        return McNemar(1.0, "no cases changed")
    if discordant < EXACT_BELOW:
        return McNemar(binomial_two_sided(regressed, discordant), "McNemar exact")
    statistic = (abs(regressed - improved) - 1) ** 2 / discordant
    return McNemar(min(1.0, chi2_sf_1dof(statistic)), "McNemar chi-square, continuity-corrected")


@dataclass(frozen=True)
class Interval:
    mean: float
    low: float
    high: float
    level: float

    @property
    def excludes_zero(self) -> bool:
        return self.low > 0 or self.high < 0


def quantile(sorted_values: Sequence[float], q: float) -> float:
    """Linear-interpolation quantile of sorted data (numpy's default method)."""
    if not sorted_values:
        raise ValueError("quantile of no values")
    pos = q * (len(sorted_values) - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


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
    values = [float(d) for d in deltas]
    n = len(values)
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(resamples))
    tail = (1 - level) / 2
    return Interval(sum(values) / n, quantile(means, tail), quantile(means, 1 - tail), level)


def format_p(p: float) -> str:
    if p < 0.001:
        return "p < 0.001"
    return f"p = {p:.3f}" if p < 0.01 else f"p = {p:.2f}"
