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


# ------------------------------------------------------------------ cross-checks
# The pure-Python implementations must agree with the scientific libraries they
# replaced. Those libraries are development-only dependencies, never installed
# for users.


def test_mcnemar_matches_statsmodels_everywhere() -> None:
    from statsmodels.stats.contingency_tables import mcnemar as sm_mcnemar

    for b in range(0, 40):
        for c in range(0, 40):
            if b + c == 0:
                continue
            ours = mcnemar_test(b, c).p_value
            theirs = sm_mcnemar([[0, b], [c, 0]], exact=b + c < 25, correction=True).pvalue
            assert ours == pytest.approx(min(1.0, theirs), abs=1e-12), (b, c)


def test_kappa_matches_scikit_learn() -> None:
    import random

    from sklearn.metrics import cohen_kappa_score

    from diffscore.calibration import kappa

    rng = random.Random(7)
    for _ in range(300):
        n = rng.randint(2, 60)
        human = [rng.random() < 0.6 for _ in range(n)]
        judge = [h if rng.random() < 0.8 else not h for h in human]
        ours, _ = kappa(human, judge)
        if ours is None:
            continue
        assert ours == pytest.approx(cohen_kappa_score(human, judge), abs=1e-12)


def test_pearson_and_quantile_match_numpy() -> None:
    import random

    import numpy as np

    from diffscore.calibration import pearson
    from diffscore.stats import quantile

    rng = random.Random(3)
    for _ in range(100):
        x = [rng.random() for _ in range(rng.randint(5, 50))]
        y = [v * rng.uniform(-1, 1) + rng.random() for v in x]
        assert pearson(x, y) == pytest.approx(float(np.corrcoef(x, y)[0, 1]), abs=1e-9)
        s = sorted(x)
        for q in (0.0, 0.025, 0.5, 0.975, 1.0):
            assert quantile(s, q) == pytest.approx(float(np.quantile(s, q)), abs=1e-12)
