"""Exclude previously used accounts and freeze the challenge before training."""

import collections
import csv
import io
import json
import random
import urllib.request
from pathlib import Path

from training.v3.source import url
from training.v5.pool import clean, load, norm, sha
from training.v6.pools import training_label

OUT = Path("export")


def prepare():
    OUT.mkdir(exist_ok=True)
    old = load("training/v4/manifest.json")
    prior = load(".runtime/v5candidates.json")
    authors, seen = map(set, load(".runtime/block.json"))
    for s, a, *_ in prior.values():
        authors.add(a)
        seen.add(sha(norm(s)))
    pending = set(old)
    replay = collections.defaultdict(list)
    proposals = collections.defaultdict(list)
    with urllib.request.urlopen(url, timeout=180) as stream:
        for i, r in enumerate(csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig"))):
            if i >= 1600000:
                break
            if r["inbound"] != "True":
                continue
            uid = r["tweet_id"]
            if uid in pending:
                s = clean(r["text"])
                k, split, digest = old[uid]
                assert sha(s) == digest
                authors.add(sha(r["author_id"]))
                seen.add(sha(norm(s)))
                pending.remove(uid)
                if split == "train" and k not in ("handoff", "unsupported"):
                    replay[k].append((uid, s, k, "replay"))
                continue
            if r["in_response_to_tweet_id"]:
                continue
            s = clean(r["text"])
            if not 12 <= len(s) <= 150 or "__" in s:
                continue
            hit = training_label(s.casefold())
            if hit:
                label, reason = hit
                proposals[reason].append((uid, s, label, reason, sha(r["author_id"])))
    assert not pending
    test = {}
    texts = load(".runtime/v6candidates.json")
    for uid, (label, source, digest) in load("training/v6/candidates.json").items():
        text, a, k, ref = texts[uid]
        assert [k, ref, sha(text)] == [label, source, digest]
        h = sha(norm(text))
        if a in authors or h in seen or uid in old or uid in prior:
            continue
        authors.add(a)
        seen.add(h)
        if len(test) < 500:
            test[uid] = [k, ref, digest]
    assert len(test) == 500
    (OUT / "test.json").write_text(json.dumps(test, indent=1))
    print(
        "Frozen test",
        len(test),
        sha((OUT / "test.json").read_text()),
        collections.Counter(v[0] for v in test.values()),
        flush=True,
    )
    train = []
    rng = random.Random(361)
    for name, n in dict(
        payment=300,
        person=250,
        intervention=200,
        software=245,
        connectivity=145,
        travel=210,
        media=150,
    ).items():
        rows = proposals[name]
        rng.shuffle(rows)
        count = 0
        for uid, s, label, reason, a in rows:
            h = sha(norm(s))
            if a in authors or h in seen or uid in test or uid in old:
                continue
            authors.add(a)
            seen.add(h)
            train.append((uid, s, label, reason))
            count += 1
            if count == n:
                break
        print(name, count, flush=True)
    for k, rows in sorted(replay.items()):
        rng.shuffle(rows)
        train.extend(rows[:160])
    # Previous v5 holdout is now development data, not training material.
    dev = [(uid, prior[uid][0], k) for uid, (k, _, _) in load("training/v5/test.json").items()]
    assert len(dev) == 500 and len(train) > 1200
    assert not set(test) & {r[0] for r in train + dev}
    (OUT / "train.json").write_text(
        json.dumps({i: [k, reason, sha(s)] for i, s, k, reason in train}, indent=1)
    )
    print("Train count", len(train), collections.Counter(r[2] for r in train), flush=True)
    return train, dev
