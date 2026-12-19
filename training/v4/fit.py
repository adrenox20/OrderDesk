"""Continue the v3 adapter using real TWCS text and weak supervision."""

import collections
import csv
import hashlib
import io
import json
import random
import re
import urllib.request
from pathlib import Path

from training.v3.source import clean, url


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


rules = {
    "track": r"\b(my parcel|my package|my shipment|where.s my order|where is my order|track my order|my order.{0,33}(?:hasn.t arrived|not arrived|late|out for delivery|shipped|dispatched|delivered)|tracking number|package.{0,20}delivered|my delivery.{0,16}(?:late|arrive|delayed))\b",
    "return": r"\b(return(?:ing)? (?:my|the|an?|this|these|it|items?|something|your)|want to return|need to return|how (?:can|do) i return|send (?:it|this|them|my .{1,20}) back|returns? label|returning items?)\b",
    "policy": r"\b(warranty|return policy|return window|returns policy|refund policy|standard shipping|shipping policy|how long (?:is|does|do|will).{0,28}(?:delivery|shipping|refund)|how many days.{0,20}return|exchange policy|delivery policy|free shipping)\b",
    "handoff": r"\b(speak (?:with|to)|talk to (?:a|an|somebody|someone|customer|your)|human being|real person|live agent|call me back|please call me|manager please|supervisor|charged (?:me )?twice|double charged|overcharged|my refund|refund me|unauthori[sz]ed (?:charge|payment)|cancel my order|wrong item|change my delivery|wrong product|charged me for|still waiting for a refund|fraudulent charge)\b",
    "greeting": r"^(thanks|thank you|many thanks|cheers|much appreciated|hi there|hello there|good morning|good evening|thank u|thx|great thanks|awesome thanks|perfect thanks|hello|hi)\b.{0,34}$",
    "unsupported": r"\b(flights?|boarding pass|airport|luggage|baggage|runway|train station|bus driver|uber driver|my ride|wi[ -]?fi|internet|broadband|mobile data|cell service|signal|streaming|songs?|spotify|playlist|netflix|itunes|ios\d*|battery life|battery drain|app crashes|login|log in|password reset|touch id|iphone update|game crashes|concert|xbox live|data plan|cable service|airline|aircraft|delayed train|bluetooth|airpods not connecting|software update|update my iphone|screen freezes|phone freezes)\b",
}
targets = dict(track=410, return_=260, policy=280, handoff=640, greeting=240, unsupported=670)
targets["return"] = targets.pop("return_")


def collect():
    authors, seen = map(set, json.loads(Path(".runtime/block.json").read_text()))
    ps = {k: re.compile(p) for k, p in rules.items()}
    pools = collections.defaultdict(list)
    with urllib.request.urlopen(url, timeout=150) as res:
        for i, r in enumerate(csv.DictReader(io.TextIOWrapper(res, encoding="utf-8-sig"))):
            if i >= 1600000:
                break
            if r["inbound"] != "True":
                continue
            s = clean(r["text"])
            if not 6 <= len(s) <= 155 or re.search(
                r"\b(?:phone number|account number|password is)\b", s, re.I
            ):
                continue
            t = s.casefold()
            if r["in_response_to_tweet_id"] and not ps["greeting"].search(t):
                continue
            keys = [k for k, p in ps.items() if p.search(t)]
            if len(keys) != 1:
                continue
            k = keys[0]
            if k == "return" and re.search(
                r"money|cash|call|funds|balance|fare|account|payment|refund me|lost|flight|wallet|return my [£$]|keys|return my n\d",
                t,
            ):
                continue
            if k == "greeting" and re.search(
                r"\?|but |not |still |waiting|wrong|bad|never |nothing|why ", t
            ):
                continue
            if (
                k == "policy"
                and "?" not in s
                and not re.search("how |what |when |can |does |need ", t)
            ):
                continue
            a = sha(r["author_id"])
            h = sha(re.sub(r"[\W_]+", "", t))
            if a in authors or h in seen:
                continue
            authors.add(a)
            seen.add(h)
            pools[k].append((r["tweet_id"], s, k))
    print("Candidate counts", {k: len(v) for k, v in pools.items()}, flush=True)
    rng = random.Random(801)
    train = []
    valid = []
    extra = []
    for k, n in targets.items():
        rows = pools[k]
        rng.shuffle(rows)
        assert len(rows) >= 90, k
        valid += rows[:50]
        train += rows[50 : 50 + n]
        extra += rows[50 + n : 50 + n + 300]
    rng.shuffle(extra)
    train += extra[: 2500 - len(train)]
    assert len(train) == 2500 and len(valid) == 300
    print("Training distribution", collections.Counter(r[2] for r in train), flush=True)
    return train, valid


def fit(train, valid):
    import torch
    from peft import PeftModel, get_peft_model_state_dict, set_peft_model_state_dict
    from transformers import AutoModelForCausalLM, AutoTokenizer

    from orderdesk.v3 import ADAPTER, MODEL, REV, install
    from orderdesk.v4 import V4Planner

    install("adapter.zip")
    torch.manual_seed(801)
    random.seed(801)
    out = Path("export")
    out.mkdir(exist_ok=True)
    manifest = {
        i: [k, split, sha(s)]
        for split, rows in [("train", train), ("validation", valid)]
        for i, s, k in rows
    }
    assert not set(manifest) & set(json.loads(Path("training/v4/test.json").read_text()))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    p = V4Planner.__new__(V4Planner)
    meta = json.loads(Path("artifacts/colab-v3.json").read_text())
    p.labels, p.system = meta["labels"], meta["system"]
    p.tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, padding_side="left")
    p.choices = [p.tok.encode(c, add_special_tokens=False)[0] for c in "ABCDEF"]
    base = AutoModelForCausalLM.from_pretrained(
        MODEL, revision=REV, dtype=torch.float16, device_map={"": "cuda"}
    )
    base.config.use_cache = False
    model = p.model = PeftModel.from_pretrained(base, str(ADAPTER), is_trainable=True)
    model.print_trainable_parameters()
    opt = torch.optim.AdamW([v for v in model.parameters() if v.requires_grad], lr=0.000075)

    def score():
        model.eval()
        return sum(
            pred == r[2]
            for i in range(0, len(valid), 16)
            for pred, r in zip(p.classify([v[1] for v in valid[i : i + 16]]), valid[i : i + 16])
        )

    before = score()
    print("Initial validation", before, flush=True)
    history = []
    best = -1
    for ep in range(3):
        random.shuffle(train)
        model.train()
        total = 0
        for i in range(0, len(train), 12):
            group = train[i : i + 12]
            opt.zero_grad()
            y = torch.tensor([p.labels.index(r[2]) for r in group], device="cuda")
            loss = torch.nn.functional.cross_entropy(p.logits([r[1] for r in group]), y)
            assert torch.isfinite(loss)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            total += loss.item() * len(group)
            if i % 600 == 0:
                print("Training epoch", ep + 1, "examples", i, flush=True)
        acc = score()
        history.append(dict(epoch=ep + 1, loss=total / len(train), correct=acc))
        print("Validation", history[-1], flush=True)
        if acc > best:
            best = acc
            chosen = ep + 1
            weights = {
                k: v.detach().cpu().clone() for k, v in get_peft_model_state_dict(model).items()
            }
    set_peft_model_state_dict(model, weights)
    model.eval()
    model.save_pretrained(out)
    (out / "metrics.json").write_text(
        json.dumps(
            dict(
                before=before,
                history=history,
                chosen=chosen,
                threshold=p.threshold,
                model=MODEL,
                revision=REV,
            ),
            indent=2,
        )
    )
    print("Saved epoch", chosen, flush=True)
    return p
