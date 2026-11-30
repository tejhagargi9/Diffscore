<picture>
  <source media="(prefers-color-scheme: dark)" srcset="web/public/logo/lockup-dark@2x.png">
  <img src="web/public/logo/lockup-light@2x.png" alt="Diffscore" width="280">
</picture>

**Pre-deploy regression tests for LLM prompts, with scoring you can verify.**

[diffscore.space](https://diffscore.space) · Python 3.12 · FastAPI · Next.js 15

> **Status: pre-alpha.** Phases 0–2 are in: the landing page, the backend
> foundations, and a CLI that runs a suite with cached model calls and
> deterministic graders. The diff with a p-value (Phase 3) and the calibrated
> judge (Phase 4) are next — see the [roadmap](docs/diffscore-roadmap.md).

---

## The problem

You ship an LLM feature. You tweak the system prompt, swap a model, change the
chunk size — and you verify it by eyeballing three examples in a playground. You
have no idea what broke everywhere else.

Diffscore answers one question: **did my prompt change make this better or worse?**

## The workflow

1. **Define a suite** — inputs plus what good looks like, as a CSV upload or a YAML file.
2. **Run it** against a prompt version and a model.
3. **Read the diff** against the previous run — which cases improved, which regressed, and why.

If you can do those three steps in under five minutes with your own API key, the
product works.

**Not in v1:** no prompt playground, no production request tracing, no
fine-tuning, no team accounts.

## How it's put together

Grading is a separate stage from generation, so fixing a rubric costs no model calls.

```
  Web UI  ──►  API (FastAPI)  ──►  Workers (Redis/RQ)  ◄──►  Model providers
                    │                     │                   (via LiteLLM)
                    │                     ▼
                    │                 Graders — deterministic, then LLM judge
                    │                     │
                    ▼                     ▼
               Postgres  ◄──  Aggregator — diff vs baseline, p-value
```

Four decisions carry the design:

- **One job per case, not per run.** A 500-case suite that dies at case 400
  resumes from 400 — and you get a real progress bar.
- **Generation and grading are separate rows.** Model calls are expensive,
  grader calls are cheap, so stored outputs can be re-graded with a new rubric
  for free.
- **Cache keyed on content hash** — `hash(prompt + input + model + params)`.
  Reruns cost nothing.
- **Graders are plugins.** A uniform `score / verdict / reason` interface means
  adding one is a single file.

The interesting work is the judge layer: measuring the judge against your own
labels (Cohen's kappa against a gold set), controlling for position, verbosity,
self-preference and version-leak bias, and never calling a two-case difference a
regression without a p-value.

## Stack

| Layer | Pick |
| --- | --- |
| API | FastAPI + Pydantic v2, Python 3.12 |
| Database | PostgreSQL 16 (`JSONB`), SQLAlchemy 2.0 + Alembic |
| Queue | Redis + RQ |
| Model calls | LiteLLM |
| Statistics | `statsmodels`, `scikit-learn`, `numpy` |
| Web | Next.js 15 App Router, TypeScript, Tailwind + shadcn/ui, TanStack Query |
| Local dev | Docker Compose — api, worker, postgres, redis |
| Hosting | Vercel (web) + Fly.io or a Hetzner VPS (api, worker) |

Deliberately absent: Kafka, Kubernetes, GraphQL, a microservice split, a
separate vector database.

## Roadmap

~71 hours across seven phases, each with a gate to pass.

| Phase | | Hours |
| --- | --- | --- |
| 0 | The face | 8 |
| 1 | Foundations | 3 |
| 2 | Core loop | 15 |
| 3 | The verdict | 12 |
| 4 | Judge and calibration ✦ | 14 |
| 5 | Make it visible | 11 |
| 6 | Ship it | 8 |

Phase 4 is the one that matters.

## Docs

- [`docs/diffscore-build-spec.md`](docs/diffscore-build-spec.md) — what and why:
  architecture, data model, the judge layer, stack, costs, traps.
- [`docs/diffscore-roadmap.md`](docs/diffscore-roadmap.md) — in what order, with
  a gate at the end of each phase.
- [`brand/README.md`](brand/README.md) — brand kit: palette, typeface, what to
  use where, and the rules worth keeping.

## Getting started

Needs Python 3.12+, [uv](https://docs.astral.sh/uv/) and Docker.

```bash
cp .env.example .env            # then add at least one provider key, e.g. GEMINI_API_KEY
docker compose up -d            # postgres 16 + redis 7
uv sync
uv run alembic upgrade head     # create the schema
uv run diffscore dbcheck        # confirm the database is reachable
uv run diffscore smoke          # one model call through LiteLLM

uv run diffscore run examples/support.yaml --rpm 14   # 50 cases; rerun it and it's free
uv run diffscore runs                                 # recent runs
uv run diffscore show <run-id> --failed --outputs     # what failed and why
```

`--rpm 14` (or `MODEL_RPM=14` in `.env`) keeps under Gemini's free-tier limit
of 15 requests a minute. `--model` swaps in any LiteLLM model string.

A suite is a YAML file: a prompt, a model, and cases with graders.
[`examples/support.yaml`](examples/support.yaml) shows every option;
`diffscore validate <file>` checks one without running it. Graders available
now: `equals`, `contains`, `not_contains`, `regex`, `json_schema`,
`max_latency_ms`, `max_cost`.

Development checks:

```bash
uv run pytest && uv run ruff check . && uv run mypy
```

The landing page lives in [`web/`](web/README.md).

## License

[MIT](LICENSE). Use it, fork it, ship it in a closed product — no conditions
beyond keeping the copyright notice.

The name and the brand assets are not covered by that licence; see
[TRADEMARK.md](TRADEMARK.md). Short version: use the mark to refer to this
project freely, give a fork its own name.
