import { EyeOff, Quote, Ruler, ShieldBan } from "lucide-react";
import {
  Eyebrow,
  Prose,
  SampleFlag,
  Section,
  SectionHeading,
  Shell,
  VerdictBadge,
} from "@/components/primitives";
import { BIAS_CONTROLS, SAMPLE_EVIDENCE, SAMPLE_JUDGE } from "@/lib/sample-data";
import { cn } from "@/lib/utils";

const BIAS_ICONS = [Ruler, Ruler, ShieldBan, EyeOff];

export function JudgeTrust() {
  const j = SAMPLE_JUDGE;

  return (
    <Section id="judge" bleed="canvas">
      <Shell>
        <SectionHeading
          eyebrow="The part nobody else ships"
          title="We measure the judge, too."
          lede="An eval tool whose scores cannot be trusted is worse than no eval tool, because it manufactures false confidence. So every LLM judge in Diffscore carries its agreement with your own labels, printed beside it, including when that number is bad."
        />

        <div className="mt-12 grid gap-5 lg:grid-cols-[minmax(0,24rem)_minmax(0,1fr)]">
          {/* The most prominent card on the page, by design. */}
          <div className="hairline-lg flex flex-col gap-5 rounded-xl bg-card p-6 ring-1 ring-improved/20">
            <div className="flex items-start justify-between gap-3">
              <div className="flex flex-col gap-1">
                <Eyebrow>Judge reliability</Eyebrow>
                <code className="font-mono text-xs text-muted-foreground">
                  {j.grader}
                </code>
              </div>
              <VerdictBadge verdict="improved">Trustworthy</VerdictBadge>
            </div>

            <div className="flex items-end gap-3">
              <span className="tnum font-mono text-[3.25rem] font-medium leading-none tracking-tight text-foreground">
                {j.kappa.toFixed(2)}
              </span>
              <div className="flex flex-col pb-1.5">
                <span className="text-sm font-medium text-foreground">
                  Cohen&rsquo;s κ
                </span>
                <span className="text-xs text-muted-foreground">
                  vs {j.labels} of your labels
                </span>
              </div>
            </div>

            {/* Threshold scale. 0.6 is the line below which the judge is guessing. */}
            <div className="flex flex-col gap-2">
              <div className="relative h-1.5 overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full bg-improved"
                  style={{ width: `${j.kappa * 100}%` }}
                />
                <div
                  className="absolute top-0 h-full w-px bg-foreground/45"
                  style={{ left: "60%" }}
                  aria-hidden
                />
              </div>
              <div className="flex justify-between text-[0.6875rem] text-subtle-foreground">
                <span className="tnum">0.00</span>
                <span className="tnum">0.60 — guessing below here</span>
                <span className="tnum">1.00</span>
              </div>
            </div>

            <dl className="flex flex-col gap-px overflow-hidden rounded-md">
              <Metric
                label="Verbosity correlation"
                value={j.verbosityCorrelation.toFixed(2)}
                note="flagged above 0.30"
                ok
              />
              <Metric
                label="Variance over 3 runs"
                value={`± ${j.varianceSpread.toFixed(2)}`}
                note={`${j.varianceSample}-case sample`}
                ok
              />
              <Metric label="Self-preference" value="blocked" note="model ≠ judge" ok />
            </dl>

            <p className="border-t border-border pt-4 text-xs leading-relaxed text-muted-foreground">
              Started at{" "}
              <span className="tnum font-mono text-foreground">
                κ {j.before.kappa.toFixed(2)}
              </span>{" "}
              when the rubric just {j.before.note} Rewriting it into named
              criteria with required evidence is what moved it.
            </p>

            <SampleFlag className="self-start" />
          </div>

          <div className="flex min-w-0 flex-col gap-5">
            {/* Failing state, shown rather than hidden. */}
            <div className="hairline-sm flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl bg-untrusted-soft/55 p-4">
              <VerdictBadge verdict="untrusted">κ 0.41</VerdictBadge>
              <p className="min-w-0 flex-1 text-xs leading-relaxed text-muted-foreground">
                <strong className="font-medium text-untrusted-text">
                  Diffscore says so when the judge is unreliable.
                </strong>{" "}
                Below 0.6 the grader is marked untrusted and its scores are
                excluded from the headline verdict until the rubric is rewritten.
              </p>
            </div>

            {/* Structured output with evidence. */}
            <div className="hairline-sm flex min-w-0 flex-col gap-3 rounded-xl bg-card p-5">
              <div className="flex items-center gap-2">
                <Quote className="size-3.5 text-subtle-foreground" aria-hidden />
                <Eyebrow>Every verdict cites evidence</Eyebrow>
              </div>
              <p className="text-[0.9375rem] leading-relaxed text-muted-foreground">
                The judge must return a score, the criterion that failed, and a
                quote from the output. A judge that cannot point at the text is
                usually hallucinating its verdict.
              </p>
              <div className="invert-theme mt-1 overflow-x-auto rounded-md bg-canvas p-3">
                <pre className="font-mono text-[0.75rem] leading-relaxed">
                  <code>
                    <span className="text-muted-foreground">{"{"}</span>
                    {"\n  "}
                    <span className="text-subtle-foreground">
                      &quot;score&quot;
                    </span>
                    <span className="text-muted-foreground">: </span>
                    <span className="text-regressed">
                      {SAMPLE_EVIDENCE.score.toFixed(1)}
                    </span>
                    <span className="text-muted-foreground">,</span>
                    {"\n  "}
                    <span className="text-subtle-foreground">
                      &quot;failed_criterion&quot;
                    </span>
                    <span className="text-muted-foreground">: </span>
                    <span className="text-foreground">
                      &quot;{SAMPLE_EVIDENCE.criterion}&quot;
                    </span>
                    <span className="text-muted-foreground">,</span>
                    {"\n  "}
                    <span className="text-subtle-foreground">
                      &quot;evidence&quot;
                    </span>
                    <span className="text-muted-foreground">: </span>
                    <span className="text-foreground">
                      &quot;{SAMPLE_EVIDENCE.quote}&quot;
                    </span>
                    {"\n"}
                    <span className="text-muted-foreground">{"}"}</span>
                  </code>
                </pre>
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Retrieved context said:{" "}
                <span className="text-foreground">
                  &ldquo;{SAMPLE_EVIDENCE.retrieved}&rdquo;
                </span>
              </p>
            </div>

            {/* The four biases. */}
            <div>
              <Eyebrow className="mb-3">Four known biases, four controls</Eyebrow>
              <div className="hairline-grid grid overflow-hidden rounded-xl sm:grid-cols-2">
                {BIAS_CONTROLS.map((bias, i) => {
                  const Icon = BIAS_ICONS[i];
                  return (
                    <div
                      key={bias.name}
                      className="flex min-w-0 flex-col gap-2 bg-card p-4"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="flex items-center gap-2">
                          <Icon
                            className="size-3.5 text-subtle-foreground"
                            aria-hidden
                          />
                          <span className="text-sm font-semibold tracking-tight">
                            {bias.name}
                          </span>
                        </span>
                        <span className="eyebrow rounded-full bg-muted px-2 py-0.5 text-subtle-foreground">
                          {bias.state}
                        </span>
                      </div>
                      <p className="text-xs leading-relaxed text-muted-foreground">
                        {bias.wrong}
                      </p>
                      <p className="mt-auto border-t border-border pt-2 text-xs leading-relaxed text-foreground">
                        {bias.control}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>

        <Prose className="mt-10">
          <p className="text-sm leading-relaxed text-muted-foreground">
            Temperature zero is not determinism. Diffscore judges a sample of
            cases three times and reports the spread, so you can see the noise
            floor instead of assuming there isn&rsquo;t one.
          </p>
        </Prose>
      </Shell>
    </Section>
  );
}

function Metric({
  label,
  value,
  note,
  ok,
}: {
  label: string;
  value: string;
  note: string;
  ok?: boolean;
}) {
  return (
    <div className="flex items-baseline justify-between gap-3 bg-muted/45 px-3 py-2">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="flex items-baseline gap-2">
        <span className="text-[0.6875rem] text-subtle-foreground">{note}</span>
        <span
          className={cn(
            "tnum font-mono text-xs font-medium",
            ok ? "text-improved-text" : "text-foreground",
          )}
        >
          {value}
        </span>
      </dd>
    </div>
  );
}
