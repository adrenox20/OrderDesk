"""Prefer concrete escalation requests over generic domain cues."""

import json
import re

from .scope import outside_scope
from .store import ROOT
from .v3 import V3Planner
from .v5 import V5Planner


def escalation(text):
    return bool(
        re.search(
            r"\b(?:speak (?:with|to)|talk to (?:a |an |some|any|customer)|contact number|customer (?:care|service) number|live agent|call me back|please call me|real person|supervisor|human being|need a human|file a complaint|overcharged|double charged|charged (?:me )?(?:twice|again|for)|charged me|unauthori[sz]ed (?:charge|transaction|purchase)|refund me|my refund|return my money|wrong (?:order|item|product)|missing part of my order|cancel (?:my |the )?orders?)\b|\borders?\b.{0,28}\bcancell?ed\b|\bcancell?ed (?:my |the )?orders?\b|\b(?:package|parcel|order)\b.{0,36}\b(?:damaged|broken|smashed|crushed)\b",
            text,
            re.I,
        )
    )


def reject(message):
    # Safety exclusions always take precedence over business rules.
    from .scope import unsafe_request

    return unsafe_request(message.casefold()) or (
        outside_scope(message) and not escalation(message)
    )


class V6Planner(V5Planner):
    name = "Qwen 3B + LoRA v6 (PEFT)"
    reject = staticmethod(reject)

    def __init__(self):
        from peft import set_peft_model_state_dict
        from safetensors.torch import load_file

        adapter = ROOT / ".runtime/v6"
        if not (adapter / "metrics.json").exists():
            raise FileNotFoundError("Install the v6 export with scripts/check_v6.py first")
        V3Planner.__init__(self, adapter)
        set_peft_model_state_dict(
            self.model,
            load_file(str(adapter / "adapter_model.safetensors")),
            adapter_name="default",
        )
        self.model.eval()
        settings = json.loads((adapter / "metrics.json").read_text())
        self.configure(settings["temperature"], settings["threshold"])

    def configure(self, temperature, threshold):
        self.temperature = temperature
        self.threshold = threshold
        self.config = dict(
            V3Planner.config, version=6, temperature=temperature, threshold=threshold
        )
        self.config.pop("archive_sha256", None)

    def plan(self, message, state):
        text = message.casefold().strip()
        if (
            "ord-" not in text
            and re.search(r"\b(?:creat|submit|request|start|open)\w* (?:a |the )?return\b", text)
            and re.search(r"\b(?:refund|pickup|money back)\b", text)
            and re.search(r"\b(?:does|will|automatically|immediately|instant)\b", text)
        ):
            return dict(
                intent="policy", query="refund processing " + message[:275], basis="explicit"
            )
        if escalation(text):
            return dict(intent="handoff", basis="escalation")
        if re.fullmatch(
            r"(?:what(?:['’]s| is) (?:happening|going on) with|(?:any |an )?updates? (?:on|for)) "
            r"(?:(?:my )?order )?ord-\d{4}[?.!]*",
            text,
        ):
            return dict(intent="track", query=message, basis="explicit")
        # Do not mistake software rollbacks or server errors for product returns.
        if re.search(
            r"\b(?:returning (?:an? )?(?:error|\d{3})|return to (?:ios|android|previous version)|return my (?:keys|wallet|calls?))\b",
            text,
        ):
            return dict(intent="unsupported", basis="nonretail")
        return super().plan(message, state)
