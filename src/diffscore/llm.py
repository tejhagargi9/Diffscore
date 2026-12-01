"""The one place Diffscore talks to a model provider.

A small built-in client covers the common providers over plain HTTPS:

    gemini/...      Google AI Studio (OpenAI-compatible endpoint)
    openai/...      OpenAI (bare gpt-*, o1-*, o3-*, o4-* work too)
    anthropic/...   Anthropic Messages API (bare claude-* works too)
    groq/...        Groq
    openrouter/...  OpenRouter, which reaches most other models
    ollama/...      a local Ollama server

Anything else goes through LiteLLM if it is installed
(`pip install "diffscore[litellm]"`). Keeping LiteLLM optional is what makes
`pip install diffscore` a few megabytes instead of ~165.

Errors are retried only when retrying can help (429, 5xx, timeouts), honouring
the provider's own retry delay. A wrong key or a retired model fails at once.

The runner never calls this directly: it takes a `CompleteFn`, so tests hand
it a fake model and run offline.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx

from diffscore.config import get_settings

Message = dict[str, str]


@dataclass(frozen=True)
class Completion:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    cost_usd: float | None
    cached: bool = False


CompleteFn = Callable[[str, list[Message], dict[str, Any]], Completion]


class ProviderError(RuntimeError):
    """A provider refused or failed a request. `retryable` says whether waiting could help."""

    def __init__(self, provider: str, status: int | None, message: str, retryable: bool = False):
        self.provider = provider
        self.status = status
        self.retryable = retryable
        where = f"{provider} {status}" if status else provider
        super().__init__(f"{where}: {message}")


# ------------------------------------------------------------------ providers


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    key_fields: tuple[str, ...]  # Settings fields that may hold the key, in order
    style: str = "openai"  # "openai" chat/completions, or "anthropic" messages


GEMINI_OPENAI_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
ANTHROPIC_URL = "https://api.anthropic.com/v1"


def _providers() -> dict[str, Provider]:
    ollama = get_settings().ollama_base_url.rstrip("/")
    return {
        p.name: p
        for p in (
            Provider("gemini", GEMINI_OPENAI_URL, ("gemini_api_key",)),
            Provider("openai", "https://api.openai.com/v1", ("openai_api_key",)),
            Provider("anthropic", ANTHROPIC_URL, ("anthropic_api_key",), "anthropic"),
            Provider("groq", "https://api.groq.com/openai/v1", ("groq_api_key",)),
            Provider("openrouter", "https://openrouter.ai/api/v1", ("openrouter_api_key",)),
            Provider("ollama", f"{ollama}/v1", ()),
        )
    }  # fmt: skip


BUILT_IN = ("gemini", "openai", "anthropic", "groq", "openrouter", "ollama")


def split_model(model: str) -> tuple[str | None, str]:
    """`gemini/gemini-3.5-flash-lite` -> ("gemini", "gemini-3.5-flash-lite")."""
    prefix, _, rest = model.partition("/")
    if rest and prefix.lower() in BUILT_IN:
        return prefix.lower(), rest
    lowered = model.lower()
    if lowered.startswith(("gpt-", "chatgpt-", "o1", "o3", "o4")):
        return "openai", model
    if lowered.startswith("claude-"):
        return "anthropic", model
    return None, model


def _key_for(provider: Provider, override: str | None) -> str | None:
    if override:
        return override
    settings = get_settings()
    for field in provider.key_fields:
        value = getattr(settings, field, None)
        if value is not None and value.get_secret_value():
            return str(value.get_secret_value())
    if provider.name == "gemini":
        import os

        return os.environ.get("GOOGLE_API_KEY")
    return None


# ------------------------------------------------------------------ calling


MAX_ATTEMPTS = 4
RETRY_STATUSES = {408, 409, 429, 500, 502, 503, 504, 529}


def complete(
    model: str, messages: list[Message], params: dict[str, Any] | None = None
) -> Completion:
    """One chat completion, with usage and (where prices are known) cost."""
    params = dict(params or {})
    provider_name, name = split_model(model)
    if provider_name is None:
        return _complete_litellm(model, messages, params)

    provider = _providers()[provider_name]
    key = _key_for(provider, params.pop("api_key", None))
    base = str(params.pop("api_base", None) or provider.base_url).rstrip("/")
    if provider.key_fields and not key:
        field = provider.key_fields[0].upper()
        raise ProviderError(provider_name, None, f"no API key: set {field} in .env")

    if provider.style == "anthropic":
        url, headers, body = _anthropic_request(base, key or "", name, messages, params)
    else:
        url, headers, body = _openai_request(provider_name, base, key, name, messages, params)

    started = time.perf_counter()
    data = _post(provider_name, url, headers, body)
    latency_ms = round((time.perf_counter() - started) * 1000)

    if provider.style == "anthropic":
        text = "".join(
            b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"
        )
        usage = data.get("usage") or {}
        tokens_in, tokens_out = usage.get("input_tokens", 0), usage.get("output_tokens", 0)
    else:
        choice = (data.get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content") or ""
        usage = data.get("usage") or {}
        tokens_in, tokens_out = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)

    return Completion(
        text=text,
        model=model,
        input_tokens=int(tokens_in or 0),
        output_tokens=int(tokens_out or 0),
        latency_ms=latency_ms,
        cost_usd=price(provider_name, name, int(tokens_in or 0), int(tokens_out or 0)),
    )


def _openai_request(
    provider: str,
    base: str,
    key: str | None,
    model: str,
    messages: list[Message],
    params: dict[str, Any],
) -> tuple[str, dict[str, str], dict[str, Any]]:
    body: dict[str, Any] = {"model": model, "messages": messages, **params}
    if provider == "openai" and "max_tokens" in body:
        # Current OpenAI models reject max_tokens; this name works for all of them.
        body["max_completion_tokens"] = body.pop("max_tokens")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return f"{base}/chat/completions", headers, body


def _anthropic_request(
    base: str, key: str, model: str, messages: list[Message], params: dict[str, Any]
) -> tuple[str, dict[str, str], dict[str, Any]]:
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    body: dict[str, Any] = {
        "model": model,
        "max_tokens": params.pop("max_tokens", 1024),  # required by this API
        "messages": [m for m in messages if m["role"] != "system"],
        **params,
    }
    if "stop" in body:
        stop = body.pop("stop")
        body["stop_sequences"] = [stop] if isinstance(stop, str) else stop
    if system:
        body["system"] = system
    headers = {
        "Content-Type": "application/json",
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
    }
    return f"{base}/messages", headers, body


def _post(provider: str, url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    last: ProviderError | None = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            res = httpx.post(url, headers=headers, json=body, timeout=120)
        except httpx.TransportError as exc:
            last = ProviderError(provider, None, f"network error: {exc}", retryable=True)
            delay = 2.0 * 2**attempt
        else:
            if res.is_success:
                parsed = res.json()
                return parsed if isinstance(parsed, dict) else {}
            message = _error_message(res)
            retryable = res.status_code in RETRY_STATUSES
            last = ProviderError(provider, res.status_code, message, retryable)
            if not retryable:
                raise last
            delay = _retry_delay(res) or 2.0 * 2**attempt
        if attempt + 1 < MAX_ATTEMPTS:
            time.sleep(min(delay, 60.0))
    assert last is not None
    raise last


def _error_message(res: httpx.Response) -> str:
    try:
        data = res.json()
    except ValueError:
        return res.text[:300] or res.reason_phrase
    if isinstance(data, list) and data:
        data = data[0]
    err = data.get("error", data) if isinstance(data, dict) else data
    if isinstance(err, dict) and err.get("message"):
        return str(err["message"])
    return str(err)[:300]


def _retry_delay(res: httpx.Response) -> float | None:
    """The provider's own advice: a Retry-After header, or Gemini's retryDelay."""
    header = res.headers.get("retry-after")
    if header:
        try:
            return float(header)
        except ValueError:
            pass
    found = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', res.text)
    return float(found.group(1)) if found else None


def _complete_litellm(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
    try:
        import litellm
    except ModuleNotFoundError as exc:
        raise ProviderError(
            "diffscore",
            None,
            f"no built-in provider for {model!r}. Use one of "
            f"{', '.join(p + '/' for p in BUILT_IN)} or install LiteLLM for the rest: "
            'pip install "diffscore[litellm]"',
        ) from exc

    get_settings().export_provider_keys()
    litellm.suppress_debug_info = True
    started = time.perf_counter()
    response = litellm.completion(model=model, messages=messages, num_retries=3, **params)
    latency_ms = round((time.perf_counter() - started) * 1000)
    try:
        cost: float | None = float(litellm.completion_cost(completion_response=response))
    except Exception:  # unknown pricing for local/free models is normal
        cost = None
    usage = response.usage
    return Completion(
        text=response.choices[0].message.content or "",
        model=model,
        input_tokens=usage.prompt_tokens,
        output_tokens=usage.completion_tokens,
        latency_ms=latency_ms,
        cost_usd=cost,
    )


# ------------------------------------------------------------------ prices

PRICES_URL = (
    "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"
)
PRICES_MAX_AGE_S = 7 * 24 * 3600


def price(provider: str, model: str, tokens_in: int, tokens_out: int) -> float | None:
    """Dollar cost of a call, from LiteLLM's public price list. None if unknown."""
    table = price_table()
    for key in (f"{provider}/{model}", model):
        entry = table.get(key)
        if isinstance(entry, dict) and "input_cost_per_token" in entry:
            return float(
                tokens_in * entry["input_cost_per_token"]
                + tokens_out * entry.get("output_cost_per_token", 0.0)
            )
    return None


@lru_cache
def price_table() -> dict[str, Any]:
    """LiteLLM's bundled table if installed; else its public JSON, cached for a week."""
    try:
        import litellm

        return dict(litellm.model_cost)
    except ModuleNotFoundError:
        pass
    cache = Path(get_settings().prices_cache)
    if cache.is_file() and time.time() - cache.stat().st_mtime < PRICES_MAX_AGE_S:
        return _read(cache)
    try:
        res = httpx.get(PRICES_URL, timeout=10)
        res.raise_for_status()
        data = dict(res.json())
    except (httpx.HTTPError, ValueError, TypeError):
        return _read(cache) if cache.is_file() else {}  # stale beats nothing
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass  # a read-only folder costs a re-fetch next time, not the prices
    return data


def _read(path: Path) -> dict[str, Any]:
    try:
        return dict(json.loads(path.read_text(encoding="utf-8")))
    except (ValueError, OSError):
        return {}


# ------------------------------------------------------------------ pacing


def throttled(
    fn: CompleteFn,
    rpm: float | None,
    *,
    per_model: dict[str, float | None] | None = None,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> CompleteFn:
    """Space calls to each model at least 60/rpm seconds apart. `None` or 0: no limit.

    Free tiers count requests per minute per model (Gemini's flash-lite allows
    15), so pace instead of retrying into the limit. `per_model` overrides
    `rpm` for named models, e.g. the judge.
    """
    overrides = dict(per_model or {})
    if not rpm and not any(overrides.values()):
        return fn
    last: dict[str, float] = {}

    def call(model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        limit = overrides.get(model, rpm)
        if limit:
            if model in last:
                wait = last[model] + 60.0 / limit - clock()
                if wait > 0:
                    sleep(wait)
            last[model] = clock()
        return fn(model, messages, params)

    return call


def describe_error(exc: BaseException, limit: int = 300) -> str:
    """The useful part of a provider error, on one line.

    Prefer a JSON "message" field (LiteLLM wraps provider bodies that way),
    then fall back to the first line.
    """
    text = str(exc)
    found = re.search(r'"message":\s*"((?:[^"\\]|\\.)*)"', text)
    if found:
        try:
            message = str(json.loads(f'"{found.group(1)}"'))
        except json.JSONDecodeError:
            message = found.group(1)
    else:
        lines = text.strip().splitlines()
        message = lines[0] if lines else type(exc).__name__
    message = " ".join(message.split())
    return message if len(message) <= limit else message[: limit - 3] + "..."
