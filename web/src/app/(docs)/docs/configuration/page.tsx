import { A, B, C, Callout, Code, DocPage, H2, P, Table } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("configuration");

const row = (name: string, def: string, what: React.ReactNode) => [
  <C key={name}>{name}</C>,
  def ? <C key={`${name}-d`}>{def}</C> : <span key={`${name}-d`} className="text-subtle-foreground">unset</span>,
  what,
];

export default function Configuration() {
  return (
    <DocPage slug="configuration">
      <P>
        Every setting is an environment variable. Diffscore also reads a <C>.env</C> file in the
        folder you run it from; real environment variables win over <C>.env</C>. Names are
        case-insensitive.
      </P>
      <Code title=".env">{String.raw`
GEMINI_API_KEY=...
MODEL_RPM=14
JUDGE_MODEL=groq/<model>
JUDGE_RPM=30
`}</Code>

      <H2>Models and keys</H2>
      <Table
        head={["Variable", "Default", "What it does"]}
        rows={[
          row("GEMINI_API_KEY", "", <>Key for <C>gemini/</C> models. <C>GOOGLE_API_KEY</C> also works.</>),
          row("OPENAI_API_KEY", "", <>Key for <C>openai/</C> and bare <C>gpt-…</C> models.</>),
          row("ANTHROPIC_API_KEY", "", <>Key for <C>anthropic/</C> and bare <C>claude-…</C> models.</>),
          row("GROQ_API_KEY", "", <>Key for <C>groq/</C> models.</>),
          row("OPENROUTER_API_KEY", "", <>Key for <C>openrouter/</C> models.</>),
          row("OLLAMA_BASE_URL", "http://localhost:11434", "Where your Ollama server is."),
          row("DEFAULT_MODEL", "gemini/gemini-3.5-flash-lite", <>Model for suites without <C>model:</C>, and for <C>smoke</C>.</>),
          row("JUDGE_MODEL", "gemini/gemini-3.1-flash-lite", <>Default model for <C>judge</C> graders. Must differ from the model under test.</>),
        ]}
      />

      <H2>Pacing and budgets</H2>
      <Table
        head={["Variable", "Default", "What it does"]}
        rows={[
          row("MODEL_RPM", "", <>Max model calls per minute (like <C>--rpm</C>). Set <C>14</C> for Gemini&rsquo;s free tier.</>),
          row("JUDGE_RPM", "", <>Max judge calls per minute (like <C>--judge-rpm</C>); falls back to <C>MODEL_RPM</C>.</>),
          row("MAX_TOKENS_PER_RUN", "500000", "Hard ceiling on tokens a run may spend (answers and judge). The run stops early when it's reached."),
          row("PRICES_CACHE", ".diffscore/prices.json", "Where the weekly model price list is cached."),
        ]}
      />

      <H2>Storage</H2>
      <Table
        head={["Variable", "Default", "What it does"]}
        rows={[
          row("DATABASE_URL", "sqlite:///.diffscore/diffscore.db", <>Where runs, results, labels and the response cache live. A SQLite file by default, created on first use. For a team, use Postgres: <C>postgresql+psycopg://user:pass@host:5432/db</C> (needs <C>diffscore[postgres]</C>, then <C>diffscore migrate</C>).</>),
        ]}
      />
      <Callout tone="info" title="What's in .diffscore/">
        <C>diffscore.db</C> holds every run, every answer and grade, your baselines, your labels
        and the response cache. <C>prices.json</C> is the cached price list. Deleting the folder
        loses history and the cache, nothing else. Keep it out of git.
      </Callout>

      <H2>Self-hosted API and worker</H2>
      <P>
        Only for running the web app&rsquo;s backend yourself; see{" "}
        <A href="/docs/http-api">Self-hosting</A>. The CLI ignores these.
      </P>
      <Table
        head={["Variable", "Default", "What it does"]}
        rows={[
          row("API_KEY", "", <>The owner&rsquo;s bearer token. <B>Unset means every request is treated as the owner</B>: fine locally, never in production.</>),
          row("FERNET_KEY", "", <>Encrypts stored provider keys. Make one with <C>diffscore genkey</C>.</>),
          row("REDIS_URL", "redis://localhost:6379/0", "The job queue."),
          row("QUEUE_SYNC", "false", "Run jobs inside the API process instead of a worker (development, tests)."),
          row("CORS_ORIGINS", "http://localhost:3000,https://diffscore.space", "Comma-separated origins the browser may call the API from."),
          row("PUBLIC_PROJECTS", "sample,playground", "Projects anyone may read without the API key."),
          row("SAMPLES_DIR", "examples", "Folder of curated suites visitors may run."),
          row("ANON_RUNS_PER_HOUR", "10", "Runs per hour per IP for visitors."),
          row("MAX_CASES_ANONYMOUS", "25", "Most cases a visitor's own suite may have."),
          row("TRUST_PROXY", "false", "Read the client IP from X-Forwarded-For (behind Caddy, Fly, a load balancer)."),
          row("SENTRY_DSN", "", "Send errors to Sentry, with anything key-shaped scrubbed first."),
          row("SECRET_KEY", "", "Reserved for app signing."),
          row("PUBLIC_BASE_URL", "https://diffscore.space", "The site's public address."),
        ]}
      />
    </DocPage>
  );
}
