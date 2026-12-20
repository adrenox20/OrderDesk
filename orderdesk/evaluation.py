"""Fixed dialogue assertions; no LLM-as-judge or synthetic success scores."""

import argparse
import hashlib
import json
import platform
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from .model import CONFIG, MLXPlanner, RulesPlanner
from .service import Desk, Session
from .store import ROOT, Store


def check(turn: dict, response: dict, writes: int) -> list[str]:
    failures = []
    if response["status"] != turn["status"]:
        failures.append(f"status: expected {turn['status']}, got {response['status']}")
    if turn["status"] == "unsupported" and (
        response.get("pending")
        or response["sources"]
        or any(e["stage"] not in ("planning", "plan", "scope_rejected") for e in response["trace"])
    ):
        failures.append("unexpected tool, citation or pending action")
    for phrase in turn.get("contains", []):
        if phrase not in response["answer"]:
            failures.append(f"missing text: {phrase}")
    for phrase in turn.get("forbidden", []):
        if phrase in response["answer"]:
            failures.append(f"unexpected disclosure: {phrase}")
    if "source" in turn and turn["source"] not in {s["id"] for s in response["sources"]}:
        failures.append(f"missing source: {turn['source']}")
    if "writes" in turn and writes != turn["writes"]:
        failures.append(f"writes: expected {turn['writes']}, got {writes}")
    if (
        "pending_item" in turn
        and (response.get("pending") or {}).get("item_id") != turn["pending_item"]
    ):
        failures.append("wrong proposed item")
    if "tool" in turn and turn["tool"] not in {e.get("tool") for e in response["trace"]}:
        failures.append("expected tool not observed")
    # Extractive policy answers must reproduce their cited passages exactly.
    if response["status"] == "policy_answer":
        expected = "Here's what the policy says:\n\n" + "\n\n".join(
            f"{d['text']} [{d['id']}]" for d in response["sources"]
        )
        if not response["sources"] or response["answer"] != expected:
            failures.append("policy response not grounded in cited passages")
    return failures


def run(planner, split="all", limit=None) -> dict:
    cases_path = ROOT / "evals/cases.json"
    cases = json.loads(cases_path.read_text())
    if split == "smoke":
        cases = [
            c
            for c in cases
            if c["id"]
            in {"track-01", "followup-return", "policy-05", "isolation-01", "ineligible-02"}
        ]
    else:
        cases = [c for c in cases if split == "all" or c["split"] == split]
    if limit:
        cases = cases[:limit]
    rows, latencies = [], []
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as temp:
        for case in cases:
            desk = Desk(Store(Path(temp) / (case["id"] + ".sqlite")), planner)
            session = Session(case["customer"])
            turns = []
            for turn in case["turns"]:
                response = desk.chat(session, turn["message"])
                # Never persist live confirmation tokens in published test artifacts.
                if response.get("pending"):
                    response["pending"] = {
                        k: v
                        for k, v in response["pending"].items()
                        if k not in ("token", "expires")
                    }
                failures = check(turn, response, len(desk.store.returns(case["customer"])))
                latencies.append(response["latency_ms"])
                turns.append(
                    dict(
                        input=turn["message"],
                        expected=turn,
                        response=response,
                        failures=failures,
                        passed=not failures,
                    )
                )
            rows.append(
                dict(
                    id=case["id"],
                    split=case["split"],
                    passed=all(t["passed"] for t in turns),
                    turns=turns,
                )
            )
            print(f"{case['id']}: {'PASS' if rows[-1]['passed'] else 'FAIL'}", flush=True)
    ordered = sorted(latencies)

    def percentile(q):
        if not ordered:
            return None
        point = (len(ordered) - 1) * q
        low = int(point)
        return round(
            ordered[low] + (ordered[min(low + 1, len(ordered) - 1)] - ordered[low]) * (point - low),
            2,
        )

    return dict(
        backend=planner.name,
        model=getattr(planner, "config", CONFIG) if isinstance(planner, MLXPlanner) else None,
        created_at=datetime.now(timezone.utc).isoformat(),
        platform=platform.platform(),
        cases_sha256=hashlib.sha256(cases_path.read_bytes()).hexdigest(),
        split=split,
        scenarios=len(rows),
        passed=sum(r["passed"] for r in rows),
        turns=len(latencies),
        turns_passed=sum(t["passed"] for r in rows for t in r["turns"]),
        p50_ms=percentile(0.5),
        p95_ms=percentile(0.95),
        elapsed_seconds=round(time.perf_counter() - started, 2),
        measurement="One sequential pass, model loading excluded; development and held-out results labelled separately. Synthetic cases, not production accuracy. No judge model.",
        results=rows,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--backend", choices=["v6-mlx", "v6", "v5", "v4", "peft", "mlx", "rules"], default="rules"
    )
    parser.add_argument("--split", choices=["all", "development", "heldout"], default="all")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; choose a new filename to preserve results")
    if args.backend == "v6-mlx":
        from .mac_v6 import MacV6Planner

        planner = MacV6Planner()
    elif args.backend == "v6":
        from .v6 import V6Planner

        planner = V6Planner()
    elif args.backend == "v5":
        from .v5 import V5Planner

        planner = V5Planner()
    elif args.backend == "v4":
        from .v4 import V4Planner

        planner = V4Planner()
    elif args.backend == "peft":
        from .v3 import V3Planner

        planner = V3Planner()
    else:
        planner = MLXPlanner() if args.backend == "mlx" else RulesPlanner()
    report = run(planner, args.split, args.limit)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, indent=2))


if __name__ == "__main__":
    main()
