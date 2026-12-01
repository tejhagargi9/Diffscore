"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Play } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  JudgeTrust,
  Notice,
  ProgressBar,
  StatusBadge,
} from "@/components/app/parts";
import { Shell } from "@/components/primitives";
import { Button } from "@/components/ui/button";
import {
  api,
  ApiError,
  getOwnerKey,
  isActive,
  money,
  setOwnerKey,
  when,
  type Run,
  type Sample,
  type Started,
  type Suite,
} from "@/lib/api";

export function RunsView() {
  const runs = useQuery({
    queryKey: ["runs"],
    queryFn: () => api<Run[]>("/api/runs?limit=50"),
    // Poll only while something is still running.
    refetchInterval: (q) => (q.state.data?.some((r) => isActive(r.status)) ? 2000 : false),
  });
  const suites = useQuery({ queryKey: ["suites"], queryFn: () => api<Suite[]>("/api/suites") });

  return (
    <Shell className="flex flex-col gap-10 py-12 sm:py-16">
      <header className="flex flex-col gap-2">
        <p className="eyebrow text-subtle-foreground">Diffscore</p>
        <h1 className="text-3xl font-semibold tracking-tight">Runs</h1>
        <p className="max-w-[40rem] text-[0.9375rem] leading-relaxed text-muted-foreground">
          Every run of every suite, newest first. Open one to read each case, or compare two to
          get a verdict with a p-value.
        </p>
      </header>

      <SamplesPanel />

      {suites.data && suites.data.length > 0 ? (
        <section className="flex flex-col gap-3" aria-labelledby="suites-h">
          <h2 id="suites-h" className="eyebrow text-subtle-foreground">
            Suites
          </h2>
          <div className="grid gap-3 md:grid-cols-2">
            {suites.data.map((s) => (
              <SuiteCard key={s.id} suite={s} />
            ))}
          </div>
        </section>
      ) : null}

      <section className="flex flex-col gap-3" aria-labelledby="runs-h">
        <h2 id="runs-h" className="eyebrow text-subtle-foreground">
          Recent runs
        </h2>
        {runs.isPending ? (
          <Notice>Loading runs…</Notice>
        ) : runs.isError ? (
          (runs.error as ApiError).status === 0 ? (
            <Notice>
              The live Diffscore service isn&rsquo;t running here. See{" "}
              <Link href="/demo" className="font-medium text-foreground underline underline-offset-2">
                the recorded demo
              </Link>{" "}
              instead: real runs, verdicts and judge evidence, nothing to install.
            </Notice>
          ) : (
            <Notice tone="error">{(runs.error as Error).message}</Notice>
          )
        ) : runs.data.length === 0 ? (
          <Notice>No runs you can see yet. Run a sample above to make one.</Notice>
        ) : (
          <RunsTable runs={runs.data} />
        )}
      </section>

      <OwnerKey />
    </Shell>
  );
}

function SamplesPanel() {
  const router = useRouter();
  const qc = useQueryClient();
  const samples = useQuery({ queryKey: ["samples"], queryFn: () => api<Sample[]>("/api/samples") });
  const start = useMutation({
    mutationFn: (name: string) =>
      api<Started>(`/api/samples/${name}/runs`, { method: "POST" }),
    onSuccess: (s) => {
      qc.invalidateQueries({ queryKey: ["runs"] });
      router.push(`/runs/${s.run_id}`);
    },
  });

  if (!samples.data?.length) return null;
  return (
    <section className="hairline-lg flex flex-col gap-4 rounded-xl bg-card p-5" aria-labelledby="samples-h">
      <div>
        <h2 id="samples-h" className="text-base font-semibold tracking-tight">
          Try a sample suite
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Curated suites on the server&rsquo;s key. Answers are cached, so most cases finish in
          seconds. Sample runs are public.
        </p>
      </div>
      <ul className="grid gap-2 sm:grid-cols-3">
        {samples.data.map((s) => (
          <li
            key={s.name}
            className="hairline-md flex flex-col justify-between gap-3 rounded-lg bg-canvas p-3"
          >
            <div className="min-w-0">
              <p className="truncate font-mono text-[0.8125rem] text-foreground">{s.name}</p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {s.cases} cases{s.has_judge ? " · LLM judge" : ""}
              </p>
            </div>
            <Button
              size="sm"
              variant="outline"
              disabled={start.isPending}
              onClick={() => start.mutate(s.name)}
            >
              <Play className="size-3.5" aria-hidden />
              {start.isPending && start.variables === s.name ? "Starting…" : "Run"}
            </Button>
          </li>
        ))}
      </ul>
      {start.isError ? (
        <Notice tone="error">{(start.error as ApiError).message}</Notice>
      ) : null}
    </section>
  );
}

function SuiteCard({ suite }: { suite: Suite }) {
  return (
    <div className="hairline-md flex flex-col gap-3 rounded-lg bg-card p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="font-mono text-sm text-foreground">{suite.name}</p>
        <p className="text-xs text-muted-foreground">
          {suite.project} · {suite.runs} {suite.runs === 1 ? "run" : "runs"}
          {suite.baseline_run_id ? (
            <>
              {" "}
              · baseline{" "}
              <Link className="font-mono underline-offset-2 hover:underline" href={`/runs/${suite.baseline_run_id}`}>
                #{suite.baseline_run_id}
              </Link>
            </>
          ) : null}
        </p>
      </div>
      {suite.judge_graders.map((g) => (
        <JudgeTrust key={g} grader={g} calibration={suite.judges.find((j) => j.grader === g)} />
      ))}
    </div>
  );
}

function RunsTable({ runs }: { runs: Run[] }) {
  return (
    <div className="hairline-lg overflow-x-auto rounded-xl bg-card">
      <table className="w-full min-w-[52rem] border-collapse text-left text-sm">
        <caption className="sr-only">Recent runs, newest first</caption>
        <thead>
          <tr className="border-b border-border">
            {["Run", "Suite", "Model", "Status", "Pass", "Fail", "Err", "Cached", "Spent", "When"].map(
              (h) => (
                <th
                  key={h}
                  scope="col"
                  className={`eyebrow px-3 py-2.5 font-semibold text-subtle-foreground ${
                    ["Pass", "Fail", "Err", "Cached", "Spent"].includes(h) ? "text-right" : ""
                  }`}
                >
                  {h}
                </th>
              ),
            )}
          </tr>
        </thead>
        <tbody>
          {runs.map((r) => (
            <tr key={r.id} className="border-b border-border last:border-b-0 hover:bg-canvas">
              <td className="px-3 py-2.5">
                <Link
                  href={`/runs/${r.id}`}
                  className="font-mono text-[0.8125rem] text-foreground underline-offset-2 hover:underline"
                >
                  #{r.id}
                </Link>
                {r.is_baseline ? (
                  <span className="eyebrow ml-2 rounded-full bg-brand-soft px-1.5 py-0.5 text-brand-text">
                    base
                  </span>
                ) : null}
              </td>
              <td className="px-3 py-2.5 font-mono text-[0.8125rem]">{r.suite}</td>
              <td className="max-w-[14rem] truncate px-3 py-2.5 font-mono text-xs text-muted-foreground">
                {r.model}
              </td>
              <td className="px-3 py-2.5">
                {isActive(r.status) ? (
                  <div className="w-32">
                    <ProgressBar done={r.done} total={r.case_count} />
                  </div>
                ) : (
                  <StatusBadge status={r.status} />
                )}
              </td>
              <td className="tnum px-3 py-2.5 text-right font-mono text-improved-text">{r.passed}</td>
              <td className="tnum px-3 py-2.5 text-right font-mono text-regressed-text">{r.failed}</td>
              <td className="tnum px-3 py-2.5 text-right font-mono text-muted-foreground">{r.errors}</td>
              <td className="tnum px-3 py-2.5 text-right font-mono text-muted-foreground">
                {r.cache_hits}/{r.case_count}
              </td>
              <td className="tnum px-3 py-2.5 text-right font-mono text-muted-foreground">
                {money(r.cost_usd)}
              </td>
              <td className="whitespace-nowrap px-3 py-2.5 text-xs text-muted-foreground">
                {when(r.created_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Paste the owner's API key to see private projects. Stored on this device only. */
function OwnerKey() {
  const qc = useQueryClient();
  const [value, setValue] = useState("");
  const [saved, setSaved] = useState(false);
  useEffect(() => setSaved(!!getOwnerKey()), []);

  return (
    <details className="hairline-md rounded-lg bg-canvas px-4 py-3 text-sm">
      <summary className="flex cursor-pointer items-center gap-2 text-muted-foreground">
        <KeyRound className="size-3.5" aria-hidden />
        Owner access {saved ? "(key saved on this device)" : ""}
      </summary>
      <form
        className="mt-3 flex flex-wrap gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          setOwnerKey(value.trim());
          setSaved(!!value.trim());
          setValue("");
          qc.invalidateQueries();
        }}
      >
        <label htmlFor="owner-key" className="sr-only">
          API key
        </label>
        <input
          id="owner-key"
          type="password"
          autoComplete="off"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="API_KEY"
          className="h-9 min-w-0 flex-1 rounded-md border border-border bg-background px-3 font-mono text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
        />
        <Button type="submit" size="sm" variant="outline">
          Save
        </Button>
        {saved ? (
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => {
              setOwnerKey("");
              setSaved(false);
              qc.invalidateQueries();
            }}
          >
            Forget
          </Button>
        ) : null}
      </form>
      <p className="mt-2 text-xs text-muted-foreground">
        With the server&rsquo;s API key you see private projects and can promote baselines. It is
        kept in this browser only and sent only to the Diffscore API.
      </p>
    </details>
  );
}
