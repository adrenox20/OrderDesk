"""Small auditable BM25 index over versioned policy passages."""

import math
import re
from collections import Counter

from .store import POLICIES

STOP = set(
    "a an the is are be to for of and or in on it my i can do does what how with this that".split()
)


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


class Retriever:
    def __init__(self, documents: list[dict] | None = None):
        self.documents = POLICIES["documents"] if documents is None else documents
        self.counts = [
            Counter(tokens(d["title"] + " " + d["text"] + " " + d.get("tags", "")))
            for d in self.documents
        ]
        self.average = sum(sum(c.values()) for c in self.counts) / max(1, len(self.counts))

    def search(self, query: str, limit: int = 3) -> list[dict]:
        scored = []
        for document, counts in zip(self.documents, self.counts):
            score = 0.0
            for term in set(tokens(query)):
                frequency = counts[term]
                df = sum(term in c for c in self.counts)
                idf = math.log(1 + (len(self.counts) - df + 0.5) / (df + 0.5))
                denominator = frequency + 1.5 * (0.25 + 0.75 * sum(counts.values()) / self.average)
                score += idf * frequency * 2.5 / denominator
            if score > 0:
                scored.append(
                    {**document, "score": round(score, 4), "version": POLICIES["version"]}
                )
        return sorted(scored, key=lambda d: (-d["score"], d["id"]))[:limit]
