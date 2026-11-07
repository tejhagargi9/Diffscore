import { Section, SectionHeading, Shell } from "@/components/primitives";
import { cn } from "@/lib/utils";

const SUITE_YAML = `name: support-tone
model: gemini-2.0-flash
prompt: prompts/support_v3.txt

cases:
  - input: "Where is my order #4182?"
    graders:
      - json_schema: schemas/order.json
      - max_latency_ms: 2000

  - input: "I want a refund, I'm in Germany."
    expect: "mentions the 14-day EU return window"
    graders:
      - contains: "14 days"
      - judge: faithfulness`;

const STEPS = [
  {
    n: "01",
    title: "Define a suite.",
    body: "Inputs plus what good looks like. A YAML file in your repo next to the prompt it tests, or a CSV upload if you would rather not write YAML.",
    aside: "yaml" as const,
  },
  {
    n: "02",
    title: "Run it.",
    body: "One job per case, so a 500-case suite that dies at case 400 resumes from 400. Every call is cached on a hash of prompt, input, model and params — the second run costs nothing.",
    aside: "run" as const,
  },
  {
    n: "03",
    title: "Read the diff.",
    body: "Improved, regressed, unchanged, against whichever run you pick as the baseline. With a p-value on the difference and an exit code your CI can act on.",
    aside: "diff" as const,
  },
];

export function HowItWorks() {
  return (
    <Section id="how" bleed="canvas">
      <Shell>
        <SectionHeading
          eyebrow="The whole workflow"
          title="Three steps, under five minutes."
          lede="There is no fourth step, and no dashboard you have to live in. If you cannot get from your own prompts to a verdict in one sitting with your own API key, the tool has failed."
        />

        <ol className="mt-14 flex flex-col gap-px">
          {STEPS.map((step, i) => (
            <li
              key={step.n}
              className={cn(
                "grid gap-6 py-8 lg:grid-cols-[auto_minmax(0,22rem)_minmax(0,1fr)] lg:gap-10",
                i > 0 && "border-t border-border",
              )}
            >
              <span className="tnum font-mono text-sm font-medium text-subtle-foreground lg:pt-1">
                {step.n}
              </span>

              <div className="flex flex-col gap-2">
                <h3 className="text-xl font-semibold tracking-tight">
                  {step.title}
                </h3>
                <p className="text-[0.9375rem] leading-relaxed text-muted-foreground">
                  {step.body}
                </p>
              </div>

              <div className="min-w-0">
                {step.aside === "yaml" ? <YamlAside /> : null}
                {step.aside === "run" ? <RunAside /> : null}
                {step.aside === "diff" ? <DiffAside /> : null}
              </div>
            </li>
          ))}
        </ol>
      </Shell>
    </Section>
  );
}

function Panel({
  label,
  children,
  className,
}: {
  label: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "invert-theme hairline-md overflow-hidden rounded-xl bg-card",
        className,
      )}
    >
      <div className="flex items-center justify-between border-b border-border px-3 py-2">
        <span className="eyebrow text-subtle-foreground">{label}</span>
        <span className="flex gap-1" aria-hidden>
          <span className="size-1.5 rounded-full bg-border-strong" />
          <span className="size-1.5 rounded-full bg-border-strong" />
          <span className="size-1.5 rounded-full bg-border-strong" />
        </span>
      </div>
      <div className="overflow-x-auto p-3">{children}</div>
    </div>
  );
}

function YamlAside() {
  return (
    <Panel label="suites/support-tone.yaml">
      <pre className="font-mono text-[0.75rem] leading-relaxed text-foreground">
        <code>{SUITE_YAML}</code>
      </pre>
    </Panel>
  );
}

function RunAside() {
  return (
    <Panel label="terminal">
      <pre className="font-mono text-[0.75rem] leading-relaxed">
        <code>
          <span className="text-subtle-foreground">$ </span>
          <span className="text-foreground">
            diffscore run suites/support-tone.yaml
          </span>
          {"\n\n"}
          <span className="text-muted-foreground">
            {"  "}60 cases · gemini-2.0-flash
          </span>
          {"\n"}
          <span className="text-improved">
            {"  "}████████████████████
          </span>
          <span className="text-muted-foreground"> 60/60</span>
          {"\n\n"}
          <span className="text-muted-foreground">{"  "}cache hits</span>
          <span className="text-foreground">{"      "}38</span>
          {"\n"}
          <span className="text-muted-foreground">{"  "}model calls</span>
          <span className="text-foreground">{"     "}22</span>
          {"\n"}
          <span className="text-muted-foreground">{"  "}cost</span>
          <span className="text-foreground">{"            "}$0.31</span>
          {"\n"}
          <span className="text-muted-foreground">{"  "}elapsed</span>
          <span className="text-foreground">{"         "}14.2s</span>
          {"\n\n"}
          <span className="text-improved">{"  ✓ "}</span>
          <span className="text-foreground">run_d41b07 stored</span>
        </code>
      </pre>
    </Panel>
  );
}

function DiffAside() {
  return (
    <Panel label="terminal">
      <pre className="font-mono text-[0.75rem] leading-relaxed">
        <code>
          <span className="text-subtle-foreground">$ </span>
          <span className="text-foreground">diffscore diff --baseline run_8f2a1c</span>
          {"\n\n"}
          <span className="text-regressed">{"  "}REGRESSION</span>
          <span className="text-muted-foreground">
            {"   "}4 cases{"  "}p = 0.02
          </span>
          {"\n\n"}
          <span className="text-regressed">{"  − "}</span>
          <span className="text-foreground">refund-window-eu</span>
          <span className="text-muted-foreground">{"    "}1.000 → 0.000</span>
          {"\n"}
          <span className="text-regressed">{"  − "}</span>
          <span className="text-foreground">refund-policy-us</span>
          <span className="text-muted-foreground">{"    "}1.000 → 0.250</span>
          {"\n"}
          <span className="text-regressed">{"  − "}</span>
          <span className="text-foreground">escalation-tier2</span>
          <span className="text-muted-foreground">{"    "}1.000 → 0.000</span>
          {"\n"}
          <span className="text-improved">{"  + "}</span>
          <span className="text-foreground">order-status-json</span>
          <span className="text-muted-foreground">{"   "}0.000 → 1.000</span>
          {"\n\n"}
          <span className="text-muted-foreground">{"  exit 1"}</span>
        </code>
      </pre>
    </Panel>
  );
}
