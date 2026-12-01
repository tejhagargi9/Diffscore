"""The built-in provider client, against faked HTTP. No network, no keys needed."""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

from diffscore import llm
from diffscore.config import get_settings
from diffscore.llm import ProviderError, complete, price, split_model

REAL_PRICE_TABLE = llm.price_table
MSGS = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "hi"}]


Reply = tuple[int, Any, dict[str, str]]


class FakeHTTP:
    """Records requests and replays canned responses in order."""

    def __init__(self, *responses: Reply) -> None:
        self.responses = list(responses)
        self.requests: list[dict[str, Any]] = []

    def __call__(
        self, url: str, *, headers: dict[str, str], json: Any, timeout: float
    ) -> httpx.Response:
        self.requests.append({"url": url, "headers": headers, "json": json})
        status, body, extra = self.responses.pop(0)
        content = body if isinstance(body, str) else __import__("json").dumps(body)
        return httpx.Response(
            status, content=content.encode(), headers=extra,
            request=httpx.Request("POST", url),
        )  # fmt: skip


OPENAI_OK: Reply = (
    200,
    {"choices": [{"message": {"content": "hello"}}], "usage": {"prompt_tokens": 7, "completion_tokens": 3}},
    {},
)  # fmt: skip


@pytest.fixture(autouse=True)
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[float]]:
    for k, v in {
        "GEMINI_API_KEY": "g-key",
        "OPENAI_API_KEY": "o-key",
        "ANTHROPIC_API_KEY": "a-key",
    }.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    get_settings.cache_clear()
    monkeypatch.setattr(
        llm,
        "price_table",
        lambda: {"gemini/gemini-x": {"input_cost_per_token": 1e-6, "output_cost_per_token": 2e-6}},
    )
    slept: list[float] = []
    monkeypatch.setattr(time, "sleep", slept.append)
    yield slept
    get_settings.cache_clear()


def use(monkeypatch: pytest.MonkeyPatch, fake: FakeHTTP) -> FakeHTTP:
    monkeypatch.setattr(httpx, "post", fake)
    return fake


# ------------------------------------------------------------------ routing


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("gemini/gemini-3.5-flash-lite", ("gemini", "gemini-3.5-flash-lite")),
        ("openrouter/meta-llama/llama-3.3-70b", ("openrouter", "meta-llama/llama-3.3-70b")),
        ("gpt-5-mini", ("openai", "gpt-5-mini")),
        ("claude-sonnet-5", ("anthropic", "claude-sonnet-5")),
        ("ollama/llama3", ("ollama", "llama3")),
        ("vertex_ai/gemini-pro", (None, "vertex_ai/gemini-pro")),
    ],
)
def test_split_model(model: str, expected: tuple[str | None, str]) -> None:
    assert split_model(model) == expected


# ------------------------------------------------------------------ request shapes


def test_openai_compatible_request_and_cost(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = use(monkeypatch, FakeHTTP(OPENAI_OK))
    out = complete("gemini/gemini-x", MSGS, {"max_tokens": 50})
    req = fake.requests[0]
    assert req["url"] == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert req["headers"]["Authorization"] == "Bearer g-key"
    assert req["json"] == {"model": "gemini-x", "messages": MSGS, "max_tokens": 50}
    assert (out.text, out.input_tokens, out.output_tokens) == ("hello", 7, 3)
    assert out.cost_usd == pytest.approx(7e-6 + 6e-6)


def test_openai_gets_max_completion_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = use(monkeypatch, FakeHTTP(OPENAI_OK))
    complete("openai/gpt-x", MSGS, {"max_tokens": 50})
    body = fake.requests[0]["json"]
    assert body["max_completion_tokens"] == 50 and "max_tokens" not in body
    assert fake.requests[0]["headers"]["Authorization"] == "Bearer o-key"


def test_anthropic_messages_request(monkeypatch: pytest.MonkeyPatch) -> None:
    reply: Reply = (
        200,
        {
            "content": [{"type": "text", "text": "hey"}],
            "usage": {"input_tokens": 5, "output_tokens": 2},
        },
        {},
    )
    fake = use(monkeypatch, FakeHTTP(reply))
    out = complete("claude-x", MSGS, {"stop": "END"})
    req = fake.requests[0]
    assert req["url"] == "https://api.anthropic.com/v1/messages"
    assert req["headers"]["x-api-key"] == "a-key"
    assert req["headers"]["anthropic-version"] == "2023-06-01"
    assert req["json"]["system"] == "Be brief."
    assert req["json"]["messages"] == [{"role": "user", "content": "hi"}]
    assert req["json"]["max_tokens"] == 1024 and req["json"]["stop_sequences"] == ["END"]
    assert (out.text, out.input_tokens, out.output_tokens) == ("hey", 5, 2)


def test_per_run_key_and_base_url_override(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = use(monkeypatch, FakeHTTP(OPENAI_OK))
    complete("gemini/gemini-x", MSGS, {"api_key": "visitor", "api_base": "http://proxy/v1/"})
    req = fake.requests[0]
    assert req["url"] == "http://proxy/v1/chat/completions"
    assert req["headers"]["Authorization"] == "Bearer visitor"
    assert "api_key" not in req["json"] and "api_base" not in req["json"]


def test_ollama_needs_no_key(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = use(monkeypatch, FakeHTTP(OPENAI_OK))
    complete("ollama/llama3", MSGS, {})
    assert fake.requests[0]["url"] == "http://localhost:11434/v1/chat/completions"
    assert "Authorization" not in fake.requests[0]["headers"]


# ------------------------------------------------------------------ errors and retries


def test_missing_key_fails_before_any_request(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = use(monkeypatch, FakeHTTP())
    with pytest.raises(ProviderError, match="set GROQ_API_KEY"):
        complete("groq/llama", MSGS, {})
    assert fake.requests == []


def test_client_errors_fail_at_once(monkeypatch: pytest.MonkeyPatch, env: list[float]) -> None:
    body = [{"error": {"code": 404, "message": "models/nope is not found"}}]
    fake = use(monkeypatch, FakeHTTP((404, body, {})))
    with pytest.raises(ProviderError, match="gemini 404: models/nope is not found") as info:
        complete("gemini/nope", MSGS, {})
    assert not info.value.retryable
    assert len(fake.requests) == 1 and env == []  # no retry, no waiting


def test_overload_is_retried_with_the_providers_delay(
    monkeypatch: pytest.MonkeyPatch, env: list[float]
) -> None:
    busy: Reply = (
        503,
        {"error": {"message": "high demand", "details": [{"retryDelay": "7s"}]}},
        {},
    )
    limited: Reply = (429, {"error": {"message": "slow down"}}, {"Retry-After": "3"})
    fake = use(monkeypatch, FakeHTTP(busy, limited, OPENAI_OK))
    assert complete("gemini/gemini-x", MSGS, {}).text == "hello"
    assert len(fake.requests) == 3
    assert env == [7.0, 3.0]


def test_gives_up_after_the_last_attempt(monkeypatch: pytest.MonkeyPatch) -> None:
    busy: Reply = (503, {"error": {"message": "high demand"}}, {})
    fake = use(monkeypatch, FakeHTTP(*[busy] * llm.MAX_ATTEMPTS))
    with pytest.raises(ProviderError, match="high demand") as info:
        complete("gemini/gemini-x", MSGS, {})
    assert info.value.retryable and len(fake.requests) == llm.MAX_ATTEMPTS


def test_unknown_provider_without_litellm_says_how_to_fix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "litellm", None)  # as if not installed
    with pytest.raises(ProviderError, match=r'pip install "diffscore\[litellm\]"'):
        complete("vertex_ai/gemini-pro", MSGS, {})


# ------------------------------------------------------------------ prices


def test_price_lookup() -> None:
    assert price("gemini", "gemini-x", 1000, 1000) == pytest.approx(0.003)
    assert price("gemini", "unknown-model", 1000, 1000) is None


def test_price_table_is_fetched_once_and_cached(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setitem(sys.modules, "litellm", None)  # no bundled table: use the public one
    cache = tmp_path / "prices.json"
    monkeypatch.setenv("PRICES_CACHE", str(cache))
    get_settings.cache_clear()
    monkeypatch.setattr(llm, "price_table", REAL_PRICE_TABLE)  # undo the fixture's stub
    calls: list[str] = []

    def fake_get(url: str, timeout: float) -> httpx.Response:
        calls.append(url)
        body = json.dumps({"m": {"input_cost_per_token": 1}}).encode()
        return httpx.Response(200, content=body, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)
    REAL_PRICE_TABLE.cache_clear()
    try:
        assert llm.price_table()["m"]["input_cost_per_token"] == 1
        assert cache.is_file()
        REAL_PRICE_TABLE.cache_clear()
        assert llm.price_table()["m"]["input_cost_per_token"] == 1  # now from the cache file
        assert calls == [llm.PRICES_URL]
    finally:
        REAL_PRICE_TABLE.cache_clear()


def test_prices_survive_a_read_only_cache_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """In the container the cache can't be written; the fetched prices must still be used."""
    monkeypatch.setitem(sys.modules, "litellm", None)
    monkeypatch.setenv("PRICES_CACHE", str(tmp_path / "prices.json"))
    get_settings.cache_clear()
    monkeypatch.setattr(llm, "price_table", REAL_PRICE_TABLE)

    def fake_get(url: str, timeout: float) -> httpx.Response:
        body = json.dumps({"m": {"input_cost_per_token": 2}}).encode()
        return httpx.Response(200, content=body, request=httpx.Request("GET", url))

    def read_only(*args: Any, **kwargs: Any) -> None:
        raise PermissionError("read-only")

    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr(Path, "write_text", read_only)
    REAL_PRICE_TABLE.cache_clear()
    try:
        assert llm.price_table()["m"]["input_cost_per_token"] == 2
    finally:
        REAL_PRICE_TABLE.cache_clear()
