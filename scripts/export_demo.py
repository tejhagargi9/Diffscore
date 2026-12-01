"""Export recorded runs as static JSON for the website's demo (web/src/data/demo/).

The demo needs no API server: these files are the same JSON the API serves,
produced by the same route functions, so the web screens render them as-is.

    uv run python scripts/export_demo.py          # reads DATABASE_URL

Only fictional example suites are exported (support, tallyloop). The prompts
under test are never included; inputs, outputs, grades and verdicts are.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from diffscore import api
from diffscore.db.session import make_session

OUT = Path(__file__).resolve().parents[1] / "web" / "src" / "data" / "demo"

# The stories the demo tells. Run ids are the real ones from the recorded history.
SCENARIOS: list[dict[str, Any]] = [
    {
        "slug": "shipping-deleted",
        "title": "Someone trims the prompt and deletes the shipping policy",
        "suite": "Support bot (50 cases)",
        "baseline": 7,
        "candidate": 10,
        "lesson": "Seven shipping answers break at once. That is too many to be chance, "
        "so Diffscore calls it a regression and fails CI.",
    },
    {
        "slug": "apology-rule",
        "title": "A reasonable edit: apologise when the customer is upset",
        "suite": "Support bot (50 cases)",
        "baseline": 7,
        "candidate": 8,
        "lesson": "It fixes the angry-customer case and quietly breaks the password-safety "
        "case. One up, one down: no significant change, and you see both.",
    },
    {
        "slug": "rag-fix",
        "title": "Fixing a RAG assistant that refused whenever the answer was 'no'",
        "suite": "Tallyloop help assistant, RAG (25 cases)",
        "baseline": 21,
        "candidate": 22,
        "lesson": "Five cases improve and one regresses. The direction is good, but 25 cases "
        "can't prove it yet (p = 0.22): Diffscore won't overclaim.",
    },
]
EXTRA_RUNS = [9, 17, 18]  # browsable too: the 'be concise' edit, the judged run, triage


def dump(obj: Any) -> Any:
    return json.loads(obj.model_dump_json()) if hasattr(obj, "model_dump_json") else obj


def main() -> int:
    owner = api.Viewer(owner=True, ip="export")
    session = make_session()
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        run_ids = sorted(
            {s["baseline"] for s in SCENARIOS}
            | {s["candidate"] for s in SCENARIOS}
            | set(EXTRA_RUNS)
        )
        runs = {rid: dump(api.run(rid, session, owner)) for rid in run_ids}
        diffs = {
            f"{s['baseline']}-{s['candidate']}": dump(
                api.diff(s["baseline"], s["candidate"], session, owner)
            )
            for s in SCENARIOS
        }
        # Every other run is diffed against its suite's baseline on its own page.
        for rid in run_ids:
            try:
                d = dump(api.diff_vs_baseline(rid, session, owner))
            except api.HTTPException:
                continue  # it is the baseline
            diffs.setdefault(f"{d['baseline']['id']}-{rid}", d)
        suite_ids = {r["run"]["suite_id"] for r in runs.values()}
        suites = [dump(s) for s in api.suites(session, owner) if s.id in suite_ids]
    finally:
        session.close()

    for s in SCENARIOS:
        d = diffs[f"{s['baseline']}-{s['candidate']}"]
        s["headline"], s["verdict"] = d["headline"], d["verdict"]

    payload = {"scenarios": SCENARIOS, "runs": runs, "diffs": diffs, "suites": suites}
    path = OUT / "demo.json"
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    size = path.stat().st_size // 1024
    print(f"wrote {path} ({size} KB): {len(runs)} runs, {len(diffs)} diffs, {len(suites)} suites")
    for s in SCENARIOS:
        print(f"  {s['baseline']}->{s['candidate']}: {s['headline']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
