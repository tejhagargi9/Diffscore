import { A, B, C, Callout, Code, DocPage, H2, H3, P, Table, UL } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("providers");

export default function Providers() {
  return (
    <DocPage slug="providers">
      <H2>Built-in providers</H2>
      <P>
        These six work out of the box, with no extra install. Pick one with the{" "}
        <C>model:</C> line of a suite, written as <C>provider/model-name</C>:
      </P>
      <Table
        head={["Provider", "Model string", "Key", "Notes"]}
        rows={[
          ["Google Gemini", <C key="1">gemini/gemini-3.5-flash-lite</C>, <C key="2">GEMINI_API_KEY</C>, <>Free tier; get a key at <A href="https://aistudio.google.com/apikey">AI Studio</A>. <C>GOOGLE_API_KEY</C> also works.</>],
          ["OpenAI", <C key="3">openai/&lt;model&gt;</C>, <C key="4">OPENAI_API_KEY</C>, <>Bare names like <C>gpt-…</C>, <C>o3-…</C> work too.</>],
          ["Anthropic", <C key="5">anthropic/&lt;model&gt;</C>, <C key="6">ANTHROPIC_API_KEY</C>, <>Bare <C>claude-…</C> works too. Uses the native Messages API.</>],
          ["Groq", <C key="7">groq/&lt;model&gt;</C>, <C key="8">GROQ_API_KEY</C>, "Fast and cheap: a good home for an LLM judge."],
          ["OpenRouter", <C key="9">openrouter/&lt;vendor&gt;/&lt;model&gt;</C>, <C key="10">OPENROUTER_API_KEY</C>, "One key for most other models."],
          ["Ollama (local)", <C key="11">ollama/llama3</C>, "none", <>Runs on your machine; set <C>OLLAMA_BASE_URL</C> if it isn&rsquo;t on <C>localhost:11434</C>.</>],
        ]}
      />
      <Callout tone="tip">
        Model names change often. Use the exact id from your provider&rsquo;s model list. A wrong
        or retired name fails at once with the provider&rsquo;s own message, e.g.{" "}
        <C>gemini 404: models/… is not found</C>.
      </Callout>

      <H2>How to give Diffscore your key</H2>
      <P>Diffscore reads keys in this order; the first one found wins:</P>
      <H3>1. Environment variables</H3>
      <Code title="macOS / Linux">{String.raw`
$ export OPENAI_API_KEY=sk-...
$ diffscore run evals/support.yaml
`}</Code>
      <Code title="Windows (PowerShell)">{String.raw`
$ $env:OPENAI_API_KEY = "sk-..."
$ diffscore run evals/support.yaml
`}</Code>
      <H3>2. A .env file</H3>
      <P>
        In the folder you run <C>diffscore</C> from. <C>diffscore init</C> creates one. Real
        environment variables override it.
      </P>
      <Code title=".env">{String.raw`
GEMINI_API_KEY=...
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
GROQ_API_KEY=gsk_...
OPENROUTER_API_KEY=sk-or-...
`}</Code>
      <H3>3. CI secrets</H3>
      <P>
        In GitHub Actions, store the key as a repository secret and pass it as an environment
        variable. See <A href="/docs/ci">Running in CI</A>.
      </P>
      <Callout tone="warn" title="Where keys go, and where they don't">
        The CLI uses a key only to call the provider. It never writes keys to its database,
        cache keys, results or logs. Keep <C>.env</C> out of git. (The self-hosted API stores
        project keys encrypted; see <A href="/docs/http-api">Self-hosting</A>.)
      </Callout>

      <H2>Choosing the model</H2>
      <UL>
        <li><B>In the suite:</B> <C>model: anthropic/&lt;model&gt;</C>. This is the normal place.</li>
        <li><B>For one run:</B> <C>diffscore run evals/x.yaml --model openai/&lt;model&gt;</C>. This is how you compare models on the same prompt.</li>
        <li><B>Default:</B> <C>DEFAULT_MODEL</C> applies when a suite has no <C>model:</C>, and to <C>diffscore smoke</C>.</li>
      </UL>
      <P>Check a key and model in one call before running a suite:</P>
      <Code title="terminal">{String.raw`
$ diffscore smoke --model groq/<model>
calling groq/<model> ...
pong
6 in | 1 out | 412 ms | $0.000001
`}</Code>

      <H2>Model parameters</H2>
      <P>A suite&rsquo;s <C>params:</C> are sent to the provider as-is:</P>
      <Code title="evals/support.yaml">{String.raw`
params:
  max_tokens: 400
  temperature: 0
`}</Code>
      <UL>
        <li>For OpenAI, <C>max_tokens</C> is sent as <C>max_completion_tokens</C>, which current models require.</li>
        <li>For Anthropic, <C>max_tokens</C> defaults to 1024 (the API requires it), and <C>stop</C> becomes <C>stop_sequences</C>.</li>
        <li>A parameter a model rejects fails loudly rather than being dropped silently. For example, Gemini 3 models reject <C>temperature</C>. That way a suite never claims a setting it didn&rsquo;t use.</li>
        <li>Parameters are part of the cache key, so changing one re-asks the model.</li>
      </UL>

      <H3>Any OpenAI-compatible server</H3>
      <P>
        vLLM, LM Studio, a gateway or a proxy: use the <C>openai/</C> prefix and point{" "}
        <C>api_base</C> at it. <C>OPENAI_API_KEY</C> must be set, even to a dummy value, if
        the server needs no key.
      </P>
      <Code title="evals/local.yaml">{String.raw`
model: openai/my-local-model
params:
  api_base: http://localhost:8000/v1
`}</Code>

      <H2>Other providers through LiteLLM</H2>
      <P>
        For Bedrock, Vertex AI, Azure OpenAI, Mistral, Cohere and the rest of{" "}
        <A href="https://docs.litellm.ai/docs/providers">LiteLLM&rsquo;s providers</A>, install
        the extra and use their model strings:
      </P>
      <Code title="terminal">{String.raw`
$ pip install "diffscore[litellm]"
$ export AZURE_API_KEY=... AZURE_API_BASE=... AZURE_API_VERSION=...
$ diffscore smoke --model azure/<deployment-name>
`}</Code>
      <Callout tone="info">
        Any model string without a built-in prefix goes to LiteLLM. Set those providers&rsquo;
        keys as real environment variables: <C>.env</C> only feeds the built-in providers&rsquo;
        keys through to LiteLLM.
      </Callout>

      <H2>Rate limits and retries</H2>
      <UL>
        <li>
          <B>Pace calls</B> to stay under a free tier: <C>MODEL_RPM=14</C> in <C>.env</C>, or{" "}
          <C>--rpm 14</C>. Cache hits don&rsquo;t count. Gemini&rsquo;s flash-lite free tier
          allows 15 requests a minute; some larger models allow only a few dozen a day.
        </li>
        <li>
          <B>Judge calls are paced separately</B> with <C>JUDGE_RPM</C> / <C>--judge-rpm</C>,
          because providers limit each model on its own.
        </li>
        <li>
          <B>Retries:</B> 429, 5xx, timeouts and network errors are retried up to 3 times,
          waiting as long as the provider asks (<C>Retry-After</C>, Gemini&rsquo;s{" "}
          <C>retryDelay</C>). Bad keys, unknown models and bad requests fail at once.
        </li>
        <li>
          <B>Stop on systemic failure:</B> after 5 errored cases in a row, a run stops and says
          why, instead of burning through the whole suite.
        </li>
      </UL>

      <H2>Costs</H2>
      <P>
        Every run reports tokens and dollars spent, including judge calls; cache hits are free.
        Prices come from{" "}
        <A href="https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json">
          LiteLLM&rsquo;s public price list
        </A>
        , downloaded once a week into <C>.diffscore/prices.json</C>. A model missing from the
        list shows its cost as unknown. With the <C>litellm</C> extra installed, its bundled
        table is used instead, offline.
      </P>
      <P>
        <B>A hard ceiling:</B> <C>MAX_TOKENS_PER_RUN</C> (default 500,000) stops a run before
        it can run away. Budgets per answer are graders: <C>max_cost</C> and{" "}
        <C>max_latency_ms</C>.
      </P>
    </DocPage>
  );
}
