"""Error formatting and pacing. No network: the model function is faked."""

from __future__ import annotations

from typing import Any

from diffscore.llm import Completion, Message, describe_error, throttled


def test_error_prefers_the_provider_message_and_unescapes_it() -> None:
    exc = RuntimeError(
        'litellm.ServiceUnavailableError: GeminiException - {\n  "error": {\n'
        '    "code": 503,\n    "message": "This model is \\"busy\\". Try later.",\n'
        '    "status": "UNAVAILABLE"\n  }\n}\nTraceback ...'
    )
    assert describe_error(exc) == 'This model is "busy". Try later.'


def test_error_is_one_line_and_bounded() -> None:
    exc = RuntimeError('{"message": "Quota exceeded.\\n* limit: 15\\nRetry in 30s."}')
    assert describe_error(exc) == "Quota exceeded. * limit: 15 Retry in 30s."
    assert len(describe_error(RuntimeError("x" * 1000))) == 300


def test_error_falls_back_to_first_line() -> None:
    assert describe_error(RuntimeError("Missing key.\nTraceback ...")) == "Missing key."
    assert describe_error(RuntimeError("")) == "RuntimeError"


def test_throttle_spaces_calls_but_never_delays_the_first() -> None:
    now = [100.0]
    slept: list[float] = []

    def sleep(seconds: float) -> None:
        slept.append(seconds)
        now[0] += seconds

    def fn(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        now[0] += 1.0  # each call takes a second
        return Completion("ok", model, 1, 1, 1000, None)

    call = throttled(fn, 15, clock=lambda: now[0], sleep=sleep)  # one call per 4 s
    for _ in range(3):
        call("m", [], {})
    assert slept == [3.0, 3.0]


def test_no_rpm_means_no_wrapper() -> None:
    def fn(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        raise AssertionError

    assert throttled(fn, None) is fn
    assert throttled(fn, 0) is fn


def test_each_model_is_paced_separately() -> None:
    now = [0.0]
    slept: list[float] = []

    def sleep(seconds: float) -> None:
        slept.append(seconds)
        now[0] += seconds

    def fn(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        return Completion("ok", model, 1, 1, 1, None)

    # answers at 15/min (4 s apart), the judge at 5/min (12 s apart)
    call = throttled(fn, 15, per_model={"judge": 5}, clock=lambda: now[0], sleep=sleep)
    call("answer", [], {})
    call("judge", [], {})  # different model: no wait
    call("answer", [], {})  # 4 s after the first answer
    call("judge", [], {})  # 12 s after the first judge call, 4 s have passed
    assert slept == [4.0, 8.0]
