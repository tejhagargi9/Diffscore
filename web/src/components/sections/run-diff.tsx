import { ArrowDownRight, ArrowUpRight, TrendingDown } from "lucide-react";
import {
  SampleFlag,
  Tile,
  TileStrip,
  VerdictBadge,
} from "@/components/primitives";
import {
  SAMPLE_DIFF,
  SAMPLE_RUN,
  fmt3,
  signed3,
  type DiffRow,
} from "@/lib/sample-data";
import { cn } from "@/lib/utils";

/**
 * The screenshot the README is built around: a verdict, then the evidence.
 * Every other tool in this category leads with the counts. The p-value is the
 * headline here and the counts are the detail underneath it.
 */
export function RunDiff() {
  const r = SAMPLE_RUN;

  return (
    <figure className="hairline-lg m-0 overflow-hidden rounded-xl bg-card">
      {/* Window chrome */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <span className="font-mono text-[0.8125rem] text-foreground">
            diffscore diff
          </span>
          <span className="truncate font-mono text-[0.8125rem] text-subtle-foreground">
            {r.baselineRef} {r.currentRef}
          </span>
        </div>
        <SampleFlag />
      </div>

      {/* The verdict. This is the headline, not the counts. */}
      <div className="flex flex-col gap-3 border-b border-border bg-regressed-soft/50 px-4 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
        <div className="flex items-start gap-3">
          <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md bg-regressed/12 text-regressed">
            <TrendingDown className="size-4" strokeWidth={2.25} aria-hidden />
          </span>
          <div className="min-w-0">
            <p className="text-[0.9375rem] font-semibold tracking-tight text-regressed-text">
              Significant regression on {r.regressed} cases
              <span className="tnum ml-2 font-mono text-sm font-medium">
                p = {r.pValue.toFixed(2)}
              </span>
            </p>
            <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
              McNemar&rsquo;s paired test over {r.cases} shared cases. Exits{" "}
              <code className="font-mono text-foreground">1</code>, so CI fails.
            </p>
          </div>
        </div>
        <code className="shrink-0 self-start rounded-md bg-card px-2 py-1 font-mono text-[0.6875rem] text-muted-foreground ring-1 ring-border sm:self-center">
          {r.promptChange}
        </code>
      </div>

      {/* Counts and the second axis: cost and latency both improved. */}
      <TileStrip className="grid-cols-2 rounded-none sm:grid-cols-3 lg:grid-cols-5">
        <Tile
          label="Regressed"
          value={r.regressed}
          tone="regressed"
          sub="4 of 60 cases"
        />
        <Tile label="Improved" value={r.improved} tone="improved" sub="2 of 60 cases" />
        <Tile label="Unchanged" value={r.unchanged} sub="54 of 60 cases" />
        <Tile
          label="Mean score Δ"
          value={signed3(r.meanDelta)}
          tone="regressed"
          sub="95% CI [−0.11, −0.02]"
        />
        <Tile
          label="Cost / run"
          value={`$${r.cost.current.toFixed(2)}`}
          tone="improved"
          sub={`was $${r.cost.baseline.toFixed(2)} · −26%`}
        />
      </TileStrip>

      {/* Changed cases only. */}
      <div className="overflow-x-auto border-t border-border">
        <table className="w-full min-w-[46rem] border-collapse text-left">
          <caption className="sr-only">
            The {r.improved + r.regressed} cases whose verdict changed between{" "}
            {r.baselineRef} and {r.currentRef}. Sample data.
          </caption>
          <thead>
            <tr className="border-b border-border">
              <Th className="w-[1px] pl-4 pr-0" />
              <Th>Case</Th>
              <Th>Grader</Th>
              <Th align="right">Baseline</Th>
              <Th align="right">Current</Th>
              <Th align="right">Δ</Th>
              <Th>Verdict</Th>
            </tr>
          </thead>
          <tbody>
            {SAMPLE_DIFF.map((row) => (
              <Row key={row.caseId} row={row} />
            ))}
            <tr>
              <td />
              <td
                colSpan={6}
                className="px-3 py-3 text-xs text-muted-foreground"
              >
                {r.unchanged} unchanged cases hidden.{" "}
                <span className="font-mono text-subtle-foreground">
                  --show all
                </span>{" "}
                to list them.
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <figcaption className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-t border-border bg-canvas px-4 py-3 text-xs text-muted-foreground">
        <span>
          Suite{" "}
          <span className="font-mono text-foreground">{r.suite}</span>
        </span>
        <span className="font-mono text-subtle-foreground" aria-hidden>
          ·
        </span>
        <span>
          Model <span className="font-mono text-foreground">{r.model}</span>
        </span>
        <span className="font-mono text-subtle-foreground" aria-hidden>
          ·
        </span>
        <span className="tnum">
          p95 latency {r.latencyP95.current.toFixed(2)}s
          <span className="text-improved-text"> ↓ from {r.latencyP95.baseline.toFixed(2)}s</span>
        </span>
        <span className="font-mono text-subtle-foreground" aria-hidden>
          ·
        </span>
        <span className="tnum">
          {(r.tokens.current / 1000).toFixed(1)}k tokens
        </span>
      </figcaption>
    </figure>
  );
}

function Th({
  children,
  align = "left",
  className,
}: {
  children?: React.ReactNode;
  align?: "left" | "right";
  className?: string;
}) {
  return (
    <th
      scope="col"
      className={cn(
        "eyebrow px-3 py-2.5 font-semibold text-subtle-foreground",
        align === "right" ? "text-right" : "text-left",
        className,
      )}
    >
      {children}
    </th>
  );
}

function Row({ row }: { row: DiffRow }) {
  const delta = row.current - row.baseline;
  const isUp = delta > 0;
  const Icon = isUp ? ArrowUpRight : ArrowDownRight;

  return (
    <tr className="group border-b border-border last:border-b-0">
      {/* A 4px verdict bar, not a tinted row — the row stays readable. */}
      <td className="w-[1px] p-0 pl-4">
        <span
          aria-hidden
          className={cn(
            "block h-7 w-[3px] rounded-full",
            isUp ? "bg-improved" : "bg-regressed",
          )}
        />
      </td>
      <td className="px-3 py-2.5">
        <span className="font-mono text-[0.8125rem] text-foreground">
          {row.caseId}
        </span>
        {row.note ? (
          <p className="mt-0.5 max-w-[34ch] text-xs leading-snug text-muted-foreground">
            {row.note}
          </p>
        ) : null}
      </td>
      <td className="px-3 py-2.5">
        <span className="font-mono text-xs text-muted-foreground">
          {row.grader}
        </span>
      </td>
      <td className="tnum px-3 py-2.5 text-right font-mono text-[0.8125rem] text-muted-foreground">
        {fmt3(row.baseline)}
      </td>
      <td className="tnum px-3 py-2.5 text-right font-mono text-[0.8125rem] font-medium text-foreground">
        {fmt3(row.current)}
      </td>
      <td
        className={cn(
          "tnum px-3 py-2.5 text-right font-mono text-[0.8125rem] font-medium",
          isUp ? "text-improved-text" : "text-regressed-text",
        )}
      >
        <span className="inline-flex items-center gap-0.5">
          <Icon className="size-3" strokeWidth={2.5} aria-hidden />
          {signed3(delta)}
        </span>
      </td>
      <td className="px-3 py-2.5">
        <VerdictBadge verdict={row.verdict} />
      </td>
    </tr>
  );
}
