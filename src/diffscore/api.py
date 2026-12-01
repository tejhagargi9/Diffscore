"""HTTP API for the web app.

Routes are thin: they call the same service functions as the CLI (`prepare_run`,
`diff_runs`, `run_detail`, ...) and only translate to and from JSON. No business
logic lives here.

Access model (v1, single user):
- With `Authorization: Bearer <API_KEY>` you can read and do everything.
- Without it you can read the public projects (PUBLIC_PROJECTS, default
  `sample` and `playground`), run a curated sample suite, or run your own suite
  with your own provider key. Both are rate limited per IP, and own-key runs are
  capped at MAX_CASES_ANONYMOUS cases. Your key is encrypted, used for that run
  only, and wiped when it finishes.
- If API_KEY is unset (local development) every request is treated as the owner.

    uvicorn diffscore.api:app --reload
"""

from __future__ import annotations

import hmac
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from redis import Redis
from rq import Queue
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from diffscore import __version__, jobs
from diffscore.config import get_settings
from diffscore.db import JudgeCalibration, Project, Run, Suite
from diffscore.db.session import make_session
from diffscore.diffing import (
    Diff,
    DiffError,
    baseline_ids,
    diff_runs,
    previous_run,
    set_baseline,
    suite_baseline,
)
from diffscore.graders import GraderConfigError
from diffscore.judge import parse_config
from diffscore.labeling import judges_in_run
from diffscore.queries import RunRow, list_runs, load_run, run_detail
from diffscore.runner import prepare_run
from diffscore.secrets import (
    PROVIDERS,
    SecretsError,
    decrypt_keys,
    encrypt_keys,
    init_sentry,
    install_log_redaction,
    provider_for,
)
from diffscore.suite import SuiteError, SuiteFile, load_suite, load_suite_text

install_log_redaction()
init_sentry()

app = FastAPI(
    title="Diffscore API",
    version=__version__,
    description="Pre-deploy regression tests for LLM prompts, with scoring you can verify.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list(),
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

# Model params a visitor may set. Anything else (api_base, base_url, headers ...)
# could point the server's HTTP client at an internal address.
VISITOR_PARAMS = {"max_tokens", "temperature", "top_p", "stop", "seed", "response_format"}

PLAYGROUND = "playground"
SAMPLE = "sample"
MAX_SUITE_BYTES = 200_000


# ------------------------------------------------------------------ dependencies


def get_session() -> Iterator[Session]:
    session = make_session()
    try:
        yield session
    finally:
        session.close()


def get_redis() -> Redis:
    return jobs.redis_connection()


def get_queue(redis: Annotated[Redis, Depends(get_redis)]) -> Queue:
    return jobs.get_queue(redis)


@dataclass(frozen=True)
class Viewer:
    owner: bool
    ip: str

    @property
    def projects(self) -> set[str] | None:
        """Projects this viewer may read; None means all of them."""
        return None if self.owner else get_settings().public_project_set()

    def can_read(self, project: str) -> bool:
        return self.projects is None or project in self.projects


def viewer(request: Request, authorization: Annotated[str | None, Header()] = None) -> Viewer:
    settings = get_settings()
    secret = settings.api_key.get_secret_value() if settings.api_key else ""
    if not secret:
        owner = True  # local development: no API_KEY configured
    else:
        token = (authorization or "").removeprefix("Bearer ").strip()
        owner = bool(token) and hmac.compare_digest(token, secret)
    ip = request.client.host if request.client else "unknown"
    if settings.trust_proxy and (fwd := request.headers.get("x-forwarded-for")):
        ip = fwd.split(",")[0].strip()
    return Viewer(owner=owner, ip=ip)


def owner_only(v: Annotated[Viewer, Depends(viewer)]) -> Viewer:
    if not v.owner:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "this needs the API key")
    return v


SessionDep = Annotated[Session, Depends(get_session)]
ViewerDep = Annotated[Viewer, Depends(viewer)]
OwnerDep = Annotated[Viewer, Depends(owner_only)]
QueueDep = Annotated[Queue, Depends(get_queue)]
RedisDep = Annotated[Redis, Depends(get_redis)]


def rate_limit(redis: Redis, v: Viewer) -> None:
    """Anonymous runs: a fixed number per IP per hour. The owner is not limited."""
    if v.owner:
        return
    hour = int(time.time() // 3600)
    key = f"diffscore:rl:{v.ip}:{hour}"
    count = int(redis.incr(key))
    if count == 1:
        redis.expire(key, 3600)
    limit = get_settings().anon_runs_per_hour
    if count > limit:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"limit of {limit} runs an hour reached; try again later",
            headers={"Retry-After": str(3600 - int(time.time()) % 3600)},
        )


# ------------------------------------------------------------------ response models


class RunOut(BaseModel):
    id: int
    suite: str
    suite_id: int
    project: str
    model: str
    status: str
    created_at: datetime
    finished_at: datetime | None
    error: str | None
    passed: int
    failed: int
    errors: int
    ungraded: int
    done: int
    case_count: int
    cache_hits: int
    tokens: int
    cost_usd: float
    is_baseline: bool

    @classmethod
    def of(cls, r: RunRow, baselines: set[int]) -> RunOut:
        return cls(
            id=r.id,
            suite=r.suite,
            suite_id=r.suite_id,
            project=r.project,
            model=r.model,
            status=r.status,
            created_at=r.created_at,
            finished_at=r.finished_at,
            error=r.error,
            passed=r.outcomes["pass"],
            failed=r.outcomes["fail"],
            errors=r.outcomes["error"],
            ungraded=r.outcomes["ungraded"],
            done=r.done,
            case_count=r.case_count,
            cache_hits=r.cache_hits,
            tokens=r.tokens,
            cost_usd=float(r.cost),
            is_baseline=r.id in baselines,
        )


class GradeOut(BaseModel):
    grader: str
    verdict: str
    score: float
    reason: str | None
    details: dict[str, Any]


class CaseOut(BaseModel):
    key: str
    outcome: str
    failures: list[str]
    input: str
    expect: str | None
    output: str | None
    latency_ms: int | None
    tokens: int | None
    cache_hit: bool
    grades: list[GradeOut]


class RunDetailOut(BaseModel):
    run: RunOut
    cases: list[CaseOut]


class ProgressOut(BaseModel):
    id: int
    status: str
    done: int
    total: int


class IntervalOut(BaseModel):
    mean: float
    low: float
    high: float
    level: float
    excludes_zero: bool


class CaseDiffOut(BaseModel):
    key: str
    change: str
    before: str | None
    after: str | None
    score_before: float | None
    score_after: float | None
    why: list[str]


class DiffOut(BaseModel):
    baseline: RunOut
    candidate: RunOut
    verdict: str
    headline: str
    p_value: float
    method: str
    alpha: float
    regressed: int
    improved: int
    unchanged: int
    new: int
    removed: int
    excluded: int
    interval: IntervalOut | None
    what_changed: str
    too_small_note: str | None
    exit_code: int
    cases: list[CaseDiffOut]


class CalibrationOut(BaseModel):
    grader: str
    version: str
    judge_model: str
    labels: int
    kappa: float | None
    agreement: float
    trustworthy: bool
    judge_pass_human_fail: int
    judge_fail_human_pass: int
    verbosity_r: float | None
    self_preference_ok: bool
    position_pairs: int | None
    position_consistent: int | None
    variance_cases: int | None
    variance_flipped: int | None
    evidence_found: int
    evidence_total: int
    created_at: datetime


class SuiteOut(BaseModel):
    id: int
    name: str
    project: str
    baseline_run_id: int | None
    runs: int
    latest_run_id: int | None
    judge_graders: list[str]  # every judge in the suite, calibrated or not
    judges: list[CalibrationOut]  # the latest calibration of each, where one exists


class SampleOut(BaseModel):
    name: str
    suite: str
    cases: int
    model: str
    has_judge: bool


class StartRunIn(BaseModel):
    suite_yaml: str = Field(max_length=MAX_SUITE_BYTES)
    model: str | None = None
    # Your own keys for this run only, e.g. {"gemini": "..."}; never stored past the run.
    provider_keys: dict[str, str] | None = None


class StartedOut(BaseModel):
    run_id: int
    status: str
    case_count: int


class KeysIn(BaseModel):
    keys: dict[str, str]


class KeysOut(BaseModel):
    project: str
    providers: list[str]  # which providers have a key; never the keys themselves


# ------------------------------------------------------------------ helpers


def _run_out(session: Session, run_id: int, v: Viewer) -> RunOut:
    rows = list_runs(session, limit=1, projects=v.projects, run_id=run_id)
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no run {run_id}")
    return RunOut.of(rows[0], baseline_ids(session))


def _visible_run(session: Session, run_id: int, v: Viewer) -> Run:
    try:
        run = load_run(session, run_id)
    except LookupError:
        run = None
    if run is None or not v.can_read(run.suite.project.name):
        # 404, not 403: don't confirm that a private run exists.
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no run {run_id}")
    return run


def _diff_out(session: Session, d: Diff, v: Viewer) -> DiffOut:
    c = d.counts
    i = d.interval
    return DiffOut(
        baseline=_run_out(session, d.a.id, v),
        candidate=_run_out(session, d.b.id, v),
        verdict=d.verdict,
        headline=d.headline,
        p_value=d.p_value,
        method=d.method,
        alpha=d.alpha,
        regressed=c["regressed"],
        improved=c["improved"],
        unchanged=c["unchanged"],
        new=c["new"],
        removed=c["removed"],
        excluded=c["excluded"],
        interval=IntervalOut(
            mean=i.mean, low=i.low, high=i.high, level=i.level, excludes_zero=i.excludes_zero
        )
        if i
        else None,
        what_changed=d.what_changed,
        too_small_note=d.too_small_note,
        exit_code=d.exit_code,
        cases=[
            CaseDiffOut(
                key=x.key,
                change=x.change,
                before=x.before,
                after=x.after,
                score_before=x.score_before,
                score_after=x.score_after,
                why=x.why,
            )
            for x in d.cases
        ],
    )


def _calibration_out(row: JudgeCalibration) -> CalibrationOut:
    return CalibrationOut(
        grader=row.grader_name,
        version=row.grader_version,
        judge_model=row.judge_model,
        labels=row.labels,
        kappa=row.kappa,
        agreement=row.agreement,
        trustworthy=row.kappa is not None and row.kappa >= 0.6,
        judge_pass_human_fail=row.judge_pass_human_fail,
        judge_fail_human_pass=row.judge_fail_human_pass,
        verbosity_r=row.verbosity_r,
        self_preference_ok=row.self_preference_ok,
        position_pairs=row.position_pairs,
        position_consistent=row.position_consistent,
        variance_cases=row.variance_cases,
        variance_flipped=row.variance_flipped,
        evidence_found=row.evidence_found,
        evidence_total=row.evidence_total,
        created_at=row.created_at,
    )


def _samples() -> dict[str, Path]:
    root = Path(get_settings().samples_dir)
    if not root.is_dir():
        return {}
    return {p.relative_to(root).with_suffix("").as_posix(): p for p in sorted(root.rglob("*.yaml"))}


def _submit(
    session: Session,
    queue: Queue,
    spec: SuiteFile,
    model: str,
    provider_keys: dict[str, str] | None = None,
) -> StartedOut:
    try:
        run = prepare_run(session, spec, model=model)
    except GraderConfigError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    if provider_keys:
        run.provider_keys_encrypted = encrypt_keys(provider_keys)
        session.commit()
    jobs.enqueue_run(queue, run.id, list(run.case_keys))
    session.refresh(run)
    return StartedOut(run_id=run.id, status=run.status, case_count=len(run.case_keys))


def _models_needing_keys(spec: SuiteFile, model: str) -> set[str]:
    models = {model}
    models |= {parse_config(g.arg).judge_model() for g in spec.all_graders() if g.name == "judge"}
    return models


# ------------------------------------------------------------------ routes: reading


@app.get("/api/health")
def health() -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "version": __version__,
        "auth": "on" if settings.api_key and settings.api_key.get_secret_value() else "off",
        "queue": "inline" if settings.queue_sync else "worker",
    }


@app.get("/api/suites", response_model=list[SuiteOut])
def suites(session: SessionDep, v: ViewerDep) -> list[SuiteOut]:
    stmt = select(Suite).join(Suite.project).order_by(Suite.id)
    if v.projects is not None:
        stmt = stmt.where(Project.name.in_(v.projects))
    out = []
    for s in session.scalars(stmt):
        runs = session.scalar(select(func.count()).select_from(Run).where(Run.suite_id == s.id))
        latest = session.scalar(select(func.max(Run.id)).where(Run.suite_id == s.id))
        newest: dict[str, JudgeCalibration] = {}
        for row in session.scalars(
            select(JudgeCalibration)
            .where(JudgeCalibration.suite_id == s.id)
            .order_by(JudgeCalibration.id)
        ):
            newest[row.grader_name] = row
        out.append(
            SuiteOut(
                id=s.id,
                name=s.name,
                project=s.project.name,
                baseline_run_id=s.baseline_run_id,
                runs=runs or 0,
                latest_run_id=latest,
                judge_graders=judges_in_run(session, latest) if latest else [],
                judges=[_calibration_out(r) for r in newest.values()],
            )
        )
    return out


@app.get("/api/runs", response_model=list[RunOut])
def runs(
    session: SessionDep, v: ViewerDep, suite_id: int | None = None, limit: int = 50
) -> list[RunOut]:
    rows = list_runs(session, limit=min(limit, 200), projects=v.projects, suite_id=suite_id)
    baselines = baseline_ids(session)
    return [RunOut.of(r, baselines) for r in rows]


@app.get("/api/runs/{run_id}", response_model=RunDetailOut)
def run(run_id: int, session: SessionDep, v: ViewerDep) -> RunDetailOut:
    _visible_run(session, run_id, v)
    row, cases = run_detail(session, run_id)
    return RunDetailOut(
        run=RunOut.of(row, baseline_ids(session)),
        cases=[
            CaseOut(
                key=c.key,
                outcome=c.outcome,
                failures=c.failures,
                input=c.input,
                expect=c.expect,
                output=c.output,
                latency_ms=c.latency_ms,
                tokens=c.tokens,
                cache_hit=c.cache_hit,
                grades=[
                    GradeOut(
                        grader=g.grader,
                        verdict=g.verdict,
                        score=g.score,
                        reason=g.reason,
                        details=g.details,
                    )
                    for g in c.grades
                ],
            )
            for c in cases
        ],
    )


@app.get("/api/runs/{run_id}/progress", response_model=ProgressOut)
def progress(run_id: int, session: SessionDep, v: ViewerDep) -> ProgressOut:
    r = _visible_run(session, run_id, v)
    return ProgressOut(id=r.id, status=r.status, done=len(r.results), total=len(r.case_keys))


@app.get("/api/runs/{run_id}/diff", response_model=DiffOut)
def diff_vs_baseline(
    run_id: int, session: SessionDep, v: ViewerDep, baseline: str | None = None
) -> DiffOut:
    """Diff a run against its suite's baseline, a given run id, or 'previous'."""
    _visible_run(session, run_id, v)
    if baseline is None:
        base = suite_baseline(session, run_id)
    elif baseline == "previous":
        base = previous_run(session, run_id)
    elif baseline.isdigit():
        base = int(baseline)
    else:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "baseline is a run id or 'previous'"
        )
    if base is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "nothing to compare this run against")
    return diff(base, run_id, session, v)


@app.get("/api/diff", response_model=DiffOut)
def diff(
    baseline: int, candidate: int, session: SessionDep, v: ViewerDep, alpha: float = 0.05
) -> DiffOut:
    _visible_run(session, baseline, v)
    _visible_run(session, candidate, v)
    try:
        d = diff_runs(session, baseline, candidate, alpha=alpha)
    except DiffError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return _diff_out(session, d, v)


@app.get("/api/samples", response_model=list[SampleOut])
def samples() -> list[SampleOut]:
    out = []
    for name, path in _samples().items():
        try:
            spec = load_suite(path).spec
        except SuiteError:
            continue
        out.append(
            SampleOut(
                name=name,
                suite=spec.name,
                cases=len(spec.cases),
                model=spec.model or get_settings().default_model,
                has_judge=any(g.name == "judge" for g in spec.all_graders()),
            )
        )
    return out


# ------------------------------------------------------------------ routes: running


@app.post("/api/samples/{name:path}/runs", response_model=StartedOut, status_code=201)
def run_sample(
    name: str, session: SessionDep, v: ViewerDep, queue: QueueDep, redis: RedisDep
) -> StartedOut:
    """Run a curated suite on the server's key. Answers are cached, so repeats are free."""
    path = _samples().get(name)
    if path is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no sample {name!r}")
    rate_limit(redis, v)
    spec = load_suite(path).spec.model_copy(update={"project": SAMPLE})
    return _submit(session, queue, spec, spec.model or get_settings().default_model)


@app.post("/api/runs", response_model=StartedOut, status_code=201)
def start_run(
    body: StartRunIn, session: SessionDep, v: ViewerDep, queue: QueueDep, redis: RedisDep
) -> StartedOut:
    """Run your own suite. Visitors bring their own provider key; the owner needn't."""
    try:
        spec = load_suite_text(body.suite_yaml)
    except SuiteError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, {"problems": exc.problems}
        ) from exc
    settings = get_settings()
    model = body.model or spec.model or settings.default_model
    keys = body.provider_keys or {}

    if not v.owner:
        rate_limit(redis, v)
        cap = settings.max_cases_anonymous
        if len(spec.cases) > cap:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"{len(spec.cases)} cases; without the API key a run is capped at {cap}",
            )
        blocked = sorted(set(spec.params) - VISITOR_PARAMS)
        if blocked:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"params {blocked} need the API key; visitors may set {sorted(VISITOR_PARAMS)}",
            )
        models = _models_needing_keys(spec, model)
        unknown = sorted(m for m in models if provider_for(m) is None)
        if unknown:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"models {unknown} aren't available without the API key; "
                f"use one from {sorted(PROVIDERS)}",
            )
        needed = {provider_for(m) for m in models}
        missing = sorted(p for p in needed if p and p not in keys)
        if missing:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"bring your own provider key for: {', '.join(missing)} "
                "(it is used for this run only), or run a sample suite",
            )
        spec = spec.model_copy(update={"project": PLAYGROUND})

    try:
        return _submit(session, queue, spec, model, keys or None)
    except SecretsError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc


@app.post("/api/runs/{run_id}/baseline", response_model=RunOut)
def make_baseline(run_id: int, session: SessionDep, v: OwnerDep) -> RunOut:
    try:
        set_baseline(session, run_id)
    except DiffError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return _run_out(session, run_id, v)


# ------------------------------------------------------------------ routes: provider keys


def _project(session: Session, name: str) -> Project:
    project = session.scalar(select(Project).where(Project.name == name))
    if project is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no project {name!r}")
    return project


@app.get("/api/projects/{name}/provider-keys", response_model=KeysOut)
def get_keys(name: str, session: SessionDep, _: OwnerDep) -> KeysOut:
    project = _project(session, name)
    return KeysOut(project=name, providers=sorted(decrypt_keys(project.provider_keys_encrypted)))


@app.put("/api/projects/{name}/provider-keys", response_model=KeysOut)
def put_keys(name: str, body: KeysIn, session: SessionDep, _: OwnerDep) -> KeysOut:
    project = _project(session, name)
    try:
        keys = decrypt_keys(project.provider_keys_encrypted) | body.keys
        project.provider_keys_encrypted = encrypt_keys(keys)
    except SecretsError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    session.commit()
    return KeysOut(project=name, providers=sorted(keys))


@app.delete("/api/projects/{name}/provider-keys/{provider}", response_model=KeysOut)
def delete_key(name: str, provider: str, session: SessionDep, _: OwnerDep) -> KeysOut:
    if provider not in PROVIDERS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"unknown provider {provider!r}")
    project = _project(session, name)
    keys = decrypt_keys(project.provider_keys_encrypted)
    keys.pop(provider, None)
    project.provider_keys_encrypted = encrypt_keys(keys) if keys else None
    session.commit()
    return KeysOut(project=name, providers=sorted(keys))
