import json
import subprocess
from pathlib import Path

from orderdesk.model import CONFIG, SYSTEM


def payload(text):
    return {"context": {"order_id": None, "item": None, "last_turns": []}, "message": text}


if __name__ == "__main__":
    data = json.loads(Path("training/phrases.json").read_text())
    for split in ["train", "valid"]:
        with Path(f"training/{split}.jsonl").open("w") as out:
            for label, examples in data.items():
                for text in examples[:-1] if split == "train" else examples[-1:]:
                    messages = [
                        dict(role="system", content=SYSTEM),
                        dict(role="user", content=json.dumps(payload(text))),
                        dict(role="assistant", content=label),
                    ]
                    print(json.dumps(dict(messages=messages)), file=out)
    model = next(Path(".cache/huggingface").glob("*/snapshots/" + CONFIG["revision"]))
    subprocess.run(
        [
            ".venv/bin/mlx_lm.lora",
            "--model",
            str(model),
            "--train",
            "--data",
            "training",
            "--mask-prompt",
            "--num-layers",
            "3",
            "--batch-size",
            "1",
            "--iters",
            "42",
            "--learning-rate",
            "0.0002",
            "--steps-per-report",
            "7",
            "--steps-per-eval",
            "42",
            "--val-batches",
            "6",
            "--save-every",
            "42",
            "--seed",
            "17",
            "--adapter-path",
            ".runtime/adapter",
        ],
        check=True,
    )
