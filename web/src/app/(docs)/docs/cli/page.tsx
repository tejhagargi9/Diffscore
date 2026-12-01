import { A, C, Callout, Code, DocPage, H2, P, Table } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("cli");

type Command = {
  name: string;
  usage: string;
  does: string;
  options?: [string, string][];
  example: string;
  group: string;
};

const COMMANDS: Command[] = [
  {
    group: "Set up",
    name: "init",
    usage: "diffscore init [DIRECTORY] [--force]",
    does: "Write a starter suite (evals/example.yaml), its prompt (evals/prompts/example.md) and a .env template. Never overwrites existing files unless --force.",
    options: [["--force", "Overwrite files that already exist."]],
    example: "$ diffscore init\n$ diffscore init my-project",
  },
  {
    group: "Set up",
    name: "smoke",
    usage: "diffscore smoke [--model MODEL] [--prompt TEXT]",
    does: "Make one model call and print the reply, tokens, latency and cost. The quickest check that a key and model work.",
    options: [
      ["--model", "Model to call. Default: DEFAULT_MODEL."],
      ["--prompt", 'What to send. Default: "Reply with exactly: pong".'],
    ],
    example: "$ diffscore smoke --model anthropic/<model>",
  },
  {
    group: "Set up",
    name: "version",
    usage: "diffscore version",
    does: "Print the installed version.",
    example: "$ diffscore version\ndiffscore 0.2.0",
  },
  {
    group: "Test prompts",
    name: "validate",
    usage: "diffscore validate SUITE",
    does: "Check a suite file without calling a model: fields, graders, regexes, schemas, template variables. Errors name the case and field.",
    example: "$ diffscore validate evals/support.yaml",
  },
  {
    group: "Test prompts",
    name: "run",
    usage: "diffscore run SUITE [options]",
    does: "Run every case, grade every answer, print pass/fail, then diff against the baseline and print the verdict. The first completed run of a suite becomes its baseline. Exits 1 on a significant regression or a run that stopped early.",
    options: [
      ["--model", "Override the suite's model for this run (compare models on the same prompt)."],
      ["--rpm", "Max model calls per minute. Default: MODEL_RPM. Cache hits are free."],
      ["--judge-rpm", "Max judge calls per minute. Default: JUDGE_RPM, else --rpm."],
      ["--baseline", "Compare against this run id, or 'previous' for the last completed run."],
      ["--no-diff", "Don't compare; just run and grade."],
      ["--alpha", "Significance level for the verdict. Default 0.05."],
      ["-q, --quiet", "Only print the summary and the verdict, not the per-case table."],
    ],
    example: "$ diffscore run evals/support.yaml\n$ diffscore run evals/support.yaml --model openai/<model> --rpm 30 -q",
  },
  {
    group: "Test prompts",
    name: "diff",
    usage: "diffscore diff [BASELINE] CANDIDATE [--alpha A] [--all]",
    does: "Compare two runs of the same suite: the verdict with a p-value, then the cases that changed. With one id, compares it to its suite's baseline. Exits 1 on a significant regression.",
    options: [
      ["--alpha", "Significance level. Default 0.05."],
      ["--all", "Also list unchanged cases."],
    ],
    example: "$ diffscore diff 12          # vs the baseline\n$ diffscore diff 9 12 --all",
  },
  {
    group: "Test prompts",
    name: "baseline",
    usage: "diffscore baseline RUN",
    does: "Make a completed run its suite's baseline: the reference later runs are compared against.",
    example: "$ diffscore baseline 12",
  },
  {
    group: "Inspect results",
    name: "runs",
    usage: "diffscore runs [--suite NAME] [--limit N]",
    does: "List recent runs, newest first: pass/fail/error counts, cache hits, spend, and which run is the baseline.",
    options: [
      ["--suite", "Only runs of this suite."],
      ["--limit", "How many to show. Default 20."],
    ],
    example: "$ diffscore runs --suite support --limit 5",
  },
  {
    group: "Inspect results",
    name: "show",
    usage: "diffscore show RUN [--failed] [--outputs]",
    does: "One run, case by case: result, latency, tokens and why each failure failed.",
    options: [
      ["--failed", "Only failing and errored cases."],
      ["--outputs", "Include the model's answers."],
    ],
    example: "$ diffscore show 12 --failed --outputs",
  },
  {
    group: "Trust the judge",
    name: "label",
    usage: "diffscore label RUN [--grader NAME] [--relabel]",
    does: "Label a run's answers pass/fail in the terminal (p, f, s to skip, q to quit). You never see the judge's verdict. Labels belong to answers, so one label covers every run that reuses it.",
    options: [
      ["--grader", "Which judge these labels calibrate, e.g. judge:tone. Default: the run's only judge."],
      ["--relabel", "Also show answers you've already labelled."],
    ],
    example: "$ diffscore label 17",
  },
  {
    group: "Trust the judge",
    name: "calibrate",
    usage: "diffscore calibrate SUITE [options]",
    does: "Re-judge your labelled answers with the rubric as the suite defines it now, and report Cohen's kappa plus bias checks. Exits 1 if kappa is below 0.6. Saves the result.",
    options: [
      ["--grader", "Which judge, if the suite has several."],
      ["--judge-rpm", "Max judge calls per minute."],
      ["--no-bias-checks", "Skip the position and variance checks (fewer judge calls)."],
      ["--disagreements", "List every answer where you and the judge disagree, with its quote."],
    ],
    example: "$ diffscore calibrate evals/support.yaml --disagreements",
  },
  {
    group: "Database & server",
    name: "migrate",
    usage: "diffscore migrate",
    does: "Create or upgrade the schema at DATABASE_URL. Only needed for Postgres: the default SQLite file sets itself up.",
    example: '$ DATABASE_URL=postgresql+psycopg://user:pass@host/db diffscore migrate',
  },
  {
    group: "Database & server",
    name: "dbcheck",
    usage: "diffscore dbcheck",
    does: "Connect to DATABASE_URL and print the schema revision.",
    example: "$ diffscore dbcheck",
  },
  {
    group: "Database & server",
    name: "serve",
    usage: "diffscore serve [--host H] [--port P] [--reload]",
    does: 'Run the HTTP API behind the web app. Needs pip install "diffscore[server]"; the queue worker runs separately.',
    options: [
      ["--host", "Interface. Default 127.0.0.1."],
      ["--port", "Port. Default 8000."],
      ["--reload", "Restart on code changes (development)."],
    ],
    example: "$ diffscore serve --port 8000",
  },
  {
    group: "Database & server",
    name: "genkey",
    usage: "diffscore genkey",
    does: "Print a new FERNET_KEY, used by the self-hosted API to encrypt stored provider keys.",
    example: "$ diffscore genkey",
  },
];

const GROUPS = Array.from(new Set(COMMANDS.map((c) => c.group)));

export default function Cli() {
  return (
    <DocPage slug="cli">
      <P>
        Every command takes <C>--help</C>. Commands read settings from the environment and from
        a <C>.env</C> in the current folder; see <A href="/docs/configuration">Configuration</A>.
      </P>
      <Table
        head={["Command", "Does"]}
        rows={COMMANDS.map((c) => [
          <a key={c.name} href={`#${c.name}`} className="font-mono text-foreground hover:underline">
            {c.name}
          </a>,
          c.does.split(". ")[0] + ".",
        ])}
      />

      {GROUPS.map((group) => (
        <section key={group} className="flex flex-col gap-5">
          <H2>{group}</H2>
          {COMMANDS.filter((c) => c.group === group).map((c) => (
            <div key={c.name} className="flex flex-col gap-3">
              <h3 id={c.name} className="scroll-mt-24 font-mono text-lg font-semibold">
                diffscore {c.name}
              </h3>
              <Code title="usage">{c.usage}</Code>
              <P>{c.does}</P>
              {c.options ? (
                <Table
                  head={["Option", "Meaning"]}
                  rows={c.options.map(([o, m]) => [<C key={o}>{o}</C>, m])}
                />
              ) : null}
              <Code title="example">{c.example}</Code>
            </div>
          ))}
        </section>
      ))}

      <H2>Exit codes</H2>
      <Table
        head={["Code", "Meaning"]}
        rows={[
          [<C key="0">0</C>, "Success: no significant regression."],
          [<C key="1">1</C>, "A significant regression, a run that stopped early, or kappa below 0.6 (calibrate)."],
          [<C key="2">2</C>, "A usage problem: invalid suite, unreachable database, missing extra, a model set to judge itself."],
        ]}
      />
      <Callout tone="info">
        Run ids come from <C>diffscore runs</C>. They&rsquo;re local to your database: run 12 on
        your laptop is not run 12 in CI.
      </Callout>
    </DocPage>
  );
}
