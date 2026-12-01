"""Suite files: schema, loading and prompt rendering.

A suite is YAML:

    name: support
    model: gemini/gemini-3.5-flash-lite
    prompt_file: prompts/support.md      # or `prompt: |` inline; may use {{vars}}
    user_template: "{{input}}"           # the user message; this is the default
    params: {temperature: 0}
    graders:                             # applied to every case
      - not_contains: "**"
    cases:
      - id: refund-window
        input: How long do I have to return something?
        graders:
          - regex: '30[- ]days?'

Validation errors name the case and the field, never just "ValidationError".
"""

from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from diffscore import judge as _judge
from diffscore.graders import REGISTRY, GraderConfigError, build
from diffscore.llm import Message

_VAR = re.compile(r"\{\{\s*(\w+)\s*\}\}")


class SuiteError(Exception):
    """A suite file that cannot be used. `problems` is one line per issue."""

    def __init__(self, path: Path | str, problems: list[str]) -> None:
        self.path = str(path)
        self.problems = problems
        super().__init__(f"{path}: " + "; ".join(problems))


# ------------------------------------------------------------------ schema


class GraderSpec(BaseModel):
    """One grader reference: `- contains: refund` or a bare `- equals`."""

    model_config = ConfigDict(frozen=True)

    name: str
    arg: Any = None

    @model_validator(mode="before")
    @classmethod
    def _from_yaml(cls, raw: Any) -> Any:
        if isinstance(raw, str):
            return {"name": raw, "arg": None}
        if isinstance(raw, dict) and set(raw) != {"name", "arg"}:
            if len(raw) != 1:
                raise ValueError(
                    f"a grader is one `name: config` pair, got keys {sorted(map(str, raw))}"
                )
            ((name, arg),) = raw.items()
            return {"name": name, "arg": arg}
        return raw

    @model_validator(mode="after")
    def _buildable(self) -> GraderSpec:
        if self.name not in REGISTRY:
            close = difflib.get_close_matches(self.name, REGISTRY, n=1)
            hint = f"; did you mean {close[0]!r}?" if close else ""
            raise ValueError(
                f"unknown grader {self.name!r}{hint} (available: {', '.join(sorted(REGISTRY))})"
            )
        try:
            build(self.name, self.arg)
        except GraderConfigError as exc:
            raise ValueError(str(exc)) from exc
        return self

    @property
    def version(self) -> str:
        """Registry version; for the judge, plus a fingerprint of rubric and model,
        so a grade always says which rubric produced it."""
        base = REGISTRY[self.name].version
        if self.name == "judge":
            return f"{base}-{_judge.parse_config(self.arg).fingerprint()}"
        return base

    @property
    def display_name(self) -> str:
        """`judge:tone` for a named judge, so two judges in one suite stay apart."""
        if self.name == "judge" and isinstance(self.arg, dict) and self.arg.get("name"):
            return f"judge:{self.arg['name']}"
        return self.name


class CaseSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=200)
    input: str | dict[str, Any]
    expect: str | None = None
    graders: list[GraderSpec] = Field(default_factory=list)

    @field_validator("id", mode="before")
    @classmethod
    def _id_as_text(cls, v: Any) -> Any:
        return str(v) if isinstance(v, int) else v

    def variables(self) -> dict[str, str]:
        if isinstance(self.input, str):
            return {"input": self.input}
        return {k: _as_text(v) for k, v in self.input.items()}


def _as_text(value: Any) -> str:
    """A template value as text. A list of strings (e.g. retrieved chunks) is
    joined with blank lines, the way a RAG pipeline concatenates them."""
    if isinstance(value, str):
        return value
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return "\n\n".join(value)
    return json.dumps(value, ensure_ascii=False)


class SuiteFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    project: str = Field(default="default", min_length=1, max_length=200)
    model: str | None = None
    prompt: str = Field(min_length=1)
    user_template: str = Field(default="{{input}}", min_length=1)
    params: dict[str, Any] = Field(default_factory=dict)
    graders: list[GraderSpec] = Field(default_factory=list)
    cases: list[CaseSpec] = Field(min_length=1)

    @model_validator(mode="after")
    def _cross_checks(self) -> SuiteFile:
        problems: list[str] = []

        seen: set[str] = set()
        for case in self.cases:
            if case.id in seen:
                problems.append(f"case id {case.id!r} is used more than once")
            seen.add(case.id)

        needed = set(_VAR.findall(self.prompt)) | set(_VAR.findall(self.user_template))
        for case in self.cases:
            missing = needed - set(case.variables())
            if missing:
                have = sorted(case.variables())
                problems.append(
                    f"case {case.id!r}: template variable(s) {sorted(missing)} not in its "
                    f"input (it has {have}); set `user_template` or rename the input keys"
                )
            if case.expect is None and any(
                g.name == "equals" and g.arg is None for g in self.graders_for(case)
            ):
                problems.append(f"case {case.id!r}: `equals` with no value needs `expect`")

        if problems:
            raise ValueError("\n".join(problems))
        return self

    def graders_for(self, case: CaseSpec) -> list[GraderSpec]:
        """Suite-level graders first, then the case's own."""
        return [*self.graders, *case.graders]

    def all_graders(self) -> list[GraderSpec]:
        """Every distinct grader in the suite, by display name, in first-seen order."""
        seen: dict[str, GraderSpec] = {}
        for g in [*self.graders, *(g for c in self.cases for g in c.graders)]:
            seen.setdefault(g.display_name, g)
        return list(seen.values())

    def messages_for(self, case: CaseSpec) -> list[Message]:
        values = case.variables()
        return [
            {"role": "system", "content": render(self.prompt, values)},
            {"role": "user", "content": render(self.user_template, values)},
        ]


def render(template: str, values: dict[str, str]) -> str:
    """Replace `{{name}}`. Unknown names are left as-is (validation catches them)."""
    return _VAR.sub(lambda m: values.get(m.group(1), m.group(0)), template)


# ------------------------------------------------------------------ loading


@dataclass(frozen=True)
class LoadedSuite:
    spec: SuiteFile
    path: Path


def load_suite(path: str | Path) -> LoadedSuite:
    """Load a suite file from disk. `prompt_file` and `context_file` resolve beside it."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SuiteError(path, [f"cannot read file: {exc.strerror or exc}"]) from exc
    return LoadedSuite(spec=_build(text, path, base=path.parent), path=path)


def load_suite_text(text: str, source: str = "suite") -> SuiteFile:
    """Load a suite sent as text (e.g. over the API).

    File references are refused: a submitted suite must never be able to read
    files on the server, so the prompt and any judge context must be inline.
    """
    return _build(text, source, base=None)


def _build(text: str, label: str | Path, base: Path | None) -> SuiteFile:
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f"line {mark.line + 1}, column {mark.column + 1}: " if mark else ""
        problem = getattr(exc, "problem", None) or str(exc)
        raise SuiteError(label, [f"invalid YAML at {where}{problem}"]) from exc

    if not isinstance(raw, dict):
        raise SuiteError(label, ["top level must be a mapping with `name`, `prompt` and `cases`"])

    # `x-` keys are free space for YAML anchors (shared documents, rubrics) that
    # cases reference with `*name`, as in docker-compose. They are not suite fields.
    raw = {k: v for k, v in raw.items() if not str(k).startswith("x-")}

    if base is None:
        if "prompt_file" in raw or _has_context_file(raw):
            raise SuiteError(
                label,
                [
                    "file references (prompt_file, context_file) aren't allowed here; "
                    "put the prompt and any judge context inline"
                ],
            )
    else:
        try:
            _inline_judge_context(raw, base)
        except OSError as exc:
            raise SuiteError(
                label, [f"judge context_file: {exc.strerror or exc}: {exc.filename}"]
            ) from exc

        if "prompt_file" in raw:
            if "prompt" in raw:
                raise SuiteError(label, ["set either `prompt` or `prompt_file`, not both"])
            prompt_path = base / str(raw.pop("prompt_file"))
            try:
                raw["prompt"] = prompt_path.read_text(encoding="utf-8")
            except OSError as exc:
                raise SuiteError(
                    label, [f"prompt_file: cannot read {prompt_path}: {exc.strerror or exc}"]
                ) from exc

    try:
        return SuiteFile.model_validate(raw)
    except ValidationError as exc:
        raise SuiteError(label, _explain(exc, raw)) from exc


def _judge_configs(raw: dict[str, Any]) -> list[dict[str, Any]]:
    lists = [raw.get("graders")]
    lists += [c.get("graders") for c in raw.get("cases") or [] if isinstance(c, dict)]
    found = []
    for graders in lists:
        for item in graders if isinstance(graders, list) else []:
            cfg = item.get("judge") if isinstance(item, dict) else None
            if isinstance(cfg, dict):
                found.append(cfg)
    return found


def _has_context_file(raw: dict[str, Any]) -> bool:
    return any("context_file" in cfg for cfg in _judge_configs(raw))


def _explain(exc: ValidationError, raw: dict[str, Any]) -> list[str]:
    """Turn Pydantic's locations into `case 'refund-04' > graders[0]: ...`."""
    lines: list[str] = []
    cases_value = raw.get("cases")
    raw_cases: list[Any] = cases_value if isinstance(cases_value, list) else []
    for err in exc.errors():
        loc = list(err["loc"])
        msg = str(err["msg"]).removeprefix("Value error, ")
        prefix = ""
        if len(loc) >= 2 and loc[0] == "cases" and isinstance(loc[1], int):
            i = loc[1]
            case = raw_cases[i] if i < len(raw_cases) else None
            case_id = case.get("id") if isinstance(case, dict) else None
            prefix = f"case {case_id!r} (cases[{i}])" if case_id else f"cases[{i}]"
            loc = loc[2:]
        field = _path(loc)
        where = " > ".join(p for p in (prefix, field) if p)
        lines.extend(f"{where}: {m}" if where else m for m in msg.splitlines())
    return lines


def _path(loc: list[Any]) -> str:
    out = ""
    for part in loc:
        if isinstance(part, int):
            out += f"[{part}]"
        elif part in {"function-after[_buildable(), GraderSpec]", "GraderSpec"}:
            continue
        else:
            out += f".{part}" if out else str(part)
    return out


def _inline_judge_context(raw: dict[str, Any], base: Path) -> None:
    """Replace `judge: {context_file: x}` with the file's text, relative to the suite."""
    for cfg in _judge_configs(raw):
        if "context_file" in cfg:
            cfg["context"] = (base / str(cfg.pop("context_file"))).read_text(encoding="utf-8")
