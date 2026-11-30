from __future__ import annotations

from typing import Any

import pytest

from diffscore.graders import REGISTRY, GraderConfigError, Output, build


def grade(name: str, arg: Any, text: str, **kw: Any) -> tuple[str, float, str]:
    g = build(name, arg)(Output(text=text, **kw))
    return g.verdict, g.score, g.reason


def test_registry_has_the_seven_deterministic_graders() -> None:
    assert set(REGISTRY) >= {
        "equals", "contains", "not_contains", "regex",
        "json_schema", "max_latency_ms", "max_cost",
    }  # fmt: skip


# ------------------------------------------------------------------ equals


def test_equals_uses_expect_and_ignores_outer_whitespace() -> None:
    assert grade("equals", None, "  Paris\n", expect="Paris")[0] == "pass"
    assert grade("equals", None, "paris", expect="Paris")[0] == "fail"


def test_equals_with_value_and_ignore_case() -> None:
    assert grade("equals", {"value": "PARIS", "ignore_case": True}, "paris")[0] == "pass"


def test_equals_without_any_expected_value_fails_clearly() -> None:
    verdict, _, reason = grade("equals", None, "x")
    assert verdict == "fail"
    assert "no expected value" in reason


# ------------------------------------------------------------------ contains / not_contains


def test_contains_scores_the_fraction_found() -> None:
    verdict, score, reason = grade(
        "contains", ["refund", "30 days", "receipt"], "refund in 30 days"
    )
    assert verdict == "fail"
    assert score == pytest.approx(2 / 3)
    assert "'receipt'" in reason


def test_contains_ignore_case() -> None:
    assert grade("contains", {"values": ["REFUND"], "ignore_case": True}, "refund")[0] == "pass"
    assert grade("contains", "REFUND", "refund")[0] == "fail"


def test_not_contains() -> None:
    assert grade("not_contains", ["**", "As an AI"], "plain answer")[0] == "pass"
    verdict, score, reason = grade("not_contains", ["**", "As an AI"], "**bold**")
    assert (verdict, score) == ("fail", 0.5)
    assert "'**'" in reason


# ------------------------------------------------------------------ regex / json


def test_regex_searches_anywhere() -> None:
    assert grade("regex", r"(?i)5\s*(-|to)\s*7", "takes 5 to 7 business days")[0] == "pass"
    assert grade("regex", r"^\d+$", "abc")[0] == "fail"


def test_json_schema_accepts_fenced_json() -> None:
    schema = {"type": "object", "required": ["intent"], "properties": {"intent": {"enum": ["a"]}}}
    assert grade("json_schema", schema, '```json\n{"intent": "a"}\n```')[0] == "pass"


def test_json_schema_reports_where_it_failed() -> None:
    schema = {"type": "object", "properties": {"n": {"type": "integer"}}}
    verdict, _, reason = grade("json_schema", schema, '{"n": "seven"}')
    assert verdict == "fail"
    assert reason.startswith("n:")
    assert grade("json_schema", {}, "not json")[2].startswith("not valid JSON")


# ------------------------------------------------------------------ latency / cost


def test_latency_and_cost_limits() -> None:
    assert grade("max_latency_ms", 1000, "x", latency_ms=999)[0] == "pass"
    assert grade("max_latency_ms", 1000, "x", latency_ms=1001)[0] == "fail"
    assert grade("max_cost", 0.01, "x", cost_usd=0.002)[0] == "pass"
    assert grade("max_cost", 0.01, "x", cost_usd=0.02)[0] == "fail"


def test_unknown_measurements_fail_rather_than_pass_silently() -> None:
    assert grade("max_latency_ms", 1000, "x")[0] == "fail"
    assert "unknown" in grade("max_cost", 0.01, "x")[2]


# ------------------------------------------------------------------ config errors


@pytest.mark.parametrize(
    ("name", "arg", "message"),
    [
        ("regex", "([unclosed", "invalid regex"),
        ("regex", None, "pattern"),
        ("contains", [], "non-empty"),
        ("contains", {"value": "x", "bogus": 1}, "unknown option"),
        ("json_schema", {"type": "nonsense"}, "invalid JSON Schema"),
        ("max_latency_ms", -5, "positive"),
        ("max_cost", True, "positive"),
        ("nope", None, "unknown grader"),
    ],
)
def test_bad_config_is_rejected_at_build_time(name: str, arg: Any, message: str) -> None:
    with pytest.raises(GraderConfigError, match=message):
        build(name, arg)
