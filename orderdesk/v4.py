"""Six-choice router with an abstention path before tools."""

import re

from .store import ROOT
from .v3 import MODEL, REV, V3Planner


class V4Planner(V3Planner):
    name = "Qwen 3B + LoRA v4 (PEFT)"
    threshold = 0.55
    config = dict(model=MODEL, revision=REV, version=4, threshold=threshold)

    def __init__(self):
        from peft import set_peft_model_state_dict
        from safetensors.torch import load_file

        adapter = ROOT / ".runtime/v4"
        if not (adapter / "adapter_model.safetensors").exists():
            raise FileNotFoundError("Run python scripts/check_v4.py ARCHIVE --install first")
        super().__init__(adapter)
        # PEFT can round the FP32 update through the base FP16 dtype during loading.
        weights = load_file(str(adapter / "adapter_model.safetensors"))
        set_peft_model_state_dict(self.model, weights, adapter_name="default")
        self.model.eval()

    def predict(self, message):
        import torch

        with torch.inference_mode():
            probs = self.logits([message])[0].softmax(dim=-1)
        return self.labels[probs.argmax().item()], probs.max().item()

    def plan(self, message, state):
        label, confidence = self.predict(message)
        return self.resolve(message, state, label, confidence)

    def resolve(self, message, state, label, confidence):
        if confidence < self.threshold:
            return dict(intent=label, confidence=confidence, needs_clarification=True)
        result = self.resolve_intent(message, state, label)
        # A billing dispute is different from a general refund policy question.
        if label == "handoff" and re.search(
            r"\b(refund|charged|overcharged|agent|human|supervisor)\b", message, re.I
        ):
            result["intent"] = "handoff"
        result["confidence"] = confidence
        return result
