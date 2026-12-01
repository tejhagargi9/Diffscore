"""Schema management for both backends.

- **SQLite** (the default for `pip install` users): the schema creates itself
  on first use and upgrades itself after a new release. Nobody should have to
  run a migration command to try a CLI.
- **Postgres** (the hosted API and anyone who sets DATABASE_URL): migrations run
  only when asked, with `diffscore migrate`, because a shared database
  shouldn't change shape just because someone ran a command against it.
"""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect

from diffscore.db.base import Base

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


def alembic_config(url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    cfg.attributes["url"] = url
    return cfg


def head_revision() -> str | None:
    return ScriptDirectory(str(MIGRATIONS)).get_current_head()


def current_revision(engine: Engine) -> str | None:
    with engine.connect() as conn:
        return MigrationContext.configure(conn).get_current_revision()


def upgrade(url: str) -> None:
    command.upgrade(alembic_config(url), "head")


def ensure_sqlite_schema(engine: Engine) -> None:
    """Create a fresh SQLite database at the latest schema, or bring an old one up to it.

    A brand-new file gets `create_all` plus a stamp: the historical Postgres
    migrations aren't replayed on SQLite. Later releases upgrade it in batch mode.
    """
    url = engine.url.render_as_string(hide_password=False)
    tables = set(inspect(engine).get_table_names())
    if "alembic_version" not in tables:
        if tables - {"alembic_version"}:
            return  # tables from something else; don't touch them
        Base.metadata.create_all(engine)
        command.stamp(alembic_config(url), "head")
        return
    if current_revision(engine) != head_revision():
        upgrade(url)
