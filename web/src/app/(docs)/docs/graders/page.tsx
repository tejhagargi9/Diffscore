import { A, B, C, Callout, Code, DocPage, H2, P, Table, UL } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("graders");

export default function Graders() {
  return (
    <DocPage slug="graders">
      <P>
        A grader is one check on one answer. Each returns a verdict (pass or fail), a score from
        0 to 1, and a reason you can read. Write graders as a list of{" "}
        <C>name: config</C> items, or just <C>- name</C> when there&rsquo;s nothing to configure.
      </P>
      <Code title="evals/support.yaml">{String.raw`
graders:                       # every case
  - not_contains: ["As an AI"]
cases:
  - id: capital
    input: What is the capital of France?
    expect: Paris
    graders:
      - equals                 # no config: compares with expect
      - max_latency_ms: 5000
`}</Code>

      <H2>Reach for the cheapest grader that works</H2>
      <P>
        Deterministic graders are free, instant and never drift. Use them for everything they
        can express, and keep the <A href="/docs/judge">LLM judge</A> for what they can&rsquo;t:
        tone, faithfulness, helpfulness. A suite that is mostly regexes and schemas gives the
        same verdict every time you rerun it.
      </P>

      <H2>At a glance</H2>
      <Table
        head={["Grader", "Passes when", "Config"]}
        rows={[
          [<C key="a">equals</C>, "the answer equals a string (outer whitespace ignored)", <>a string, or nothing to use <C>expect</C>; or <C>{"{value, ignore_case}"}</C></>],
          [<C key="b">contains</C>, "every listed string appears", <>a string, a list, or <C>{"{values, ignore_case}"}</C></>],
          [<C key="c">not_contains</C>, "none of the listed strings appear", "same as contains"],
          [<C key="d">regex</C>, "the pattern matches anywhere", "a regex string"],
          [<C key="e">json_schema</C>, "the answer is JSON matching a schema", <>a JSON Schema; <C>{"{}"}</C> accepts any JSON</>],
          [<C key="f">max_latency_ms</C>, "the model answered within N ms", "a positive number"],
          [<C key="g">max_cost</C>, "the call cost at most N US dollars", "a positive number"],
          [<C key="h">judge</C>, "an LLM grades it as meeting every rubric criterion", <>a rubric; see <A href="/docs/judge">LLM judge</A></>],
        ]}
      />

      <H2>equals</H2>
      <Code>{String.raw`
- equals                                   # compare with the case's expect
- equals: "Paris"
- equals: {value: "PARIS", ignore_case: true}
`}</Code>
      <P>Best for classifiers and short fixed answers. For free text, prefer <C>contains</C> or <C>regex</C>.</P>

      <H2>contains and not_contains</H2>
      <Code>{String.raw`
- contains: "30 days"
- contains: ["refund", "30 days", "receipt"]          # all must appear
- contains: {values: [refund], ignore_case: true}
- not_contains: ["**", "##", "As an AI"]               # none may appear
`}</Code>
      <P>
        The score is the fraction found (or absent), so with three required strings, two
        present scores 0.67 and fails. That partial score feeds the mean-score interval in the{" "}
        <A href="/docs/verdict">verdict</A>.
      </P>
      <Callout tone="warn" title="Watch for negations">
        <C>{"not_contains: \"share your card\""}</C> also fails the good answer &ldquo;Never share
        your card number&rdquo;. Ban the bad request itself (&ldquo;send me your card&rdquo;),
        not words a good answer might use.
      </Callout>

      <H2>regex</H2>
      <Code>{String.raw`
- regex: '30[- ]days?'
- regex: '(?i)\b(yes|you can)\b'                 # (?i) makes it case-insensitive
- regex: '(?i)(can.t|cannot|not possible)'        # . matches ' and ’ in "can't"
- regex: '"priority"\s*:\s*"(high|urgent)"'       # a field inside JSON text
`}</Code>
      <P>
        Uses Python&rsquo;s <C>re.search</C>: a match anywhere passes. Write regexes in single
        quotes in YAML. A broken pattern is rejected by <C>validate</C>, not halfway through a
        run.
      </P>

      <H2>json_schema</H2>
      <Code>{String.raw`
- json_schema:
    type: object
    required: [category, priority, needs_human]
    additionalProperties: false
    properties:
      category: {enum: [billing, bug, how_to, other]}
      priority: {enum: [urgent, high, normal, low]}
      needs_human: {type: boolean}
`}</Code>
      <UL>
        <li>Draft 2020-12 JSON Schema. <C>{"json_schema: {}"}</C> only checks the answer is valid JSON.</li>
        <li>A <C>```json</C> code fence around the answer is stripped first. Models love adding one.</li>
        <li>Failures name the field: <C>{"priority: 'medium' is not one of [...]"}</C>.</li>
        <li>Put it at suite level and add a <C>regex</C> per case for the field values that case must have.</li>
      </UL>

      <H2>max_latency_ms and max_cost</H2>
      <Code>{String.raw`
- max_latency_ms: 3000      # this answer must take at most 3 s
- max_cost: 0.002           # and cost at most $0.002
`}</Code>
      <P>
        Cached answers keep their original latency and cost, so these give the same verdict on a
        rerun. If a model&rsquo;s price isn&rsquo;t known, <C>max_cost</C> fails and says so,
        rather than passing silently.
      </P>

      <H2>How grades combine</H2>
      <UL>
        <li>A case <B>passes</B> only if all its graders pass: suite-level first, then the case&rsquo;s own.</li>
        <li>A model error, or a judge that couldn&rsquo;t produce a verdict, makes the case an <B>error</B>, not a failure. Errors are kept out of the verdict, so an outage can&rsquo;t fake a regression.</li>
        <li>Every grade is stored with its grader&rsquo;s version (a judge&rsquo;s includes a fingerprint of its rubric). If the graders change between two runs, the diff says <C>graders changed (+judge)</C> instead of blaming the prompt.</li>
        <li>Grading runs on stored answers, so fixing a check and rerunning costs nothing: the answers come from cache.</li>
      </UL>
    </DocPage>
  );
}
