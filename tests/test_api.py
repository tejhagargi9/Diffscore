"""The HTTP API end to end: SQLite, fakeredis, jobs run inline, a fake model."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import fakeredis
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from rq import Queue
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from diffscore import api, jobs
from diffscore.config import get_settings
from diffscore.db import Cache, Run
from diffscore.llm import Completion, Message

OWNER = {"Authorization": "Bearer owner-secret"}
VISITOR_KEY = "AIzaVisitorKey0000000000000000000"


def suite_yaml(name: str = "s", prompt: str = "Be helpful.", cases: int = 3) -> str:
    body = "\n".join(
        f"  - {{id: c{i}, input: q{i}, graders: [{{contains: good}}]}}" for i in range(cases)
    )
    return f"name: {name}\nmodel: gemini/fake-model\nprompt: {prompt}\ncases:\n{body}\n"


class FakeModel:
    """Says 'good', except under the prompt 'Be terse.' for q0 and q1."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def __call__(self, model: str, messages: list[Message], params: dict[str, Any]) -> Completion:
        self.calls.append(params)
        bad = messages[0]["content"] == "Be terse." and messages[-1]["content"] in {"q0", "q1"}
        return Completion("bad" if bad else "good", model, 3, 2, 10, 0.0001)


@pytest.fixture
def model() -> FakeModel:
    return FakeModel()


@pytest.fixture
def client(
    engine: Engine, model: FakeModel, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    (tmp_path / "samples").mkdir()
    (tmp_path / "samples" / "demo.yaml").write_text(suite_yaml("demo"), encoding="utf-8")
    env = {
        "API_KEY": "owner-secret",
        "FERNET_KEY": Fernet.generate_key().decode(),
        "SAMPLES_DIR": str(tmp_path / "samples"),
        "PUBLIC_PROJECTS": "sample,playground",
        "ANON_RUNS_PER_HOUR": "3",
        "MAX_CASES_ANONYMOUS": "5",
        "QUEUE_SYNC": "true",
    }
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()

    def new_session() -> Session:
        return Session(engine, expire_on_commit=False)

    def session_dep() -> Iterator[Session]:
        s = new_session()
        try:
            yield s
        finally:
            s.close()

    redis = fakeredis.FakeRedis()
    monkeypatch.setattr(jobs, "make_session", new_session)
    monkeypatch.setattr(jobs, "_paced", lambda: model)
    api.app.dependency_overrides[api.get_session] = session_dep
    api.app.dependency_overrides[api.get_redis] = lambda: redis
    api.app.dependency_overrides[api.get_queue] = lambda: Queue(
        "t", connection=redis, is_async=False
    )
    with TestClient(api.app) as c:
        yield c
    api.app.dependency_overrides.clear()
    get_settings.cache_clear()


# ------------------------------------------------------------------ owner


def test_health(client: TestClient) -> None:
    from diffscore import __version__

    assert client.get("/api/health").json() == {
        "status": "ok", "version": __version__, "auth": "on", "queue": "inline",
    }  # fmt: skip


def test_owner_runs_a_suite_and_reads_the_diff(client: TestClient) -> None:
    first = client.post("/api/runs", json={"suite_yaml": suite_yaml()}, headers=OWNER)
    assert first.status_code == 201, first.text
    a = first.json()["run_id"]
    assert first.json()["case_count"] == 3

    progress = client.get(f"/api/runs/{a}/progress", headers=OWNER).json()
    assert progress == {"id": a, "status": "completed", "done": 3, "total": 3}

    detail = client.get(f"/api/runs/{a}", headers=OWNER).json()
    assert detail["run"]["passed"] == 3
    assert detail["run"]["is_baseline"]  # the first completed run became the baseline
    assert detail["cases"][0]["input"] == "q0"
    assert detail["cases"][0]["grades"][0]["grader"] == "contains"

    b = client.post(
        "/api/runs", json={"suite_yaml": suite_yaml(prompt="Be terse.")}, headers=OWNER
    ).json()["run_id"]
    d = client.get(f"/api/runs/{b}/diff", headers=OWNER).json()
    assert (d["regressed"], d["improved"], d["unchanged"]) == (2, 0, 1)
    assert d["verdict"] == "no_change"
    assert d["headline"] == "no significant change (p = 0.50)"
    assert d["what_changed"] == "prompt changed"
    assert d["too_small_note"].startswith("only 3 comparable cases")
    assert d["baseline"]["id"] == a and d["candidate"]["id"] == b

    assert (
        client.get(f"/api/diff?baseline={a}&candidate={b}", headers=OWNER).json()["regressed"] == 2
    )


def test_rerun_is_free_and_spend_is_reported(client: TestClient, model: FakeModel) -> None:
    client.post("/api/runs", json={"suite_yaml": suite_yaml()}, headers=OWNER)
    calls = len(model.calls)
    again = client.post("/api/runs", json={"suite_yaml": suite_yaml()}, headers=OWNER).json()
    assert len(model.calls) == calls
    run = client.get(f"/api/runs/{again['run_id']}", headers=OWNER).json()["run"]
    assert (run["cache_hits"], run["tokens"]) == (3, 0)


def test_suite_errors_come_back_as_problems(client: TestClient) -> None:
    bad = suite_yaml().replace("contains", "contain")
    r = client.post("/api/runs", json={"suite_yaml": bad}, headers=OWNER)
    assert r.status_code == 422
    assert "did you mean 'contains'" in r.json()["detail"]["problems"][0]


def test_submitted_suites_cannot_read_server_files(client: TestClient) -> None:
    sneaky = "name: s\nprompt_file: ../../.env\ncases:\n  - {id: a, input: b}\n"
    r = client.post("/api/runs", json={"suite_yaml": sneaky}, headers=OWNER)
    assert r.status_code == 422
    assert "file references" in r.json()["detail"]["problems"][0]

    judge = (
        "name: s\nprompt: p\ngraders:\n  - judge:\n      context_file: /etc/passwd\n"
        "      rubric: [{name: ok, description: anything at all}]\ncases:\n  - {id: a, input: b}\n"
    )
    assert client.post("/api/runs", json={"suite_yaml": judge}, headers=OWNER).status_code == 422


def test_baseline_endpoint_needs_the_owner(client: TestClient) -> None:
    a = client.post("/api/runs", json={"suite_yaml": suite_yaml()}, headers=OWNER).json()["run_id"]
    b = client.post("/api/runs", json={"suite_yaml": suite_yaml()}, headers=OWNER).json()["run_id"]
    assert client.post(f"/api/runs/{b}/baseline").status_code == 401
    r = client.post(f"/api/runs/{b}/baseline", headers=OWNER)
    assert r.status_code == 200 and r.json()["is_baseline"]
    assert not client.get(f"/api/runs/{a}", headers=OWNER).json()["run"]["is_baseline"]


# ------------------------------------------------------------------ visitors


def test_visitors_see_public_projects_only(client: TestClient) -> None:
    private = client.post("/api/runs", json={"suite_yaml": suite_yaml()}, headers=OWNER)
    rid = private.json()["run_id"]
    assert client.get("/api/runs").json() == []
    assert client.get(f"/api/runs/{rid}").status_code == 404  # not 403: no existence leak
    assert client.get(f"/api/runs/{rid}/progress").status_code == 404
    assert client.get("/api/suites").json() == []
    owner_view = client.get("/api/suites", headers=OWNER).json()
    assert owner_view[0]["judge_graders"] == [] and owner_view[0]["runs"] == 1
    assert len(client.get("/api/runs", headers=OWNER).json()) == 1


def test_wrong_api_key_is_a_visitor(client: TestClient) -> None:
    client.post("/api/runs", json={"suite_yaml": suite_yaml()}, headers=OWNER)
    assert client.get("/api/runs", headers={"Authorization": "Bearer nope"}).json() == []


def test_visitors_can_run_samples_on_the_server_key(client: TestClient) -> None:
    samples = client.get("/api/samples").json()
    assert samples == [
        {
            "name": "demo",
            "suite": "demo",
            "cases": 3,
            "model": "gemini/fake-model",
            "has_judge": False,
        }
    ]
    r = client.post("/api/samples/demo/runs")
    assert r.status_code == 201
    run = client.get(f"/api/runs/{r.json()['run_id']}").json()["run"]
    assert (run["project"], run["status"], run["passed"]) == ("sample", "completed", 3)
    assert client.post("/api/samples/nope/runs").status_code == 404


def test_visitor_runs_need_their_own_key(client: TestClient) -> None:
    r = client.post("/api/runs", json={"suite_yaml": suite_yaml()})
    assert r.status_code == 403
    assert "bring your own provider key for: gemini" in r.json()["detail"]


def test_visitor_key_is_used_once_then_wiped(
    client: TestClient, model: FakeModel, engine: Engine
) -> None:
    r = client.post(
        "/api/runs",
        json={"suite_yaml": suite_yaml(), "provider_keys": {"gemini": VISITOR_KEY}},
    )
    assert r.status_code == 201, r.text
    assert VISITOR_KEY not in r.text
    assert all(c.get("api_key") == VISITOR_KEY for c in model.calls)  # their key, not ours

    rid = r.json()["run_id"]
    body = client.get(f"/api/runs/{rid}").text
    assert VISITOR_KEY not in body
    with Session(engine) as s:
        run = s.get(Run, rid)
        assert run is not None and run.suite.project.name == "playground"
        assert run.provider_keys_encrypted is None  # wiped when the run finished
        cached = s.scalars(select(Cache)).all()
        assert cached and all(VISITOR_KEY not in c.key + c.output for c in cached)


@pytest.mark.parametrize(
    ("yaml_text", "message"),
    [
        (suite_yaml(cases=6), "capped at 5"),
        (suite_yaml() + "params: {api_base: 'http://169.254.169.254'}\n", "api_base"),
        (suite_yaml().replace("gemini/fake-model", "ollama/llama3"), "aren't available"),
    ],
)
def test_visitor_guardrails(client: TestClient, yaml_text: str, message: str) -> None:
    r = client.post(
        "/api/runs", json={"suite_yaml": yaml_text, "provider_keys": {"gemini": VISITOR_KEY}}
    )
    assert r.status_code == 422
    assert message in r.json()["detail"]


def test_visitors_are_rate_limited(client: TestClient) -> None:
    for _ in range(3):
        assert client.post("/api/samples/demo/runs").status_code == 201
    r = client.post("/api/samples/demo/runs")
    assert r.status_code == 429
    assert "Retry-After" in r.headers
    assert client.post("/api/samples/demo/runs", headers=OWNER).status_code == 201


# ------------------------------------------------------------------ provider keys


def test_project_keys_are_write_only(client: TestClient, engine: Engine) -> None:
    client.post("/api/runs", json={"suite_yaml": suite_yaml()}, headers=OWNER)
    url = "/api/projects/default/provider-keys"
    assert client.put(url, json={"keys": {"gemini": VISITOR_KEY}}).status_code == 401

    r = client.put(url, json={"keys": {"gemini": VISITOR_KEY}}, headers=OWNER)
    assert r.json() == {"project": "default", "providers": ["gemini"]}
    assert VISITOR_KEY not in r.text
    assert VISITOR_KEY not in client.get(url, headers=OWNER).text

    with Session(engine) as s:
        from diffscore.db import Project

        blob = s.scalar(select(Project.provider_keys_encrypted).where(Project.name == "default"))
        assert blob is not None and VISITOR_KEY.encode() not in blob  # ciphertext at rest

    bad = client.put(url, json={"keys": {"myspace": "x"}}, headers=OWNER)
    assert bad.status_code == 422
    gone = client.delete(f"{url}/gemini", headers=OWNER).json()
    assert gone["providers"] == []
