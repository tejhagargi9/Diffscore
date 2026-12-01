/**
 * The recorded demo: real runs exported from a Diffscore database by
 * scripts/export_demo.py. Same JSON shapes as the live API, so the same
 * components render them. No server is needed to show these.
 */
import data from "@/data/demo/demo.json";
import type { Diff, DiffVerdict, RunDetail, Suite } from "@/lib/api";

export type Scenario = {
  slug: string;
  title: string;
  suite: string;
  baseline: number;
  candidate: number;
  lesson: string;
  headline: string;
  verdict: DiffVerdict;
};

type DemoData = {
  scenarios: Scenario[];
  runs: Record<string, RunDetail>;
  diffs: Record<string, Diff>;
  suites: Suite[];
};

export const DEMO = data as unknown as DemoData;

export const demoRunIds = () => Object.keys(DEMO.runs).map(Number).sort((a, b) => a - b);

export const demoRun = (id: number): RunDetail | undefined => DEMO.runs[String(id)];

export const demoDiff = (baseline: number, candidate: number): Diff | undefined =>
  DEMO.diffs[`${baseline}-${candidate}`];

/** The verdict a run page shows: against its suite's baseline, if it has one. */
export const demoDiffForRun = (id: number): Diff | null =>
  Object.values(DEMO.diffs).find((d) => d.candidate.id === id && d.baseline.is_baseline) ??
  Object.values(DEMO.diffs).find((d) => d.candidate.id === id) ??
  null;

export const demoSuite = (suiteId: number): Suite | undefined =>
  DEMO.suites.find((s) => s.id === suiteId);
