# Diffscore — Phase Roadmap

How to build it, in order, with a gate at the end of each phase.

**diffscore.space** · ~65 hours · Nov 7, 2026 · Tej Hagargi

> Companion to `SPEC.md`. The spec says *what* and *why*; this file says *in what order*.

---

## The shape of it

```
   WHAT YOU BUILD                              GATE TO PASS
   ─────────────────────────────────────       ──────────────────────────────

   Phase 0 · Foundations          3h     ──►   compose up + one model call
        │
        ▼
   Phase 1 · Core loop           15h     ──►   50 cases pass/fail, rerun free
        │
        ▼
   Phase 2 · The verdict         12h     ──►   terminal prints a p-value
        │
        ▼
 ✦ Phase 3 · Judge + calibration 14h     ──►   kappa ≥ 0.6 printed
        │
        ▼
   Phase 4 · Make it visible     16h     ──►   a diff in the browser
        │
        ▼
   Phase 5 · Ship it              8h     ──►   video + README live

   ✦ = the phase that makes this project worth more than a tutorial
```

**The ordering is the whole trick.** Phases 0–3 have no user interface. Everything runs in the terminal, which keeps React, deployment, queues and state management off the critical path until the engine is proven. At the end of Phase 3 — about 44 hours in — you can already answer every interview question this project exists to answer. Phase 4 only makes that visible to other people.

Don't start a phase until its gate passes. A half-finished diff engine plus a half-finished UI is a project you abandon.

---

## Phase 0 · Foundations — 3 hours

**Goal:** an empty project that boots, migrates and can reach a model.

- [ ] `uv init diffscore`, MIT licence, `ruff` + `mypy` configured
- [ ] `docker-compose.yml` with `postgres:16` and `redis:7` only
- [ ] SQLAlchemy models: `project`, `prompt_version`, `suite`, `case`, `run`, `result`, `grade`, `human_label`, `cache`
- [ ] `alembic init`, first migration, `alembic upgrade head`
- [ ] `.env.example` with every variable from the spec
- [ ] LiteLLM smoke test: one call to Gemini's free tier, printed to stdout
- [ ] Claim `diffscore` on PyPI and npm, and the GitHub org

**Gate:** `docker compose up` and `alembic upgrade head` both succeed, and one model call returns text.

**Resist:** designing the grader plugin interface before you have two graders. You'll get it wrong from imagination and right from examples.

---

## Phase 1 · Core loop — 15 hours

**Goal:** a CLI that runs a suite and tells you what passed.

- [ ] Suite schema in Pydantic: name, prompt (inline or file), model, `cases[]` with `input`, `expect`, `graders`
- [ ] YAML loader with useful validation errors — name the case and the field, not just "ValidationError"
- [ ] Runner: for each case → cache lookup → LiteLLM call → persist `result` with tokens, latency, cost
- [ ] Content-hash cache: `sha256(prompt + input + model + params)` → output
- [ ] Deterministic graders: `equals`, `contains`, `not_contains`, `regex`, `json_schema`, `max_latency_ms`, `max_cost`
- [ ] Grader registry — a dict of name → callable returning `Grade(score, verdict, reason)`
- [ ] Typer CLI: `diffscore run <suite.yaml>`, `diffscore runs`, `diffscore show <run_id>`, Rich tables
- [ ] Tests: every grader unit-tested against a **fake model function**, so the suite runs offline with no API key

**Gate:** a 50-case suite runs end to end and prints per-case pass/fail. Run it a second time and watch zero API calls happen.

**Resist:** parallelism and the queue. Sequential is fine for 50 cases and you'll add RQ in Phase 4 when the API needs it anyway.

---

## Phase 2 · The verdict — 12 hours

**Goal:** the thing the product is named after.

- [ ] Baseline pointer per suite, plus `--baseline <run_id>` to override
- [ ] Diff engine: join two runs on `case_id`, classify each as improved / regressed / unchanged / new
- [ ] McNemar's test via `statsmodels.stats.contingency_tables.mcnemar` on the pass→fail and fail→pass counts
- [ ] Bootstrap confidence interval on the mean score delta, for non-binary graders
- [ ] `diffscore diff <runA> <runB>` — verdict banner, then only the changed cases
- [ ] Exit code 1 on a *significant* regression, 0 otherwise — this is what makes it CI-usable
- [ ] A GitHub Actions snippet in the README that uses that exit code

**Gate:** change a prompt, rerun, and the terminal prints something like `regression on 4 cases (p = 0.02)` with a non-zero exit code. An insignificant change must print `no significant change (p = 0.41)` and exit 0.

**Resist:** showing raw counts as the headline. The count is the detail; the verdict is the headline. Getting this backwards is the single most common mistake in this category.

---

## Phase 3 · Judge and calibration — 14 hours ✦

**Goal:** a judge whose verdicts you can defend. This is the differentiator — if you only finish three phases, finish these.

- [ ] Rubric schema: criteria with names and descriptions
- [ ] Judge grader with structured output: `score`, `failed_criterion`, `evidence` (a quote from the output)
- [ ] Blinding — the judge prompt contains input and output only, never the prompt version or model name
- [ ] `diffscore label <run_id>` — a terminal loop showing one output at a time, recording pass/fail into `human_label`
- [ ] `diffscore calibrate` — `sklearn.metrics.cohen_kappa_score` of judge vs human, printed per grader
- [ ] Position bias: pairwise mode runs both orders and keeps only agreeing verdicts
- [ ] Verbosity check: Pearson correlation of score vs output length, flagged above 0.3
- [ ] Self-preference block: refuse to judge model X with model X
- [ ] Variance: judge 3× on a 20-case sample, report the spread

**Gate:** `diffscore calibrate` prints a kappa of 0.6 or better, plus the three bias indicators. If kappa is below 0.6, the rubric is wrong — rewrite it and rerun. That loop *is* the phase.

**Resist:** trusting a judge you haven't calibrated, even temporarily. Every number downstream inherits its error.

---

## Phase 4 · Make it visible — 16 hours

**Goal:** other people can see it without a terminal.

- [ ] FastAPI wrapping the **same service functions** the CLI calls — no business logic in the route handlers
- [ ] RQ worker and Redis, one job per case, with a progress endpoint
- [ ] Next.js: runs list → run detail (per-case input, output, grades) → diff view with the verdict banner on top
- [ ] TanStack Query polling for in-flight runs
- [ ] Encrypt provider keys with Fernet; scrub them from logs and Sentry
- [ ] Deploy: Vercel on `diffscore.space`, API and worker on `api.diffscore.space`
- [ ] Rate limit anonymous runs, cap suite size, enforce `MAX_TOKENS_PER_RUN`

**Gate:** someone who has never seen the project opens diffscore.space and understands a diff without you narrating.

**Resist:** polishing the UI. shadcn defaults are good enough. The kappa badge next to a grader is worth more than any amount of spacing work.

---

## Phase 5 · Ship it — 8 hours

**Goal:** the artifacts people actually consume.

- [ ] Dogfood on Bloort.ai's real RAG prompts; **write down how many regressions it caught**
- [ ] README: positioning sentence, screenshot of a diff with a p-value, install in three lines
- [ ] 90-second demo video following the four-beat script in `SPEC.md`
- [ ] Blog post on judge calibration with your own before/after kappa numbers
- [ ] `pip install diffscore` works from a clean machine

**Gate:** the video is live, the README is live, and a stranger can install it.

---

## Running alongside: the gold set

This is not a phase. Starting the night you finish Phase 1, **label 20 outputs a day.** By the time Phase 3 needs 100 human labels they already exist, and the phase costs 14 hours instead of 30.

It is the most postponed item in the plan and the most expensive to postpone, because without it Phase 3 cannot start at all.

---

## Suggested schedule

Evenings of roughly 2 hours plus one longer weekend session.

| Week | Phases | Hours | You can honestly say |
| --- | --- | --- | --- |
| 1 | 0 and most of 1 | ~14 | "I have a prompt test runner" |
| 2 | Finish 1, all of 2 | ~16 | "It tells me if a change is statistically significant" |
| 3 | Phase 3 | ~14 | "My judge agrees with me 78% of the time, and I can prove it" |
| 4 | Phase 4 | ~16 | "It's deployed and other people can use it" |
| 5 | Phase 5 | ~8 | "Here's the demo and the write-up" |

Full-time, the same work is about two weeks.

---

## If time runs short, cut in this order

1. **Multi-model comparison.** One provider proves the architecture, and LiteLLM makes adding more a config change you can demo live.
2. **The hosted demo.** A local run in the video is nearly as persuasive, and dropping it removes deployment, rate limiting and the cost ceiling from the schedule.
3. **CSV upload.** YAML-only is fine for a portfolio piece.
4. **Cost and latency columns.** Nice, not load-bearing.

**Never cut Phase 3, or the significance test in Phase 2.** Those two are the entire reason this beats a weekend tutorial. A reviewer who sees neither is looking at another prompt runner, and there are already three of those on PyPI.

---

## Definition of done

The project is finished when all four of these are true:

- `pip install diffscore && diffscore run examples/support.yaml` works on a machine that has never seen the repo
- The README shows a diff with a p-value and a kappa score in the same screenshot
- You can state, from memory, the kappa of your own judge and what you changed to raise it
- A number replaces the N in "surfaced N silent regressions" on your resume
