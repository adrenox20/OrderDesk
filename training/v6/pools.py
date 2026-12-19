"""Build disjoint pools. Only the original customer turn is fed to the model."""

import csv
import json
import random
import re
from pathlib import Path

from training.v5.pool import clean, load, norm, patterns, sha


def records(name):
    with open(".runtime/" + name + ".csv", errors="ignore") as f:
        next(f)
        for r in csv.reader(f):
            if len(r) == 7 and r[2] == "True" and r[0].isdigit():
                text = clean(r[4])
                if (
                    7 <= len(text) <= 150
                    and "__" not in text
                    and not re.search(
                        r"\b(?:my password is|card number|account number)\b", text, re.I
                    )
                ):
                    yield r, text


def training_label(s):
    # Require an action as well as a domain. Discard competing labels.
    signals = {
        "payment": (
            r"charg|bill|debited|payment|money|refund",
            r"twice|double|overcharg|wrong|cancel|didn.t|never|still waiting|unauthori|fraud|without|not received|haven.t|no refund|missing",
        ),
        "person": (
            r"agent|supervisor|customer (?:service|care)|representative|human|real person|manager|someone|somebody",
            r"speak (?:to|with)|talk to|connect me|contact (?:number|details)|call me back|how (?:do|can) i (?:reach|contact)|transfer me",
        ),
        "intervention": (
            r"order|item|parcel|package|shipment|product",
            r"cancel|damaged|broken|wrong item|wrong order|wrong product|missing (?:part|items?)|change .{0,12}(?:destination|address)|arrived open|threw|thrown",
        ),
        "software": (
            r"\b(?:app|ios|update|login|password|log in|browser|software|screen|bluetooth|battery)\b",
            r"error|crash|fail|reset|stuck|unable|can.t|not |won.t|slow|freez|issue|problem|why|how do|drain",
        ),
        "connectivity": (
            r"\b(?:wifi|wi-fi|broadband|internet|network|data plan|signal|cable|4g|lte)\b",
            r"slow|outage|out |down|no |offline|disconnect|not |can.t|lost|speed|issue|problem|working",
        ),
        "travel": (
            r"\b(?:flight|luggage|airport|boarding|bus|train|airline|uber|ride|driver)\b",
            r"missed|delay|late|station|gate|passenger|schedule|cancel|route|trip|boarding|platform|plane|terminal|taxi|ride|destination",
        ),
        "media": (
            r"\b(?:playlist|music|spotify|itunes|netflix|streaming|song|album|xbox live)\b",
            r"play|listen|stream|watch|artist|account|login|offline|app|skip|shuffle|track|download|feature",
        ),
    }
    hits = [k for k, (p, q) in signals.items() if re.search(p, s) and re.search(q, s)]
    if not hits:
        return
    h = [k for k in hits if k in ("payment", "person", "intervention")]
    if (
        h
        and len(h) == len(hits)
        and not re.search(
            r"warranty|return policy|return (?:my|the|a )|how long.*refund|flight cancel|driver cancel",
            s,
        )
    ):
        return "handoff", h[0]
    if not h and not re.search(
        r"\b(order|item|package|parcel|return|shipping|delivery|warranty|refund|payment|charged|charge|customer service|human|representative|supervisor|speak|talk to)\b",
        s,
    ):
        return "unsupported", hits[0]


if __name__ == "__main__":
    rng = random.Random(602)
    authors, seen = map(set, load(".runtime/block.json"))
    for s, a, *_ in load(".runtime/v5candidates.json").values():
        authors.add(a)
        seen.add(sha(norm(s)))
    prior = load("training/v4/manifest.json")
    pats = list(map(re.compile, patterns))
    pools = [[] for _ in pats]
    for r, s in records("v6"):
        if r[0] in prior:
            continue
        for i, pat in enumerate(pats):
            if (i == 4 or not r[6]) and pat.search(s.casefold()):
                pools[i].append([r[0], s, sha(r[1]), i])
                break
    out = []
    for group, n in zip(pools, [155, 155, 115, 165, 92, 190]):
        rng.shuffle(group)
        count = 0
        for uid, s, a, i in group:
            h = sha(norm(s))
            if a in authors or h in seen:
                continue
            authors.add(a)
            seen.add(h)
            out.append([uid, s, a, i])
            count += 1
            if count == n:
                break
        print(len(group), len(out), flush=True)
    Path(".runtime/pool6.json").write_text(json.dumps(out))
