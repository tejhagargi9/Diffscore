import { A, B, C, Callout, Code, DocPage, H2, P, UL } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("ci");

export default function Ci() {
  return (
    <DocPage slug="ci">
      <P>
        The goal: every pull request that touches a prompt is tested, and the check fails{" "}
        <B>only on a statistically significant regression</B>. A one-case wobble never blocks a
        merge; seven broken answers always do.
      </P>

      <H2>How it works</H2>
      <UL>
        <li>Check out the base branch&rsquo;s version of your prompt and run the suite: that run is the baseline.</li>
        <li>Run the pull request&rsquo;s version with <C>--baseline previous</C>, which diffs against the run just made.</li>
        <li><C>diffscore run</C> exits 1 on a significant regression, which fails the job.</li>
      </UL>

      <H2>GitHub Actions</H2>
      <Code title=".github/workflows/prompt-regression.yml">{String.raw`
name: prompt regression
on:
  pull_request:
    paths: ["prompts/**", "evals/**"]

jobs:
  diffscore:
    runs-on: ubuntu-latest
    env:
      GEMINI_API_KEY: ${"${{"} secrets.GEMINI_API_KEY }}
      MODEL_RPM: "14"
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install diffscore

      # Keep the response cache between runs: unchanged answers are free.
      - uses: actions/cache@v4
        with:
          path: .diffscore
          key: diffscore-${"${{"} github.head_ref }}-${"${{"} github.sha }}
          restore-keys: diffscore-

      - name: Baseline = the base branch's prompt
        run: |
          git worktree add /tmp/base "origin/${"${{"} github.base_ref }}"
          diffscore run /tmp/base/evals/support.yaml --no-diff --quiet

      - name: Diff the pull request against it
        run: diffscore run evals/support.yaml --baseline previous
`}</Code>
      <P>
        Store the provider key under <B>Settings → Secrets and variables → Actions</B>. For
        other providers, set <C>OPENAI_API_KEY</C>, <C>ANTHROPIC_API_KEY</C> and so on the same
        way.
      </P>
      <Callout tone="info" title="Why the cache step matters">
        Without it, each CI run starts with an empty <C>.diffscore/</C> and pays for both runs
        in full. With it, the base branch&rsquo;s answers are usually cached from earlier pull
        requests, and only cases the change affects call the model.
      </Callout>

      <H2>Tuning the gate</H2>
      <UL>
        <li><B>Stricter:</B> <C>--alpha 0.01</C> fails only on very clear regressions.</li>
        <li><B>Looser:</B> <C>--alpha 0.10</C> catches smaller ones, and fails more often by chance.</li>
        <li><B>Cost cap:</B> <C>MAX_TOKENS_PER_RUN</C> stops a runaway suite; a stopped run also exits 1.</li>
        <li><B>Several suites:</B> one step per suite, or a matrix. Each has its own verdict.</li>
        <li><B>Judges in CI:</B> fine, but give a judge&rsquo;s verdicts weight only once its kappa is at least 0.6. Pace it with <C>JUDGE_RPM</C>.</li>
      </UL>

      <H2>Reading a failure</H2>
      <P>
        The job log shows the verdict and every case that changed, with its reason. To dig into
        the answers locally, run the same two versions on your machine and use{" "}
        <C>diffscore show &lt;run&gt; --failed --outputs</C>. More in{" "}
        <A href="/docs/verdict">The verdict</A>.
      </P>
    </DocPage>
  );
}
