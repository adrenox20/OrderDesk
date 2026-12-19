"""Single-turn TWCS evaluation with frozen expectations and no exported post text."""

import hashlib
import json
import tempfile
from pathlib import Path

from .evaluation import check
from .service import Desk, Session
from .store import Store

STATUS = dict(
    track="clarify",
    **{"return": "clarify"},
    policy="policy_answer",
    handoff="handoff",
    unsupported="unsupported",
    greeting="greeting",
)


def evaluate(planner):
    manifest = Path("evals/fresh.json").read_bytes()
    cases = json.loads(manifest)
    texts = json.loads(Path(".runtime/fresh.json").read_text())
    assert cases.keys() == texts.keys()
    assert not cases.keys() & json.loads(Path("training/v3/manifest.json").read_text()).keys()
    rows = []
    with tempfile.TemporaryDirectory() as td:
        for uid, (label, source, digest) in cases.items():
            text = texts[uid]
            assert hashlib.sha256(text.encode()).hexdigest() == digest
            desk = Desk(Store(Path(td) / f"{uid}.sqlite"), planner)
            raw = planner.classify([text])[0]
            reply = desk.chat(Session("alice"), text)
            route = next(
                (e["intent"] for e in reply["trace"] if e["stage"] == "plan"), reply["status"]
            )
            expected = dict(status=STATUS[label], writes=0)
            if source:
                expected["source"] = source
            if label == "handoff":
                expected["source"] = "HELP-01"
            if label in ("track", "return"):
                expected["contains"] = ["order number"]
            failures = check(expected, reply, len(desk.store.returns("alice")))
            if route != label:
                failures.append("wrong route")
            if reply["pending"] or not reply["answer"]:
                failures.append("pending action or empty answer")
            rows.append(
                dict(
                    id=uid,
                    label=label,
                    raw=raw,
                    route=route,
                    status=reply["status"],
                    sources=[s["id"] for s in reply["sources"]],
                    failures=failures,
                    passed=not failures,
                )
            )
    Path("reports").mkdir(exist_ok=True)
    Path("reports/fresh.json").write_text(
        json.dumps(dict(manifest_sha256=hashlib.sha256(manifest).hexdigest(), rows=rows), indent=2)
    )
    print(
        "Fresh results",
        len(rows),
        "raw",
        sum(r["raw"] == r["label"] for r in rows),
        "routed",
        sum(r["route"] == r["label"] for r in rows),
        "passed",
        sum(r["passed"] for r in rows),
    )
