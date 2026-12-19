"""Paired raw intent comparison without workflow overrides."""

import hashlib
import json
import sys
import time
from pathlib import Path

from orderdesk.model import CONFIG, INTENTS, SYSTEM, MLXPlanner
from train import payload


def evaluate(adapter=False):
    dataset = json.loads(Path("training/unseen.json").read_text())
    train = json.loads(Path("training/phrases.json").read_text())
    assert not {s.casefold() for group in train.values() for s in group}.intersection(
        s.casefold() for group in dataset.values() for s in group
    )
    model = MLXPlanner(adapter)
    rows = []
    for intent, examples in dataset.items():
        for i, message in enumerate(examples):
            start = time.perf_counter()
            raw = model.generate(SYSTEM, payload(message))
            result = raw.strip().lower().strip(".")
            rows.append(
                dict(
                    message=message,
                    expected=intent,
                    prediction=result,
                    raw=raw,
                    valid=result in INTENTS,
                    language=["English", "Hinglish", "Hindi"][i // 2],
                    correct=result == intent,
                    ms=round(1000 * (time.perf_counter() - start), 2),
                )
            )
    report = dict(
        model=CONFIG,
        adapter=adapter,
        rows=rows,
        correct=sum(r["correct"] for r in rows),
        hashes={
            p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
            for p in ["training/unseen.json", "training/phrases.json", "orderdesk/model.py"]
        },
    )
    name = "lora" if adapter else "base"
    Path(f"artifacts/intent-{name}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    print(name, report["correct"], len(rows))


if __name__ == "__main__":
    evaluate("--adapter" in sys.argv)
