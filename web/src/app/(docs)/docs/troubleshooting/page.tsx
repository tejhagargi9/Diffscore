import { A, B, C, DocPage, H2, P, Table } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("troubleshooting");

type Issue = [React.ReactNode, React.ReactNode];

const KEYS: Issue[] = [
  [<C key="1">gemini: no API key: set GEMINI_API_KEY in .env</C>, <>Add the key to <C>.env</C> in the folder you run from, or export it. Keys are per provider: an <C>openai/</C> model needs <C>OPENAI_API_KEY</C>.</>],
  [<C key="2">gemini 404: models/… is not found</C>, "The model name is wrong or retired. Use an exact id from the provider's model list, and test it with diffscore smoke --model …."],
  [<C key="3">gemini 401 / 403 …</C>, "The key is wrong, expired, or for a different provider. Bad keys fail at once rather than retrying."],
  [<C key="4">no built-in provider for &apos;vertex_ai/…&apos;</C>, <>Use one of the built-in prefixes, or <C>pip install &quot;diffscore[litellm]&quot;</C> for other providers (and set their keys as real environment variables).</>],
];

const LIMITS: Issue[] = [
  [<C key="1">429 … quota exceeded / requests per minute</C>, <>Set <C>MODEL_RPM</C> (e.g. 14 for Gemini&rsquo;s free tier) and <C>JUDGE_RPM</C> for the judge. Some models also have small daily limits; switch model if you hit one.</>],
  [<C key="2">503 … experiencing high demand</C>, "Retried automatically, waiting as the provider asks. If it persists, the model is overloaded: try again later or use another model."],
  [<span key="3">A run stops: <C>5 cases in a row errored</C></span>, "Something systemic: a bad key, a wrong model, a provider outage. The message quotes the first error. Fix it and rerun; completed cases are cached."],
  [<span key="4">A run stops: <C>token budget reached</C></span>, <>Raise <C>MAX_TOKENS_PER_RUN</C>, or lower <C>max_tokens</C> in <C>params</C>.</>],
  [<span key="5">A provider rejects a parameter (e.g. <C>temperature</C>)</span>, <>Some models don&rsquo;t accept every parameter; Gemini 3 rejects <C>temperature</C>. Remove it from <C>params</C>.</>],
];

const SUITES: Issue[] = [
  [<C key="1">invalid YAML at line 9, column 47</C>, <>Usually an unquoted <C>?</C> or <C>:</C> inside <C>{"{ … }"}</C>. Quote the string. Use single quotes around regexes.</>],
  [<C key="2">unknown grader &apos;contain&apos;; did you mean &apos;contains&apos;?</C>, <>A typo; the <A href="/docs/graders">grader list</A> is in the message.</>],
  [<C key="3">template variable(s) [&apos;plan&apos;] not in its input</C>, <>A <C>{"{{variable}}"}</C> in the prompt or <C>user_template</C> that this case doesn&rsquo;t provide.</>],
  [<C key="4">`equals` with no value needs `expect`</C>, <>Give the case an <C>expect:</C>, or give <C>equals</C> a value.</>],
  [<C key="5">the judge model (…) is the model under test</C>, <>Set the judge&rsquo;s <C>model:</C> or <C>JUDGE_MODEL</C> to a different model.</>],
];

const RESULTS: Issue[] = [
  [<span key="1">&ldquo;No significant change&rdquo;, but regressions are listed</span>, <>Too few flips to rule out chance. At least 6 must flip the same way. Read the listed cases anyway, and grow the suite. See <A href="/docs/verdict">The verdict</A>.</>],
  [<span key="2">The diff says <C>graders changed (+judge)</C></span>, "The two runs were graded differently, so flips may come from the checks, not the prompt. Promote a run graded the new way as the baseline."],
  [<span key="3">My runs disappeared</span>, <>Results live in <C>.diffscore/</C> under the folder you ran from. Run from the same folder, or set <C>DATABASE_URL</C> to an absolute path.</>],
  [<span key="4">A rerun didn&rsquo;t call the model</span>, "Expected: identical prompt, input, model and params come from the cache. Change any of them to re-ask."],
  [<span key="5">Cost shows as unknown / n/a</span>, <>The model isn&rsquo;t in the price list yet, or the list couldn&rsquo;t be downloaded. Tokens are still counted. <C>max_cost</C> fails rather than guess.</>],
  [<span key="6">The judge&rsquo;s quote is flagged <C>[evidence not found in output]</C></span>, "It cited text that isn't in the answer. Treat that verdict with suspicion, and check calibration."],
];

const SETUP: Issue[] = [
  [<span key="1">The first run on Windows is slow</span>, "Windows Defender scans newly installed files on first import. Once only."],
  [<C key="2">this needs the server extras</C>, <><C>pip install &quot;diffscore[server]&quot;</C>. Only needed for <C>serve</C> and <C>genkey</C>.</>],
  [<C key="3">DATABASE_URL points at Postgres, but its driver isn&apos;t installed</C>, <><C>pip install &quot;diffscore[postgres]&quot;</C>, or unset <C>DATABASE_URL</C> to use SQLite.</>],
  [<C key="4">database schema missing or out of date</C>, <>Postgres only: run <C>diffscore migrate</C>.</>],
  [<span key="5">Errors about a path that&rsquo;s too long (Windows, with the litellm extra)</span>, "LiteLLM writes tokenizer files inside its install folder. Keep the virtual environment in a short path, or enable Windows long paths."],
  [<span key="6"><C>pip install diffscore[litellm]</C> fails in zsh</span>, <>Quote it: <C>pip install &quot;diffscore[litellm]&quot;</C>.</>],
];

function Block({ title, rows }: { title: string; rows: Issue[] }) {
  return (
    <>
      <H2>{title}</H2>
      <Table head={["You see", "What to do"]} rows={rows} />
    </>
  );
}

export default function Troubleshooting() {
  return (
    <DocPage slug="troubleshooting">
      <P>
        Error messages name the cause, and usually the fix. Here are the ones you&rsquo;re most
        likely to meet. Still stuck? <A href="https://github.com/tejhagargi9/Diffscore/issues">Open an issue</A>{" "}
        with the command, the full message, and <C>diffscore version</C>.
      </P>
      <Block title="Keys and models" rows={KEYS} />
      <Block title="Rate limits, retries and budgets" rows={LIMITS} />
      <Block title="Suite files" rows={SUITES} />
      <Block title="Results and verdicts" rows={RESULTS} />
      <Block title="Installation and setup" rows={SETUP} />
      <P>
        <B>Never paste an API key into an issue.</B> Diffscore scrubs key-shaped strings from
        its own logs, but not from text you copy.
      </P>
    </DocPage>
  );
}
