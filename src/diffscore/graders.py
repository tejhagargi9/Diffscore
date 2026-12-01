"""Graders and the registry they live in.

A grader is built once from its config (`factory(arg)`), which is where bad
config is rejected — so a typo in a regex fails when the suite loads, not 40
cases into a run. The built grader is a plain function `Output -> Grade`.

Adding a grader is one decorated function. The deterministic ones live here;
the LLM judge (`diffscore.judge`) registers itself the same way, with
`uses_model=True` so it is handed a way to call a model.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from diffscore.llm import CompleteFn

Verdict = Literal["pass", "fail"]


@dataclass(frozen=True)
class Grade:
    score: float  # 0..1
    verdict: Verdict
    reason: str
    details: dict[str, Any] = field(default_factory=dict)  # e.g. the judge's evidence

    @classmethod
    def of(cls, ok: bool, reason: str, score: float | None = None) -> Grade:
        if score is None:
            score = 1.0 if ok else 0.0
        return cls(score=score, verdict="pass" if ok else "fail", reason=reason)


@dataclass(frozen=True)
class Output:
    """Everything a grader may look at. Deliberately excludes the prompt and model."""

    text: str
    expect: str | None = None
    latency_ms: int | None = None
    cost_usd: float | None = None
    input: str = ""  # the case's user message, for graders that judge relevance


Grader = Callable[[Output], Grade]
Factory = Callable[..., Grader]  # (arg) or, with uses_model, (arg, deps)


class GraderConfigError(ValueError):
    """Raised by a factory when its config is unusable."""


class GraderRuntimeError(RuntimeError):
    """A grader could not produce a verdict (e.g. the judge model failed).

    Distinct from a failing grade: the output under test is not at fault, so
    the case is reported as an error and kept out of the significance test.
    """


@dataclass(frozen=True)
class GraderDeps:
    """What a model-using grader needs at run time."""

    ask: CompleteFn | None = None  # cached, budgeted model access
    candidate_model: str | None = None  # the model whose outputs are being graded


@dataclass(frozen=True)
class GraderDef:
    name: str
    version: str
    factory: Factory
    summary: str
    uses_model: bool = False


REGISTRY: dict[str, GraderDef] = {}


def register(
    name: str, version: str = "1", *, uses_model: bool = False
) -> Callable[[Factory], Factory]:
    def deco(factory: Factory) -> Factory:
        doc = (factory.__doc__ or "").strip()
        REGISTRY[name] = GraderDef(name, version, factory, doc, uses_model)
        return factory

    return deco


def build(name: str, arg: Any, deps: GraderDeps | None = None) -> Grader:
    """Build a grader. Without `deps`, a model-using grader only validates its config."""
    if name not in REGISTRY:
        raise GraderConfigError(f"unknown grader {name!r}")
    definition = REGISTRY[name]
    if definition.uses_model:
        return definition.factory(arg, deps or GraderDeps())
    return definition.factory(arg)


# ------------------------------------------------------------------ helpers


def _texts(arg: Any, what: str) -> tuple[list[str], bool]:
    """Accept `"x"`, `["x", "y"]` or `{values: [...], ignore_case: true}`."""
    ignore_case = False
    if isinstance(arg, dict):
        extra = set(arg) - {"value", "values", "ignore_case"}
        if extra:
            raise GraderConfigError(f"unknown option(s) {sorted(extra)} for {what}")
        ignore_case = bool(arg.get("ignore_case", False))
        arg = arg.get("values", arg.get("value"))
    if isinstance(arg, str):
        arg = [arg]
    if (
        not isinstance(arg, list)
        or not arg
        or not all(isinstance(v, str | int | float) for v in arg)
    ):
        raise GraderConfigError(f"{what} needs a string or a non-empty list of strings")
    return [str(v) for v in arg], ignore_case


def _fold(s: str, ignore_case: bool) -> str:
    return s.casefold() if ignore_case else s


def _positive_number(arg: Any, what: str) -> float:
    if isinstance(arg, bool) or not isinstance(arg, int | float) or arg <= 0:
        raise GraderConfigError(f"{what} needs a positive number, got {arg!r}")
    return float(arg)


_FENCE = re.compile(r"^\s*```[\w-]*\s*\n(.*?)\n\s*```\s*$", re.DOTALL)


def _strip_fence(text: str) -> str:
    """Models love wrapping JSON in ```json fences; graders shouldn't care."""
    found = _FENCE.match(text)
    return found.group(1) if found else text


# ------------------------------------------------------------------ graders


@register("equals")
def equals(arg: Any) -> Grader:
    """Output equals a string (default: the case's `expect`), ignoring outer whitespace."""
    ignore_case = False
    if isinstance(arg, dict):
        ignore_case = bool(arg.get("ignore_case", False))
        arg = arg.get("value")
    if arg is not None and not isinstance(arg, str | int | float):
        raise GraderConfigError("equals needs a string, or nothing to compare against `expect`")
    fixed = None if arg is None else str(arg)

    def grade(out: Output) -> Grade:
        want = fixed if fixed is not None else out.expect
        if want is None:
            return Grade.of(False, "no expected value to compare against")
        ok = _fold(out.text.strip(), ignore_case) == _fold(want.strip(), ignore_case)
        return Grade.of(ok, "matches" if ok else f"expected {want.strip()!r}")

    return grade


@register("contains")
def contains(arg: Any) -> Grader:
    """Output contains every listed string. Score is the fraction found."""
    needles, ignore_case = _texts(arg, "contains")

    def grade(out: Output) -> Grade:
        hay = _fold(out.text, ignore_case)
        missing = [n for n in needles if _fold(n, ignore_case) not in hay]
        score = 1 - len(missing) / len(needles)
        if not missing:
            return Grade.of(True, "all present", score)
        return Grade.of(False, f"missing {', '.join(map(repr, missing))}", score)

    return grade


@register("not_contains")
def not_contains(arg: Any) -> Grader:
    """Output contains none of the listed strings. Score is the fraction absent."""
    needles, ignore_case = _texts(arg, "not_contains")

    def grade(out: Output) -> Grade:
        hay = _fold(out.text, ignore_case)
        found = [n for n in needles if _fold(n, ignore_case) in hay]
        score = 1 - len(found) / len(needles)
        if not found:
            return Grade.of(True, "none present", score)
        return Grade.of(False, f"found forbidden {', '.join(map(repr, found))}", score)

    return grade


@register("regex")
def regex(arg: Any) -> Grader:
    """Output matches a regular expression anywhere (re.search). Use (?i) for case-insensitive."""
    if not isinstance(arg, str) or not arg:
        raise GraderConfigError("regex needs a pattern string")
    try:
        pattern = re.compile(arg)
    except re.error as exc:
        raise GraderConfigError(f"invalid regex {arg!r}: {exc}") from exc

    def grade(out: Output) -> Grade:
        found = pattern.search(out.text)
        if found:
            return Grade.of(True, f"matched {found.group(0)!r}")
        return Grade.of(False, f"no match for /{arg}/")

    return grade


@register("json_schema")
def json_schema(arg: Any) -> Grader:
    """Output parses as JSON (code fences allowed) and validates against a JSON Schema."""
    if arg is None:
        arg = {}
    if not isinstance(arg, dict):
        raise GraderConfigError("json_schema needs a JSON Schema object ({} accepts any JSON)")
    try:
        Draft202012Validator.check_schema(arg)
    except SchemaError as exc:
        raise GraderConfigError(f"invalid JSON Schema: {exc.message}") from exc
    validator = Draft202012Validator(arg)

    def grade(out: Output) -> Grade:
        try:
            data = json.loads(_strip_fence(out.text))
        except json.JSONDecodeError as exc:
            return Grade.of(False, f"not valid JSON: {exc.msg} at line {exc.lineno}")
        errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
        if not errors:
            return Grade.of(True, "valid")
        first = errors[0]
        where = "/".join(map(str, first.path)) or "(root)"
        more = f" (+{len(errors) - 1} more)" if len(errors) > 1 else ""
        return Grade.of(False, f"{where}: {first.message}{more}")

    return grade


@register("max_latency_ms")
def max_latency_ms(arg: Any) -> Grader:
    """Model call took at most this many milliseconds."""
    limit = _positive_number(arg, "max_latency_ms")

    def grade(out: Output) -> Grade:
        if out.latency_ms is None:
            return Grade.of(False, "latency unknown")
        ok = out.latency_ms <= limit
        return Grade.of(ok, f"{out.latency_ms} ms (limit {limit:g})")

    return grade


@register("max_cost")
def max_cost(arg: Any) -> Grader:
    """Model call cost at most this many US dollars. Fails if the cost is unknown."""
    limit = _positive_number(arg, "max_cost")

    def grade(out: Output) -> Grade:
        if out.cost_usd is None:
            return Grade.of(False, "cost unknown for this model; cannot check")
        ok = out.cost_usd <= limit
        return Grade.of(ok, f"${out.cost_usd:.6f} (limit ${limit:g})")

    return grade
