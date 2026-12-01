/**
 * Typed client for the Diffscore API (src/diffscore/api.py).
 *
 * The owner's API key, if the visitor pastes one, lives in localStorage on
 * this device only. Without it the API shows public projects (the samples
 * and the playground) and lets you run samples.
 */

export const API_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"
).replace(/\/$/, "");

const OWNER_KEY = "diffscore.ownerKey";

export function getOwnerKey(): string {
  try {
    return window.localStorage.getItem(OWNER_KEY) ?? "";
  } catch {
    return "";
  }
}

export function setOwnerKey(value: string): void {
  try {
    if (value) window.localStorage.setItem(OWNER_KEY, value);
    else window.localStorage.removeItem(OWNER_KEY);
  } catch {
    /* private mode: the key just won't persist */
  }
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public problems: string[] = [],
  ) {
    super(message);
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const key = typeof window === "undefined" ? "" : getOwnerKey();
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(key ? { Authorization: `Bearer ${key}` } : {}),
        ...init?.headers,
      },
    });
  } catch {
    throw new ApiError(0, `Can't reach the API at ${API_URL}. Is it running?`);
  }
  if (!res.ok) {
    let message = res.statusText;
    let problems: string[] = [];
    try {
      const body = await res.json();
      const detail = body?.detail;
      if (typeof detail === "string") message = detail;
      else if (detail?.problems) {
        problems = detail.problems;
        message = "The suite has problems";
      }
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, message, problems);
  }
  return res.json() as Promise<T>;
}

/* ── Shapes returned by the API ─────────────────────────────────────────── */

export type RunStatus = "pending" | "running" | "completed" | "failed" | "cancelled";
export type Outcome = "pass" | "fail" | "error" | "ungraded";
export type Change = "regressed" | "improved" | "unchanged" | "new" | "removed" | "excluded";
export type DiffVerdict = "regression" | "improvement" | "no_change" | "nothing_to_compare";

export type Run = {
  id: number;
  suite: string;
  suite_id: number;
  project: string;
  model: string;
  status: RunStatus;
  created_at: string;
  finished_at: string | null;
  error: string | null;
  passed: number;
  failed: number;
  errors: number;
  ungraded: number;
  done: number;
  case_count: number;
  cache_hits: number;
  tokens: number;
  cost_usd: number;
  is_baseline: boolean;
};

export type Grade = {
  grader: string;
  verdict: "pass" | "fail";
  score: number;
  reason: string | null;
  details: {
    judge_model?: string;
    criteria?: Record<string, "pass" | "fail">;
    failed_criterion?: string | null;
    evidence?: string;
    evidence_found?: boolean;
  };
};

export type CaseResult = {
  key: string;
  outcome: Outcome;
  failures: string[];
  input: string;
  expect: string | null;
  output: string | null;
  latency_ms: number | null;
  tokens: number | null;
  cache_hit: boolean;
  grades: Grade[];
};

export type RunDetail = { run: Run; cases: CaseResult[] };

export type Progress = { id: number; status: RunStatus; done: number; total: number };

export type CaseDiff = {
  key: string;
  change: Change;
  before: Outcome | null;
  after: Outcome | null;
  score_before: number | null;
  score_after: number | null;
  why: string[];
};

export type Diff = {
  baseline: Run;
  candidate: Run;
  verdict: DiffVerdict;
  headline: string;
  p_value: number;
  method: string;
  alpha: number;
  regressed: number;
  improved: number;
  unchanged: number;
  new: number;
  removed: number;
  excluded: number;
  interval: { mean: number; low: number; high: number; level: number; excludes_zero: boolean } | null;
  what_changed: string;
  too_small_note: string | null;
  exit_code: number;
  cases: CaseDiff[];
};

export type Calibration = {
  grader: string;
  version: string;
  judge_model: string;
  labels: number;
  kappa: number | null;
  agreement: number;
  trustworthy: boolean;
  judge_pass_human_fail: number;
  judge_fail_human_pass: number;
  verbosity_r: number | null;
  self_preference_ok: boolean;
  position_pairs: number | null;
  position_consistent: number | null;
  variance_cases: number | null;
  variance_flipped: number | null;
  evidence_found: number;
  evidence_total: number;
  created_at: string;
};

export type Suite = {
  id: number;
  name: string;
  project: string;
  baseline_run_id: number | null;
  runs: number;
  latest_run_id: number | null;
  judge_graders: string[]; // every judge in the suite, calibrated or not
  judges: Calibration[]; // the latest calibration of each, where one exists
};

export type Sample = {
  name: string;
  suite: string;
  cases: number;
  model: string;
  has_judge: boolean;
};

export type Started = { run_id: number; status: RunStatus; case_count: number };

/* ── Formatting ─────────────────────────────────────────────────────────── */

export const formatP = (p: number) =>
  p < 0.001 ? "p < 0.001" : p < 0.01 ? `p = ${p.toFixed(3)}` : `p = ${p.toFixed(2)}`;

export const signed = (n: number, digits = 3) =>
  `${n > 0 ? "+" : n < 0 ? "−" : ""}${Math.abs(n).toFixed(digits)}`;

export const money = (n: number) => (n === 0 ? "$0" : n < 0.01 ? `$${n.toFixed(4)}` : `$${n.toFixed(2)}`);

export const when = (iso: string) =>
  new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

export const isActive = (s: RunStatus) => s === "running" || s === "pending";
