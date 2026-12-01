"""The LLM judge: a rubric, a blinded prompt, and verdicts that must cite evidence.

Reach for it last. A deterministic grader is free and never drifts; the judge
is for what string matching cannot express (faithfulness, tone, helpfulness),
and it is only worth trusting once `diffscore calibrate` says it agrees with you.

Controls built in here:

- **Blinding.** The judge sees the case input, the output and optional
  reference material. Never the prompt under test, its version, or the model
  that produced the output.
- **Structured output.** A pass/fail per rubric criterion, the criterion that
  failed, and a verbatim quote from the output as evidence. The score is the
  fraction of criteria met, computed here rather than invented by the judge.
- **Evidence check.** A quote that does not appear in the output is flagged:
  a judge that cannot cite is usually hallucinating its verdict.
- **Self-preference.** A model may not judge its own outputs.
- **Position bias.** Pairwise comparisons run in both orders, and only verdicts
  that survive the swap are kept.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from diffscore.config import get_settings
from diffscore.graders import (
    Grade,
    Grader,
    GraderConfigError,
    GraderDeps,
    GraderRuntimeError,
    Output,
    register,
)
from diffscore.llm import CompleteFn, Message

# ------------------------------------------------------------------ config


class Criterion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=r"^[A-Za-z][\w-]{0,39}$")
    description: str = Field(min_length=10)


class JudgeConfig(BaseModel):
    """`judge:` in a suite file."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, pattern=r"^[A-Za-z][\w-]{0,39}$")
    model: str | None = None
    rubric: list[Criterion] = Field(min_length=1, max_length=8)
    # Ground truth the judge may consult, e.g. the policy a support bot must follow.
    # A suite file may give `context_file:` instead; the loader inlines it.
    context: str | None = None
    max_tokens: int = Field(default=2048, ge=256, le=16384)

    @field_validator("rubric")
    @classmethod
    def _unique(cls, rubric: list[Criterion]) -> list[Criterion]:
        names = [c.name for c in rubric]
        dupes = sorted({n for n in names if names.count(n) > 1})
        if dupes:
            raise ValueError(f"rubric criteria must have unique names; repeated: {dupes}")
        return rubric

    def judge_model(self) -> str:
        return self.model or get_settings().judge_model

    def fingerprint(self) -> str:
        """Changes whenever the rubric, context or judge model does: the grader version."""
        blob = json.dumps(
            {**self.model_dump(exclude={"name"}), "model": self.judge_model()}, sort_keys=True
        )
        return hashlib.sha256(blob.encode()).hexdigest()[:8]


def parse_config(arg: Any) -> JudgeConfig:
    if not isinstance(arg, dict):
        raise GraderConfigError("judge needs a mapping with at least a `rubric:` list")
    if "context_file" in arg:
        raise GraderConfigError("context_file is only supported in suite files")
    try:
        return JudgeConfig.model_validate(arg)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        raise GraderConfigError(
            f"judge {where}: {str(first['msg']).removeprefix('Value error, ')}"
        ) from exc


def same_model(a: str, b: str) -> bool:
    """`gemini/gemini-3.5-flash` and `openrouter/google/gemini-3.5-flash` are one model."""
    return a.rsplit("/", 1)[-1].lower() == b.rsplit("/", 1)[-1].lower()


def check_not_self_judging(cfg: JudgeConfig, candidate_model: str) -> None:
    if same_model(cfg.judge_model(), candidate_model):
        raise GraderConfigError(
            f"the judge model ({cfg.judge_model()}) is the model under test; models rate "
            "their own outputs generously. Set `model:` on the judge or JUDGE_MODEL "
            "to a different model."
        )


# ------------------------------------------------------------------ prompts

SYSTEM = (
    "You are a strict, impartial evaluator. You grade one response against a rubric. "
    "Judge only what the response actually says; do not reward length, confidence or "
    "style beyond what the rubric asks. You do not know, and must not guess, which "
    "system or prompt produced the response. Reply with JSON only."
)


def _rubric_lines(cfg: JudgeConfig) -> str:
    return "\n".join(f"- {c.name}: {c.description}" for c in cfg.rubric)


def judge_messages(cfg: JudgeConfig, out: Output) -> list[Message]:
    """The full judge prompt. Contains the input and output, never the prompt under test."""
    parts = [f"## Input\n{out.input or '(none)'}"]
    if cfg.context:
        parts.append(f"## Reference material (ground truth)\n{cfg.context}")
    if out.expect:
        parts.append(f"## Reference answer\n{out.expect}")
    parts.append(f"## Response to grade\n<response>\n{out.text}\n</response>")
    shape = ", ".join(f'"{c.name}": "pass" | "fail"' for c in cfg.rubric)
    parts.append(
        f"## Rubric\n{_rubric_lines(cfg)}\n\n"
        "## Reply\nJSON only, exactly this shape:\n"
        f'{{"criteria": {{{shape}}}, "failed_criterion": "<name of the most serious '
        'failed criterion, or null if all pass>", "evidence": "<a short verbatim quote '
        'copied exactly from the response that supports your verdict>"}'
    )
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n\n".join(parts)}]


def pairwise_messages(cfg: JudgeConfig, input_text: str, first: str, second: str) -> list[Message]:
    parts = [f"## Input\n{input_text or '(none)'}"]
    if cfg.context:
        parts.append(f"## Reference material (ground truth)\n{cfg.context}")
    parts += [
        f"## Response 1\n<response_1>\n{first}\n</response_1>",
        f"## Response 2\n<response_2>\n{second}\n</response_2>",
        f"## Rubric\n{_rubric_lines(cfg)}",
        "## Reply\nWhich response better satisfies the rubric overall? JSON only: "
        '{"better": "1" | "2" | "tie", "reason": "<one sentence>"}',
    ]
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n\n".join(parts)}]


# ------------------------------------------------------------------ parsing


class JudgeReplyError(ValueError):
    """The judge's reply was not the JSON we asked for."""


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def _json_object(raw: str) -> dict[str, Any]:
    text = raw.strip()
    fenced = _FENCE.search(text)
    if fenced:
        text = fenced.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise JudgeReplyError(f"no JSON object in judge reply: {raw[:120]!r}")
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise JudgeReplyError(f"judge reply is not valid JSON ({exc.msg})") from exc
    if not isinstance(data, dict):
        raise JudgeReplyError("judge reply is not a JSON object")
    return data


# Curly quotes -> straight, so a quote copied with "smart" punctuation still matches.
_STRAIGHTEN = str.maketrans({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"'})


def _normalise(text: str) -> str:
    return " ".join(text.translate(_STRAIGHTEN).split()).casefold()


@dataclass(frozen=True)
class JudgeVerdict:
    criteria: dict[str, bool]
    failed_criterion: str | None
    evidence: str
    evidence_found: bool

    @property
    def score(self) -> float:
        return sum(self.criteria.values()) / len(self.criteria)

    @property
    def passed(self) -> bool:
        return all(self.criteria.values())

    def details(self, model: str) -> dict[str, Any]:
        return {
            "judge_model": model,
            "criteria": {k: "pass" if v else "fail" for k, v in self.criteria.items()},
            "failed_criterion": self.failed_criterion,
            "evidence": self.evidence,
            "evidence_found": self.evidence_found,
        }


def parse_verdict(raw: str, cfg: JudgeConfig, output_text: str) -> JudgeVerdict:
    data = _json_object(raw)
    given = data.get("criteria")
    if not isinstance(given, dict):
        raise JudgeReplyError("judge reply has no `criteria` object")
    criteria: dict[str, bool] = {}
    for c in cfg.rubric:
        value = str(given.get(c.name, "")).strip().lower()
        if value not in {"pass", "fail"}:
            raise JudgeReplyError(f"judge gave no pass/fail for criterion {c.name!r}")
        criteria[c.name] = value == "pass"

    failed = data.get("failed_criterion")
    failed = failed if isinstance(failed, str) and failed in criteria else None
    if failed is None and not all(criteria.values()):
        failed = next(name for name, ok in criteria.items() if not ok)
    if all(criteria.values()):
        failed = None

    evidence = data.get("evidence")
    evidence = evidence.strip().strip('"') if isinstance(evidence, str) else ""
    found = bool(evidence) and _normalise(evidence) in _normalise(output_text)
    if not output_text.strip():
        found = True  # nothing to quote from an empty response
    return JudgeVerdict(criteria, failed, evidence, found)


# ------------------------------------------------------------------ calling


def run_judge(ask: CompleteFn, cfg: JudgeConfig, out: Output, repeat: int = 0) -> JudgeVerdict:
    """Ask the judge once, retrying once on a malformed reply.

    `repeat` > 0 asks again for a fresh sample instead of the cached answer;
    the variance check uses it.
    """
    model = cfg.judge_model()
    messages = judge_messages(cfg, out)
    last: Exception | None = None
    for attempt in range(2):
        params: dict[str, Any] = {"max_tokens": cfg.max_tokens}
        if repeat or attempt:
            params["_repeat"] = f"{repeat}.{attempt}"
        try:
            reply = ask(model, messages, params)
        except Exception as exc:
            raise GraderRuntimeError(f"judge model call failed: {exc}") from exc
        try:
            return parse_verdict(reply.text, cfg, out.text)
        except JudgeReplyError as exc:
            last = exc
    raise GraderRuntimeError(f"judge reply unusable after a retry: {last}")


Preference = Literal["first", "second", "tie"]


@dataclass(frozen=True)
class PairVerdict:
    a_first: Preference  # verdict with output A shown first
    b_first: Preference  # verdict with output B shown first, mapped back to A/B

    @property
    def consistent(self) -> bool:
        return self.a_first == self.b_first

    @property
    def winner(self) -> Preference | None:
        """Only a verdict that survives swapping the order counts."""
        return self.a_first if self.consistent else None


def _preference(raw: str) -> Literal["1", "2", "tie"]:
    data = _json_object(raw)
    better = str(data.get("better", "")).strip().lower()
    if better not in {"1", "2", "tie"}:
        raise JudgeReplyError(f"pairwise reply has no usable `better`: {better!r}")
    return better  # type: ignore[return-value]


def judge_pair(ask: CompleteFn, cfg: JudgeConfig, input_text: str, a: str, b: str) -> PairVerdict:
    """Compare outputs A and B in both orders. 'first' means A is better."""
    model = cfg.judge_model()
    params: dict[str, Any] = {"max_tokens": cfg.max_tokens}
    try:
        ab = _preference(ask(model, pairwise_messages(cfg, input_text, a, b), params).text)
        ba = _preference(ask(model, pairwise_messages(cfg, input_text, b, a), params).text)
    except JudgeReplyError as exc:
        raise GraderRuntimeError(str(exc)) from exc
    except Exception as exc:
        raise GraderRuntimeError(f"judge model call failed: {exc}") from exc
    to_ab: dict[str, Preference] = {"1": "first", "2": "second", "tie": "tie"}
    swapped: dict[str, Preference] = {"1": "second", "2": "first", "tie": "tie"}
    return PairVerdict(to_ab[ab], swapped[ba])


# ------------------------------------------------------------------ the grader


@dataclass
class _JudgeGrader:
    cfg: JudgeConfig
    deps: GraderDeps
    calls: list[JudgeVerdict] = field(default_factory=list)

    def __call__(self, out: Output) -> Grade:
        if self.deps.ask is None:
            raise GraderRuntimeError("judge was built without model access")
        if self.deps.candidate_model:
            try:
                check_not_self_judging(self.cfg, self.deps.candidate_model)
            except GraderConfigError as exc:
                raise GraderRuntimeError(str(exc)) from exc
        v = run_judge(self.deps.ask, self.cfg, out)
        if v.passed:
            reason = "meets every criterion"
        else:
            quote = f' "{v.evidence[:120]}"' if v.evidence else ""
            reason = f"{v.failed_criterion}:{quote}"
        if not v.evidence_found:
            reason += " [evidence not found in output]"
        return Grade(
            score=v.score,
            verdict="pass" if v.passed else "fail",
            reason=reason,
            details=v.details(self.cfg.judge_model()),
        )


@register("judge", uses_model=True)
def judge(arg: Any, deps: GraderDeps) -> Grader:
    """LLM judge against a rubric. Blinded, evidence-citing, never judges its own model."""
    return _JudgeGrader(parse_config(arg), deps)
