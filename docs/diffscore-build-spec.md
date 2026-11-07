# Diffscore — Build Spec

Pre-deploy regression tests for LLM prompts, with scoring you can verify.

**diffscore.space** · Build spec and 6-week plan · Nov 7, 2026 · Tej Hagargi

> **Handles still to claim:** `diffscore` on PyPI and npm, and the `diffscore` GitHub org.
> The domain is registered. Grab the rest in one sitting before the first commit.

---

## What Diffscore is

Diffscore answers one question: did my prompt change make this better or worse?

The user is a developer shipping an LLM feature who currently verifies changes by eyeballing three examples in a playground. They edit a system prompt, swap a model, change chunk size — and have no way to know what broke elsewhere.

The one workflow it must nail:

1. Define a suite — inputs plus what good looks like, as a CSV upload or a YAML file.
2. Run it against a prompt version and a model.
3. See a diff against the previous run: which cases improved, which regressed, and why.

Everything else is optional. If a user can do those three steps in under five minutes with their own API key, the product works.

Explicit non-goals for v1: no prompt playground, no production request tracing, no fine-tuning, no team accounts.

---

## Why this gets you hired

Most AI-engineer portfolios prove you can call an API. This one proves you can tell whether the call got better, which is the part teams are actually failing at.

Three interview questions it answers for you, with evidence:

- How do you know a prompt change is an improvement?
- How would you evaluate a RAG pipeline?
- What are the failure modes of LLM-as-judge?

The risk is that it reads as a thin wrapper around an API loop. Three things prevent that:

- **The measurement layer is the product.** Agreement scores, bias controls and significance testing are what a reviewer can't get from a weekend tutorial. Build those properly and skimp elsewhere.
- **Dogfood it.** Run it against the real RAG prompts in Bloort.ai and put those screenshots in the README. A tool with a real before-and-after is worth more than one with seeded demo data.
- **Write up the judge calibration.** One blog post with your own numbers — "my judge agreed with me only 54% of the time until I did X" — is the single highest-leverage artifact this project produces.

A note on the competitive field: `evaldiff`, `promptdiff` and `promptproof` are all taken on PyPI by tools pitching CI-native prompt regression testing. The idea is not scarce. The judge reliability layer is what nobody else ships, so that is the part you must not cut.

---

## Architecture

Grading is a separate stage from generation, so fixing a rubric costs no model calls.

```
                        ┌──────────────────────────────┐
                        │  Web UI                      │
                        │  Trigger a run, read the diff│
                        └──────────────┬───────────────┘
                                       │
                        ┌──────────────▼───────────────┐
      ┌─────────────┐   │  API                         │
      │  Postgres   │───│  FastAPI, one job per case   │
      │             │   └──────────────┬───────────────┘
      │  runs       │                  │
      │  results    │   ┌──────────────▼───────────────┐      ┌──────────────────┐
      │  grades     │───│  Workers                     │◄────►│  Model providers │
      │  human      │   │  Redis queue, cache, then    │      │  via LiteLLM     │
      │   labels    │   │  the model call              │      └──────────────────┘
      │  cache      │   └──────────────┬───────────────┘
      │             │                  │
      │             │   ┌──────────────▼───────────────┐
      │             │───│  Graders                     │
      │             │   │  Deterministic, then LLM     │
      │             │   │  judge                       │
      │             │   └──────────────┬───────────────┘
      │             │                  │
      │             │   ┌──────────────▼───────────────┐
      └─────────────┘───│  Aggregator                  │
                        │  Diff vs baseline, p-value   │
                        └──────────────────────────────┘
```

A run fans out into one queued job per case, so work is parallel, retryable and resumable after a crash. Graders read stored outputs rather than live model responses, which is why a rubric fix is free.

The choices that matter:

- **One job per case, not per run.** A 500-case suite that dies at case 400 resumes from 400. This also gives you a real progress bar, which users ask for immediately.
- **LiteLLM for provider calls.** Writing your own adapters for four providers is a week of work that demonstrates nothing. Spend that week on the judge layer.
- **Cache keyed on content hash.** `hash(prompt + input + model + params)` — reruns cost nothing, which makes both your demo and your own iteration free.
- **Graders as plugins.** A uniform interface returning score, verdict and reason means adding a grader is one file, and users can contribute them.
- **Postgres only.** No vector store, no separate analytics DB. `pgvector` covers embedding similarity if you add a reference-based grader.

---

## Data model

One decision drives the whole schema: generation and grading are separate rows. Model calls are expensive, grader calls are cheap, so you must be able to re-grade stored outputs with a new grader without paying to regenerate them.

| Table | Holds | Key point |
| --- | --- | --- |
| `project` | A user's app under test | Owns API keys and default model |
| `prompt_version` | Prompt template text, params, content hash | Immutable; never updated in place |
| `suite` / `case` | Test inputs, reference output, per-case grader config | A case can carry its own assertions |
| `run` | One execution: suite + prompt_version + model + timestamp | Immutable snapshot; the unit you diff |
| `result` | Raw model output per case, tokens, latency, cost | No score here — that's the point |
| `grade` | Score 0–1, verdict, reason, grader name and version | Many grades per result, re-runnable |
| `human_label` | Your own verdict on a result | The gold set the judge is measured against |
| `cache` | `hash(prompt + input + model + params)` → output | Makes reruns free and demos cheap |

Two consequences worth noticing. Because `run` is immutable, diffing any two runs is a join rather than a recomputation. And because `grade` carries a grader version, you can show how a score moved when you fixed the rubric, not just when the prompt changed.

---

## The hard core: making the judge trustworthy

An eval tool whose scores can't be trusted is worse than no eval tool, because it manufactures false confidence. This section is the project's actual engineering contribution — build it even if the UI stays ugly.

### Reach for the cheapest grader that works

Use an LLM judge last, not first. In order of preference:

1. **Deterministic** — exact or fuzzy match, regex, JSON schema validity, required and forbidden strings, valid tool call with correct arguments, latency and cost thresholds. Free, instant, perfectly reliable.
2. **Reference-based** — embedding similarity or ROUGE against a known-good answer. Cheap, no judgement involved.
3. **LLM judge with a rubric** — only for things the first two genuinely cannot express, like tone, faithfulness to retrieved context, or helpfulness.

A suite where 70% of assertions are deterministic runs fast and never drifts. Make that the default the UI nudges users toward.

### Measure the judge against yourself

Hand-label about 100 outputs pass/fail before you trust any judge. Then compute **Cohen's kappa** between the judge and your labels and display it in the UI beside every judge-based grader.

Kappa below roughly 0.6 means the judge is guessing and the rubric needs rewriting. Showing that number is what separates this from a wrapper — you are evaluating your evaluator and admitting when it fails.

### Control the four known biases

| Bias | What goes wrong | Control |
| --- | --- | --- |
| Position | In pairwise comparison, whichever output comes first wins more | Run both orders, keep only agreeing verdicts |
| Verbosity | Longer answers score higher regardless of quality | Report score-vs-length correlation per grader; flag it above 0.3 |
| Self-preference | A model rates its own output generously | Block judging a model with itself |
| Version leak | Judge told which prompt version produced the output | Blind it — judge sees only input and output |

Also force the judge into structured output: a score, the rubric criterion that failed, and a short quote from the output as evidence. Reasons make failures debuggable, and a judge that can't cite evidence is usually hallucinating its verdict.

Finally, run the judge three times on a sample of cases and report the variance. Temperature zero is not determinism, and users should see the noise floor.

### Never call a two-case difference a regression

This is the feature that makes the project look senior, and it is where the name comes from — the diff of scores, not the raw counts. Because both runs use the same cases, the comparison is paired, so use **McNemar's test** on the pass/fail flip counts, or a bootstrap confidence interval on the mean score difference.

The UI then says "no significant change (p = 0.41)" instead of "−2 cases", and "regression on 4 cases (p = 0.02)" when it matters. Every other tool in this space shows raw counts; showing significance is a small amount of code and a large amount of credibility.

---

## Six weeks to something shippable

Each week ends with something that works end to end. If a week slips, cut scope inside it rather than pushing the whole plan — a CLI-only tool with a trustworthy judge beats a pretty UI with a judge nobody checked.

| Week | Build | Done when |
| --- | --- | --- |
| 1 | Schema, provider adapter via LiteLLM, YAML suite parser, one case against one model, CLI only. Start hand-labelling the gold set now. | `diffscore run suite.yaml` prints per-case pass/fail |
| 2 | Deterministic graders, Redis queue, worker pool, response cache | A 100-case suite runs in parallel; the second run costs nothing |
| 3 | Next.js UI: project list, trigger a run, run detail with per-case input, output and grade | You never need the CLI again |
| 4 | Diff engine and McNemar significance; improved / regressed / unchanged view | Editing a prompt shows a verdict with a p-value |
| 5 | LLM judge with rubrics, labelling screen for the gold set, kappa and bias indicators | The UI tells you how much to trust each judge |
| 6 | Multi-model comparison, cost and latency columns, deploy, README, demo video, blog post | A stranger can run their own suite on the hosted demo |

Week 1's gold set is the item most likely to get postponed, and postponing it is the main way this project fails. Label 20 outputs a day while you build the plumbing.

If you want a week 7, the highest-value addition is a GitHub Action that runs the suite on every pull request and comments the diff. It turns the tool from a dashboard into part of someone's workflow, and it reuses the GitHub integration work you'd planned for the code review bot.

---

## Stack

Everything here is a boring, well-documented default. The interesting work is the judge layer, so no decision in this table should cost you more than an hour.

| Layer | Pick | Why this one |
| --- | --- | --- |
| Language | Python 3.12 | Every eval and stats library you need is here |
| API | FastAPI + Pydantic v2 | You already know it; Pydantic gives you typed grader configs free |
| Database | PostgreSQL 16 | `JSONB` for grader configs and raw outputs; `pgvector` later if you add similarity grading |
| ORM and migrations | SQLAlchemy 2.0 + Alembic | Schema will churn weekly; migrations are not optional |
| Queue | Redis + RQ | Simplest thing that gives you retries and parallelism. Use `arq` instead if you want async workers |
| Model calls | LiteLLM | One interface for every provider, with per-call cost accounting built in |
| Statistics | `statsmodels` (McNemar), `scikit-learn` (Cohen's kappa), `numpy` | Don't hand-roll these — a wrong p-value is worse than no p-value |
| Frontend | Next.js 15 (App Router) + TypeScript | Vercel deploy, and you've shipped React already |
| UI | Tailwind + shadcn/ui | Free competence; a hand-rolled design system is six weeks you don't have |
| Data fetching | TanStack Query | Run status polling is the main UI problem and this solves it |
| Charts | Recharts | Score-over-time and per-grader breakdowns |
| Auth (v1) | A single API key in an env var | Real auth is week 8 work. Clerk or Supabase Auth when you need it |
| Secrets | `cryptography` Fernet for users' provider keys | Encrypt at rest, never log, never return them from the API |
| Local dev | Docker Compose: api, worker, postgres, redis | One `docker compose up` for contributors is worth the setup day |
| Hosting | Vercel (web) + Fly.io or Hetzner VPS (api, worker) | Hetzner CX22 is about ₹400/month and runs everything |
| Monitoring | `structlog` + Sentry free tier | You need to see worker crashes; skip full OpenTelemetry until someone asks |
| Tests | `pytest` + `pytest-asyncio` | An eval tool with no tests is a bad look on a resume |
| CI | GitHub Actions | Also where the week-7 PR-comment feature lives |

Things to deliberately not add: Kafka, Kubernetes, a separate analytics warehouse, a microservice split, GraphQL, or your own vector database. Each one is a week of work that makes the project worse to explain.

---

## Keys, accounts and costs

You need fewer paid accounts than you'd expect, because most development should run against a free or local model and only touch the paid ones when you're testing the multi-provider path.

| Service | Needed for | Cost to you |
| --- | --- | --- |
| Ollama (local) | Day-to-day development — run Llama or Qwen on your own machine | Free, no key |
| Google AI Studio (Gemini) | Default dev model; generous free tier | Free tier, key in 2 minutes |
| Groq | Fast cheap judge calls while iterating on rubrics | Free tier |
| OpenAI | Proving the multi-provider claim | Pay as you go, $5 minimum top-up |
| Anthropic | Same | Pay as you go, $5 minimum |
| Neon or Supabase | Managed Postgres | Free tier is enough |
| Upstash | Managed Redis if you don't self-host | Free tier is enough |
| Vercel | Frontend | Free (hobby) |
| Fly.io or Hetzner | API and worker | ₹400–800/month |
| Sentry | Worker crash visibility | Free tier |
| GitHub | Repo, org handle, Actions | Free |

**An alternative worth considering:** one OpenRouter key gives you every provider behind a single endpoint, so you can skip the individual OpenAI and Anthropic accounts entirely during development. LiteLLM speaks to it natively. The tradeoff is that you learn less about per-provider quirks, which is mild — take the simplicity.

Budget realistically: if caching works from week 2 and you default to Gemini and Groq, the whole six weeks should cost under ₹2,000 in model calls. The expensive mistake is a loop that re-runs a 500-case suite against GPT-class models while you debug the worker. Put the per-run token ceiling in before you put the parallelism in.

### Environment variables

```bash
# Core
DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/diffscore
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=                 # app signing
FERNET_KEY=                 # encrypts users' provider keys at rest
API_KEY=                    # the single v1 auth token

# Model providers (only the ones you actually use)
OPENROUTER_API_KEY=
GEMINI_API_KEY=
GROQ_API_KEY=
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
OLLAMA_BASE_URL=http://localhost:11434

# Guardrails
MAX_TOKENS_PER_RUN=500000
MAX_CASES_ANONYMOUS=25

# Ops
SENTRY_DSN=
PUBLIC_BASE_URL=https://diffscore.space
```

---

## Deployment, cost and ops

Simplest setup that still looks production-grade: Next.js on Vercel pointed at `diffscore.space`, and one small VPS running `docker compose` with api, worker, Postgres, Redis and Caddy behind it. Put the API on `api.diffscore.space` so the frontend and backend can deploy independently. Managed Postgres (Neon or Supabase) if you'd rather not own backups.

Cost is the real operational risk — a public demo of a tool whose job is to make thousands of model calls can empty a card overnight. Four controls, all in v1:

- **Bring your own key.** Users supply their own provider key, encrypted at rest. Your own key powers only the read-only sample project.
- **Hard per-run budget.** Estimate tokens before dispatch, refuse the run above a ceiling, and kill mid-run if actual cost exceeds the estimate by 50%.
- **Cache everything.** Keyed on prompt, input, model and params, so a demo visitor replaying the sample project triggers zero calls.
- **Rate limit anonymous runs** by IP, and cap suite size for unauthenticated users.

Show cost and latency per run in the UI from week 2. It's cheap to add, it's the first thing a real user asks about, and it gives you a second axis to diff on — a prompt that scores the same for half the tokens is a win your tool can prove.

---

## The demo and the bullets

The 90-second video is the deliverable most people will actually consume, so script it around one story:

1. Here's a customer-support prompt and a 60-case suite.
2. I make a small, reasonable-looking edit — adding "be concise".
3. Run. Diffscore reports a regression on 4 cases, p = 0.02, and the judge quotes the outputs where the model dropped the refund policy.
4. The judge itself shows kappa 0.78 against my own labels, so that verdict is worth believing.

Step 4 is the one nobody else's demo has. Make sure it's on screen.

Resume bullets this produces, written to survive a skeptical reader:

- Built Diffscore, an open-source regression testing harness for LLM applications: parallel worker pool executes 500-case suites across four model providers, with content-hash caching reducing rerun cost to zero.
- Designed its judge reliability layer — Cohen's kappa against a 100-item human-labelled gold set, position and verbosity bias controls, and McNemar paired significance testing — so prompt changes are reported as statistically significant rather than as raw pass counts.
- Used it on a production RAG chatbot's prompts, surfacing N silent regressions that manual spot-checking had missed.

Fill in that last N with a real number once you've dogfooded it. A concrete count of bugs found is the most persuasive line on the whole resume.

---

## Traps and deliberate cuts

The failure mode for this project is scope, not difficulty. Langfuse, Braintrust and Promptfoo all exist, and trying to match their surface area will sink you. Your position is narrow and defensible: pre-deploy regression tests with trustworthy scoring. Write that sentence in the README and cut anything that doesn't serve it.

Don't build:

- A prompt playground or IDE. Every LLM tool has one, it's where the time goes, and it isn't your differentiator.
- Production request tracing. That's the observability category and a much larger build.
- Team accounts, roles or billing in v1. A single user with an API key is enough.
- Adapters for twelve providers. LiteLLM gives you breadth free; test three properly and say so.
- Your own vector store, your own queue, or anything else that has a boring correct answer.

Four specific traps:

- **Postponing the gold set.** Without human labels you cannot know your judge works, and the judge reliability layer is the whole project. Week 1.
- **Seeded demo data.** Reviewers can smell a tool that has never met real inputs. Your own Bloort and Meetignite prompts are the fix.
- **YAML-only input.** Developers tolerate it; nobody else will try your tool. Add CSV upload in week 3.
- **Scoring generation and grading together.** If a grade can only exist at generation time, every rubric fix costs a full rerun and you'll stop fixing rubrics. The schema already prevents this — don't shortcut it under deadline.

One honest caveat: this project is weaker than a consumer app at the "helps everyday users" test. Its users are developers. If you want a portfolio that shows both range and depth, pair this with a consumer-facing build later — but ship this one first, because it's the one that changes the kind of interview you get.

---

## What else, beyond the code

These are the items that decide whether the project reads as finished, and they're the ones usually left until there's no time left.

- [ ] **Claim the remaining handles.** `diffscore` on PyPI and npm, and the GitHub org. The domain is registered.
- [ ] **Real test cases to build the gold set from.** Pull actual prompts and inputs from Bloort.ai or Meetignite. Invented cases produce an invented judge.
- [ ] **100 hand-labelled outputs.** The single highest-value non-code asset. Twenty a day during week 1.
- [x] **A licence.** MIT, with the brand assets carved out in `TRADEMARK.md`. The category
      splits MIT (promptfoo) and Apache-2.0 (deepeval, opik); the restrictive ones (Langfuse,
      Phoenix/ELv2) are venture-backed firms protecting a hosted product, which this is not.
- [ ] **A README that opens with the positioning sentence.** "Pre-deploy regression tests for LLM prompts, with scoring you can verify." Then a screenshot of a diff with a p-value, then install in three lines.
- [ ] **A 90-second demo video.** Loom or OBS. More people will watch this than will clone the repo.
- [ ] **The judge calibration blog post.** Your own kappa numbers, before and after fixing the rubric.
- [ ] **A terms page.** You'd be holding other people's provider keys. Say how they're stored and that you don't log prompt content.

One security item that isn't optional: users' API keys get encrypted with a key held in the environment, never written to logs, never echoed back by any endpoint, and scrubbed from Sentry payloads. A portfolio project that leaks keys is worse than no portfolio project, and reviewers do check this.
