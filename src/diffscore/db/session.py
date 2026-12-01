from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from diffscore.config import get_settings


@lru_cache
def get_engine() -> Engine:
    url = make_url(get_settings().database_url)
    if url.get_backend_name() != "sqlite":
        return create_engine(url, pool_pre_ping=True)

    # SQLite: the zero-setup default. Make the folder, turn on foreign keys,
    # and create or upgrade the schema so `diffscore run` just works.
    if url.database and url.database != ":memory:":
        Path(url.database).expanduser().parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _foreign_keys(dbapi_conn: Any, _record: Any) -> None:
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    from diffscore.db.migrate import ensure_sqlite_schema

    ensure_sqlite_schema(engine)
    return engine


def make_session() -> Session:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)()
