"""Paired diagnostic on identical test inputs, without further tuning."""

import json
import tempfile
from pathlib import Path

from orderdesk.evaluation import check
from orderdesk.fresh import STATUS
from orderdesk.service import Desk, Session
from orderdesk.store import Store
from orderdesk.v3 import V3Planner
from orderdesk.v4 import V4Planner


def compare(path):
    cases = json.loads(Path("training/v4/test.json").read_text())
    texts = json.loads(Path(".runtime/v4test.json").read_text())
    rows = json.loads(Path(path).read_text())["rows"]

    class Prior(V3Planner):
        def __init__(self, label):
            self.label = label

        def generate(self, system, payload):
            return self.label

    class Forced(V4Planner):
        threshold = 0.0

        def __init__(self, row):
            self.row = row

        def predict(self, message):
            return self.row["raw"], self.row["confidence"]

    with tempfile.TemporaryDirectory() as td:
        for row in rows:
            uid = row["id"]
            label, source, _ = cases[uid]
            expected = dict(status=STATUS[label], writes=0)
            if source:
                expected["source"] = source
            if label == "handoff":
                expected["source"] = "HELP-01"
            if label in ("track", "return"):
                expected["contains"] = ["order number"]
            for name, engine in [
                ("previous_chat", Prior(row["v3"])),
                ("without_fallback", Forced(row)),
            ]:
                desk = Desk(Store(Path(td) / (uid + name + ".sqlite")), engine)
                reply = desk.chat(Session("alice"), texts[uid])
                route = next(
                    (e["intent"] for e in reply["trace"] if e["stage"] == "plan"), reply["status"]
                )
                row[name] = (
                    route == label
                    and not check(expected, reply, len(desk.store.returns("alice")))
                    and not reply["pending"]
                    and bool(reply["answer"])
                )
            if row["status"] != "uncertain":
                assert row["without_fallback"] == row["passed"]
    return rows


if __name__ == "__main__":
    import sys

    rows = compare(sys.argv[1])
    for label in ["all", *sorted({r["label"] for r in rows})]:
        group = [r for r in rows if label == "all" or r["label"] == label]
        print(
            label,
            len(group),
            {
                key: sum(r[key] for r in group)
                for key in ["previous_chat", "without_fallback", "passed"]
            },
        )
    print(
        "Wins",
        sum(r["passed"] and not r["previous_chat"] for r in rows),
        "losses",
        sum(not r["passed"] and r["previous_chat"] for r in rows),
    )
