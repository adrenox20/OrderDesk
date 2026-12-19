"""Validate frozen split and calculate paired outcomes without loading a model."""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from zipfile import ZipFile


def read(path):
    return json.loads(Path(path).read_text())


def check(path):
    with ZipFile(path) as z:
        data = {
            key: json.loads(z.read(key + ".json"))
            for key in ["test", "results", "calibration", "eval-v5"]
        }
        assert (
            hashlib.sha256(z.read("test.json")).hexdigest()
            == "ca9f136e51ea963b9f4e58c53c62ef6f215b800e11c16045c562f39ad3e532bb"
        )
    cases = data["test"]
    rows = data["results"]
    candidates = read("training/v5/candidates.json")
    assert len(cases) == len(rows) == 500 and list(cases) == [r["id"] for r in rows]
    assert all(candidates[k] == v for k, v in cases.items())
    assert len({v[2] for v in cases.values()}) == 500
    for old in [
        "training/v3/manifest.json",
        "training/v4/manifest.json",
        "training/v4/test.json",
        "evals/fresh.json",
    ]:
        previous = read(old)
        assert not (previous.keys() & cases.keys())
        assert not ({v[2] for v in previous.values()} & {v[2] for v in cases.values()})
    for r in rows:
        assert cases[r["id"]][0] == r["label"]
        for k in ["v4", "v5"]:
            result = r[k]
            assert result["passed"] == (not result["failures"])
            if result["passed"]:
                assert result["route"] == r["label"] and result["status"] != "uncertain"
    for key in ["all", *sorted(set(r["label"] for r in rows))]:
        group = [r for r in rows if key == "all" or r["label"] == key]
        print(
            key,
            len(group),
            sum(r["raw"] == r["label"] for r in group),
            *[sum(r[k]["passed"] for r in group) for k in ["v4", "v5"]],
            *[sum(r[k]["status"] == "uncertain" for r in group) for k in ["v4", "v5"]],
        )
    print("Transitions", Counter((r["v4"]["passed"], r["v5"]["passed"]) for r in rows))
    print("Routes", Counter(r["v5"]["basis"] for r in rows))
    print("Misses", Counter((r["label"], r["v5"]["status"]) for r in rows if not r["v5"]["passed"]))
    print("Calibration", data["calibration"])
    report = data["eval-v5"]
    assert (
        hashlib.sha256(Path("evals/cases.json").read_bytes()).hexdigest() == report["cases_sha256"]
    )
    print(
        "Regression",
        report["passed"],
        report["turns_passed"],
        [
            (c["id"], t["failures"])
            for c in report["results"]
            for t in c["turns"]
            if not t["passed"]
        ],
    )
    return data


if __name__ == "__main__":
    data = check(sys.argv[1])
    if "--save" in sys.argv:
        with ZipFile(sys.argv[1]) as z:
            for key in data:
                file = key + ".json"
                Path("artifacts" if key == "eval-v5" else "training/v5", file).write_bytes(
                    z.read(file)
                )
