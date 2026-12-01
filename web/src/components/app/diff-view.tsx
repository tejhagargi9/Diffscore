"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { ChangeBadge, Notice, VerdictBanner } from "@/components/app/parts";
import { Shell, Tile, TileStrip } from "@/components/primitives";
import { Button } from "@/components/ui/button";
import { api, formatP, signed, type Diff } from "@/lib/api";

/** /diff?baseline=7&candidate=10: the verdict first, then the cases that changed. */
export function DiffView() {
  const params = useSearchParams();
  const baseline = params.get("baseline");
  const candidate = params.get("candidate");
  const diff = useQuery({
    queryKey: ["diff", baseline, candidate],
    queryFn: () => api<Diff>(`/api/diff?baseline=${baseline}&candidate=${candidate}`),
    enabled: !!baseline && !!candidate,
  });

  return (
    <Shell className="flex flex-col gap-8 py-12 sm:py-16">
      <header className="flex flex-col gap-2">
        <Link href="/runs" className="text-xs text-muted-foreground hover:text-foreground">
          ← All runs
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight">
          <span className="font-mono">
            #{baseline ?? "?"} → #{candidate ?? "?"}
          </span>
        </h1>
        <p className="text-sm text-muted-foreground">
          Did the change make it better or worse? Paired on every shared case.
        </p>
      </header>

      {!baseline || !candidate ? (
        <Notice>Pick two runs: /diff?baseline=7&amp;candidate=10</Notice>
      ) : diff.isPending ? (
        <Notice>Comparing…</Notice>
      ) : diff.isError ? (
        <Notice tone="error">{(diff.error as Error).message}</Notice>
      ) : (
        <DiffBody d={diff.data} />
      )}
    </Shell>
  );
}

/** The verdict, then the cases that changed. Renders live or recorded data. */
export function DiffBody({
  d,
  runHref = (id) => `/runs/${id}`,
}: {
  d: Diff;
  runHref?: (id: number) => string;
}) {
  const [showAll, setShowAll] = useState(false);
  const onToggle = () => setShowAll((v) => !v);
  const rows = d.cases.filter((c) => showAll || c.change !== "unchanged");
  const paired = d.regressed + d.improved + d.unchanged;
  return (
    <>
      <figure className="hairline-lg m-0 overflow-hidden rounded-xl bg-card">
        <VerdictBanner diff={d} />
        <TileStrip className="grid-cols-2 rounded-none sm:grid-cols-3 lg:grid-cols-5">
          <Tile label="Regressed" value={d.regressed} tone={d.regressed ? "regressed" : "default"} sub={`of ${paired} paired`} />
          <Tile label="Improved" value={d.improved} tone={d.improved ? "improved" : "default"} sub={`of ${paired} paired`} />
          <Tile label="Unchanged" value={d.unchanged} />
          <Tile
            label="Mean score Δ"
            value={d.interval ? signed(d.interval.mean) : "n/a"}
            tone={
              !d.interval || !d.interval.excludes_zero
                ? "default"
                : d.interval.mean < 0
                  ? "regressed"
                  : "improved"
            }
            sub={
              d.interval
                ? `${Math.round(d.interval.level * 100)}% CI [${signed(d.interval.low)}, ${signed(d.interval.high)}]`
                : undefined
            }
          />
          <Tile label="p-value" value={formatP(d.p_value).replace(/^p\s*=\s*/, "").replace(/^p\s*/, "")} sub={`alpha ${d.alpha}`} />
        </TileStrip>
        <figcaption className="flex flex-wrap gap-x-4 gap-y-1 border-t border-border bg-canvas px-4 py-3 text-xs text-muted-foreground">
          <span>
            Suite <span className="font-mono text-foreground">{d.candidate.suite}</span>
          </span>
          <span>{d.what_changed}</span>
          {d.new ? <span>{d.new} new</span> : null}
          {d.removed ? <span>{d.removed} removed</span> : null}
          {d.excluded ? <span>{d.excluded} excluded (errors)</span> : null}
        </figcaption>
      </figure>

      <section className="flex flex-col gap-3" aria-labelledby="changed-h">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="changed-h" className="eyebrow text-subtle-foreground">
            {showAll ? "All cases" : "Cases that changed"}
          </h2>
          <Button size="sm" variant="ghost" onClick={onToggle}>
            {showAll ? "Hide unchanged" : `Show ${d.unchanged} unchanged`}
          </Button>
        </div>
        <div className="hairline-lg overflow-x-auto rounded-xl bg-card">
          <table className="w-full min-w-[44rem] border-collapse text-left text-sm">
            <caption className="sr-only">Per-case changes between the two runs</caption>
            <thead>
              <tr className="border-b border-border">
                {["Case", "Change", "Before → after", "Why"].map((h) => (
                  <th key={h} scope="col" className="eyebrow px-3 py-2.5 font-semibold text-subtle-foreground">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-3 py-4 text-muted-foreground">
                    No case changed.
                  </td>
                </tr>
              ) : (
                rows.map((c) => (
                  <tr key={c.key} className="border-b border-border align-top last:border-b-0">
                    <td className="px-3 py-2.5 font-mono text-[0.8125rem]">
                      <Link
                        className="hover:underline"
                        href={runHref(d.candidate.id)}
                        title="Open the run to read this case"
                      >
                        {c.key}
                      </Link>
                    </td>
                    <td className="px-3 py-2.5">
                      <ChangeBadge change={c.change} />
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5 font-mono text-xs text-muted-foreground">
                      {c.before ?? "–"} → {c.after ?? "–"}
                    </td>
                    <td className="px-3 py-2.5 text-xs text-muted-foreground">{c.why.join("; ")}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
