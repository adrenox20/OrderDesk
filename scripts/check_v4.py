"""Verify a private Colab export against the locked test split and install the weights."""

import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]


def check(archive):
    raw = (root / "training/v4/test.json").read_bytes()
    cases = json.loads(raw)
    manifest = json.loads(archive.read("manifest.json"))
    results = json.loads(archive.read("test-results.json"))
    metrics = json.loads(archive.read("metrics.json"))
    previous = set(json.loads((root / "training/v3/manifest.json").read_text())) | set(
        json.loads((root / "evals/fresh.json").read_text())
    )
    assert len(cases) == 500 and len(manifest) == 2800
    assert not (cases.keys() & manifest.keys() or previous & (set(cases) | set(manifest)))
    assert len({v[2] for v in [*manifest.values(), *cases.values()]}) == 3300
    assert collections.Counter(v[1] for v in manifest.values()) == {
        "train": 2500,
        "validation": 300,
    }
    assert results["test_sha256"] == hashlib.sha256(raw).hexdigest()
    assert (
        metrics["threshold"] == 0.55
        and metrics["chosen"] == max(metrics["history"], key=lambda x: x["correct"])["epoch"]
    )
    rows = results["rows"]
    assert len(rows) == 500 and {r["id"] for r in rows} == set(cases)
    for r in rows:
        assert r["label"] == cases[r["id"]][0] and 0 <= r["confidence"] <= 1
        assert r["passed"] == (not r["failures"])
        if r["status"] == "uncertain":
            assert not r["passed"] and r["confidence"] < metrics["threshold"]
        if r["passed"]:
            assert r["route"] == r["label"]
    for k in ["all", *sorted({r["label"] for r in rows})]:
        group = [r for r in rows if k == "all" or r["label"] == k]
        print(
            k,
            len(group),
            *[sum(r[col] == r["label"] for r in group) for col in ("v3", "raw")],
            sum(r["passed"] for r in group),
            sum(r["status"] == "uncertain" for r in group),
        )
    correct = sum(r["passed"] for r in rows)
    n = len(rows)
    p = correct / n
    z = 1.96
    mid = p + z * z / (2 * n)
    delta = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    print("Wilson interval", [(mid + d) / (1 + z * z / n) for d in [-delta, delta]])
    print(
        "Failures", collections.Counter((r["label"], r["status"]) for r in rows if not r["passed"])
    )
    print("Validation", metrics)
    report = json.loads(archive.read("eval-peft-v4.json"))
    assert (
        report["cases_sha256"]
        == hashlib.sha256((root / "evals/cases.json").read_bytes()).hexdigest()
    )
    print(
        "Dialogues",
        report["passed"],
        report["scenarios"],
        report["turns_passed"],
        [c["id"] for c in report["results"] if not c["passed"]],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    with ZipFile(args.archive) as archive:
        check(archive)
        if args.install:
            target = root / ".runtime/v4"
            target.mkdir(exist_ok=True, parents=True)
            for f in ("adapter_config.json", "adapter_model.safetensors"):
                (target / f).write_bytes(archive.read(f))
