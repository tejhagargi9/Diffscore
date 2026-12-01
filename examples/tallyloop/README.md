# Tallyloop evals

Regression tests for two AI features of Tallyloop, a (fictional) invoicing and
expense SaaS. Run them with Diffscore before shipping any prompt or model change.

| Suite | Feature | What it checks |
| --- | --- | --- |
| `help-assistant.yaml` | In-app help assistant (RAG over the help center) | 25 questions with imperfect search results: outdated articles, irrelevant hits, a tampered article, unanswerable questions, plan-gated features. Regex checks plus an LLM judge for grounding, relevance and safety. |
| `ticket-triage.yaml` | Support-ticket router | 24 tickets in, routing JSON out: category, priority, needs_human. Includes a Spanish ticket, a vague one and a prompt injection. |

Prompts under test live in `prompts/`. Edit them, rerun, and read the verdict.

## Run

From the repo root (it holds the API key in `.env`), with Docker running:

```powershell
# from the repo root
.venv\Scripts\activate

diffscore run examples/tallyloop/ticket-triage.yaml --rpm 14
diffscore run examples/tallyloop/help-assistant.yaml --rpm 14
diffscore show <run-id> --failed --outputs
```

The first run of each suite becomes its baseline. After a prompt edit, the
same command prints the verdict: `regression on N cases (p = ...)` or
`no significant change`.

## Trusting the help assistant's judge

```powershell
diffscore label <help-run-id>
diffscore calibrate examples/tallyloop/help-assistant.yaml
```

Kappa of 0.6 or more against your own labels means the judge's verdicts are worth believing.
