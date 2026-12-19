"""Audit the private Colab export before installing the adapter locally."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
LOCK = "d07e15e251bdf1d39fa420565e2257c3bf0a9ebcbced9bc9024179344d9eeeb3"


def read(path):
    return json.loads((ROOT / path).read_text())


def check(z):
    assert hashlib.sha256(z.read("test.json")).hexdigest() == LOCK
    cases, rows, train, metrics, reg = [
        json.loads(z.read(f + ".json")) for f in ["test", "results", "train", "metrics", "eval-v6"]
    ]
    assert len(cases) == len(rows) == 500 and list(cases) == [r["id"] for r in rows]
    assert not cases.keys() & train.keys()
    assert len(train) == 2140 and len(set(v[2] for v in [*cases.values(), *train.values()])) == 2640
    candidates = read("training/v6/candidates.json")
    assert all(candidates[k] == v for k, v in cases.items())
    for f in [
        "training/v3/manifest.json",
        "training/v4/manifest.json",
        "training/v4/test.json",
        "evals/fresh.json",
        "training/v5/candidates.json",
    ]:
        old = read(f)
        assert not (cases.keys() & old.keys())
        assert not ({v[2] for v in cases.values()} & {v[2] for v in old.values()})
    assert (
        metrics["chosen"]
        == max(metrics["history"], key=lambda v: v["correct"] + v["handoff"] + v["unsupported"])[
            "epoch"
        ]
    )
    assert metrics["threshold"] == 0.45 and metrics["temperature"] == 0.95
    assert (
        hashlib.sha256((ROOT / "evals/cases.json").read_bytes()).hexdigest() == reg["cases_sha256"]
    )
    versions = ("v5", "weights_only", "v6")
    for r in rows:
        assert r["label"] == cases[r["id"]][0] and 0 <= r["confidence"] <= 1
        for key in versions:
            v = r[key]
            assert v["passed"] == (not v["failures"])
            if v["passed"]:
                assert v["route"] == r["label"] and v["status"] != "uncertain"
    print("Class, N, raw before, raw after, v5, new weights, v6, clarifications")
    for key in ["all", *sorted({r["label"] for r in rows})]:
        group = [r for r in rows if key == "all" or key == r["label"]]
        print(
            key,
            len(group),
            *[sum(r[k] == r["label"] for r in group) for k in ("old", "new")],
            *[sum(r[k]["passed"] for r in group) for k in versions],
            sum(r["v6"]["status"] == "uncertain" for r in group),
        )
    print("Transitions", Counter((r["v5"]["passed"], r["v6"]["passed"]) for r in rows))
    print("Misses", Counter((r["label"], r["v6"]["status"]) for r in rows if not r["v6"]["passed"]))
    print("Routes", Counter(r["v6"]["basis"] for r in rows))
    print("Validation", metrics)
    print(
        "Regression",
        reg["passed"],
        reg["turns_passed"],
        [r["id"] for r in reg["results"] if not r["passed"]],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--reports", action="store_true")
    args = parser.parse_args()
    with ZipFile(args.archive) as z:
        check(z)
        if args.install:
            target = ROOT / ".runtime/v6"
            target.mkdir(parents=True, exist_ok=True)
            for f in ["adapter_model.safetensors", "adapter_config.json", "metrics.json"]:
                (target / f).write_bytes(z.read(f))
        if args.reports:
            for f in ["metrics.json", "train.json", "test.json", "results.json", "eval-v6.json"]:
                (ROOT / ("artifacts" if f.startswith("eval") else "training/v6") / f).write_bytes(
                    z.read(f)
                )
