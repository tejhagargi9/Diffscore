import { CommandLine } from "@/components/copy-button";
import { Eyebrow, Section, SectionHeading, Shell } from "@/components/primitives";

const STEPS = [
  { command: "pip install diffscore", note: "Python 3.12 or newer." },
  {
    command: "export GEMINI_API_KEY=...",
    note: "Or OpenAI, Anthropic, Groq, OpenRouter, or a local Ollama.",
  },
  {
    command: "diffscore run examples/support.yaml",
    note: "Ships with a worked example, so there is something to run immediately.",
  },
];

const ACTION_YAML = `name: prompts
on: [pull_request]

jobs:
  diffscore:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install diffscore
      - run: diffscore run suites/support-tone.yaml
      - run: diffscore diff --baseline main
        # non-zero exit on a significant regression
        env:
          GEMINI_API_KEY: \${{ secrets.GEMINI_API_KEY }}`;

export function Install() {
  return (
    <Section id="install" bleed="canvas">
      <Shell>
        <SectionHeading
          eyebrow="Install"
          title="Three lines to a verdict."
          lede="Bring your own provider key. Diffscore encrypts it at rest, never logs it, and never returns it from an endpoint."
        />

        <div className="mt-10 grid gap-10 lg:grid-cols-2 lg:gap-14">
          <ol className="flex flex-col gap-5">
            {STEPS.map((step, i) => (
              <li key={step.command} className="flex min-w-0 gap-4">
                <span className="tnum mt-2 font-mono text-xs text-subtle-foreground">
                  {String(i + 1).padStart(2, "0")}
                </span>
                <div className="flex min-w-0 flex-1 flex-col gap-2">
                  <CommandLine command={step.command} />
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    {step.note}
                  </p>
                </div>
              </li>
            ))}
          </ol>

          <div className="flex min-w-0 flex-col gap-3">
            <Eyebrow>Then put it in CI</Eyebrow>
            <div className="invert-theme hairline-md min-w-0 overflow-hidden rounded-xl bg-card">
              <div className="flex items-center justify-between border-b border-border px-3 py-2">
                <span className="font-mono text-[0.6875rem] text-subtle-foreground">
                  .github/workflows/prompts.yml
                </span>
              </div>
              <div className="overflow-x-auto p-3">
                <pre className="font-mono text-[0.75rem] leading-relaxed text-foreground">
                  <code>{ACTION_YAML}</code>
                </pre>
              </div>
            </div>
            <p className="text-xs leading-relaxed text-muted-foreground">
              The exit code is the whole integration. No app to open, no webhook
              to configure — a regression fails the pull request the same way a
              failing unit test does.
            </p>
          </div>
        </div>
      </Shell>
    </Section>
  );
}
