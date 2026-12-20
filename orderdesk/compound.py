"""Compose supported multi-part policy answers from the same evidence as the Worker."""

import json
import re

from .store import ROOT

TOPICS = json.loads((ROOT / "site/fixtures/topics.json").read_text())
TIMING = "The policy does not specify a refund timeline. A specialist must check the timing."


def tracking_clause(text: str) -> bool:
    return bool(
        re.search(r"\b(track|status|where is|where's)\b", text)
        and re.search(r"\b(and|also|plus)\b|[?&;]", text)
        and re.search(r"\b(order|package|parcel|ord-\d+|it|shipment)\b", text)
    )


def topics(text: str) -> list[str]:
    if re.search(
        r"human|agent|specialist|cancel|dispute|charged|password|credit card|refund me|missing item|wrong item|change.*address|supervisor|representative|manager",
        text,
    ):
        return []
    codes = [key for key, pattern in TOPICS.items() if re.search(pattern, text)]
    if (
        (tracking_clause(text) and any(c != "RET-02" for c in codes))
        or len(codes) >= 2
        or ("RET-03" in codes and re.search(r"how long|when|timeline|days", text))
    ):
        return codes
    return []


def compose(text: str, docs: list[dict]) -> str:
    parts = [f"{d['text']} [{d['id']}]" for d in docs]
    if any(d["id"] == "RET-03" for d in docs) and re.search(r"how long|when|timeline|days", text):
        parts.append(TIMING)
    return "\n\n".join(parts)
