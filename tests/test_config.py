from __future__ import annotations

import os

import pytest

from diffscore.config import Settings


def test_secrets_never_appear_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-very-secret")
    settings = Settings(_env_file=None)
    assert "sk-very-secret" not in repr(settings)
    assert settings.openai_api_key is not None
    assert settings.openai_api_key.get_secret_value() == "sk-very-secret"


def test_guardrail_defaults_match_spec() -> None:
    settings = Settings(_env_file=None)
    assert settings.max_tokens_per_run == 500_000
    assert settings.max_cases_anonymous == 25


def test_export_does_not_override_real_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "from-shell")
    settings = Settings(_env_file=None, groq_api_key="from-dotenv")
    settings.export_provider_keys()
    assert os.environ["GROQ_API_KEY"] == "from-shell"
