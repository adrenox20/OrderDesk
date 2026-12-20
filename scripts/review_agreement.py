"""Compare two independent, exported reviews without publishing comments."""

import argparse
import json
from pathlib import Path

SUITE = json.loads((Path(__file__).resolve().parents[1] / "site/public/dialogues.json").read_text())


def labels(report: dict) -> dict[int, str]:
    if report["suite"] != SUITE["suite"] or report["version"] != 2:
        raise ValueError("Different conversation suite or review version")
    out = {}
    for key, item in report["votes"].items():
        i = int(key)
        if not 0 <= i < len(SUITE["rows"]) or str(i) != key:
            raise ValueError("Unknown conversation")
        if item["value"] not in {"Pass", "Miss", "Unsure"}:
            raise ValueError("Unknown vote")
        out[i] = item["value"]
    return out


def compare(a: dict, b: dict) -> dict:
    left, right = labels(a), labels(b)
    overlap = sorted(left.keys() & right.keys())
    unresolved = [i + 1 for i in overlap if left[i] != right[i] or left[i] == "Unsure"]
    return {
        "reviewed_by_both": len(overlap),
        "missing_second_or_first": len(SUITE["rows"]) - len(overlap),
        "agreed_pass": sum(left[i] == right[i] == "Pass" for i in overlap),
        "agreed_miss": sum(left[i] == right[i] == "Miss" for i in overlap),
        "needs_adjudication": unresolved,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs=2, type=Path)
    paths = parser.parse_args().reports
    if paths[0].samefile(paths[1]):
        parser.error("Provide exports from two different reviewers")
    print(json.dumps(compare(*(json.loads(path.read_text()) for path in paths)), indent=2))
