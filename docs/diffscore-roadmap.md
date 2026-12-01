# Diffscore — Phase Roadmap

How to build it, in order, with a gate at the end of each phase.

**diffscore.space** · ~71 hours · Nov 7, 2026 · Tej Hagargi

> Companion to `SPEC.md`. The spec says *what* and *why*; this file says *in what order*.

---

## The shape of it

```
   WHAT YOU BUILD                              GATE TO PASS
   ─────────────────────────────────────       ──────────────────────────────

   Phase 0 · The face             8h     ──►   landing page live on the domain
        │
        ▼
   Phase 1 · Foundations          3h     ──►   compose up + one model call
        │
        ▼
   Phase 2 · Core loop           15h     ──►   50 cases pass/fail, rerun free
        │
        ▼
   Phase 3 · The verdict         12h     ──►   terminal prints a p-value
        │
        ▼
 ✦ Phase 4 · Judge + calibration 14h     ──►   kappa ≥ 0.6 printed
        │
        ▼
   Phase 5 · Make it visible     11h     ──►   a diff in the browser
        │
        ▼
   Phase 6 · Ship it              8h     ──►   video + README live

   ✦ = the phase that makes this project worth more than a tutorial
```

**The ordering is the whole trick.** Phase 0 builds the marketing front and the web workspace, then stops. Phases 1–4 have no new user interface at all — everything runs in the terminal, which keeps React, deployment, queues and state management off the critical path while the engine is proven. At the end of Phase 4 — about 52 hours in — you can already answer every interview question this project exists to answer. Phase 5 only makes that visible to other people.

Don't start a phase until its gate passes. A half-finished diff engine plus a half-finished UI is a project you abandon.

**Why the landing page comes first, against the usual advice.** Three reasons, and they only hold if the phase stays boxed at 8 hours:

1. The Next.js, Tailwind and shadcn scaffold has to exist sometime. Building it once, up front, against a page with no live data is the cheapest time to get the token layer, theming and component conventions right. Phase 5 then writes screens instead of setting up a toolchain.
2. The landing page forces the positioning sentence to be final before any code depends on it. If "pre-deploy regression tests for LLM prompts, with scoring you can verify" cannot be made to look convincing on a page, that is worth knowing in hour 3 rather than hour 60.
3. It is the one artifact that can be shared while the rest is still a terminal program.

**The trap this creates:** the landing page is the most fun part of the project and has no gate that can fail objectively, so it is the easiest place to lose a week. The page shows a *mocked* diff and a *mocked* kappa until Phase 5 wires real data. The moment you catch yourself adjusting spacing instead of shipping, the phase is over.

---

## Phase 0 · The face — 8 hours

**Goal:** the front door, and a web workspace the rest of the project can build on.

- [x] `create-next-app` into `web/` — TypeScript, App Router, Tailwind v4, ESLint
- [x] `shadcn init` (radix base, nova preset), then add only what the page uses: `button`, `card`, `badge`, `table`, `separator`, `accordion`, `tooltip`
- [x] Token layer in `globals.css` from `docs/ui-design-language.md` — Geist greys, `.dark`, `.invert-theme`
- [x] Inter + JetBrains Mono via `next/font`, self-hosted
- [x] Landing page: hero, the three-step workflow, the significance section, the judge-trust section, the grader ladder, install, non-goals, footer
- [x] The two mocked artifacts that carry the page: a run-diff table with a p-value verdict banner, and a grader trust card showing kappa with bias indicators. **Marked as sample data.**
- [x] Dark mode working in both directions — system preference and explicit toggle
- [x] Structural responsive work: `max()` gutters, flex/grid wrapping, every wide table and code block in its own `overflow-x-auto`, visible focus rings, `prefers-reduced-motion` honoured
- [ ] **Look at it on a real phone and in both themes.** The structure is right; the judgement calls are not verified until someone has seen them
- [ ] Deploy to Vercel on `diffscore.space`
- [ ] Claim `diffscore` on PyPI and npm, and the GitHub org, while you are in account-admin mode anyway

**Gate:** `diffscore.space` loads, reads correctly on a phone, and a developer who has never heard of the project can say what it does after ten seconds on the page.

**Resist:** building any app screen. No runs list, no project page, no auth, no API calls. This phase ends at the marketing page and the component conventions. Every real screen is Phase 5, where there is data to put in it.

**Also resist:** making the mocked numbers flattering. Use `kappa 0.78` and `p = 0.02` — the real figures from the spec's demo script. Inventing `0.95` on the landing page and shipping `0.61` in the product is the one credibility mistake this project cannot afford.

---

## Phase 1 · Foundations — 3 hours

**Goal:** an empty backend that boots, migrates and can reach a model.

- [x] `uv init`, MIT licence, `ruff` + `mypy` configured
- [x] `docker-compose.yml` with `postgres:16` and `redis:7` only
- [x] SQLAlchemy models: `project`, `prompt_version`, `suite`, `case`, `run`, `result`, `grade`, `human_label`, `cache`
- [x] `alembic init`, first migration, `alembic upgrade head`
- [x] `.env.example` with every variable from the spec
- [x] LiteLLM smoke test: one call to Gemini's free tier, printed to stdout

**Gate:** `docker compose up` and `alembic upgrade head` both succeed, and one model call returns text.

**Resist:** designing the grader plugin interface before you have two graders. You'll get it wrong from imagination and right from examples.

---

## Phase 2 · Core loop — 15 hours

**Goal:** a CLI that runs a suite and tells you what passed.

- [x] Suite schema in Pydantic: name, prompt (inline or file), model, `cases[]` with `input`, `expect`, `graders`
- [x] YAML loader with useful validation errors — name the case and the field, not just "ValidationError"
- [x] Runner: for each case → cache lookup → LiteLLM call → persist `result` with tokens, latency, cost
- [x] Content-hash cache: `sha256(prompt + input + model + params)` → output
- [x] Deterministic graders: `equals`, `contains`, `not_contains`, `regex`, `json_schema`, `max_latency_ms`, `max_cost`
- [x] Grader registry — a dict of name → callable returning `Grade(score, verdict, reason)`
- [x] Typer CLI: `diffscore run <suite.yaml>`, `diffscore runs`, `diffscore show <run_id>`, Rich tables
- [x] Tests: every grader unit-tested against a **fake model function**, so the suite runs offline with no API key

**Gate:** a 50-case suite runs end to end and prints per-case pass/fail. Run it a second time and watch zero API calls happen.

**Resist:** parallelism and the queue. Sequential is fine for 50 cases and you'll add RQ in Phase 5 when the API needs it anyway.

---

## Phase 3 · The verdict — 12 hours

**Goal:** the thing the product is named after.

- [x] Baseline pointer per suite, plus `--baseline <run_id>` to override
- [x] Diff engine: join two runs on `case_id`, classify each as improved / regressed / unchanged / new
- [x] McNemar's test via `statsmodels.stats.contingency_tables.mcnemar` on the pass→fail and fail→pass counts
- [x] Bootstrap confidence interval on the mean score delta, for non-binary graders
- [x] `diffscore diff <runA> <runB>` — verdict banner, then only the changed cases
- [x] Exit code 1 on a *significant* regression, 0 otherwise — this is what makes it CI-usable
- [x] A GitHub Actions snippet in the README that uses that exit code

**Gate:** change a prompt, rerun, and the terminal prints something like `regression on 4 cases (p = 0.02)` with a non-zero exit code. An insignificant change must print `no significant change (p = 0.41)` and exit 0.

**Resist:** showing raw counts as the headline. The count is the detail; the verdict is the headline. Getting this backwards is the single most common mistake in this category.

---

## Phase 4 · Judge and calibration — 14 hours ✦

**Goal:** a judge whose verdicts you can defend. This is the differentiator — if you only finish four phases, finish these.

- [x] Rubric schema: criteria with names and descriptions
- [x] Judge grader with structured output: `score`, `failed_criterion`, `evidence` (a quote from the output)
- [x] Blinding — the judge prompt contains input and output only, never the prompt version or model name
- [x] `diffscore label <run_id>` — a terminal loop showing one output at a time, recording pass/fail into `human_label`
- [x] `diffscore calibrate` — `sklearn.metrics.cohen_kappa_score` of judge vs human, printed per grader
- [x] Position bias: pairwise mode runs both orders and keeps only agreeing verdicts
- [x] Verbosity check: Pearson correlation of score vs output length, flagged above 0.3
- [x] Self-preference block: refuse to judge model X with model X
- [x] Variance: judge 3× on a 20-case sample, report the spread

> **Status (2026-12-01):** all tooling built, including `calibrate --disagreements` and saved calibration results for the Phase 5 trust card. The gate itself waits on a hand-labelled gold set.

**Gate:** `diffscore calibrate` prints a kappa of 0.6 or better, plus the three bias indicators. If kappa is below 0.6, the rubric is wrong — rewrite it and rerun. That loop *is* the phase.

**Resist:** trusting a judge you haven't calibrated, even temporarily. Every number downstream inherits its error.

**When this phase lands, go back and fix the landing page.** Replace the mocked kappa and p-value from Phase 0 with your real measured numbers, and say in the copy that they are yours. A landing page quoting its own product's real calibration is a thing no competitor has.

---

## Phase 5 · Make it visible — 11 hours

**Goal:** other people can operate it without a terminal. The scaffold and the component conventions already exist from Phase 0, so this phase is screens and data only.

- [x] FastAPI wrapping the **same service functions** the CLI calls — no business logic in the route handlers
- [x] RQ worker and Redis, one job per case, with a progress endpoint
- [x] Screens in the existing `web/` app: runs list → run detail (per-case input, output, grades) → diff view with the verdict banner on top
- [x] The run-diff table and grader trust card from the landing page, promoted to real components fed by the API
- [x] TanStack Query polling for in-flight runs
- [x] Encrypt provider keys with Fernet; scrub them from logs and Sentry
- [ ] Deploy the API and worker on `api.diffscore.space`
- [x] Rate limit anonymous runs, cap suite size, enforce `MAX_TOKENS_PER_RUN`

> **Status (2026-12-01):** built and tested locally (API + worker in Docker, screens checked in a browser). Deploying to `api.diffscore.space` needs a server, which is the remaining item.

**Gate:** someone who has never seen the project opens diffscore.space, runs the sample suite, and understands the diff without you narrating.

**Resist:** redesigning. The token layer was settled in Phase 0 and the shadcn defaults on top of it are good enough. The kappa badge next to a grader is worth more than any amount of spacing work.

---

## Phase 6 · Ship it — 8 hours

**Goal:** the artifacts people actually consume.

- [ ] Dogfood on Bloort.ai's real RAG prompts; **write down how many regressions it caught**
- [ ] README: positioning sentence, screenshot of a diff with a p-value, install in three lines
- [ ] 90-second demo video following the four-beat script in `SPEC.md`
- [ ] Blog post on judge calibration with your own before/after kappa numbers
- [ ] `pip install diffscore` works from a clean machine
  > 2026-12-01: works from the built wheel in a clean venv (init → run → diff, SQLite, no Docker). Live once the first GitHub Release publishes to PyPI; see RELEASING.md.

**Gate:** the video is live, the README is live, and a stranger can install it.

---

## Running alongside: the gold set

This is not a phase. Starting the night you finish Phase 2, **label 20 outputs a day.** By the time Phase 4 needs 100 human labels they already exist, and the phase costs 14 hours instead of 30.

It is the most postponed item in the plan and the most expensive to postpone, because without it Phase 4 cannot start at all.

---

## Suggested schedule

Evenings of roughly 2 hours plus one longer weekend session.

| Week | Phases | Hours | You can honestly say |
| --- | --- | --- | --- |
| 1 | 0, and 1 | ~11 | "It has a front door and the backend boots" |
| 2 | Phase 2 | ~15 | "I have a prompt test runner" |
| 3 | Phase 3 | ~12 | "It tells me if a change is statistically significant" |
| 4 | Phase 4 | ~14 | "My judge agrees with me 78% of the time, and I can prove it" |
| 5 | Phase 5 | ~11 | "It's deployed and other people can use it" |
| 6 | Phase 6 | ~8 | "Here's the demo and the write-up" |

Full-time, the same work is about two weeks.

---

## If time runs short, cut in this order

1. **Multi-model comparison.** One provider proves the architecture, and LiteLLM makes adding more a config change you can demo live.
2. **The hosted app.** The landing page stays up either way; a local run in the video is nearly as persuasive, and dropping the hosted app removes the worker deployment, rate limiting and the cost ceiling from the schedule.
3. **CSV upload.** YAML-only is fine for a portfolio piece.
4. **Cost and latency columns.** Nice, not load-bearing.

**Never cut Phase 4, or the significance test in Phase 3.** Those two are the entire reason this beats a weekend tutorial. A reviewer who sees neither is looking at another prompt runner, and there are already three of those on PyPI.

Phase 0 is cuttable in principle, but not after it has started — a half-built landing page on the domain is worse than no domain.

---

## Definition of done

The project is finished when all five of these are true:

- `pip install diffscore && diffscore run examples/support.yaml` works on a machine that has never seen the repo
- The README shows a diff with a p-value and a kappa score in the same screenshot
- `diffscore.space` quotes your own real kappa, not the Phase 0 placeholder
- You can state, from memory, the kappa of your own judge and what you changed to raise it
- A number replaces the N in "surfaced N silent regressions" on your resume
