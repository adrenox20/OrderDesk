"""Train and evaluate on Colab. Test predictions never select a checkpoint."""

import json
import random
import tempfile
from pathlib import Path

from orderdesk.evaluation import run
from orderdesk.v3 import MODEL, REV
from orderdesk.v5 import V5Planner
from orderdesk.v6 import V6Planner
from training.v5.evaluate import turn
from training.v6.prepare import OUT, load, sha


def fit(train, dev):
    import torch
    from peft import PeftModel, get_peft_model_state_dict, set_peft_model_state_dict
    from safetensors.torch import load_file
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(361)
    rng = random.Random(361)
    p = V6Planner.__new__(V6Planner)
    meta = load("artifacts/colab-v3.json")
    p.labels, p.system = meta["labels"], meta["system"]
    p.tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, padding_side="left")
    p.choices = [p.tok.encode(c, add_special_tokens=False)[0] for c in "ABCDEF"]
    base = AutoModelForCausalLM.from_pretrained(
        MODEL, revision=REV, dtype=torch.float16, device_map={"": "cuda"}
    )
    base.config.use_cache = False
    m = p.model = PeftModel.from_pretrained(base, ".runtime/v4", is_trainable=True)
    set_peft_model_state_dict(m, load_file(".runtime/v4/adapter_model.safetensors"))
    p.configure(0.95, 0.45)
    m.print_trainable_parameters()
    opt = torch.optim.AdamW([v for v in m.parameters() if v.requires_grad], lr=0.000045)

    def validate():
        m.eval()
        labels = [
            k for i in range(0, len(dev), 16) for k in p.classify([r[1] for r in dev[i : i + 16]])
        ]
        right = [r[2] for r, k in zip(dev, labels) if k == r[2]]
        return dict(
            correct=len(right),
            handoff=right.count("handoff"),
            unsupported=right.count("unsupported"),
        )

    before = validate()
    print("Starting validation", before, flush=True)
    history = []
    best = -1
    for epoch in range(1, 4):
        m.train()
        rng.shuffle(train)
        total = 0
        for i in range(0, len(train), 12):
            group = train[i : i + 12]
            opt.zero_grad()
            y = torch.tensor([p.labels.index(r[2]) for r in group], device="cuda")
            loss = torch.nn.functional.cross_entropy(p.logits([r[1] for r in group]), y)
            assert torch.isfinite(loss)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0)
            opt.step()
            total += loss.item() * len(group)
            if i % 720 == 0:
                print("Epoch progress", epoch, i, flush=True)
        v = validate()
        history.append(dict(epoch=epoch, loss=total / len(train), **v))
        print("Validation", history[-1], flush=True)
        # Give one extra vote to each correct target-class prediction.
        score = v["correct"] + v["handoff"] + v["unsupported"]
        if score > best:
            best = score
            chosen = epoch
            weights = {k: v.detach().cpu().clone() for k, v in get_peft_model_state_dict(m).items()}
    set_peft_model_state_dict(m, weights)
    m.eval()
    m.save_pretrained(OUT)
    (OUT / "metrics.json").write_text(
        json.dumps(
            dict(
                before=before,
                history=history,
                chosen=chosen,
                temperature=p.temperature,
                threshold=p.threshold,
                model=MODEL,
                revision=REV,
            ),
            indent=2,
        )
    )
    print("Saved checkpoint", chosen, flush=True)
    return p


class Replay(V5Planner):
    def __init__(self, prediction):
        self.prediction = prediction
        self.threshold = 0.45

    def predict(self, message):
        return self.prediction


def score(p):
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file

    test = load(OUT / "test.json")
    texts = load(".runtime/v6candidates.json")
    assert len(test) == 500 and all(sha(texts[i][0]) == v[2] for i, v in test.items())
    m = p.model
    # Compare the exact saved tensors after reloading them at full precision.
    for key, path in [("old", ".runtime/v4"), ("restored", "export")]:
        m.load_adapter(path, adapter_name=key)
        m.set_adapter(key)
        set_peft_model_state_dict(
            m, load_file(path + "/adapter_model.safetensors"), adapter_name=key
        )
        m.eval()

    def predict(name):
        m.set_adapter(name)
        m.eval()
        return [p.predict(texts[i][0]) for i in test]

    old = predict("old")
    print("Baseline scored", len(old), flush=True)
    saved = predict("restored")
    print("New predictions", len(saved), flush=True)
    m.set_adapter("default")
    m.eval()
    for i, uid in enumerate(test):
        if i % 25 == 0:
            k, c = p.predict(texts[uid][0])
            assert k == saved[i][0] and abs(c - saved[i][1]) < 1e-5
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for (uid, (label, source, _)), prev, new in zip(test.items(), old, saved):
            text = texts[uid][0]
            result = dict(id=uid, label=label, old=prev[0], new=new[0], confidence=new[1])
            for name, engine in [("v5", Replay(prev)), ("weights_only", Replay(new)), ("v6", p)]:
                result[name] = turn(engine, text, label, source, Path(tmp) / (uid + name))
            rows.append(result)
    (OUT / "results.json").write_text(json.dumps(rows, indent=1))
    print(
        "First turns",
        *[sum(r[k]["passed"] for r in rows) for k in ("v5", "weights_only", "v6")],
        flush=True,
    )
    report = run(p)
    (OUT / "eval-v6.json").write_text(json.dumps(report, indent=1))
    print(
        "Dialogues",
        report["passed"],
        [r["id"] for r in report["results"] if not r["passed"]],
        flush=True,
    )
