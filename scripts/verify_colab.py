"""Validate the exported adapter and independently score paired predictions."""

import argparse
import hashlib
import json
import math
import zipfile
from collections import Counter
from pathlib import Path


def verify(path):
    raw = Path("training/v2/dataset.json").read_bytes()
    data = json.loads(raw)
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        assert archive.getinfo("adapter_model.safetensors").file_size > 1000000
        results = json.loads(archive.read("results.json"))
        config = json.loads(archive.read("adapter_config.json"))
        assert config["r"] == 8
    assert results["dataset_sha256"] == hashlib.sha256(raw).hexdigest()
    assert results["chosen"] == max(results["history"], key=lambda row: row["validation"])["epoch"]
    pairs = list(zip(data["test"], results["base"], results["tuned"], strict=True))
    assert len(pairs) == 72
    assert set(Counter((r["language"], r["label"]) for r, _, _ in pairs).values()) == {4}
    for row, a, b in pairs:
        for item in [a, b]:
            assert all(item[k] == v for k, v in row.items())
            assert item["prediction"] in results["labels"]
            assert item["correct"] == (item["prediction"] == row["label"])
    wins = sum(b["correct"] and not a["correct"] for _, a, b in pairs)
    losses = sum(a["correct"] and not b["correct"] for _, a, b in pairs)
    assert (wins, losses) == (results["wins"], results["losses"])
    n = wins + losses
    assert math.isclose(
        results["p"], min(1, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)
    )
    for key in ["language", "label"]:
        for value in sorted({row[key] for row, _, _ in pairs}):
            subset = [p for p in pairs if p[0][key] == value]
            print(value, *(sum(p[i]["correct"] for p in subset) for i in [1, 2]), len(subset))
    print("All", *(sum(p[i]["correct"] for p in pairs) for i in [1, 2]), len(pairs))
    print("wins, losses, p", wins, losses, results["p"])
    print(results["history"], results["chosen"])
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    args = parser.parse_args()
    report = verify(args.zip)
    Path("artifacts/colab-v2.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
