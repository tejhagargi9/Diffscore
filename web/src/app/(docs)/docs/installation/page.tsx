import { A, B, C, Callout, Code, DocPage, H2, P, Table, UL } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("installation");

export default function Installation() {
  return (
    <DocPage slug="installation">
      <H2>Requirements</H2>
      <UL>
        <li>Python 3.12 or newer.</li>
        <li>An API key for at least one model provider, or a local Ollama server.</li>
        <li>Nothing else: no database server, no Docker.</li>
      </UL>

      <H2>Install into a virtual environment</H2>
      <P>Keep Diffscore with the project it tests, not in your global Python:</P>
      <Code title="macOS / Linux">{String.raw`
$ python3 -m venv .venv
$ source .venv/bin/activate
$ pip install diffscore
$ diffscore version
`}</Code>
      <Code title="Windows (PowerShell)">{String.raw`
$ python -m venv .venv
$ .venv\Scripts\activate
$ pip install diffscore
$ diffscore version
`}</Code>
      <P>
        Prefer <A href="https://docs.astral.sh/uv/">uv</A>? <C>uv add --dev diffscore</C> in a
        uv project, or <C>uvx diffscore version</C> to try it without installing.
      </P>

      <H2>What gets installed</H2>
      <P>
        The default install is about 9 MB: an HTTP client, SQLAlchemy with SQLite, Pydantic,
        Typer and Rich. The statistics are plain Python, so there is no numpy, scipy or
        pandas, and six model providers are built in without LiteLLM.
      </P>

      <H2>Optional extras</H2>
      <Table
        head={["Extra", "Install", "Adds"]}
        rows={[
          [<C key="1">litellm</C>, <C key="2">pip install &quot;diffscore[litellm]&quot;</C>, "LiteLLM, for the 100+ providers beyond the built-in six (Bedrock, Vertex AI, Azure, Mistral, Cohere and more). About 80 MB."],
          [<C key="3">postgres</C>, <C key="4">pip install &quot;diffscore[postgres]&quot;</C>, "The Postgres driver, to share one database across a team instead of a local SQLite file."],
          [<C key="5">server</C>, <C key="6">pip install &quot;diffscore[server]&quot;</C>, "The HTTP API and queue worker behind the web app (FastAPI, RQ, Redis, encryption). Only for self-hosting."],
        ]}
      />
      <Callout tone="info">
        Quote the brackets in your shell: <C>pip install &quot;diffscore[litellm]&quot;</C>.
        Unquoted, zsh treats <C>[...]</C> as a file pattern.
      </Callout>

      <H2>Upgrading</H2>
      <Code title="terminal">{String.raw`
$ pip install --upgrade diffscore
$ diffscore version
`}</Code>
      <P>
        Your local results database upgrades itself on the next command. Nothing to migrate by
        hand unless you use Postgres (then run <C>diffscore migrate</C>).
      </P>

      <H2>First run on Windows</H2>
      <Callout tone="tip" title="The first command can be slow, once">
        Windows Defender scans newly installed files the first time Python imports them, so the
        very first <C>diffscore run</C> after installing can take noticeably longer. Later runs
        start in a second or two.
      </Callout>

      <H2>Uninstalling</H2>
      <P>
        <C>pip uninstall diffscore</C>, then delete the <C>.diffscore/</C> folder in any project
        where you ran it. That folder holds your local results and response cache. Your
        suites in <C>evals/</C> are yours to keep.
      </P>

      <P>
        <B>Next:</B> <A href="/docs/quickstart">Quick start</A>, from install to your first verdict.
      </P>
    </DocPage>
  );
}
