import { A, B, C, Callout, Code, DocPage, H2, H3, OL, P, Table, UL } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("judge");

export default function Judge() {
  return (
    <DocPage slug="judge">
      <P>
        Some things a regex can&rsquo;t check: is the answer faithful to the retrieved
        documents, does it actually help, is the tone right? For those, a second model grades
        each answer against a rubric you write. <B>Don&rsquo;t trust it until you&rsquo;ve
        measured it</B>, which is what labelling and calibration are for.
      </P>

      <H2>Adding a judge</H2>
      <Code title="evals/support.yaml">{String.raw`
graders:
  - judge:
      model: groq/<model>                  # optional; default JUDGE_MODEL
      context_file: reference/policy.md     # optional ground truth the judge may consult
      rubric:
        - name: accurate
          description: >-
            Every fact in the answer (numbers, time frames, prices, rules) agrees with the
            reference policy. Saying the information isn't available is acceptable.
        - name: helpful
          description: >-
            It answers what was asked, or points to support when the policy doesn't cover it.
        - name: tone
          description: Polite and calm. If the customer is upset, it acknowledges it.
`}</Code>
      <Table
        head={["Field", "What it is"]}
        rows={[
          [<C key="a">rubric</C>, <>1 to 8 criteria, each with a <C>name</C> (letters, digits, <C>-</C>, <C>_</C>) and a <C>description</C> of at least 10 characters. An answer passes only if it meets <B>every</B> criterion.</>],
          [<C key="b">model</C>, <>The judge&rsquo;s model. Default <C>JUDGE_MODEL</C> (<C>gemini/gemini-3.1-flash-lite</C>). <B>Must differ from the model under test.</B></>],
          [<span key="c"><C>context</C> / <C>context_file</C></span>, "Reference material: a policy, a spec, the facts the answer must agree with. context_file is relative to the suite file."],
          [<C key="d">name</C>, <>Name the judge to use several in one suite: <C>name: tone</C> shows up as <C>judge:tone</C>.</>],
          [<C key="e">max_tokens</C>, "Room for the judge's reply: 256 to 16384, default 2048."],
        ]}
      />
      <P>
        For RAG, leave out <C>context</C>: put the retrieved documents in the user message
        (see <A href="/docs/suites">Testing a RAG pipeline</A>) and write a <C>grounded</C>{" "}
        criterion. The judge sees the input, so it sees the documents.
      </P>

      <H2>What keeps it honest</H2>
      <UL>
        <li>
          <B>Blinded.</B> The judge sees the case&rsquo;s input, the answer, the reference
          material and the case&rsquo;s <C>expect</C>, if any. It never sees the system prompt
          under test, its version, or which model wrote the answer, so it can&rsquo;t favour the
          new prompt.
        </li>
        <li>
          <B>Structured verdicts.</B> Pass or fail per criterion, the criterion that failed,
          and a <B>verbatim quote</B> from the answer as evidence. The score is the fraction of
          criteria met, computed by Diffscore, not made up by the judge.
        </li>
        <li>
          <B>Evidence is checked.</B> A quote that doesn&rsquo;t appear in the answer is flagged{" "}
          <C>[evidence not found in output]</C>. A judge that can&rsquo;t cite is usually
          guessing.
        </li>
        <li>
          <B>No self-grading.</B> A run refuses to start if the judge is the model under test,
          even through a different provider prefix. Models rate their own answers generously.
        </li>
        <li>
          <B>Failures aren&rsquo;t blamed on the answer.</B> If the judge errors or replies with
          something unusable (after one retry), the case is marked an error and kept out of the
          verdict.
        </li>
        <li>
          <B>Versioned.</B> Editing the rubric or the judge model creates a new grader version,
          so a diff says <C>graders changed (judge rubric/version)</C> rather than blaming the
          prompt.
        </li>
      </UL>

      <H2>Label a gold set</H2>
      <P>
        Mark answers pass or fail yourself. You see the input, the answer and the rubric, never
        the judge&rsquo;s verdict, so it can&rsquo;t sway you.
      </P>
      <Code title="terminal">{String.raw`
$ diffscore label 17
Labelling run #17 for judge: 50 outputs. Keys: pass  fail  skip  quit
Judge as the rubric does. Pass only if every point holds:
  - accurate: Every fact in the answer ... agrees with the reference policy.
  ...
[1/50] return-window: input
How long do I have to return something?
output
You have within 30 days of delivery to return an item, provided it is unused...
p / f / s / q >
`}</Code>
      <UL>
        <li><C>p</C> pass, <C>f</C> fail (then an optional reason), <C>s</C> skip, <C>q</C> quit. Progress is saved as you go.</li>
        <li>A label belongs to the <B>answer</B>, not the run: the same answer in a later run is already labelled.</li>
        <li>Label <B>50 to 100</B> answers. Label two runs with different prompts to enable the position check.</li>
        <li>Several judges in one suite: <C>--grader judge:tone</C>. Redo labels with <C>--relabel</C>.</li>
      </UL>

      <H2>Calibrate</H2>
      <Code title="terminal">{String.raw`
$ diffscore calibrate evals/support.yaml
judge (version 1-a3f9c2e1, judged by gemini/gemini-3.1-flash-lite)
48 labelled outputs, using labels for judge

 kappa 0.52  below 0.6: the judge is close to guessing; rewrite the rubric   (raw agreement 79%)
  judge passed what you failed: 2   judge failed what you passed: 8

bias checks
  verbosity        r = +0.08 (score vs length, flag > 0.3)  ok
  self-preference  judge gemini-3.1-flash-lite vs outputs from gemini-3.5-flash-lite  ok
  position         9/10 pairwise verdicts survive swapping the order (90%)  ok
  variance         2/20 verdicts flipped across 3 repeats  ok
  evidence         48/48 quotes found verbatim in the output
`}</Code>
      <P>(Example output; your numbers depend on your labels.)</P>
      <Table
        head={["Measure", "What it tells you", "Bar"]}
        rows={[
          [<B key="k">Cohen&rsquo;s kappa</B>, "Agreement with your labels beyond what chance would give. Raw agreement flatters a judge that passes almost everything; kappa doesn't.", <>≥ 0.6 is trustworthy; the command exits 1 below</>],
          [<B key="v">verbosity</B>, "Correlation between the judge's score and answer length. High means length is buying score.", "flag above 0.3"],
          [<B key="s">self-preference</B>, "Whether any labelled answer came from the judge's own model.", "must be none"],
          [<B key="p">position</B>, "Two different answers to the same case, compared in both orders. A fair judge picks the same winner either way.", "flag below 80%"],
          [<B key="r">variance</B>, "20 answers judged 3 times each. Temperature 0 is not determinism.", "flag above 10% flipped"],
          [<B key="e">evidence</B>, "How often the judge's quote really appears in the answer.", "should be near 100%"],
        ]}
      />
      <P>
        Every calibration is saved, so the web app shows each judge&rsquo;s kappa beside its
        verdicts. <C>--no-bias-checks</C> skips the extra judge calls for position and
        variance.
      </P>

      <H2>Improving a rubric</H2>
      <OL>
        <li>
          See exactly where you and the judge disagree:
          <Code title="terminal">{String.raw`
$ diffscore calibrate evals/support.yaml --disagreements
`}</Code>
        </li>
        <li>
          Read the judge&rsquo;s reasons. Where it failed answers you passed, it&rsquo;s too
          strict. Where it passed ones you failed, it&rsquo;s too lenient.
        </li>
        <li>
          Make the description concrete about that point. For example, &ldquo;A short, correct
          answer is helpful; it doesn&rsquo;t need extra detail.&rdquo;
        </li>
        <li>
          Calibrate again. Only the judge is re-asked, never the model under test, so this loop
          is quick and cheap. An unchanged rubric is answered from cache for free.
        </li>
      </OL>
      <Callout tone="tip" title="Use a strong judge">
        The judge should be at least as capable as the model it grades. A small model makes a
        cheap but noisy judge, and calibration will show it. A larger model on a fast provider,
        such as Groq or OpenRouter, is a good choice; pace it with <C>JUDGE_RPM</C>.
      </Callout>

      <H3>How many labels?</H3>
      <P>
        Kappa from 10 labels swings wildly. Around 50 it settles; 100 gives a number you can
        quote. Fewer than 50 and the report says so.
      </P>
    </DocPage>
  );
}
