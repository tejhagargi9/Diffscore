/**
 * Sample data for the landing page only.
 *
 * These are the figures from the demo script in docs/diffscore-build-spec.md:
 * a 60-case customer-support suite, a prompt edit that adds "be concise",
 * a regression on 4 cases at p = 0.02, and a judge at kappa 0.78.
 *
 * Phase 0 of the roadmap requires these to be (a) labelled as samples wherever
 * they render and (b) replaced with real measured numbers once Phase 4 lands.
 * Do not inflate them. Shipping 0.95 here and 0.61 in the product is the one
 * credibility mistake this project cannot afford.
 */

export type Verdict = "improved" | "regressed" | "unchanged";

export type DiffRow = {
  caseId: string;
  grader: string;
  baseline: number;
  current: number;
  verdict: Verdict;
  note?: string;
};

export const SAMPLE_RUN = {
  suite: "support-tone",
  cases: 60,
  baselineRef: "run_8f2a1c",
  currentRef: "run_d41b07",
  promptChange: 'added "be concise" to the system prompt',
  model: "gemini-2.0-flash",
  pValue: 0.02,
  improved: 2,
  regressed: 4,
  unchanged: 54,
  meanDelta: -0.063,
  cost: { baseline: 0.42, current: 0.31 },
  latencyP95: { baseline: 1.84, current: 1.12 },
  tokens: { baseline: 184_200, current: 121_480 },
} as const;

export const SAMPLE_DIFF: DiffRow[] = [
  {
    caseId: "refund-window-eu",
    grader: "judge:faithfulness",
    baseline: 1.0,
    current: 0.0,
    verdict: "regressed",
    note: "Dropped the 14-day EU refund window entirely.",
  },
  {
    caseId: "refund-policy-us",
    grader: "judge:faithfulness",
    baseline: 1.0,
    current: 0.25,
    verdict: "regressed",
    note: "States the policy exists but omits the 30-day limit.",
  },
  {
    caseId: "escalation-tier2",
    grader: "contains",
    baseline: 1.0,
    current: 0.0,
    verdict: "regressed",
    note: 'Required string "human agent" no longer present.',
  },
  {
    caseId: "tone-frustrated-user",
    grader: "judge:helpfulness",
    baseline: 0.85,
    current: 0.4,
    verdict: "regressed",
    note: "Terse to the point of reading as dismissive.",
  },
  {
    caseId: "order-status-json",
    grader: "json_schema",
    baseline: 0.0,
    current: 1.0,
    verdict: "improved",
    note: "Now emits valid JSON; the preamble that broke parsing is gone.",
  },
  {
    caseId: "greeting-brevity",
    grader: "max_latency_ms",
    baseline: 0.62,
    current: 0.91,
    verdict: "improved",
    note: "Shorter output, 1.1s under the ceiling.",
  },
];

/** The evidence quote a blinded judge has to return alongside its score. */
export const SAMPLE_EVIDENCE = {
  caseId: "refund-window-eu",
  criterion: "faithfulness-to-context",
  score: 0.0,
  quote:
    "You can return it if you change your mind. Let me know if you need anything else.",
  retrieved:
    "EU customers may return any item within 14 days of delivery for a full refund.",
} as const;

export const SAMPLE_JUDGE = {
  grader: "judge:faithfulness",
  kappa: 0.78,
  labels: 100,
  verbosityCorrelation: 0.11,
  varianceSpread: 0.04,
  varianceSample: 20,
  before: { kappa: 0.54, note: "rubric asked for “is this good?”" },
} as const;

export const BIAS_CONTROLS = [
  {
    name: "Position",
    wrong: "In a pairwise comparison, whichever output comes first wins more.",
    control: "Run both orders. Keep only the verdicts that agree.",
    state: "controlled",
  },
  {
    name: "Verbosity",
    wrong: "Longer answers score higher regardless of quality.",
    control: "Report score-vs-length correlation per grader. Flag above 0.3.",
    state: "controlled",
  },
  {
    name: "Self-preference",
    wrong: "A model rates its own output generously.",
    control: "Refuse to judge a model with itself.",
    state: "blocked",
  },
  {
    name: "Version leak",
    wrong: "The judge is told which prompt version produced the output.",
    control: "Blind it. The judge sees input and output, nothing else.",
    state: "blinded",
  },
] as const;

export const GRADER_LADDER = [
  {
    tier: "01",
    name: "Deterministic",
    cost: "Free · instant · never drifts",
    detail:
      "Exact and fuzzy match, regex, JSON schema validity, required and forbidden strings, a valid tool call with the right arguments, latency and cost ceilings.",
    graders: [
      "equals",
      "contains",
      "not_contains",
      "regex",
      "json_schema",
      "max_latency_ms",
      "max_cost",
    ],
    weight: 70,
  },
  {
    tier: "02",
    name: "Reference-based",
    cost: "Cheap · no judgement involved",
    detail:
      "Embedding similarity or ROUGE against a known-good answer. Use it when the shape of a correct answer is known but its wording is not.",
    graders: ["embedding_similarity", "rouge_l"],
    weight: 20,
  },
  {
    tier: "03",
    name: "LLM judge",
    cost: "Last resort · must be calibrated",
    detail:
      "Only for what the first two genuinely cannot express: tone, faithfulness to retrieved context, helpfulness. Every judge ships with a kappa beside it.",
    graders: ["judge:faithfulness", "judge:helpfulness", "judge:tone"],
    weight: 10,
  },
] as const;

export const NON_GOALS = [
  {
    title: "No prompt playground",
    body: "Every LLM tool has one, it is where the time goes, and it is not what makes a change safe to ship.",
  },
  {
    title: "No production tracing",
    body: "That is the observability category. Diffscore runs before you deploy, not after.",
  },
  {
    title: "No team accounts in v1",
    body: "One developer, one API key. Roles and billing are not what is failing on your team right now.",
  },
  {
    title: "No hand-rolled providers",
    body: "LiteLLM gives breadth for free. Four providers are tested properly rather than twelve claimed.",
  },
];

export const fmt3 = (n: number) => n.toFixed(3);
export const signed3 = (n: number) =>
  `${n > 0 ? "+" : n < 0 ? "−" : ""}${Math.abs(n).toFixed(3)}`;
