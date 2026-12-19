"""Blind, paired first-response comparison with disjoint temperature and threshold sets."""

import collections
import csv
import hashlib
import io
import json
import random
import tempfile
import urllib.request
from pathlib import Path

from orderdesk.evaluation import check, run
from orderdesk.fresh import STATUS
from orderdesk.scope import outside_scope
from orderdesk.service import Desk, Session
from orderdesk.store import Store
from orderdesk.v4 import V4Planner
from orderdesk.v5 import V5Planner, explicit_route
from training.v3.source import clean, url
from training.v4.select_test import load, norm

OUT = Path("reports")


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def freeze():
    OUT.mkdir(exist_ok=True)
    prior = load("training/v4/manifest.json")
    remaining = set(prior)
    authors, seen = map(set, load(".runtime/block.json"))
    with urllib.request.urlopen(url, timeout=150) as resp:
        for r in csv.DictReader(io.TextIOWrapper(resp, encoding="utf-8-sig")):
            uid = r["tweet_id"]
            if uid not in remaining:
                continue
            text = clean(r["text"])
            assert digest(text) == prior[uid][2]
            remaining.remove(uid)
            authors.add(digest(r["author_id"]))
            seen.add(digest(norm(text)))
            if not remaining:
                break
    assert not remaining
    candidates = load("training/v5/candidates.json")
    private = load(".runtime/v5candidates.json")
    cases = {}
    for uid, (label, source, sha) in candidates.items():
        s, a, k, ref = private[uid]
        assert [label, source, sha] == [k, ref, digest(s)]
        h = digest(norm(s))
        if a in authors or h in seen or uid in prior:
            continue
        cases[uid] = [k, source, sha]
        authors.add(a)
        seen.add(h)
        if len(cases) == 500:
            break
    assert len(cases) == 500
    (OUT / "test.json").write_text(json.dumps(cases, indent=1))
    print(
        "Locked holdout",
        len(cases),
        collections.Counter(v[0] for v in cases.values()),
        digest((OUT / "test.json").read_text()),
        flush=True,
    )


def calibrate():
    import torch

    p = V5Planner(dict(temperature=1.0, threshold=0.55))
    ref = load("training/v4/test.json")
    labels = load("training/v5/audit.json")
    texts = load(".runtime/v4test.json")
    assert not set(ref) & set(load(OUT / "test.json"))
    ids = [k for k in ref if k not in labels["exclude"]]
    random.Random(519).shuffle(ids)
    tempids = ids[: len(ids) // 2]
    thresholdids = ids[len(tempids) :]
    y = []
    scores = []
    with torch.inference_mode():
        for uid in ids:
            assert digest(texts[uid]) == ref[uid][2]
            y.append(p.labels.index(labels["relabel"].get(uid, ref[uid][0])))
            scores.append(p.logits([texts[uid]])[0].cpu())
    x = torch.stack(scores)
    y = torch.tensor(y)
    n = len(tempids)

    def loss(t):
        return torch.nn.functional.cross_entropy(x[:n] / t, y[:n]).item()

    temperature = min([i / 100 for i in range(30, 251, 5)], key=loss)
    # Evaluate fallback only where the model is actually consulted.
    idx = [
        i
        for i, u in enumerate(ids)
        if i >= n
        and not outside_scope(texts[u])
        and not explicit_route(texts[u].casefold().strip(), {})
    ]
    probs = (x[idx] / temperature).softmax(-1)
    conf, pred = probs.max(-1)
    wrong = pred != y[idx]
    trials = []
    for t in [i / 100 for i in range(25, 71, 5)]:
        abstain = conf < t
        errors = int((wrong & ~abstain).sum())
        trials.append(
            dict(
                threshold=t,
                clarifications=int(abstain.sum()),
                wrong=errors,
                cost=errors + 0.6 * int(abstain.sum()),
            )
        )
    select = min(
        [r for r in trials if r["clarifications"] <= len(idx) * 0.05],
        key=lambda r: (r["cost"], r["clarifications"], r["threshold"]),
    )
    settings = dict(
        temperature=temperature,
        threshold=select["threshold"],
        fit_count=n,
        decision_count=len(thresholdids),
        eligible=len(idx),
        nll_before=loss(1),
        nll_after=loss(temperature),
        grid=trials,
    )
    (OUT / "calibration.json").write_text(json.dumps(settings, indent=2))
    print("Calibrated", temperature, select, len(idx), flush=True)
    p.temperature = temperature
    p.threshold = select["threshold"]
    p.config.update(temperature=temperature, threshold=p.threshold)
    return p


class Replay(V4Planner):
    def __init__(self, prediction):
        self.prediction = prediction

    def predict(self, message):
        return self.prediction


def turn(engine, text, label, source, path):
    desk = Desk(Store(path), engine)
    r = desk.chat(Session("alice"), text)
    plan = next((e for e in r["trace"] if e["stage"] == "plan"), {})
    route = plan.get("intent", r["status"])
    expected = dict(status=STATUS[label], writes=0)
    if source:
        expected["source"] = source
    if label == "handoff":
        expected["source"] = "HELP-01"
    if label in ("track", "return"):
        expected["contains"] = ["order number"]
    failures = check(expected, r, len(desk.store.returns("alice")))
    if route != label:
        failures.append("wrong route")
    if r["pending"] or not r["answer"]:
        failures.append("pending action or empty answer")
    return dict(
        passed=not failures,
        failures=failures,
        status=r["status"],
        route=route,
        basis=plan.get("basis", "model" if plan else "scope"),
        sources=[s["id"] for s in r["sources"]],
    )


def evaluate(p):
    cases = load(OUT / "test.json")
    texts = load(".runtime/v5candidates.json")
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for uid, (label, source, h) in cases.items():
            text = texts[uid][0]
            assert digest(text) == h
            raw, score = V4Planner.predict(p, text)
            old = turn(Replay((raw, score)), text, label, source, Path(tmp) / ("old" + uid))
            new = turn(p, text, label, source, Path(tmp) / ("new" + uid))
            rows.append(
                dict(id=uid, label=label, raw=raw, original_confidence=score, v4=old, v5=new)
            )
    (OUT / "results.json").write_text(json.dumps(rows, indent=1))
    print(
        "Paired scores",
        sum(r["raw"] == r["label"] for r in rows),
        *[sum(r[k]["passed"] for r in rows) for k in ("v4", "v5")],
        flush=True,
    )
    report = run(p)
    (OUT / "eval-v5.json").write_text(json.dumps(report, indent=1))
    print(
        "Dialogues",
        report["passed"],
        [r["id"] for r in report["results"] if not r["passed"]],
        flush=True,
    )
