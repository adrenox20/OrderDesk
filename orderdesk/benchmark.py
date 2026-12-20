"""Aggregate the frozen comparison without sending individual records to the browser."""

import json

from .store import ROOT


def summary():
    rows = json.loads((ROOT / "training/v6/results.json").read_text())
    groups = []
    for label in ("all", "handoff", "unsupported", "track", "return", "policy", "greeting"):
        subset = [r for r in rows if label == "all" or r["label"] == label]
        counts = {k: sum(r[k]["passed"] for r in subset) for k in ("v5", "weights_only", "v6")}
        groups.append(dict(label=label, total=len(subset), **counts))
    return groups
