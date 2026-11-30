from __future__ import annotations

from pathlib import Path

import pytest

from diffscore.suite import SuiteError, load_suite

ROOT = Path(__file__).resolve().parents[1]


def write(tmp_path: Path, body: str, name: str = "suite.yaml") -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


def problems(tmp_path: Path, body: str) -> list[str]:
    with pytest.raises(SuiteError) as info:
        load_suite(write(tmp_path, body))
    return info.value.problems


GOOD = """
name: demo
prompt: You answer questions about {{topic}}.
user_template: "{{question}}"
graders:
  - not_contains: "**"
cases:
  - id: one
    input: {topic: refunds, question: "How long?"}
    expect: 30 days
    graders:
      - equals
      - contains: {values: [days], ignore_case: true}
"""


def test_loads_and_renders(tmp_path: Path) -> None:
    spec = load_suite(write(tmp_path, GOOD)).spec
    case = spec.cases[0]
    assert [g.name for g in spec.graders_for(case)] == ["not_contains", "equals", "contains"]
    assert spec.messages_for(case) == [
        {"role": "system", "content": "You answer questions about refunds."},
        {"role": "user", "content": "How long?"},
    ]


def test_the_bundled_example_is_valid_and_has_fifty_cases() -> None:
    spec = load_suite(ROOT / "examples" / "support.yaml").spec
    assert len(spec.cases) == 50
    assert "Larkspur" in spec.prompt  # came from prompt_file


def test_prompt_file_is_relative_to_the_suite(tmp_path: Path) -> None:
    (tmp_path / "p.md").write_text("Be brief.", encoding="utf-8")
    body = "name: x\nprompt_file: p.md\ncases:\n  - {id: a, input: hi}\n"
    assert load_suite(write(tmp_path, body)).spec.prompt == "Be brief."


def test_unknown_grader_names_the_case_and_suggests_a_fix(tmp_path: Path) -> None:
    body = "name: x\nprompt: p\ncases:\n  - id: refund-04\n    input: hi\n    graders:\n"
    body += "      - contain: refund\n"
    [line] = problems(tmp_path, body)
    assert line.startswith("case 'refund-04' (cases[0]) > graders[0]")
    assert "did you mean 'contains'" in line


def test_bad_grader_config_names_the_case(tmp_path: Path) -> None:
    body = "name: x\nprompt: p\ncases:\n  - id: r1\n    input: hi\n    graders:\n"
    body += "      - regex: '([oops'\n"
    [line] = problems(tmp_path, body)
    assert "case 'r1'" in line
    assert "invalid regex" in line


def test_missing_template_variable_names_the_case(tmp_path: Path) -> None:
    body = "name: x\nprompt: p\ncases:\n  - id: q1\n    input: {question: hi}\n"
    [line] = problems(tmp_path, body)
    assert "case 'q1'" in line
    assert "['input']" in line
    assert "user_template" in line


def test_duplicate_ids_and_equals_without_expect(tmp_path: Path) -> None:
    body = "name: x\nprompt: p\ngraders: [equals]\ncases:\n"
    body += "  - {id: a, input: hi, expect: yo}\n  - {id: a, input: hi}\n"
    found = problems(tmp_path, body)
    assert any("'a' is used more than once" in p for p in found)
    assert any("`equals` with no value needs `expect`" in p for p in found)


def test_unknown_field_is_reported_with_its_path(tmp_path: Path) -> None:
    body = "name: x\nprompt: p\ncases:\n  - {id: a, input: hi, expected: yo}\n"
    [line] = problems(tmp_path, body)
    assert line.startswith("case 'a' (cases[0]) > expected:")


def test_yaml_syntax_error_has_a_line_number(tmp_path: Path) -> None:
    [line] = problems(tmp_path, "name: x\ncases: [\n  - a\n")
    assert line.startswith("invalid YAML at line")


def test_no_cases_and_no_prompt(tmp_path: Path) -> None:
    found = problems(tmp_path, "name: x\ncases: []\n")
    assert any(p.startswith("prompt:") for p in found)
    assert any(p.startswith("cases:") for p in found)


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(SuiteError, match="cannot read file"):
        load_suite(tmp_path / "nope.yaml")


def test_x_keys_hold_anchors_and_lists_of_chunks_are_joined(tmp_path: Path) -> None:
    body = """
x-docs:
  a: &plans "plans.md: Growth is $29."
  b: &refunds "refunds.md: 14 days."
name: rag
prompt: Answer from the docs.
user_template: "{{context}}\\n\\nQ: {{question}}"
cases:
  - id: one
    input: {context: [*plans, *refunds], question: "Price?"}
"""
    spec = load_suite(write(tmp_path, body)).spec
    user = spec.messages_for(spec.cases[0])[-1]["content"]
    assert user == "plans.md: Growth is $29.\n\nrefunds.md: 14 days.\n\nQ: Price?"
