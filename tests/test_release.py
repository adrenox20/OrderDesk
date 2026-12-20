"""Check the numbers reviewers see against the locked prediction rows."""

import json
from zipfile import ZipFile

from orderdesk.benchmark import summary
from orderdesk.store import ROOT
from scripts.check_v6 import check
from scripts.install_v6 import BUNDLE, install


def test_public_adapter(tmp_path):
    path = tmp_path / "v6"
    install(path)
    install(path)
    assert json.loads((path / "metrics.json").read_text())["threshold"] == 0.45


def test_published_results():
    class SavedRun:
        @staticmethod
        def read(name):
            folder = "artifacts" if name == "eval-v6.json" else "training/v6"
            return (ROOT / folder / name).read_bytes()

    check(SavedRun())
    rows = json.loads(SavedRun.read("results.json"))
    assert summary() == json.loads((ROOT / "site/fixtures/benchmark.json").read_bytes())
    with ZipFile(BUNDLE) as bundle:
        published = json.loads(bundle.read("results.json"))
    for group in summary():
        key = group["label"]
        selected = [r for r in rows if key == "all" or r["label"] == key]
        totals = published["all"] if key == "all" else published["per_intent"][key]
        assert totals["n"] == len(selected) == group["total"]
        for v in ("old", "new"):
            assert totals[v] == sum(r[v] == r["label"] for r in selected)
        for v in ("v5", "weights_only", "v6"):
            assert totals[v] == group[v]
