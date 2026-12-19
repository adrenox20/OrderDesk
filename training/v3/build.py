import collections
import hashlib
import json
import random
import re
from itertools import islice
from pathlib import Path

from source import fetch, thanks

ids = {
    "policy": "290062 452012 111610 123418 211214 382950 116688 335683 315279 302551 165601 135785",
    "handoff": "42852 372956 431226 239152 247307 192322 426033 267200 390990 426879 349838 313018",
    "track": "275547 171879 178966 254575 293379 208305 434501 46519",
    "return": "31395 286349 259927 197688 397131 363356 283979 56637",
    "unsupported": "370379 178056 18790 233664 385167 388774 218310 232576",
    "greeting": "336 1434 1501 2518 3642 4402 4490 5155",
}
rows = list(fetch()) + list(islice(thanks(), 80))
lookup = {t: (a, s) for i, t, a, s, k in rows}


def norm(s):
    return re.sub(r"[\W_]+", "", s.casefold())


old = json.load(open("training/v2/dataset.json"))
seen = {norm(r["text"]) for group in old.values() for r in group}
seen.update(
    norm(s)
    for f in ["phrases", "unseen"]
    for group in json.load(open("training/" + f + ".json")).values()
    for s in group
)
seen.update(norm(t["message"]) for c in json.load(open("evals/cases.json")) for t in c["turns"])
authors = set()
manifest = {}
for k, values in ids.items():
    for t in values.split():
        a, s = lookup[t]
        assert norm(s) not in seen and a not in authors, t
        authors.add(a)
        seen.add(norm(s))
        manifest[t] = [k, "test", hashlib.sha256(s.encode()).hexdigest()]
random.Random(903).shuffle(rows)
counts = collections.Counter()
for _, t, a, s, k in rows:
    if a in authors or norm(s) in seen or counts[k] >= 110:
        continue
    if k == "policy" and "?" not in s:
        continue
    if k == "return" and re.search("money|funds|payment|emails|airtime|call", s, re.I):
        continue
    if k == "handoff" and not re.search(
        "call me|charged twice|double charged|cancel my order|talk to|speak (to|with)|real person",
        s,
        re.I,
    ):
        continue
    if k == "greeting" and len(s) > 30:
        continue
    authors.add(a)
    seen.add(norm(s))
    counts[k] += 1
    manifest[t] = [k, "train", hashlib.sha256(s.encode()).hexdigest()]
print(counts)
Path("training/v3/manifest.json").write_text(json.dumps(manifest, indent=1))
