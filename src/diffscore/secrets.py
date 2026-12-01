"""Users' provider keys: encrypted at rest, never logged, never returned.

A portfolio project that leaks keys is worse than no project, so the rules are
enforced in one place:

- Keys are stored only as Fernet ciphertext (`project.provider_keys_encrypted`),
  with the Fernet key held in the environment (FERNET_KEY), never in the DB.
- The API only ever reports which providers have a key, never a key.
- `Redactor` scrubs anything key-shaped from log records and Sentry events.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from diffscore.config import get_settings

# Providers we accept keys for, and the LiteLLM model prefixes they serve.
PROVIDERS: dict[str, tuple[str, ...]] = {
    "gemini": ("gemini/",),
    "openai": ("openai/", "gpt-", "o1", "o3", "o4"),
    "anthropic": ("anthropic/", "claude-"),
    "groq": ("groq/",),
    "openrouter": ("openrouter/",),
}


class SecretsError(ValueError):
    pass


def _fernet() -> Fernet:
    key = get_settings().fernet_key
    if key is None or not key.get_secret_value():
        raise SecretsError(
            "FERNET_KEY is not set, so provider keys cannot be stored. Generate one with "
            "`diffscore genkey`"
        )
    try:
        return Fernet(key.get_secret_value().encode())
    except ValueError as exc:
        raise SecretsError("FERNET_KEY is not a valid Fernet key") from exc


def encrypt_keys(keys: dict[str, str]) -> bytes:
    unknown = set(keys) - set(PROVIDERS)
    if unknown:
        raise SecretsError(f"unknown provider(s) {sorted(unknown)}; use {sorted(PROVIDERS)}")
    return _fernet().encrypt(json.dumps(keys).encode())


def decrypt_keys(blob: bytes | None) -> dict[str, str]:
    if not blob:
        return {}
    try:
        data = json.loads(_fernet().decrypt(blob))
    except InvalidToken as exc:
        raise SecretsError("stored provider keys cannot be decrypted with this FERNET_KEY") from exc
    return {str(k): str(v) for k, v in data.items()}


def provider_for(model: str) -> str | None:
    lowered = model.lower()
    for provider, prefixes in PROVIDERS.items():
        if lowered.startswith(prefixes):
            return provider
    return None


# ------------------------------------------------------------------ redaction

# Shapes of real provider keys. Over-matching is fine; leaking is not.
_KEY_SHAPES = re.compile(
    r"(AIza[0-9A-Za-z_\-]{20,}|AQ\.[0-9A-Za-z_\-]{20,}|sk-[0-9A-Za-z_\-]{16,}"
    r"|gsk_[0-9A-Za-z]{16,}|sk-ant-[0-9A-Za-z_\-]{16,}|gh[opsu]_[0-9A-Za-z]{20,})"
)


def redact(text: str, extra: tuple[str, ...] = ()) -> str:
    for secret in extra:
        if secret:
            text = text.replace(secret, "[redacted]")
    return _KEY_SHAPES.sub("[redacted]", text)


class Redactor(logging.Filter):
    """Logging filter that scrubs key-shaped strings from every record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(str(record.getMessage()))
        record.args = None
        return True


def install_log_redaction() -> None:
    root = logging.getLogger()
    if not any(isinstance(f, Redactor) for f in root.filters):
        root.addFilter(Redactor())
    for handler in root.handlers:
        if not any(isinstance(f, Redactor) for f in handler.filters):
            handler.addFilter(Redactor())


def scrub_event(event: Any, _hint: Any = None) -> Any:
    """Sentry `before_send`: redact keys anywhere in the event."""
    if isinstance(event, dict):
        return {k: scrub_event(v) for k, v in event.items()}
    if isinstance(event, list):
        return [scrub_event(v) for v in event]
    if isinstance(event, str):
        return redact(event)
    return event


def init_sentry() -> None:
    dsn = get_settings().sentry_dsn
    if dsn is None or not dsn.get_secret_value():
        return
    import sentry_sdk

    sentry_sdk.init(
        dsn=dsn.get_secret_value(),
        before_send=scrub_event,
        traces_sample_rate=0.0,
    )
