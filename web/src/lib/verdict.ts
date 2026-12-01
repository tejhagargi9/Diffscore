/**
 * The verdict maths, in the browser: the same McNemar test the Python package
 * runs (src/diffscore/stats.py). Exact binomial below 25 flipped cases, the
 * continuity-corrected chi-square approximation from 25 up.
 */

export const EXACT_BELOW = 25;

/** Two-sided exact binomial p for k of n flips going one way, under a fair coin. */
export function binomialTwoSided(k: number, n: number): number {
  const low = Math.min(k, n - k);
  let term = Math.pow(0.5, n); // C(n, 0) / 2^n
  let tail = term;
  for (let i = 1; i <= low; i++) {
    term = (term * (n - i + 1)) / i;
    tail += term;
  }
  return Math.min(1, 2 * tail);
}

/** erfc, Numerical Recipes' Chebyshev fit: |error| < 1.2e-7, plenty for a p-value. */
function erfc(x: number): number {
  const z = Math.abs(x);
  const t = 1 / (1 + 0.5 * z);
  const r =
    t *
    Math.exp(
      -z * z -
        1.26551223 +
        t * (1.00002368 + t * (0.37409196 + t * (0.09678418 + t * (-0.18628806 +
        t * (0.27886807 + t * (-1.13520398 + t * (1.48851587 + t * (-0.82215223 +
        t * 0.17087277)))))))),
    );
  return x >= 0 ? r : 2 - r;
}

export function mcnemar(regressed: number, improved: number): { p: number; method: string } {
  const n = regressed + improved;
  if (n === 0) return { p: 1, method: "no cases changed" };
  if (n < EXACT_BELOW) return { p: binomialTwoSided(regressed, n), method: "McNemar exact" };
  const stat = (Math.abs(regressed - improved) - 1) ** 2 / n;
  return { p: Math.min(1, erfc(Math.sqrt(stat / 2))), method: "McNemar chi-square" };
}

export type Verdict = "regression" | "improvement" | "no_change";

export function verdict(regressed: number, improved: number, alpha = 0.05) {
  const { p, method } = mcnemar(regressed, improved);
  const kind: Verdict = p >= alpha ? "no_change" : regressed > improved ? "regression" : "improvement";
  return { p, method, kind };
}

/** Smallest number of one-way flips that can ever be significant. */
export function minFlips(alpha = 0.05): number {
  let n = 1;
  while (binomialTwoSided(n, n) >= alpha) n++;
  return n;
}
