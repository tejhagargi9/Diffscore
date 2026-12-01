"""Settings, read from the environment and an optional `.env` file.

Every variable from the spec lives here so there is one place to look. Secrets
are `SecretStr` so they never show up in a repr, a traceback or a log line.
"""

from __future__ import annotations

import os
from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Provider keys, exported to the environment when the optional LiteLLM path is used.
_PROVIDER_ENV = {
    "openrouter_api_key": "OPENROUTER_API_KEY",
    "gemini_api_key": "GEMINI_API_KEY",
    "groq_api_key": "GROQ_API_KEY",
    "openai_api_key": "OPENAI_API_KEY",
    "anthropic_api_key": "ANTHROPIC_API_KEY",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Core
    # A local SQLite file by default, so `pip install diffscore` works with no setup.
    # Postgres for the hosted API: postgresql+psycopg://user:pass@host:5432/db
    database_url: str = "sqlite:///.diffscore/diffscore.db"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: SecretStr | None = None
    fernet_key: SecretStr | None = None
    api_key: SecretStr | None = None

    # Model providers
    openrouter_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None
    ollama_base_url: str = "http://localhost:11434"
    default_model: str = "gemini/gemini-3.5-flash-lite"
    # Must differ from the model under test: models grade their own outputs generously.
    # Default fits Gemini's free tier (gemini-3.6-flash allows only 20 requests a day);
    # a stronger judge such as groq/llama-3.3-70b-versatile is worth a free Groq key.
    judge_model: str = "gemini/gemini-3.1-flash-lite"
    judge_rpm: float | None = None  # judge calls per minute when the judge has its own limit

    # Guardrails
    max_tokens_per_run: int = 500_000
    max_cases_anonymous: int = 25
    model_rpm: float | None = None  # pace model calls; Gemini's free tier allows 15/min

    # Model prices (LiteLLM's public list), refreshed weekly; used when LiteLLM isn't installed.
    prices_cache: str = ".diffscore/prices.json"

    # API and queue (Phase 5)
    queue_sync: bool = False  # run jobs inline in the API process (dev and tests)
    cors_origins: str = "http://localhost:3000,https://diffscore.space"
    public_projects: str = "sample,playground"  # readable without API_KEY
    samples_dir: str = "examples"  # curated suites anyone may run
    anon_runs_per_hour: int = 10  # per client IP
    trust_proxy: bool = False  # use X-Forwarded-For (behind Caddy/Fly)

    # Ops
    sentry_dsn: SecretStr | None = None
    public_base_url: str = "https://diffscore.space"

    def public_project_set(self) -> set[str]:
        return {p.strip() for p in self.public_projects.split(",") if p.strip()}

    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def export_provider_keys(self) -> None:
        """Make keys from `.env` visible to LiteLLM, which reads `os.environ`.

        Keys already set in the real environment win over `.env`.
        """
        for field, env_name in _PROVIDER_ENV.items():
            value: SecretStr | None = getattr(self, field)
            if value is not None and value.get_secret_value() and env_name not in os.environ:
                os.environ[env_name] = value.get_secret_value()
        os.environ.setdefault("OLLAMA_API_BASE", self.ollama_base_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
