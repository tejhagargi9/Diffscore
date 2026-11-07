import { Check, X } from "lucide-react";
import {
  Prose,
  SampleFlag,
  Section,
  SectionHeading,
  Shell,
} from "@/components/primitives";
import { cn } from "@/lib/utils";

const CI_YAML = `- name: Prompt regression tests
  run: diffscore diff --baseline main
  # exits 1 on a significant regression`;

export function Significance() {
  return (
    <Section id="verdict">
      <Shell>
        <SectionHeading
          eyebrow="Paired significance testing"
          title="A count is not a verdict."
          lede="Two cases flipping is noise. Four cases flipping on a 60-case suite might not be. Every other tool in this category shows you the raw count and lets you guess which one you are looking at."
        />

        <div className="mt-10 grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,26rem)] lg:gap-14">
          <Prose className="flex flex-col gap-4 text-[0.9375rem] leading-relaxed text-muted-foreground">
            <p>
              Both runs execute the same cases, so the comparison is{" "}
              <strong className="font-medium text-foreground">paired</strong>.
              That makes the right test{" "}
              <strong className="font-medium text-foreground">
                McNemar&rsquo;s
              </strong>{" "}
              on the pass→fail and fail→pass counts, or a bootstrap confidence
              interval on the mean score delta when the grader is not binary.
            </p>
            <p>
              Diffscore reports the verdict first and the counts second, then
              hands your CI an exit code that matches. It is a small amount of
              code and a large amount of credibility.
            </p>
            <div className="hairline-sm mt-2 rounded-xl bg-card p-4">
              <p className="eyebrow text-subtle-foreground">In your pipeline</p>
              <pre className="mt-3 overflow-x-auto font-mono text-[0.75rem] leading-relaxed text-foreground">
                <code>{CI_YAML}</code>
              </pre>
            </div>
          </Prose>

          <div className="flex min-w-0 flex-col gap-4">
            <div className="flex items-center justify-between">
              <p className="eyebrow text-subtle-foreground">
                What the terminal says
              </p>
              <SampleFlag />
            </div>

            <Outcome
              tone="regressed"
              headline="Significant regression on 4 cases"
              stat="p = 0.02"
              body="Four cases flipped pass→fail and none flipped back. On 60 paired cases that is unlikely to be chance."
              exit={1}
              exitLabel="CI fails"
            />
            <Outcome
              tone="unchanged"
              headline="No significant change"
              stat="p = 0.41"
              body="Two cases flipped each way. The counts moved; the suite did not. Shipping this is fine."
              exit={0}
              exitLabel="CI passes"
            />
          </div>
        </div>
      </Shell>
    </Section>
  );
}

function Outcome({
  tone,
  headline,
  stat,
  body,
  exit,
  exitLabel,
}: {
  tone: "regressed" | "unchanged";
  headline: string;
  stat: string;
  body: string;
  exit: 0 | 1;
  exitLabel: string;
}) {
  const bad = tone === "regressed";
  return (
    <div
      className={cn(
        "hairline-sm flex flex-col gap-3 rounded-xl p-4",
        bad ? "bg-regressed-soft/55" : "bg-card",
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-2.5">
          <span
            className={cn(
              "mt-px flex size-5 shrink-0 items-center justify-center rounded-full",
              bad
                ? "bg-regressed/15 text-regressed"
                : "bg-improved/15 text-improved",
            )}
          >
            {bad ? (
              <X className="size-3" strokeWidth={3} aria-hidden />
            ) : (
              <Check className="size-3" strokeWidth={3} aria-hidden />
            )}
          </span>
          <p
            className={cn(
              "text-[0.9375rem] font-semibold tracking-tight",
              bad ? "text-regressed-text" : "text-foreground",
            )}
          >
            {headline}
          </p>
        </div>
        <span
          className={cn(
            "tnum shrink-0 font-mono text-sm font-medium",
            bad ? "text-regressed-text" : "text-muted-foreground",
          )}
        >
          {stat}
        </span>
      </div>

      <p className="pl-[1.9rem] text-xs leading-relaxed text-muted-foreground">
        {body}
      </p>

      <div className="flex items-center gap-2 pl-[1.9rem]">
        <code
          className={cn(
            "rounded-md px-1.5 py-0.5 font-mono text-[0.6875rem] ring-1",
            bad
              ? "bg-regressed/10 text-regressed-text ring-regressed/25"
              : "bg-muted text-muted-foreground ring-border",
          )}
        >
          exit {exit}
        </code>
        <span className="text-xs text-subtle-foreground">{exitLabel}</span>
      </div>
    </div>
  );
}
