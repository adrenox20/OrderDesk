import hashlib
import json
import tempfile
from pathlib import Path

from orderdesk.evaluation import check, run
from orderdesk.fresh import STATUS
from orderdesk.service import Desk, Session
from orderdesk.store import Store
from orderdesk.v3 import ADAPTER


def score(p):
    manifest = Path("training/v4/test.json").read_bytes()
    cases = json.loads(manifest)
    texts = json.loads(Path(".runtime/v4test.json").read_text())
    assert len(cases) == 500 and cases.keys() == texts.keys()
    assert all(hashlib.sha256(texts[k].encode()).hexdigest() == v[2] for k, v in cases.items())
    out = Path("export")
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, (uid, (label, source, _)) in enumerate(cases.items()):
            text = texts[uid]
            raw, conf = p.predict(text)
            desk = Desk(Store(Path(tmp) / f"{uid}.sqlite"), p)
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
                    confidence=conf,
                    route=route,
                    status=reply["status"],
                    passed=not failures,
                    failures=failures,
                )
            )
    print(
        "First turns",
        sum(r["passed"] for r in rows),
        "raw",
        sum(r["raw"] == r["label"] for r in rows),
        "abstentions",
        sum(r["status"] == "uncertain" for r in rows),
        flush=True,
    )
    results = dict(test_sha256=hashlib.sha256(manifest).hexdigest(), rows=rows)
    (out / "test-results.json").write_text(json.dumps(results, indent=1))
    report = run(p)
    (out / "eval-peft-v4.json").write_text(json.dumps(report, indent=1))
    print(
        "Dialogues",
        report["passed"],
        [r["id"] for r in report["results"] if not r["passed"]],
        flush=True,
    )
    p.model.load_adapter(str(ADAPTER), adapter_name="previous")
    p.model.set_adapter("previous")
    p.model.eval()
    for row in rows:
        row["v3"] = p.predict(texts[row["id"]])[0]
    p.model.set_adapter("default")
    p.model.eval()
    print("Previous adapter", sum(r["v3"] == r["label"] for r in rows), flush=True)
    (out / "test-results.json").write_text(json.dumps(results, indent=1))
