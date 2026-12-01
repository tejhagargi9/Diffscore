"""Reference values worked by hand, so a library upgrade can't quietly change a p-value."""

from __future__ import annotations

import pytest

from diffscore.stats import bootstrap_mean_ci, format_p, mcnemar_test


@pytest.mark.parametrize(
    ("regressed", "improved", "p", "method"),
    [
        # exact: two-sided binomial, 2 * P(X <= min) with X ~ Bin(n, 1/2)
        (4, 0, 2 * 0.5**4, "McNemar exact"),  # 0.125: four flips alone are NOT significant
        (6, 0, 2 * 0.5**6, "McNemar exact"),  # 0.03125
        (10, 2, 2 * (1 + 12 + 66) / 4096, "McNemar exact"),  # 0.0386
        (3, 3, 1.0, "McNemar exact"),
        # n >= 25: chi-square with continuity correction, (|b - c| - 1)^2 / (b + c) = 121/28
        (20, 8, 0.037635, "McNemar chi-square, continuity-corrected"),
    ],
)
def test_mcnemar_matches_hand_calculation(
    regressed: int, improved: int, p: float, method: str
) -> None:
    result = mcnemar_test(regressed, improved)
    assert result.p_value == pytest.approx(p, abs=1e-5)
    assert result.method == method


def test_mcnemar_is_symmetric_and_handles_no_change() -> None:
    assert mcnemar_test(7, 1).p_value == mcnemar_test(1, 7).p_value
    assert mcnemar_test(0, 0).p_value == 1.0
    with pytest.raises(ValueError):
        mcnemar_test(-1, 0)


def test_bootstrap_ci_is_seeded_and_brackets_the_mean() -> None:
    deltas = [-0.5, -0.25, 0.0, -1.0, 0.0, -0.5, 0.0, 0.0, -0.25, 0.0]
    first = bootstrap_mean_ci(deltas)
    assert first == bootstrap_mean_ci(deltas)  # same seed, same interval
    assert first is not None
    assert first.mean == pytest.approx(-0.25)
    assert first.low < first.mean < first.high
    assert first.high < 0
    assert first.excludes_zero


def test_bootstrap_ci_of_no_change_includes_zero() -> None:
    ci = bootstrap_mean_ci([0.0] * 30 + [0.5, -0.5])
    assert ci is not None
    assert not ci.excludes_zero
    assert bootstrap_mean_ci([]) is None


@pytest.mark.parametrize(
    ("p", "text"),
    [(0.41, "p = 0.41"), (0.02, "p = 0.02"), (0.0386, "p = 0.04"), (0.0039, "p = 0.004"),
     (0.0004, "p < 0.001"), (1.0, "p = 1.00")],
)  # fmt: skip
def test_format_p(p: float, text: str) -> None:
    assert format_p(p) == text
