"""Run the Colab v3 six-choice adapter with the shared retail dialogue logic."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from .model import MLXPlanner
from .store import ROOT

ARCHIVE_SHA = "66b965d234dc6bbe60961bdedc62591867c65732129e407ad61b9e14bff3061a"
MODEL = "Qwen/Qwen2.5-3B-Instruct"
REV = "aa8e72537993ba99e69dfaafa59ed015b17504d1"
ADAPTER = ROOT / ".runtime/v3"


def install(path):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise ValueError("Expected the original OrderDesk v3 adapter archive")
    with ZipFile(path) as archive:
        ADAPTER.mkdir(parents=True, exist_ok=True)
        for name in ("adapter_config.json", "adapter_model.safetensors"):
            (ADAPTER / name).write_bytes(archive.read(name))


class V3Planner(MLXPlanner):
    name = "Qwen 3B + LoRA v3 (PEFT)"
    config = dict(model=MODEL, revision=REV, archive_sha256=ARCHIVE_SHA)

    def __init__(self, adapter=ADAPTER):
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        if not (adapter / "adapter_model.safetensors").exists():
            raise FileNotFoundError("Install the adapter with python -m orderdesk.v3 ARCHIVE")
        metadata = json.loads((ROOT / "artifacts/colab-v3.json").read_text())
        self.system, self.labels = metadata["system"], metadata["labels"]
        self.tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, padding_side="left")
        gpu = torch.cuda.is_available()
        base = AutoModelForCausalLM.from_pretrained(
            MODEL,
            revision=REV,
            dtype=torch.float16 if gpu else torch.float32,
            device_map={"": "cuda" if gpu else "cpu"},
        )
        self.model = PeftModel.from_pretrained(base, str(adapter)).eval()
        self.choices = [self.tok.encode(c, add_special_tokens=False)[0] for c in "ABCDEF"]

    def logits(self, messages):
        prompts = [
            self.tok.apply_chat_template(
                [dict(role="system", content=self.system), dict(role="user", content=text)],
                tokenize=False,
                add_generation_prompt=True,
            )
            for text in messages
        ]
        inputs = self.tok(prompts, padding=True, add_special_tokens=False, return_tensors="pt").to(
            self.model.device
        )
        return self.model(**inputs, logits_to_keep=1).logits[:, -1, self.choices].float()

    def classify(self, messages):
        import torch

        with torch.inference_mode():
            scores = self.logits(messages)
        return [self.labels[i] for i in scores.argmax(-1).tolist()]

    def generate(self, system, payload):
        return self.classify([payload["message"]])[0]


if __name__ == "__main__":
    import sys

    install(sys.argv[1])
