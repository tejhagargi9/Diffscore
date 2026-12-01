"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Quote } from "lucide-react";
import { useState } from "react";
import {
  JudgeTrust,
  Notice,
  OutcomeBadge,
  ProgressBar,
  StatusBadge,
  VerdictBanner,
} from "@/components/app/parts";
import { Shell, Tile, TileStrip } from "@/components/primitives";
import { Button } from "@/components/ui/button";
import {
  api,
  ApiError,
  isActive,
  money,
  when,
  type CaseResult,
  type Diff,
  type Grade,
  type RunDetail,
  type Suite,
} from "@/lib/api";
import { cn } from "@/lib/utils";

type Filter = "all" | "fail" | "error";

/** Where links point: the live app (/runs, /diff) or the recorded demo (/demo/...). */
export type Links = {
  run: (id: number) => string;
  diff: (baseline: number, candidate: number) => string;
  back: { href: string; label: string };
};

export const LIVE_LINKS: Links = {
  run: (id) => `/runs/${id}`,
  diff: (a, b) => `/diff?baseline=${a}&candidate=${b}`,
  back: { href: "/runs", label: "All runs" },
};

export function RunView({ id }: { id: number }) {
  const qc = useQueryClient();
  const detail = useQuery({
    queryKey: ["run", id],
    queryFn: () => api<RunDetail>(`/api/runs/${id}`),
    refetchInterval: (q) => (q.state.data && isActive(q.state.data.run.status) ? 1500 : false),
  });
  const run = detail.data?.run;
  const finished = !!run && !isActive(run.status);

  const diff = useQuery({
    queryKey: ["diff-vs-baseline", id],
    queryFn: () => api<Diff>(`/api/runs/${id}/diff`),
    enabled: finished,
    retry: (n, e) => (e as ApiError).status !== 404 && n < 1,
  });
  const suites = useQuery({
    queryKey: ["suites"],
    queryFn: () => api<Suite[]>("/api/suites"),
    enabled: !!run,
  });
  const promote = useMutation({
    mutationFn: () => api(`/api/runs/${id}/baseline`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries(),
  });

  if (detail.isPending) return <Page><Notice>Loading run #{id}…</Notice></Page>;
  if (detail.isError)
    return (
      <Page>
        <Notice tone="error">{(detail.error as Error).message}</Notice>
      </Page>
    );

  return (
    <RunBody
      detail={detail.data}
      diff={diff.data ?? (diff.isPending && finished ? undefined : null)}
      suite={suites.data?.find((s) => s.id === detail.data.run.suite_id)}
      links={LIVE_LINKS}
      promote={{
        onClick: () => promote.mutate(),
        pending: promote.isPending,
        error: promote.isError ? (promote.error as ApiError).message : undefined,
      }}
    />
  );
}

/**
 * One run, rendered from data: live from the API, or recorded for the demo.
 * `diff` is the verdict against the baseline: undefined while loading, null if none.
 */
export function RunBody({
  detail,
  diff,
  suite,
  links,
  promote,
  banner,
  showSpend = true,
}: {
  detail: RunDetail;
  diff: Diff | null | undefined;
  suite?: Suite;
  links: Links;
  promote?: { onClick: () => void; pending: boolean; error?: string };
  banner?: React.ReactNode;
  /** Off for recorded runs made before spend was tracked, where $0 would mislead. */
  showSpend?: boolean;
}) {
  const [filter, setFilter] = useState<Filter>("all");
  const { cases } = detail;
  const r = detail.run;
  const finished = !isActive(r.status);
  const judgeNames = Array.from(
    new Set(cases.flatMap((c) => c.grades.map((g) => g.grader)).filter((g) => g.startsWith("judge"))),
  );
  const shown = cases.filter((c) => filter === "all" || c.outcome === filter);

  return (
    <Page>
      <header className="flex flex-col gap-3">
        <Link href={links.back.href} className="text-xs text-muted-foreground hover:text-foreground">
          ← {links.back.label}
        </Link>
        {banner}
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="font-mono text-2xl font-semibold tracking-tight">Run #{r.id}</h1>
          <StatusBadge status={r.status} />
          {r.is_baseline ? (
            <span className="eyebrow rounded-full bg-brand-soft px-2 py-1 text-brand-text">
              baseline
            </span>
          ) : null}
        </div>
        <p className="text-sm text-muted-foreground">
          <span className="font-mono text-foreground">{r.suite}</span> ·{" "}
          <span className="font-mono">{r.model}</span> · {r.project} · {when(r.created_at)}
        </p>
        {isActive(r.status) ? <ProgressBar done={r.done} total={r.case_count} /> : null}
        {r.error ? <Notice tone="error">{r.error}</Notice> : null}
      </header>

      {finished ? (
        <section aria-label="Verdict against the baseline" className="hairline-lg overflow-hidden rounded-xl bg-card">
          {diff ? (
            <>
              <VerdictBanner diff={diff} />
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border px-4 py-2.5 text-xs text-muted-foreground">
                <span>
                  vs baseline{" "}
                  <Link className="font-mono text-foreground hover:underline" href={links.run(diff.baseline.id)}>
                    #{diff.baseline.id}
                  </Link>{" "}
                  · {diff.what_changed} · {diff.regressed} regressed, {diff.improved} improved,{" "}
                  {diff.unchanged} unchanged
                </span>
                <Link
                  href={links.diff(diff.baseline.id, r.id)}
                  className="inline-flex items-center gap-1 font-medium text-foreground hover:underline"
                >
                  Full diff <ArrowRight className="size-3" aria-hidden />
                </Link>
              </div>
            </>
          ) : diff === undefined ? (
            <p className="px-4 py-4 text-sm text-muted-foreground">Comparing with the baseline…</p>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-4 text-sm text-muted-foreground">
              <span>
                {r.is_baseline
                  ? "This run is the suite's baseline: later runs are compared against it."
                  : "No baseline to compare against yet."}
              </span>
              {promote && !r.is_baseline && r.status === "completed" ? (
                <Button size="sm" variant="outline" onClick={promote.onClick} disabled={promote.pending}>
                  Make this the baseline
                </Button>
              ) : null}
            </div>
          )}
          {promote?.error ? (
            <div className="px-4 pb-3">
              <Notice tone="error">{promote.error}</Notice>
            </div>
          ) : null}
        </section>
      ) : null}

      <TileStrip
        className={cn("grid-cols-2 sm:grid-cols-3", showSpend ? "lg:grid-cols-6" : "lg:grid-cols-3")}
      >
        <Tile label="Passed" value={r.passed} tone="improved" sub={`of ${r.case_count}`} />
        <Tile label="Failed" value={r.failed} tone={r.failed ? "regressed" : "default"} />
        <Tile label="Errors" value={r.errors} tone={r.errors ? "untrusted" : "default"} />
        {showSpend ? (
          <>
            <Tile label="Cached" value={`${r.cache_hits}/${r.done}`} sub="free on rerun" />
            <Tile label="Spent" value={money(r.cost_usd)} sub="answers + judge" />
            <Tile label="Tokens" value={r.tokens.toLocaleString()} />
          </>
        ) : null}
      </TileStrip>

      {judgeNames.length ? (
        <section className="flex flex-col gap-2" aria-label="How far to trust the judge">
          {judgeNames.map((g) => (
            <JudgeTrust key={g} grader={g} calibration={suite?.judges.find((j) => j.grader === g)} />
          ))}
        </section>
      ) : null}

      <section className="flex flex-col gap-3" aria-labelledby="cases-h">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="cases-h" className="eyebrow text-subtle-foreground">
            Cases
          </h2>
          <div className="flex gap-1" role="group" aria-label="Filter cases">
            {(
              [
                ["all", `All ${cases.length}`],
                ["fail", `Failed ${r.failed}`],
                ["error", `Errors ${r.errors}`],
              ] as const
            ).map(([key, label]) => (
              <Button
                key={key}
                size="sm"
                variant={filter === key ? "secondary" : "ghost"}
                aria-pressed={filter === key}
                onClick={() => setFilter(key)}
              >
                {label}
              </Button>
            ))}
          </div>
        </div>
        <ul className="hairline-lg divide-y divide-border overflow-hidden rounded-xl bg-card">
          {shown.length === 0 ? (
            <li className="px-4 py-4 text-sm text-muted-foreground">Nothing here.</li>
          ) : (
            shown.map((c) => <CaseRow key={c.key} c={c} />)
          )}
        </ul>
      </section>
    </Page>
  );
}

function Page({ children }: { children: React.ReactNode }) {
  return <Shell className="flex flex-col gap-8 py-12 sm:py-16">{children}</Shell>;
}

function CaseRow({ c }: { c: CaseResult }) {
  return (
    <li>
      <details className="group">
        <summary className="flex cursor-pointer list-none flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3 hover:bg-canvas">
          <OutcomeBadge outcome={c.outcome} />
          <span className="font-mono text-[0.8125rem] text-foreground">{c.key}</span>
          {c.cache_hit ? <span className="text-xs text-subtle-foreground">cached</span> : null}
          <span className="min-w-0 flex-1 truncate text-xs text-muted-foreground">
            {c.failures.join("; ")}
          </span>
          {c.latency_ms !== null ? (
            <span className="tnum font-mono text-xs text-subtle-foreground">{c.latency_ms} ms</span>
          ) : null}
        </summary>
        <div className="grid gap-4 border-t border-border bg-canvas px-4 py-4 lg:grid-cols-2">
          <Block label="Input">{c.input}</Block>
          <Block label="Output">{c.output ?? "(no output)"}</Block>
          {c.expect ? <Block label="Expected">{c.expect}</Block> : null}
          <div className="flex flex-col gap-2 lg:col-span-2">
            <p className="eyebrow text-subtle-foreground">Grades</p>
            <ul className="flex flex-col gap-2">
              {c.grades.map((g, i) => (
                <GradeRow key={`${g.grader}-${i}`} g={g} />
              ))}
            </ul>
          </div>
        </div>
      </details>
    </li>
  );
}

function Block({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <p className="eyebrow text-subtle-foreground">{label}</p>
      <pre className="hairline-md max-h-72 overflow-auto whitespace-pre-wrap break-words rounded-md bg-card px-3 py-2 font-mono text-xs leading-relaxed text-foreground">
        {children}
      </pre>
    </div>
  );
}

function GradeRow({ g }: { g: Grade }) {
  const d = g.details;
  const isJudge = !!d.criteria;
  return (
    <li className="hairline-md rounded-md bg-card px-3 py-2 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <span
          className={cn(
            "font-mono font-semibold",
            g.verdict === "pass" ? "text-improved-text" : "text-regressed-text",
          )}
        >
          {g.verdict}
        </span>
        <span className="font-mono text-foreground">{g.grader}</span>
        <span className="tnum font-mono text-subtle-foreground">score {g.score.toFixed(2)}</span>
        {!isJudge && g.reason ? <span className="text-muted-foreground">{g.reason}</span> : null}
      </div>
      {isJudge ? (
        <div className="mt-2 flex flex-col gap-1.5">
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(d.criteria ?? {}).map(([name, v]) => (
              <span
                key={name}
                className={cn(
                  "rounded-full px-2 py-0.5 font-mono ring-1",
                  v === "pass"
                    ? "bg-improved-soft text-improved-text ring-improved/25"
                    : "bg-regressed-soft text-regressed-text ring-regressed/25",
                )}
              >
                {name}: {v}
              </span>
            ))}
          </div>
          {d.evidence ? (
            <p className="flex items-start gap-1.5 text-muted-foreground">
              <Quote className="mt-0.5 size-3 shrink-0" aria-hidden />
              <span>
                <span className="text-foreground">{d.evidence}</span>
                {d.evidence_found === false ? (
                  <span className="ml-1.5 text-untrusted-text">(quote not found in the output)</span>
                ) : null}
              </span>
            </p>
          ) : null}
          {d.judge_model ? (
            <p className="text-subtle-foreground">
              judged by <span className="font-mono">{d.judge_model}</span>, blind to the prompt and model
            </p>
          ) : null}
        </div>
      ) : null}
    </li>
  );
}
