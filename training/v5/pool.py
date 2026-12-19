"""Collect candidate messages from the next disjoint 90 MB TWCS slice."""

import csv
import hashlib
import json
import random
import re
from pathlib import Path

from training.v4.select_test import clean, load, norm

patterns = [
    r"\b(?:parcel|my packages?|my delivery|tracking number|my shipment|my order|delivery date|ordered .{1,40}(?:still|yet|arriv))\b",
    r"\b(?:return(?:ing)? (?:it|my|the|a|an|these|this|items?|something)|send .{1,18}back|how do i return|return label|need to return|can i return|want to return|returns process)\b",
    r"\b(?:warranty|returns? policy|returns? window|refund policy|how long .{0,32}(?:shipping|delivery|refund|return)|shipping policy|exchange policy|return period|standard shipping|extended returns|return deadline)\b",
    r"\b(?:speak (?:to|with)|talk to|charged twice|charged me|overcharged|double charged|wrong (?:item|order)|real person|call me|manager|supervisor|my refund|refund me|unauthori[sz]ed|cancel my order|customer service number|contact number|live (?:chat|agent)|human being|fraudulent charge|change my order)\b",
    r"^(?:thanks|thank you|cheers|many thanks|much appreciated|thx|thank u|awesome thanks|perfect thanks|great thanks)\b.{1,43}$",
    r"\b(?:password|login|spotify|songs?|playlist|flight|airport|bus|luggage|train|ios|update|internet|wi.?fi|mobile data|signal|streaming|battery|netflix|driver|ride|screen|app|crash|software|bluetooth|broadband|cable|concert|hotel)\b",
]


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


if __name__ == "__main__":
    authors, seen = map(set, load(".runtime/block.json"))
    old = load("training/v4/manifest.json")
    ps = list(map(re.compile, patterns))
    groups = [[] for _ in ps]
    with open(".runtime/v5.csv", errors="ignore") as f:
        next(f)
        for r in csv.reader(f):
            if len(r) != 7 or r[2] != "True" or r[0] in old:
                continue
            s = clean(r[4])
            if not 7 <= len(s) <= 148:
                continue
            for i, p in enumerate(ps):
                if (i == 4 or not r[6]) and p.search(s.casefold()):
                    groups[i].append((r[0], s, sha(r[1]), i))
                    break
    rng = random.Random(501)
    out = []
    for rows, n in zip(groups, [145, 150, 115, 165, 95, 195]):
        rng.shuffle(rows)
        count = 0
        for k, s, a, i in rows:
            h = sha(norm(s))
            if a in authors or h in seen:
                continue
            authors.add(a)
            seen.add(h)
            out.append([k, s, a, i])
            count += 1
            if count == n:
                break
        print(len(rows), len(out))
    Path(".runtime/pool5.json").write_text(json.dumps(out))
