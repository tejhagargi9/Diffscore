"""The one place Diffscore talks to a model provider.

Everything goes through LiteLLM, so swapping providers is a model string, not
an adapter. The runner never calls this directly: it takes a `CompleteFn`, so
tests can hand it a fake model and run offline.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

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


def complete(
    model: str, messages: list[Message], params: dict[str, Any] | None = None
) -> Completion:
    """One chat completion, with usage and cost accounting.

    `params` go straight to LiteLLM (temperature, max_tokens, ...). Transient
    provider errors (429, 503) are retried with backoff by LiteLLM.
    """
    import litellm  # slow import; keep it off the CLI's startup path

    get_settings().export_provider_keys()
    litellm.suppress_debug_info = True

    started = time.perf_counter()
    response = litellm.completion(model=model, messages=messages, num_retries=3, **(params or {}))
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
    15, flash 5), and LiteLLM's short retries give up long before the window
    resets, so pace instead of retrying. `per_model` overrides `rpm` for named
    models, e.g. the judge.
    """
    overrides = {k: v for k, v in (per_model or {}).items()}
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
    """The useful part of a LiteLLM error, on one line.

    LiteLLM wraps the provider's JSON body and appends a traceback and a
    bug-report URL, so prefer the provider's own "message" field, then fall
    back to the first line.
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
