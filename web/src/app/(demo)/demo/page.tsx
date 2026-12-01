import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { VerdictBanner } from "@/components/app/parts";
import { VerdictCalculator } from "@/components/app/demo-views";
import { CopyButton } from "@/components/copy-button";
import { Shell } from "@/components/primitives";
import { DEMO, demoDiff, demoRunIds, demoRun } from "@/lib/demo";

export const metadata: Metadata = {
  title: "Demo: real prompt regressions, caught",
  description:
    "Recorded Diffscore runs on a support bot and a RAG assistant: the verdict with a p-value, every case, and an LLM judge quoting its evidence. Nothing to install.",
};

const RUN_NOTES: Record<number, string> = {
  7: "Support bot, original prompt: the baseline",
  8: "+ “apologise when the customer is upset”",
  9: "+ “keep every answer to one short sentence”",
  10: "Shipping policy deleted from the prompt",
  17: "Original prompt, graded by an LLM judge too",
  18: "Ticket triage: tickets in, routing JSON out",
  21: "RAG help assistant, original prompt: the baseline",
  22: "RAG prompt fixed to answer “no” properly",
};

export default function DemoPage() {
  return (
    <Shell className="flex flex-col gap-14 py-12 sm:py-16">
      <header className="flex max-w-[44rem] flex-col gap-3">
        <p className="eyebrow text-subtle-foreground">Demo · nothing to install</p>
        <h1 className="text-4xl font-semibold tracking-tight">
          Real prompt changes, and what Diffscore said about them
        </h1>
        <p className="text-[1.0625rem] leading-relaxed text-muted-foreground">
          These are recorded runs: real calls to{" "}
          <span className="font-mono text-foreground">gemini-3.5-flash-lite</span> on two
          fictional products, saved and replayed here. Each story is a prompt edit, and the
          verdict Diffscore gave it.
        </p>
      </header>

      <section className="flex flex-col gap-4" aria-labelledby="stories-h">
        <h2 id="stories-h" className="eyebrow text-subtle-foreground">
          Three prompt changes
        </h2>
        <div className="grid gap-4 lg:grid-cols-3">
          {DEMO.scenarios.map((s) => {
            const d = demoDiff(s.baseline, s.candidate);
            if (!d) return null;
            return (
              <article
                key={s.slug}
                className="hairline-lg flex flex-col overflow-hidden rounded-xl bg-card"
              >
                <div className="flex flex-1 flex-col gap-2 p-4">
                  <p className="eyebrow text-subtle-foreground">{s.suite}</p>
                  <h3 className="text-base font-semibold leading-snug tracking-tight">{s.title}</h3>
                  <p className="text-sm leading-relaxed text-muted-foreground">{s.lesson}</p>
                </div>
                <VerdictBanner diff={d} compact />
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border px-4 py-3 text-xs">
                  <span className="text-muted-foreground">
                    {d.regressed} worse · {d.improved} better · {d.unchanged} same
                  </span>
                  <Link
                    href={`/demo/diff/${s.baseline}-${s.candidate}`}
                    className="inline-flex items-center gap-1 font-medium text-foreground hover:underline"
                  >
                    See every case <ArrowRight className="size-3" aria-hidden />
                  </Link>
                </div>
              </article>
            );
          })}
        </div>
      </section>

      <section className="flex flex-col gap-4" aria-labelledby="calc-h">
        <div className="flex max-w-[44rem] flex-col gap-2">
          <h2 id="calc-h" className="text-2xl font-semibold tracking-tight">
            Try the verdict yourself
          </h2>
          <p className="text-sm leading-relaxed text-muted-foreground">
            Models wobble: rerun the same prompt and a case or two can flip. So Diffscore never
            calls a handful of flips a regression. It asks how likely the result is if your
            change did nothing at all. Move the sliders.
          </p>
        </div>
        <VerdictCalculator />
      </section>

      <section className="flex flex-col gap-4" aria-labelledby="judge-h">
        <div className="flex max-w-[44rem] flex-col gap-2">
          <h2 id="judge-h" className="text-2xl font-semibold tracking-tight">
            An LLM judge that has to quote its evidence
          </h2>
          <p className="text-sm leading-relaxed text-muted-foreground">
            For what a string check can&rsquo;t judge, like tone or helpfulness, a second model
            grades each answer against a rubric. It never sees the prompt under test, and every
            verdict quotes the answer. It isn&rsquo;t calibrated against human labels yet, and
            the page says so instead of hiding it.
          </p>
        </div>
        <Link
          href="/demo/runs/17"
          className="hairline-md inline-flex w-fit items-center gap-2 rounded-lg bg-card px-4 py-2.5 text-sm font-medium hover:bg-canvas"
        >
          Open the judged run <ArrowRight className="size-3.5" aria-hidden />
        </Link>
      </section>

      <section className="flex flex-col gap-4" aria-labelledby="runs-h">
        <h2 id="runs-h" className="eyebrow text-subtle-foreground">
          Every recorded run
        </h2>
        <ul className="hairline-lg divide-y divide-border overflow-hidden rounded-xl bg-card">
          {demoRunIds().map((id) => {
            const r = demoRun(id)!.run;
            return (
              <li key={id}>
                <Link
                  href={`/demo/runs/${id}`}
                  className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 hover:bg-canvas"
                >
                  <span className="font-mono text-[0.8125rem] text-foreground">#{id}</span>
                  <span className="min-w-0 flex-1 text-sm text-muted-foreground">
                    {RUN_NOTES[id] ?? r.suite}
                  </span>
                  <span className="tnum font-mono text-xs">
                    <span className="text-improved-text">{r.passed} pass</span>
                    {" · "}
                    <span className="text-regressed-text">{r.failed} fail</span>
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      </section>

      <section className="hairline-lg flex flex-col gap-3 rounded-xl bg-card p-5" aria-labelledby="own-h">
        <h2 id="own-h" className="text-lg font-semibold tracking-tight">
          Run it on your own prompt
        </h2>
        <p className="text-sm text-muted-foreground">
          A 9 MB install. Your results stay on your machine.
        </p>
        <div className="flex flex-col gap-2">
          {["pip install diffscore", "diffscore init", "diffscore run evals/example.yaml"].map((cmd) => (
            <div
              key={cmd}
              className="hairline-md flex items-center justify-between gap-3 rounded-md bg-canvas px-3 py-2"
            >
              <code className="font-mono text-sm">
                <span className="text-subtle-foreground">$ </span>
                {cmd}
              </code>
              <CopyButton value={cmd} />
            </div>
          ))}
        </div>
      </section>
    </Shell>
  );
}
