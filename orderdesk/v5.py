"""Calibrated v4 adapter with policy evidence and context-aware routing."""

import json
import re

from .store import ROOT
from .v4 import V4Planner


def policy_topic(text):
    if re.search(r"\b(warrant(?:y|ies)|guarantee period|manufacturing defects?)\b", text):
        return "WAR-01"
    if re.search(r"\b(refunds?|pickup|money back|reimburse)", text):
        return "RET-03"
    if re.search(r"\b(return|send back|sent back)", text):
        return (
            "RET-02"
            if re.search(r"\b(opened|sealed|unopened|earbuds|condition|unsealed)\b", text)
            else "RET-01"
        )
    if re.search(r"\b(delivery|dispatch|shipping|shipped)\b", text):
        return "SHIP-01"


def explicit_route(text, state):
    if re.search(
        r"\b(?:speak|talk|connect) (?:to|with|me with)\b|\b(?:real person|human being|live agent|supervisor|manager please|call me back|please call me|need a human|charged (?:me )?twice|double charged|overcharged|unauthori[sz]ed charges?|wrong (?:item|product)|cancel (?:my |the )?orders?|change (?:my |the )?(?:delivery address|destination)|refund me|my refund|charged me for)\b",
        text,
    ):
        return "handoff"
    if "ord-" in text:
        if re.search(r"\b(return|send back)\b", text):
            return "return"
        if re.search(r"\b(where|track|status|show|arrived|delivery)\b", text) or re.fullmatch(
            r"ord-\d{4}", text
        ):
            return "track"
        return None
    history = state.get("last_turns") or []
    if (
        state.get("order_id")
        and history
        and history[-1]["status"] == "clarify"
        and re.fullmatch(r"(?:the |my )?(?:headphones|keyboard|earbuds)(?: please)?[.!]?", text)
    ):
        return "return"
    if re.search(
        r"\b(warrant(?:ies|y)|returns? policy|return window|exchange policy|refund policy|shipping policy|standard shipping|refund processing|estimated delivery date|return period)\b",
        text,
    ):
        return "policy"
    if (
        re.search(r"\b(return|returned|returnable|sent back)\b", text)
        and re.search(
            r"\b(must|sealed|unsealed|returnable|how (?:long|many)|be returned|need to keep)\b",
            text,
        )
        and not re.search(r"\b(my|these|this|mine|from it)\b", text)
    ):
        return "policy"
    if re.search(
        r"\bhow (?:long|many days)\b.*\b(shipping|refunds?|delivery|dispatch)\b", text
    ) and not re.search(r"\bmy\b", text):
        return "policy"
    if re.search(
        r"\b(return(?:ing)? (?:my|the|this|these|it|an?|items?)|send (?:it|this|them) back|return label|want to return|need to return)\b",
        text,
    ) and not re.search(
        r"\b(money|funds|cash|call|balance|fare|account|keys|payment|flight|lost)\b", text
    ):
        return "return"
    if re.search(r"\b(parcel|package|order|shipment|delivery|tracking)\b", text) and re.search(
        r"\b(where|late|missing|track|tracking|deliver(?:ed)?|arriv(?:e|ed)|delayed|lost|transit|dispatched|shipped|waiting|status)\b",
        text,
    ):
        return "track"
    return None


class V5Planner(V4Planner):
    name = "Qwen 3B + LoRA v4 (PEFT) · calibrated v5"

    def __init__(self, calibration=None):
        super().__init__()
        settings = calibration or json.loads((ROOT / "training/v5/calibration.json").read_text())
        self.temperature = settings["temperature"]
        self.threshold = settings["threshold"]
        self.config = dict(
            V4Planner.config, version=5, threshold=self.threshold, temperature=self.temperature
        )

    def predict(self, message):
        import torch

        with torch.inference_mode():
            probs = (self.logits([message])[0] / self.temperature).softmax(-1)
        return self.labels[probs.argmax().item()], probs.max().item()

    def plan(self, message, state):
        text = message.casefold().strip()
        explicit = explicit_route(text, state)
        if explicit:
            result = self.resolve_intent(message, state, explicit)
            result.update(intent=explicit, basis="explicit")
            if explicit == "policy":
                anchor = {
                    "WAR-01": "warranty",
                    "RET-03": "refund",
                    "RET-01": "return window",
                    "RET-02": "opened earbuds",
                    "SHIP-01": "shipping",
                }.get(policy_topic(text), "")
                result["query"] = (anchor + " " + message)[:300]
            return result
        label, confidence = self.predict(message)
        return self.resolve(message, state, label, confidence)

    def select(self, query, documents):
        code = policy_topic(query.casefold())
        if code and any(d["id"] == code for d in documents):
            return [code]
        return super().select(query, documents)
