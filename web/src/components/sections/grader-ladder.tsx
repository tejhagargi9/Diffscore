import { Eyebrow, Prose, Section, SectionHeading, Shell } from "@/components/primitives";
import { GRADER_LADDER } from "@/lib/sample-data";
import { cn } from "@/lib/utils";

export function GraderLadder() {
  return (
    <Section id="graders">
      <Shell>
        <SectionHeading
          eyebrow="Grader escalation"
          title="Reach for the cheapest grader that works."
          lede="An LLM judge should be the last tool you pick up, not the first. A suite where most assertions are deterministic runs in seconds, costs nothing and never drifts — so that is the default Diffscore nudges you toward."
        />

        <ol className="mt-12 flex flex-col gap-px overflow-hidden rounded-xl hairline-grid">
          {GRADER_LADDER.map((tier) => (
            <li
              key={tier.tier}
              className="grid gap-5 bg-card p-5 sm:p-6 lg:grid-cols-[auto_minmax(0,16rem)_minmax(0,1fr)_minmax(0,11rem)] lg:items-start lg:gap-8"
            >
              <span className="tnum font-mono text-sm font-medium text-subtle-foreground">
                {tier.tier}
              </span>

              <div className="flex flex-col gap-1.5">
                <h3 className="text-lg font-semibold tracking-tight">
                  {tier.name}
                </h3>
                <span
                  className={cn(
                    "text-xs",
                    tier.tier === "01"
                      ? "text-improved-text"
                      : tier.tier === "03"
                        ? "text-untrusted-text"
                        : "text-muted-foreground",
                  )}
                >
                  {tier.cost}
                </span>
              </div>

              <div className="flex min-w-0 flex-col gap-3">
                <p className="text-[0.9375rem] leading-relaxed text-muted-foreground">
                  {tier.detail}
                </p>
                <ul className="flex flex-wrap gap-1.5">
                  {tier.graders.map((g) => (
                    <li key={g}>
                      <code className="rounded-md bg-muted px-2 py-0.5 font-mono text-[0.6875rem] text-muted-foreground ring-1 ring-border">
                        {g}
                      </code>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="flex flex-col gap-2 lg:items-end">
                <Eyebrow>Target share</Eyebrow>
                <div className="flex w-full items-center gap-2 lg:w-32">
                  <div className="h-1.5 min-w-0 flex-1 overflow-hidden rounded-full bg-muted">
                    <div
                      className={cn(
                        "h-full rounded-full",
                        tier.tier === "01"
                          ? "bg-improved"
                          : tier.tier === "03"
                            ? "bg-untrusted"
                            : "bg-foreground/45",
                      )}
                      style={{ width: `${tier.weight}%` }}
                    />
                  </div>
                  <span className="tnum font-mono text-xs font-medium text-foreground">
                    {tier.weight}%
                  </span>
                </div>
              </div>
            </li>
          ))}
        </ol>

        <Prose className="mt-8">
          <p className="text-sm leading-relaxed text-muted-foreground">
            Graders are plugins. The interface is one function returning a score,
            a verdict and a reason, so adding your own is a single file — and
            contributing it back is a pull request.
          </p>
        </Prose>
      </Shell>
    </Section>
  );
}
