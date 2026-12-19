"""Run in the private Colab workspace. Keep customer text out of exported reports."""

import hashlib
import json
from pathlib import Path

import pytest

from .evaluation import run
from .scope import outside_scope
from .v3 import V3Planner


def replay(planner):
    texts = json.loads(Path(".runtime/test.json").read_text())
    manifest = json.loads(Path("training/v3/manifest.json").read_text())
    previous = json.loads(Path("artifacts/colab-v3.json").read_text())["tuned"]
    rows = []
    for row in previous:
        uid = row["id"]
        text = texts[uid]
        assert manifest[uid] == [row["label"], "test", hashlib.sha256(text.encode()).hexdigest()]
        raw = planner.classify([text])[0]
        guarded = "unsupported" if outside_scope(text) else raw
        rows.append(
            dict(id=uid, label=row["label"], previous=row["prediction"], raw=raw, guarded=guarded)
        )
    assert len(rows) == len(texts) == 56
    return rows


def verify(planner):
    out = Path("reports")
    out.mkdir(exist_ok=True)
    rows = replay(planner)
    (out / "scope-v3.json").write_text(json.dumps(rows, indent=2))
    print(
        "Intent scores",
        {k: sum(r[k] == r["label"] for r in rows) for k in ("previous", "raw", "guarded")},
    )
    report = run(planner)
    (out / "eval-peft-v3.json").write_text(json.dumps(report, indent=2))
    print(
        "Dialogues",
        report["passed"],
        "of",
        report["scenarios"],
        [r["id"] for r in report["results"] if not r["passed"]],
    )
    # Repeat the same HTTP tests with real inference, keeping the rules suite intact.
    assert pytest.main(["-q", "tests"]) == 0
    import test_http

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(test_http, "RulesPlanner", lambda: planner)
        assert pytest.main(["-q", "tests/test_http.py"]) == 0
    print("Integration complete")


if __name__ == "__main__":
    verify(V3Planner())
