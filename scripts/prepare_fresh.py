"""Rebuild both private evaluation inputs from the pinned TWCS CSV."""

import csv
import hashlib
import json
import re
import sys
from pathlib import Path

from training.v3.source import clean


def normalize(text):
    return re.sub(r"[\W_]+", "", text.casefold())


def prepare(path):
    old = json.loads(Path("training/v3/manifest.json").read_text())
    fresh = json.loads(Path("evals/fresh.json").read_text())
    remaining = set(old) | set(fresh)
    assert len(remaining) == len(old) + len(fresh)
    seen = {
        normalize(r["text"])
        for group in json.loads(Path("training/v2/dataset.json").read_text()).values()
        for r in group
    }
    seen.update(
        normalize(s)
        for f in ["phrases", "unseen"]
        for group in json.loads(Path(f"training/{f}.json").read_text()).values()
        for s in group
    )
    seen.update(
        normalize(t["message"])
        for case in json.loads(Path("evals/cases.json").read_text())
        for t in case["turns"]
    )
    authors = set()
    outputs = {"fresh": {}, "test": {}}
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            uid = row["tweet_id"]
            if uid not in remaining:
                continue
            remaining.remove(uid)
            text = clean(row["text"])
            spec = fresh.get(uid) or old[uid]
            assert hashlib.sha256(text.encode()).hexdigest() == spec[2]
            assert row["inbound"].lower() == "true"
            assert row["author_id"] not in authors and normalize(text) not in seen
            authors.add(row["author_id"])
            seen.add(normalize(text))
            if uid in fresh:
                outputs["fresh"][uid] = text
            elif spec[1] == "test":
                outputs["test"][uid] = text
            if not remaining:
                break
    assert not remaining
    Path(".runtime").mkdir(exist_ok=True)
    for key, data in outputs.items():
        Path(f".runtime/{key}.json").write_text(json.dumps(data))


if __name__ == "__main__":
    prepare(sys.argv[1])
