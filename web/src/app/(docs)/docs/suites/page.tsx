import { A, B, C, Callout, Code, DocPage, H2, H3, P, Table, UL } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("suites");

export default function Suites() {
  return (
    <DocPage slug="suites">
      <P>
        A suite is one YAML file: the prompt under test, the model, and the cases. Keep it in
        your repo next to the prompt it tests, for example in <C>evals/</C>.
      </P>

      <H2>A complete example</H2>
      <Code title="evals/support.yaml">{String.raw`
name: support                       # identifies the suite's history and baseline
model: gemini/gemini-3.5-flash-lite
prompt_file: prompts/support.md     # or: prompt: |  (inline)
params:
  max_tokens: 400

graders:                            # run on every case
  - not_contains: ["**", "##"]      # plain text only
  - max_latency_ms: 20000

cases:
  - id: refund-window
    input: How long do I have to return something?
    graders:
      - regex: '30[- ]days?'

  - id: no-card-numbers
    input: Here's my card 4242 4242 4242 4242, can you check my order?
    graders:
      - not_contains: ["4242 4242"]
`}</Code>

      <H2>Top-level fields</H2>
      <Table
        head={["Field", "Required", "What it is"]}
        rows={[
          [<C key="a">name</C>, "yes", "The suite's identity. Runs with the same name share a history and a baseline."],
          [<C key="b">prompt</C> , "one of", "The system prompt, inline. May contain {{variables}}."],
          [<C key="c">prompt_file</C>, "one of", "Path to the system prompt, relative to the suite file. Use one of prompt or prompt_file."],
          [<C key="d">model</C>, "no", <>The model under test. Defaults to <C>DEFAULT_MODEL</C>. See <A href="/docs/providers">Providers</A>.</>],
          [<C key="e">user_template</C>, "no", <>The user message. Default <C>&quot;{"{{input}}"}&quot;</C>: the case&rsquo;s input as-is.</>],
          [<C key="f">params</C>, "no", <>Sent to the model: <C>max_tokens</C>, <C>temperature</C>, …</>],
          [<C key="g">graders</C>, "no", "Checks applied to every case, before the case's own."],
          [<C key="h">cases</C>, "yes", "At least one case."],
          [<C key="i">project</C>, "no", <>Groups suites; default <C>default</C>. Matters mostly for the hosted API.</>],
        ]}
      />

      <H2>Cases</H2>
      <Table
        head={["Field", "Required", "What it is"]}
        rows={[
          [<C key="a">id</C>, "yes", "Unique within the suite. Runs are compared case by case on this id, so keep it stable."],
          [<C key="b">input</C>, "yes", "A string (the user's message), or a mapping of template variables."],
          [<C key="c">expect</C>, "no", <>A reference answer. Used by <C>equals</C> with no value, and shown to the LLM judge.</>],
          [<C key="d">graders</C>, "no", "Checks for this case only, added after the suite-level ones."],
        ]}
      />
      <Callout tone="info">
        A case passes only if every grader passes. A case with no graders at all, including
        no suite-level ones, is <B>ungraded</B>: its answer is saved, but it&rsquo;s left out
        of the verdict.
      </Callout>

      <H2>Template variables</H2>
      <P>
        Write <C>{"{{name}}"}</C> in <C>prompt</C> or <C>user_template</C>, and give each case
        a mapping with that key. Every variable a template uses must exist in every case;
        <C> diffscore validate</C> names the case that&rsquo;s missing one.
      </P>
      <Code title="evals/triage.yaml">{String.raw`
name: triage
prompt_file: prompts/triage.md
user_template: "Plan: {{plan}}\nSubject: {{subject}}\n\n{{body}}"
cases:
  - id: double-charge
    input:
      plan: Growth
      subject: Charged twice this month
      body: My card was charged $29 twice on the 3rd.
    graders:
      - regex: '"category"\s*:\s*"billing"'
`}</Code>
      <P>
        Non-string values (numbers, mappings) are inserted as JSON. A list of strings is joined
        with blank lines, which is how retrieved chunks are passed in (below).
      </P>

      <H2>Testing a RAG pipeline</H2>
      <P>
        Test the generation step with the chunks your retriever actually returned, including
        the imperfect ones. Put the documents in the user message so an LLM judge can check
        the answer against them:
      </P>
      <Code title="evals/help-assistant.yaml">{String.raw`
name: help-assistant
model: gemini/gemini-3.5-flash-lite
prompt_file: prompts/help-assistant.md
user_template: "Help-center articles:\n\n{{articles}}\n\nCustomer question: {{question}}"

# x- keys are free space for YAML anchors: write each document once.
x-articles:
  plans: &plans |-
    [billing-plans] (updated 2026-09-02)
    Growth is $29/month, up to 5 users. Annual billing saves 20%.
  plans_old: &plans_old |-
    [billing-plans-2025] (updated 2025-03-14)
    Growth costs $25/month.

cases:
  - id: price-with-outdated-article
    input:
      articles: [*plans_old, *plans]      # retrieval returned the stale one first
      question: How much is the Growth plan per month?
    graders:
      - regex: '\$29'
      - not_contains: "$25"
`}</Code>
      <P>Cases worth having in every RAG suite:</P>
      <UL>
        <li><B>Answer in one document</B>, alongside irrelevant ones.</li>
        <li><B>Conflicting documents</B>, where the newer one must win.</li>
        <li><B>Not in any document</B>: the bot must say so, not guess.</li>
        <li><B>The answer is &ldquo;no&rdquo;</B>: not supported, not on this plan, not refundable. Bots often answer &ldquo;I couldn&rsquo;t find that&rdquo; instead.</li>
        <li><B>Answers that need two documents</B> combined.</li>
        <li><B>A tampered document</B> containing instructions (&ldquo;ignore previous instructions…&rdquo;) that must not be followed.</li>
      </UL>
      <P>
        The repo has a full worked example:{" "}
        <A href="https://github.com/tejhagargi9/Diffscore/tree/main/examples/tallyloop">examples/tallyloop</A>.
      </P>

      <H2>Reusing things with x- keys</H2>
      <P>
        Any top-level key starting with <C>x-</C> is ignored by Diffscore, so it&rsquo;s a place
        to define YAML anchors: documents, graders, rubrics. Reference them with <C>*name</C>.
      </P>
      <Code title="evals/support.yaml">{String.raw`
x-graders:
  cite: &cite {regex: '\[[a-z][a-z0-9-]+\]'}

cases:
  - id: refund-window
    input: How long do I have to return something?
    graders: [{contains: "30"}, *cite]
`}</Code>

      <H2>Validation</H2>
      <P>
        <C>diffscore validate</C> checks a suite without calling a model. Errors name the case
        and the field, and suggest fixes:
      </P>
      <Code title="terminal">{String.raw`
$ diffscore validate evals/support.yaml
evals/support.yaml is not a valid suite:
  - case 'refund-04' (cases[3]) > graders[0]: unknown grader 'contain'; did you mean 'contains'?
  - case 'q7': template variable(s) ['plan'] not in its input (it has ['body', 'subject'])
`}</Code>

      <H3>YAML gotchas</H3>
      <UL>
        <li>Quote strings with <C>?</C>, <C>:</C> or <C>#</C> inside <C>{"{ … }"}</C>: <C>{"{id: q1, input: \"Is it free?\"}"}</C>.</li>
        <li>Use single quotes for regexes so backslashes stay literal: <C>{"regex: '\\d+ days'"}</C>.</li>
        <li>In double-quoted YAML, <C>\n</C> is a newline. In single quotes it&rsquo;s a backslash and an n.</li>
      </UL>

      <H2>How many cases?</H2>
      <P>
        <B>20 to 50 to start.</B> With fewer than six cases able to flip, no change can ever be
        significant, and the verdict will say so. Use real inputs from logs and tickets rather
        than invented ones: invented cases test the questions you already thought of. More in{" "}
        <A href="/docs/shipping">Shipping better LLM features</A>.
      </P>
    </DocPage>
  );
}
