"""Build a private candidate pool from TWCS bytes 310000000..399999999."""

import csv
import json
import random
import re
from pathlib import Path

from training.v3.source import clean


def norm(s):
    return re.sub(r"[\W_]+", "", s.casefold())


def load(path):
    return json.loads(Path(path).read_text())


def previous():
    old = load("training/v3/manifest.json")
    prior = {r[1]: r for f in ["candidates", "thanks"] for r in load(".runtime/" + f + ".json")}
    authors = {prior[k][2] for k in old}
    seen = {norm(prior[k][3]) for k in old}
    seen.update(
        norm(r["text"]) for group in load("training/v2/dataset.json").values() for r in group
    )
    seen.update(
        norm(s)
        for f in ["phrases", "unseen"]
        for g in load("training/" + f + ".json").values()
        for s in g
    )
    seen.update(norm(t["message"]) for c in load("evals/cases.json") for t in c["turns"])
    fresh = load("evals/fresh.json")
    with open(".runtime/fresh.csv", errors="ignore") as f:
        next(f)
        for r in csv.reader(f):
            if len(r) == 7 and r[0] in fresh:
                authors.add(r[1])
                seen.add(norm(clean(r[4])))
    return authors, seen


patterns = [
    r"\b(parcel|shipment|my delivery|my package|order tracking|where.s? my order|where is my order|my order.*(?:arriv|deliver|ship|late|dispatch))",
    r"\b(return(?:ing)? (?:it|my|this|a |the |an |these)|send .{0,12}back|want to return|can i return|need to return)",
    r"\b(warranty|return policy|shipping policy|return window|how long.*(?:delivery|shipping|return)|returns policy|refund policy|standard shipping)",
    r"\b(double charged|charged twice|speak (?:with|to)|cancel my order|call me|live agent|talk to|real person|human being|overcharged|unauthori[sz]ed charge|refund me|my refund|wrong item)",
    r"^(?:thanks|thank you|cheers|many thanks|much appreciated).{1,35}$",
    r"\b(concert|wifi|flight|playlist|streaming|app crashes|cell service|train station|boarding|password reset|spotify|internet|data plan|song|iphone update|netflix|mobile data|login|ios|battery|signal|bus driver|train service|ride|luggage)\b",
]

if __name__ == "__main__":
    authors, seen = previous()
    ps = list(map(re.compile, patterns))
    groups = [[] for _ in ps]
    with open(".runtime/hold.csv", errors="ignore") as f:
        next(f)
        for r in csv.reader(f):
            if len(r) != 7 or r[2] != "True" or r[1] in authors:
                continue
            s = clean(r[4])
            if not 6 <= len(s) <= 150 or norm(s) in seen:
                continue
            for i, p in enumerate(ps):
                if (i == 4 or not r[6]) and p.search(s.lower()):
                    groups[i].append((r[0], s, r[1], i))
                    break
    rng = random.Random(413)
    out = []
    for rows, n in zip(groups, [120, 120, 100, 150, 85, 160]):
        rng.shuffle(rows)
        print(len(rows))
        count = 0
        for k, s, a, i in rows:
            if a in authors or norm(s) in seen:
                continue
            authors.add(a)
            seen.add(norm(s))
            out.append([k, s, a, i])
            count += 1
            if count == n:
                break
        print(len(out))
    Path(".runtime/v4pool.json").write_text(json.dumps(out))
