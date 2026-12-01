import { A, B, C, Callout, Code, DocPage, H2, H3, P, Table, UL } from "@/components/docs/content";
import { docMeta } from "@/lib/docs-nav";

export const metadata = docMeta("http-api");

export default function HttpApi() {
  return (
    <DocPage slug="http-api">
      <P>
        You don&rsquo;t need any of this to use Diffscore: the CLI is the product. Self-host the
        API when you want the web screens (runs, diffs, judge trust) for a team, or to let
        others start runs from a browser.
      </P>

      <H2>What runs</H2>
      <Table
        head={["Service", "Role"]}
        rows={[
          [<B key="a">API</B>, <>FastAPI (<C>diffscore serve</C>). The same functions as the CLI, behind JSON endpoints.</>],
          [<B key="b">Worker</B>, <>RQ. Executes runs as <B>one job per case</B>, so a crashed run resumes where it stopped, and progress is real.</>],
          [<B key="c">Postgres</B>, "Shared results, baselines, labels and cache."],
          [<B key="d">Redis</B>, "The job queue."],
          [<B key="e">Web</B>, <>The Next.js site (<C>web/</C>). Point it at the API with <C>NEXT_PUBLIC_API_URL</C>.</>],
        ]}
      />

      <H2>Run it with Docker Compose</H2>
      <Code title="terminal">{String.raw`
$ git clone https://github.com/tejhagargi9/Diffscore && cd Diffscore
$ cp .env.example .env            # add API_KEY, FERNET_KEY, a provider key
$ docker compose --profile app up -d
$ curl http://localhost:8000/api/health
{"status":"ok","version":"0.2.0","auth":"on","queue":"worker"}
`}</Code>
      <P>
        Plain <C>docker compose up -d</C> starts only Postgres and Redis; <C>--profile app</C>{" "}
        adds the API (port 8000, which applies migrations on start) and the worker. Interactive
        API docs are at <C>/docs</C> on the API. The worker needs Linux (RQ forks), which is why
        it runs in a container on Windows and macOS.
      </P>
      <Code title="the web screens">{String.raw`
$ cd web && npm install
$ NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev     # http://localhost:3000/runs
`}</Code>

      <H3>Production checklist</H3>
      <UL>
        <li><B>Set <C>API_KEY</C></B> to a long random string. Unset, every request is treated as the owner.</li>
        <li><B>Set <C>FERNET_KEY</C></B> (<C>diffscore genkey</C>) to encrypt stored provider keys.</li>
        <li>Put the API behind HTTPS (Caddy, a load balancer, Fly) and set <C>TRUST_PROXY=true</C> so rate limits see real client IPs.</li>
        <li>Set <C>CORS_ORIGINS</C> to your site&rsquo;s origin.</li>
        <li>Set <C>MODEL_RPM</C> and <C>MAX_TOKENS_PER_RUN</C>: a public demo of a tool that makes model calls can spend money fast.</li>
        <li>Optional: <C>SENTRY_DSN</C>. Events are scrubbed of anything key-shaped before sending.</li>
      </UL>

      <H2>Who can do what</H2>
      <Table
        head={["", "Owner (Authorization: Bearer API_KEY)", "Visitor (no key)"]}
        rows={[
          [<B key="r">Read</B>, "every project", <>only <C>PUBLIC_PROJECTS</C>; anything else is a 404, which doesn&rsquo;t confirm it exists</>],
          [<B key="s">Run samples</B>, "yes", <>yes, on the server&rsquo;s key, rate limited (<C>ANON_RUNS_PER_HOUR</C>)</>],
          [<B key="o">Run own suite</B>, "any suite, any model", <>with <B>their own provider key</B>, at most <C>MAX_CASES_ANONYMOUS</C> cases, built-in providers only, and only the params <C>max_tokens</C>, <C>temperature</C>, <C>top_p</C>, <C>stop</C>, <C>seed</C>, <C>response_format</C></>],
          [<B key="b">Baselines, keys</B>, "yes", "no (401)"],
        ]}
      />
      <Callout tone="warn" title="Keys and files">
        A visitor&rsquo;s key is encrypted, used for that one run, and wiped when it finishes.
        Project keys are stored encrypted and never returned: the API only lists which
        providers have one. Suites submitted over the API can&rsquo;t use{" "}
        <C>prompt_file</C> or <C>context_file</C>, so they can&rsquo;t read files on the server.
      </Callout>

      <H2>Endpoints</H2>
      <Table
        head={["Method & path", "Does", "Who"]}
        rows={[
          [<C key="1">GET /api/health</C>, "Status, version, whether auth is on, queue mode.", "anyone"],
          [<C key="2">GET /api/suites</C>, "Suites with run counts, baseline, judges and their latest calibration (kappa, bias checks).", "anyone*"],
          [<C key="3">GET /api/runs?suite_id=&amp;limit=</C>, "Recent runs with counts, spend and baseline flag.", "anyone*"],
          [<C key="4">GET /api/runs/{"{id}"}</C>, "One run: every case's input, output, failures and grades (including judge criteria and evidence).", "anyone*"],
          [<C key="5">GET /api/runs/{"{id}"}/progress</C>, "done / total and status, for polling.", "anyone*"],
          [<C key="6">GET /api/runs/{"{id}"}/diff?baseline=</C>, <>Verdict vs the suite&rsquo;s baseline, a run id, or <C>previous</C>.</>, "anyone*"],
          [<C key="7">GET /api/diff?baseline=&amp;candidate=&amp;alpha=</C>, "Verdict between any two runs.", "anyone*"],
          [<C key="8">GET /api/samples</C>, "Curated suites visitors may run.", "anyone"],
          [<C key="9">POST /api/samples/{"{name}"}/runs</C>, "Start a sample run.", "anyone, rate limited"],
          [<C key="10">POST /api/runs</C>, <>Start a run from YAML: <C>{"{suite_yaml, model?, provider_keys?}"}</C>.</>, "owner, or visitor with own key"],
          [<C key="11">POST /api/runs/{"{id}"}/baseline</C>, "Make a run the baseline.", "owner"],
          [<C key="12">GET|PUT /api/projects/{"{name}"}/provider-keys</C>, <>List providers with a key / add keys (<C>{"{keys: {gemini: \"...\"}}"}</C>).</>, "owner"],
          [<C key="13">DELETE /api/projects/{"{name}"}/provider-keys/{"{provider}"}</C>, "Remove one key.", "owner"],
        ]}
      />
      <P>* Visitors see public projects only.</P>

      <H3>Examples</H3>
      <Code title="start a run and poll it">{String.raw`
$ curl -s -X POST http://localhost:8000/api/runs \
    -H "Authorization: Bearer $API_KEY" -H "Content-Type: application/json" \
    -d '{"suite_yaml": "name: smoke\nmodel: gemini/gemini-3.5-flash-lite\nprompt: Answer briefly.\ncases:\n  - {id: c1, input: \"Capital of France?\", graders: [{contains: Paris}]}\n"}'
{"run_id":42,"status":"running","case_count":1}

$ curl -s http://localhost:8000/api/runs/42/progress -H "Authorization: Bearer $API_KEY"
{"id":42,"status":"completed","done":1,"total":1}
`}</Code>
      <Code title="the verdict as JSON">{String.raw`
$ curl -s "http://localhost:8000/api/diff?baseline=7&candidate=10" -H "Authorization: Bearer $API_KEY"
{"verdict":"regression","headline":"regression on 7 cases (p = 0.02)","p_value":0.0156,
 "regressed":7,"improved":0,"unchanged":43,"exit_code":1,"cases":[...], ...}
`}</Code>
      <P>
        Full request and response schemas are in the OpenAPI docs the API serves at{" "}
        <C>/docs</C> and <C>/openapi.json</C>. Source:{" "}
        <A href="https://github.com/tejhagargi9/Diffscore/blob/main/src/diffscore/api.py">src/diffscore/api.py</A>.
      </P>
    </DocPage>
  );
}
