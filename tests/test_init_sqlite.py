"""`diffscore init` and the zero-setup SQLite database a pip user gets."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text
from typer.testing import CliRunner

from diffscore import cli
from diffscore.db.migrate import current_revision, ensure_sqlite_schema, head_revision
from diffscore.suite import load_suite


def test_init_writes_a_suite_that_validates(tmp_path: Path) -> None:
    result = CliRunner().invoke(cli.app, ["init", str(tmp_path)])
    assert result.exit_code == 0, result.output
    for rel in ("evals/example.yaml", "evals/prompts/example.md", ".env"):
        assert (tmp_path / rel).is_file(), rel
    assert "diffscore run" in result.output

    spec = load_suite(tmp_path / "evals" / "example.yaml").spec
    assert len(spec.cases) == 10
    assert "Kettlewise" in spec.prompt  # prompt_file resolved beside the suite
    assert "GEMINI_API_KEY=" in (tmp_path / ".env").read_text(encoding="utf-8")


def test_init_never_overwrites_without_force(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("GEMINI_API_KEY=mine\n", encoding="utf-8")
    result = CliRunner().invoke(cli.app, ["init", str(tmp_path)])
    assert "kept" in result.output
    assert env.read_text(encoding="utf-8") == "GEMINI_API_KEY=mine\n"  # their key survives

    CliRunner().invoke(cli.app, ["init", str(tmp_path), "--force"])
    assert "mine" not in env.read_text(encoding="utf-8")


def test_a_fresh_sqlite_file_gets_the_latest_schema(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{(tmp_path / 'd.db').as_posix()}")
    ensure_sqlite_schema(engine)
    tables = set(inspect(engine).get_table_names())
    assert {"run", "result", "grade", "cache", "judge_calibration", "alembic_version"} <= tables
    assert current_revision(engine) == head_revision()

    ensure_sqlite_schema(engine)  # second call: nothing to do
    assert current_revision(engine) == head_revision()
    engine.dispose()


def test_someone_elses_tables_are_left_alone(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{(tmp_path / 'other.db').as_posix()}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE notes (id INTEGER PRIMARY KEY)"))
    ensure_sqlite_schema(engine)
    assert set(inspect(engine).get_table_names()) == {"notes"}
    engine.dispose()


def test_the_cli_works_with_no_database_setup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What a pip user sees: no Docker, no migrate, `diffscore runs` just works."""
    from diffscore.config import get_settings
    from diffscore.db import session as db_session

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///.diffscore/diffscore.db")
    get_settings.cache_clear()
    db_session.get_engine.cache_clear()
    try:
        result = CliRunner().invoke(cli.app, ["runs"])
        assert result.exit_code == 0, result.output
        assert "no runs yet" in result.output
        assert (tmp_path / ".diffscore" / "diffscore.db").is_file()
    finally:
        db_session.get_engine().dispose()
        db_session.get_engine.cache_clear()
        get_settings.cache_clear()


def test_missing_extra_message_names_the_extra(monkeypatch: pytest.MonkeyPatch) -> None:
    """Rich treats [server] as a style tag unless escaped; the hint must survive."""
    import importlib.util

    real = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util, "find_spec", lambda name, *a: None if name == "uvicorn" else real(name, *a)
    )
    result = CliRunner().invoke(cli.app, ["serve"])
    assert result.exit_code == 2
    assert 'pip install "diffscore[server]"' in " ".join(result.output.split())
