import json
from pathlib import Path

from orderdesk.model import INTENTS
from train import payload


def test_balanced_separate_intent_sets():
    train, test = [
        json.loads(Path(f"training/{name}.json").read_text()) for name in ("phrases", "unseen")
    ]
    assert set(train) == set(test) == INTENTS
    assert all(len(group) == 6 for group in test.values())
    messages = [
        m.casefold().strip() for data in (train, test) for group in data.values() for m in group
    ]
    assert len(set(messages)) == len(messages)
    assert payload("hello")["context"]["last_turns"] == []
