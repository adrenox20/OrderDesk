import json

import pytest

from orderdesk.model import RulesPlanner
from orderdesk.service import Desk, Session
from orderdesk.store import ROOT, Store


@pytest.mark.parametrize(
    "question,expected",
    [
        ("Can I return opened earbuds and how long will my refund take?", {"RET-02", "RET-03"}),
        ("What is standard shipping and the warranty?", {"SHIP-01", "WAR-01"}),
        ("What is the return period for opened headphones?", {"RET-01", "RET-02"}),
        ("How long does a refund take?", {"RET-03"}),
    ],
)
def test_evidence(tmp_path, question, expected):
    desk = Desk(Store(tmp_path / "test.db"), RulesPlanner())
    session = Session("alice")
    desk.chat(session, "Track ORD-1042")
    r = desk.chat(session, question)
    assert r["status"] == "policy_answer"
    assert not r["pending"]
    assert {d["id"] for d in r["sources"]} == expected
    for d in r["sources"]:
        assert d["text"] + " [" + d["id"] + "]" in r["answer"]
    if "refund" in question:
        assert "does not specify a refund timeline" in r["answer"]


def test_tracking_and_policy(tmp_path):
    desk = Desk(Store(tmp_path / "test.db"), RulesPlanner())
    for code, expected in [("1042", "order_status"), ("2042", "unavailable")]:
        r = desk.chat(Session("alice"), f"Track ORD-{code} and explain the warranty")
        assert r["status"] == expected
        if expected == "order_status":
            assert "2026-12-03" in r["answer"] and "WAR-01" in r["answer"]
        else:
            assert "earbuds" not in r["answer"].lower()
        assert not r["pending"]


def test_evaluation_assets():
    def read(name):
        return json.loads((ROOT / name).read_text())

    assert read("site/public/pairs.json") == read("training/v6/results.json")
    assert read("data/policies.json") == read("site/fixtures/policies.json")
    before, after = [read(f"site/public/{f}.json") for f in ("before", "dialogues")]
    assert before["suite"] == after["suite"]
    assert len(before["rows"]) == len(after["rows"]) == 100
    for a, b in zip(before["rows"], after["rows"], strict=True):
        assert all(a[k] == b[k] for k in ("open", "q", "status", "codes", "id"))
    for run in [before, after]:
        assert sum(r["passed"] for r in run["rows"]) == run["stats"]["passes"]


def test_review_coverage():
    from scripts.review_agreement import SUITE, compare

    def report(values):
        return dict(
            version=2,
            suite=SUITE["suite"],
            votes={str(i): dict(value=v) for i, v in enumerate(values)},
        )

    first = report(["Pass", "Miss", "Pass", "Unsure", "Pass"])
    second = report(["Pass", "Miss", "Miss", "Unsure"])
    assert compare(first, second) == dict(
        reviewed_by_both=4,
        missing_second_or_first=96,
        agreed_pass=1,
        agreed_miss=1,
        needs_adjudication=[3, 4],
    )
    with pytest.raises(ValueError):
        compare(first, dict(second, version=1))
