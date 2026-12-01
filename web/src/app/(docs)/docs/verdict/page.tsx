import { A, B, C, Callout, Code, DocPage, H2, H3, P, Table, UL } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("verdict");

export default function Verdict() {
  return (
    <DocPage slug="verdict">
      <H2>Baselines</H2>
      <P>
        The <B>baseline</B> is the run every later run of a suite is compared against: the
        version you&rsquo;re happy with. The first completed run of a suite becomes its
        baseline automatically. Move it when you accept a change:
      </P>
      <Code title="terminal">{String.raw`
$ diffscore baseline 12                                 # run 12 is now the reference
$ diffscore run evals/x.yaml --baseline 9               # compare against run 9, this once
$ diffscore run evals/x.yaml --baseline previous        # compare against the last completed run
$ diffscore diff 9 12                                   # any two runs of the same suite
`}</Code>

      <H2>Reading a verdict</H2>
      <Code>{String.raw`
 regression on 7 cases (p = 0.02)
run #7 (baseline) -> run #10  |  prompt changed  |  support
7 regressed, 0 improved, 43 unchanged  |  McNemar exact, alpha 0.05
mean score change -0.047 (95% CI -0.080 to -0.020)
`}</Code>
      <Table
        head={["Line", "Means"]}
        rows={[
          [<B key="1">headline</B>, <>The verdict: <C>regression on N cases</C>, <C>improvement on N cases</C>, or <C>no significant change</C>, with its p-value.</>],
          [<B key="2">what changed</B>, <><C>prompt changed</C>, <C>model a -&gt; b</C>, <C>graders changed (+judge)</C>, or <C>same prompt, model and graders</C>.</>],
          [<B key="3">counts</B>, <><B>regressed</B>: passed before, fails now. <B>improved</B>: the reverse. <B>unchanged</B>: same result. Also <B>new</B>, <B>removed</B> and <B>excluded</B> (errors).</>],
          [<B key="4">mean score change</B>, "The average change in score across cases, with a 95% bootstrap interval. If the interval includes 0, no real change is a plausible explanation."],
        ]}
      />
      <P>Then a table of only the cases that changed, each with its reason. <C>--all</C> lists the unchanged ones too.</P>

      <H2>Why a p-value, not a count</H2>
      <P>
        Models are noisy. Rerun an unchanged prompt and a case or two can flip on its own, so
        &ldquo;2 cases got worse&rdquo; is usually not news. The question Diffscore asks is:{" "}
        <B>if this change did nothing, how likely is a result this lopsided?</B> That likelihood
        is the p-value. Below 0.05 (the default <C>alpha</C>), the change is unlikely to be
        noise, so it&rsquo;s called a regression or an improvement.
      </P>

      <H3>The test</H3>
      <UL>
        <li>
          Both runs answer the same cases, so the comparison is <B>paired</B>. Only cases that
          flipped carry information: pass→fail and fail→pass.
        </li>
        <li>
          <B>McNemar&rsquo;s test</B> treats each flip as a coin toss under &ldquo;no
          change&rdquo;. With fewer than 25 flips, the exact binomial probability is used;
          from 25 up, the continuity-corrected chi-square approximation.
        </li>
        <li>
          The mean-score interval is a seeded <B>paired bootstrap</B> (10,000 resamples), so the
          same two runs always print the same interval. It picks up partial scores and judge
          scores that pass/fail alone misses.
        </li>
      </UL>
      <P>
        Try it with sliders on the <A href="/demo">demo page</A>.
      </P>

      <H2>How many cases you need</H2>
      <Table
        head={["Flips, all one way", "p-value", "Verdict at alpha 0.05"]}
        rows={[
          ["2 worse, 0 better", "0.50", "no significant change"],
          ["4 worse, 0 better", "0.125", "no significant change"],
          ["5 worse, 0 better", "0.0625", "no significant change"],
          [<B key="6">6 worse, 0 better</B>, <B key="6p">0.031</B>, <B key="6v">regression</B>],
          ["7 worse, 0 better", "0.016", "regression"],
          ["7 worse, 2 better", "0.18", "no significant change"],
        ]}
      />
      <UL>
        <li>At least <B>6 cases must flip the same way</B> before anything can be significant. A suite with fewer than 6 cases can never reach a verdict, and the diff says so.</li>
        <li>Improvements offset regressions: a change that fixes some cases and breaks others needs more evidence either way.</li>
        <li><B>20 to 50 cases</B> is a good start. More cases catch smaller regressions.</li>
      </UL>
      <Callout tone="tip" title="Not significant doesn't mean nothing happened">
        &ldquo;No significant change&rdquo; with two regressions listed still shows you exactly
        which answers broke. Read them. The verdict only says the evidence isn&rsquo;t strong
        enough to fail a build on its own.
      </Callout>

      <H2>Exit codes</H2>
      <Table
        head={["Code", "When"]}
        rows={[
          [<C key="0">0</C>, "No significant change, a significant improvement, or no baseline yet."],
          [<C key="1">1</C>, <>A <B>statistically significant regression</B>, or a run that stopped early (token budget, repeated errors).</>],
          [<C key="2">2</C>, "A usage problem: an invalid suite, an unreachable database, a model judging itself."],
        ]}
      />
      <P>
        This is what makes it CI-friendly: a pull request fails only on a regression that is
        unlikely to be chance. Change the bar with <C>--alpha 0.01</C> (stricter) or{" "}
        <C>--alpha 0.10</C> (looser).
      </P>

      <H2>What is compared</H2>
      <UL>
        <li>Runs are compared <B>case by case on the case <C>id</C></B>. Rename an id and it shows up as one case removed and one new.</li>
        <li>Errored or ungraded cases are excluded from the test and listed separately.</li>
        <li>Only runs of the same suite can be compared.</li>
      </UL>
    </DocPage>
  );
}
