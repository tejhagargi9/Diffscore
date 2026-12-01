import { A, B, C, Callout, Code, DocPage, H2, OL, P } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("quickstart");

export default function Quickstart() {
  return (
    <DocPage slug="quickstart">
      <P>
        This walks through the whole loop on a starter suite: install, run, break the prompt on
        purpose, read the verdict, and lock in a baseline. It costs about a tenth of a cent with
        Gemini&rsquo;s free tier.
      </P>

      <H2>1. Install and create a starter suite</H2>
      <Code title="terminal">{String.raw`
$ mkdir my-evals && cd my-evals
$ python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
$ pip install diffscore
$ diffscore init
`}</Code>
      <P><C>init</C> writes three files and never overwrites existing ones:</P>
      <Code title="created">{String.raw`
evals/example.yaml          10 test cases for a small support bot
evals/prompts/example.md    the prompt under test
.env                        where your API key goes
`}</Code>

      <H2>2. Add your API key</H2>
      <P>
        Open <C>.env</C> and fill in a key. The starter uses Gemini, which has a free tier
        (get a key at <A href="https://aistudio.google.com/apikey">aistudio.google.com/apikey</A>):
      </P>
      <Code title=".env">{String.raw`
GEMINI_API_KEY=your-key-here
MODEL_RPM=14
`}</Code>
      <Callout tone="warn" title="Keep keys out of git">
        Add <C>.env</C> and <C>.diffscore/</C> to your <C>.gitignore</C>. The first holds your
        key, the second your local results and cache.
      </Callout>
      <P>
        Using OpenAI, Anthropic or another provider instead? Set its key and change the{" "}
        <C>model:</C> line. See <A href="/docs/providers">Providers &amp; API keys</A>.
      </P>

      <H2>3. Check the suite, then run it</H2>
      <Code title="terminal">{String.raw`
$ diffscore validate evals/example.yaml
ok example: 10 cases, 33 grader checks, model gemini/gemini-3.5-flash-lite

$ diffscore run evals/example.yaml
...
10 passed | 0 failed of 10  |  10 API calls, 0 cache hits  |  2,204 tokens, $0.001033 spent  |  run #1

run #1 is now the baseline for example; later runs are diffed against it.
`}</Code>
      <P>The first completed run of a suite becomes its <B>baseline</B>: the version later runs are compared against.</P>

      <H2>4. Break something on purpose</H2>
      <P>
        Open <C>evals/prompts/example.md</C> and delete the line about pausing and cancelling.
        Then run again:
      </P>
      <Code title="terminal">{String.raw`
$ diffscore run evals/example.yaml

 no significant change (p = 0.50)
run #1 (baseline) -> run #2  |  prompt changed  |  example
2 regressed, 0 improved, 8 unchanged  |  McNemar exact, alpha 0.05
| pause  | regressed | pass -> fail | regex: no match for /(?i)pause/; contains: missing '8' |
| cancel | regressed | pass -> fail | regex: no match for /(?i)account settings|settings/    |
`}</Code>
      <P>
        Both broken cases are caught, with the reason. The verdict says <B>no significant change</B>{" "}
        because ten cases are too few to prove two flips aren&rsquo;t chance. With nothing
        offsetting, at least six cases must flip the same way before any result can be
        significant. Real suites have 20 to 50 cases. <A href="/docs/verdict">Why?</A>
      </P>

      <H2>5. Look closer</H2>
      <Code title="terminal">{String.raw`
$ diffscore show 2 --failed --outputs     # the failing answers, word for word
$ diffscore runs                          # history
$ diffscore diff 1 2                      # any two runs
`}</Code>

      <H2>6. Fix it and lock it in</H2>
      <P>Put the line back, run again, and make the good run your new reference:</P>
      <Code title="terminal">{String.raw`
$ diffscore run evals/example.yaml        # cases pass again, mostly from cache
$ diffscore baseline 3
`}</Code>

      <H2>Now make it yours</H2>
      <OL>
        <li>Replace <C>evals/prompts/example.md</C> with your real system prompt.</li>
        <li>Replace the cases with 20 to 50 real questions your users ask, each with a check. <A href="/docs/suites">Writing suites</A> shows how, including RAG.</li>
        <li>Add an <A href="/docs/judge">LLM judge</A> for things a regex can&rsquo;t judge.</li>
        <li>Run it on every pull request with the <A href="/docs/ci">CI recipe</A>.</li>
      </OL>
    </DocPage>
  );
}
