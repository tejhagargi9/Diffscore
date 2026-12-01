"use client";

import { Minus, TrendingDown, TrendingUp } from "lucide-react";
import { useState } from "react";
import { DiffBody } from "@/components/app/diff-view";
import { RunBody, type Links } from "@/components/app/run-view";
import { formatP, type Diff, type RunDetail, type Suite } from "@/lib/api";
import { cn } from "@/lib/utils";
import { minFlips, verdict } from "@/lib/verdict";

const DEMO_LINKS: Links = {
  run: (id) => `/demo/runs/${id}`,
  diff: (a, b) => `/demo/diff/${a}-${b}`,
  back: { href: "/demo", label: "Demo" },
};

export function RecordedNote() {
  return (
    <p className="hairline-md rounded-lg bg-muted/50 px-3 py-2 text-xs text-muted-foreground">
      A recorded run: real calls to <span className="font-mono">gemini-3.5-flash-lite</span>,
      saved and replayed here. Nothing to install. To run your own suite,{" "}
      <code className="font-mono text-foreground">pip install diffscore</code>.
    </p>
  );
}

export function DemoRun({
  detail,
  diff,
  suite,
}: {
  detail: RunDetail;
  diff: Diff | null;
  suite?: Suite;
}) {
  return (
    <RunBody
      detail={detail}
      diff={diff}
      suite={suite}
      links={DEMO_LINKS}
      banner={<RecordedNote />}
      showSpend={false}
    />
  );
}

export function DemoDiff({ d }: { d: Diff }) {
  return <DiffBody d={d} runHref={DEMO_LINKS.run} />;
}

/* ── The verdict calculator: the core idea, in the browser ──────────────── */

export function VerdictCalculator() {
  const [total, setTotal] = useState(50);
  const [worse, setWorse] = useState(4);
  const [better, setBetter] = useState(0);
  const w = Math.min(worse, total);
  const b = Math.min(better, total - w);
  const v = verdict(w, b);
  const needed = minFlips();

  const tone = {
    regression: { wrap: "bg-regressed-soft/60", text: "text-regressed-text", Icon: TrendingDown },
    improvement: { wrap: "bg-improved-soft/60", text: "text-improved-text", Icon: TrendingUp },
    no_change: { wrap: "bg-muted/60", text: "text-foreground", Icon: Minus },
  }[v.kind];
  const headline =
    v.kind === "regression"
      ? `Regression on ${w} ${w === 1 ? "case" : "cases"}`
      : v.kind === "improvement"
        ? `Improvement on ${b} ${b === 1 ? "case" : "cases"}`
        : "No significant change";

  return (
    <div className="hairline-lg overflow-hidden rounded-xl bg-card">
      <div className="grid gap-5 p-5 sm:grid-cols-3">
        <Slider label="Cases in the suite" value={total} min={6} max={200} onChange={setTotal} />
        <Slider
          label="Got worse"
          value={w}
          min={0}
          max={total}
          onChange={setWorse}
          tone="text-regressed-text"
        />
        <Slider
          label="Got better"
          value={b}
          min={0}
          max={total - w}
          onChange={setBetter}
          tone="text-improved-text"
        />
      </div>
      <div className={cn("flex items-start gap-3 border-t border-border px-5 py-4", tone.wrap)} aria-live="polite">
        <tone.Icon className={cn("mt-0.5 size-5 shrink-0", tone.text)} aria-hidden />
        <div className="min-w-0">
          <p className={cn("text-[0.9375rem] font-semibold tracking-tight", tone.text)}>
            {headline}
            <span className="tnum ml-2 font-mono text-sm font-medium">{formatP(v.p)}</span>
          </p>
          <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
            {v.method} over {total} paired cases.{" "}
            {v.kind === "regression"
              ? "CI fails: this is unlikely to be chance."
              : v.kind === "no_change" && w + b > 0
                ? "Could easily be the model's normal wobble, so CI passes."
                : "CI passes."}{" "}
            With nothing offsetting, at least {needed} cases must flip one way before anything
            can be significant.
          </p>
        </div>
      </div>
    </div>
  );
}

function Slider({
  label,
  value,
  min,
  max,
  onChange,
  tone,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  onChange: (v: number) => void;
  tone?: string;
}) {
  const id = `slider-${label.replace(/\W+/g, "-").toLowerCase()}`;
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="flex items-baseline justify-between gap-2">
        <span className="eyebrow text-subtle-foreground">{label}</span>
        <span className={cn("tnum font-mono text-xl font-medium", tone ?? "text-foreground")}>
          {value}
        </span>
      </label>
      <input
        id={id}
        type="range"
        min={min}
        max={Math.max(min, max)}
        value={Math.min(value, Math.max(min, max))}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-[var(--foreground)]"
      />
    </div>
  );
}
