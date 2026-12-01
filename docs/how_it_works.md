
# How Diffscore works

A plain-language guide for developers new to LLM evaluation.

## The problem

Your chatbot is controlled by a **prompt**. When you change one line of it,
did the bot get better or worse everywhere else? Checking three examples by
hand doesn't tell you.

**Diffscore is unit testing for prompts.** You write test cases once. After
every prompt or model change, Diffscore reruns them all and tells you whether
the change made things better, worse, or no real difference, with statistics
to back it up.


## The flow, end to end

```
 suite.yaml ──► diffscore run ──► AI model ──► graders ──► database ──► diff vs baseline
 (your tests)                     (answers)    (checks)    (history)    (verdict + p-value)
```

1. You write a **suite**: a prompt plus test cases.
2. `diffscore run` sends each case to the AI model.
3. **Graders** check each answer and mark it pass or fail.
4. Everything is saved in the **database**.
5. The run is compared with the **baseline** (your last good run), and you get
   a **verdict** with a **p-value**.
6. If an **LLM judge** does the grading, you **label** some answers yourself
   and **calibrate** the judge to see whether it can be trusted.

## Glossary

### Suite

A YAML file holding a test set: the prompt under test, the model, and a list of
cases. Like a test file in pytest or Jest.

### Case

One test: an `id`, an `input` (what the user asks), and optionally an `expect`
(a reference answer). Like one test function.

### Prompt / prompt version

The instructions that control the bot's behaviour. Every distinct prompt text
is saved as a new **prompt version**, so you can always see which prompt
produced which run.

### Model

The AI that answers, e.g. `gemini/gemini-3.5-flash-lite`. Diffscore calls
models through **LiteLLM**, so switching provider means changing this one
string.

### Grader

A check on an answer: the `assert` of prompt testing. Each grader returns a
**score** (0–1), a **verdict** (pass/fail) and a **reason**. A case passes only
if all its graders pass.

| Grader                            | Checks                                        |
| --------------------------------- | --------------------------------------------- |
| `contains` / `not_contains`   | the answer includes, or avoids, some text     |
| `regex`                         | the answer matches a pattern                  |
| `equals`                        | exact match (good for labels like "positive") |
| `json_schema`                   | the answer is valid JSON of the right shape   |
| `max_latency_ms` / `max_cost` | speed and cost limits                         |
| `judge`                         | another AI grades the answer against a rubric |

Graders at the top of the suite apply to **every** case; graders inside a case
apply to that case only.

### Run

One execution of a whole suite, numbered (#1, #2, …). Runs never change once
they finish, so any two can be compared.

### Result vs grade

- **Result:** the AI's raw answer to one case. Expensive, because it costs an AI call.
- **Grade:** one grader's verdict on that answer. Cheap.

They're stored separately, so after fixing a check you can **re-grade saved
answers for free**, without asking the AI again.

### Cache

Before calling the AI, Diffscore makes a fingerprint (a hash) of
`prompt + input + model + settings`. If that exact fingerprint has been answered
before, it reuses the saved answer. Rerunning an unchanged suite therefore costs
**$0** and shows `(cached)`.

### Baseline

The run you treat as "last known good". The first completed run of a suite
becomes its baseline automatically. Move it with `diffscore baseline <run>`.
Every new run is compared against it.

### Diff

The case-by-case comparison of two runs. Each case is labelled:

- **regressed:** passed before, fails now
- **improved:** failed before, passes now
- **unchanged:** same result both times
- **new / removed:** the case exists in only one of the two runs
- **excluded:** errored in one run, so it's left out of the maths

### Verdict

The headline answer to "did my change matter?":

- `regression on 7 cases (p = 0.02)`: it got worse, for real
- `improvement on 5 cases (p = 0.03)`: it got better, for real
- `no significant change (p = 0.41)`: what changed could just be randomness

### p-value

AI models are a bit random, so a few cases can flip by luck. The p-value is
the chance of seeing a result this lopsided **if your change actually did
nothing**.

- **Below 0.05:** very unlikely to be luck, so it's a real change.
- **0.05 or above:** it could be luck, so Diffscore won't call it a regression.

### McNemar's test

The statistical test behind the p-value. It only counts the cases that flipped
(pass→fail vs fail→pass), because the unchanged cases say nothing about the
change. Consequence: **at least 6 cases must flip the same way** before
anything can be significant. Small suites can't prove much, so aim for 20–50
cases.

### Confidence interval (CI)

The likely range of the true change in average score, e.g.
`−0.08 to −0.02`. If the range **includes 0**, "no real change" is still
plausible.

### Exit code

`diffscore run` and `diffscore diff` exit with **1** only on a significant
regression, and **0** otherwise. A CI pipeline (e.g. GitHub Actions) can then
block a bad prompt change automatically.

### Judge (LLM judge)

A **second AI model** that grades answers against a **rubric** (a list of named
criteria such as `grounded` or `polite`). Used for what a regex can't check.
Its safeguards:

- **Blinded:** it never sees the prompt under test or which model answered.
- **Evidence:** it must quote the answer; a quote that isn't really in the
  answer gets flagged.
- **No self-grading:** it refuses to judge answers from its own model.

### Rubric

The judge's checklist. Each criterion has a `name` and a plain-English
`description` of what passing means. Clearer wording makes a more accurate
judge.

### Label

**Your own** pass/fail verdict on an answer. `diffscore label <run>` shows you
each question and answer, never the judge's opinion, and you press `p` (pass),
`f` (fail), `s` (skip) or `q` (quit). Labels are your answer key.

### Gold set

The collection of your labels, ideally 50–100 of them. It's the ground truth
the judge is measured against.

### Calibrate

`diffscore calibrate <suite>` re-runs the judge on every answer you labelled,
compares its verdicts with yours, and reports:

- **Kappa:** agreement corrected for chance. **0.6 or above means trustworthy**;
  below that, the judge is close to guessing and the rubric needs rewriting.
- **Bias checks:**
  - **Verbosity:** does it favour longer answers?
  - **Position:** in a side-by-side comparison, does it favour whichever answer is shown first?
  - **Self-preference:** is it grading its own model?
  - **Variance:** does it change its mind when asked again?
  - **Evidence:** are its quotes real?
- `--disagreements` lists exactly which answers you and the judge disagree on.

The loop: **label → calibrate → rewrite the rubric → calibrate again**. Only
the judge is re-asked, so each round is cheap.

### Cohen's kappa

The agreement score used by calibrate. Raw agreement can look high by luck
(e.g. when most answers pass), so kappa subtracts the agreement you'd expect by
chance. 1.0 means perfect agreement; 0 means no better than chance.

## What happens inside `diffscore run`

1. Read and validate the suite. Typos fail here, before any money is spent.
2. Refuse if the judge is the same model as the one being tested.
3. Save the project, prompt version, suite and cases; open a new run.
4. For each case:
   1. Build the message (prompt + input).
   2. Fingerprint it: if cached, reuse the answer; otherwise call the AI,
      paced to stay under free-tier rate limits.
   3. Save the answer.
   4. Run every grader (judge calls are cached too).
   5. Save the grades and commit, so a crash keeps progress.
   6. Stop early if 5 cases in a row error (e.g. a bad API key).
5. Mark the run finished and record tokens and cost.
6. Print the pass/fail table.
7. Diff against the baseline and print the verdict and the changed cases.
8. Exit 1 on a significant regression, otherwise 0.

## Command cheat-sheet

| Command                                     | What it does                          | Calls the AI?       |
| ------------------------------------------- | ------------------------------------- | ------------------- |
| `diffscore validate <suite>`              | check a suite for mistakes            | no                  |
| `diffscore run <suite>`                   | run, grade, diff against the baseline | only uncached cases |
| `diffscore runs`                          | list recent runs                      | no                  |
| `diffscore show <run> --failed --outputs` | see failures and the actual answers   | no                  |
| `diffscore diff <a> <b>`                  | compare any two runs                  | no                  |
| `diffscore baseline <run>`                | make a run the reference              | no                  |
| `diffscore label <run>`                   | record your own pass/fail labels      | no                  |
| `diffscore calibrate <suite>`             | measure the judge against your labels | judge only          |
| `diffscore smoke`                         | one test call to check your API key   | yes, tiny           |
| `diffscore migrate` / `dbcheck`         | set up or check the database          | no                  |

Useful flags: `--rpm 14` stays under Gemini's free-tier limit; `-q` prints only
the summary; `--model …` tries another model; `--baseline previous` compares
with the last run.

## A worked example (Tallyloop)

- **Suite:** a help bot for a made-up invoicing app. It must answer **only**
  from retrieved help articles (this is called RAG). The test inputs
  deliberately include outdated, irrelevant and tampered articles.
- **Baseline run #21:** 19/25 passed. The diff showed a real bug: when the
  correct answer was "no" (no refunds on monthly plans), the bot said "I
  couldn't find that".
- **Fix:** add to the prompt: *"A 'no' is an answer…"* and rerun.
- **Result:** the diff lists exactly which cases improved or regressed. The
  p-value says whether 25 cases are enough to prove the fix is real; with only
  25 cases, it may not be, and Diffscore says so instead of overclaiming.

## The tools underneath

| Piece          | Tool                                     |
| -------------- | ---------------------------------------- |
| Language       | Python 3.12                              |
| CLI and tables | Typer + Rich                             |
| Suite files    | YAML + Pydantic                          |
| AI calls       | LiteLLM                                  |
| Database       | PostgreSQL (Docker), SQLAlchemy, Alembic |
| Statistics     | statsmodels (McNe                        |
