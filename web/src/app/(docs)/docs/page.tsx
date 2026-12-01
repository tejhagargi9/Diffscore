import { A, B, C, CardLinks, Code, DocPage, H2, P, Table, UL } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("");

export default function Introduction() {
  return (
    <DocPage slug="">
      <P>
        <B>Diffscore is regression testing for LLM prompts.</B> You change a system prompt,
        swap a model, or tweak retrieval, and Diffscore tells you whether that made your
        feature better, worse, or made no real difference, with a p-value instead of a gut
        feeling. It runs on your machine and in CI, before you deploy. It is never part of
        your production app.
      </P>

      <Code title="terminal">{String.raw`
$ pip install diffscore
$ diffscore init
$ diffscore run evals/example.yaml
`}</Code>

      <H2>The problem it solves</H2>
      <P>
        Most teams check a prompt change by trying three examples in a playground. A change
        that fixes the case you were looking at can quietly break five others: a refund policy
        stops being quoted, JSON stops parsing, an angry customer stops getting an apology.
        Nobody notices until users do.
      </P>
      <P>
        Running a bigger test set is only half the fix. Models are noisy: rerun the same prompt
        and a case or two can flip on its own. So &ldquo;2 cases got worse&rdquo; is not news,
        and &ldquo;7 cases got worse&rdquo; might be. Diffscore makes that call with a
        statistical test instead of leaving it to whoever reads the numbers.
      </P>

      <H2>How it works in one minute</H2>
      <Table
        head={["Step", "What happens"]}
        rows={[
          [<B key="1">1. A suite</B>, <>A YAML file: your prompt, a model, and real user inputs, each with checks (graders) that say what a good answer must contain or avoid.</>],
          [<B key="2">2. A run</B>, <><C>diffscore run</C> sends every case to the model, grades every answer, and saves it. The first run becomes the <B>baseline</B>.</>],
          [<B key="3">3. A change</B>, <>You edit the prompt or the model and run again. Only what changed calls the model: everything else comes from a local cache, free and instant.</>],
          [<B key="4">4. The verdict</B>, <>Diffscore pairs each case with its baseline result and runs McNemar&rsquo;s test on the flips: <C>regression on 7 cases (p = 0.02)</C>, or <C>no significant change (p = 0.50)</C>. In CI, a real regression fails the build.</>],
        ]}
      />

      <Code title="what a verdict looks like">{String.raw`
 regression on 7 cases (p = 0.02)
run #7 (baseline) -> run #10  |  prompt changed  |  support
7 regressed, 0 improved, 43 unchanged  |  McNemar exact, alpha 0.05
mean score change -0.047 (95% CI -0.080 to -0.020)
`}</Code>

      <H2>What makes it different</H2>
      <UL>
        <li>
          <B>The verdict, not a count.</B> It never calls a two-case wobble a regression, and it
          tells you when a suite is too small to prove anything.
        </li>
        <li>
          <B>A judge you can check.</B> For tone, helpfulness or faithfulness, an LLM judge
          grades against your rubric, quotes the answer as evidence, never sees which prompt
          produced it, and is measured against your own labels (Cohen&rsquo;s kappa) before you
          trust it.
        </li>
        <li>
          <B>Cheap to rerun.</B> Every model answer is cached by content, so iterating on a
          prompt only pays for what changed, and re-grading never regenerates answers.
        </li>
        <li>
          <B>Small and local.</B> A 9 MB install, results in a SQLite file beside your project,
          six model providers built in.
        </li>
      </UL>

      <H2>Who it is for</H2>
      <P>
        Developers shipping an LLM feature: a support bot, a RAG assistant over your docs, a
        classifier that routes tickets, an extraction step that must return valid JSON. If you
        edit prompts and want to know what you broke before your users do, it is for you.
      </P>

      <H2>Where to go next</H2>
      <CardLinks
        items={[
          { href: "/docs/quickstart", title: "Quick start", text: "Your first verdict in five minutes." },
          { href: "/docs/providers", title: "Providers & API keys", text: "Gemini, OpenAI, Anthropic, Groq, OpenRouter, Ollama." },
          { href: "/docs/suites", title: "Writing suites", text: "Turn your real user questions into tests." },
          { href: "/demo", title: "See the demo", text: "Recorded runs and verdicts, nothing to install." },
        ]}
      />
      <P>
        The source is on <A href="https://github.com/tejhagargi9/Diffscore">GitHub</A> and the
        package is on <A href="https://pypi.org/project/diffscore/">PyPI</A>, MIT licensed.
      </P>
    </DocPage>
  );
}
