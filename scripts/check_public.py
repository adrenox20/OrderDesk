"""Audit the Colab v3 export against the frozen IDs and paired predictions."""

import argparse
import json
import math
import zipfile
from collections import Counter
from pathlib import Path


def verify(path):
    manifest = json.loads(Path("training/v3/manifest.json").read_text())
    expected = {k: v[0] for k, v in manifest.items() if v[1] == "test"}
    assert len(expected) == 56
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        assert archive.getinfo("adapter_model.safetensors").file_size > 1000000
        r = json.loads(archive.read("results.json"))
        assert json.loads(archive.read("adapter_config.json"))["r"] == 8
    assert len(r["history"]) == 3
    assert r["chosen"] == max(r["history"], key=lambda x: x["validation"])["epoch"]
    for key in ("base", "tuned"):
        rows = r[key]
        assert len(rows) == len(expected)
        assert {x["id"]: x["label"] for x in rows} == expected
        assert all(
            x["prediction"] in r["labels"]
            and x["correct"] == (x["prediction"] == x["label"])
            and "text" not in x
            for x in rows
        )
    pairs = list(zip(r["base"], r["tuned"], strict=True))
    assert all(a["id"] == b["id"] for a, b in pairs)
    w = sum(b["correct"] and not a["correct"] for a, b in pairs)
    losses = sum(a["correct"] and not b["correct"] for a, b in pairs)
    assert (w, losses) == (r["wins"], r["losses"])
    p = min(
        1, 2 * sum(math.comb(w + losses, i) for i in range(min(w, losses) + 1)) / 2 ** (w + losses)
    )
    assert math.isclose(p, r["p"])
    summary = []
    for label in r["labels"] + ["Overall"]:
        group = [pair for pair in pairs if label == "Overall" or pair[0]["label"] == label]
        counts = [sum(pair[i]["correct"] for pair in group) for i in [0, 1]]
        summary.append([label, *counts, len(group)])
    print(summary, w, losses, p, r["history"])
    print(Counter((a["label"], a["prediction"]) for a in r["tuned"] if not a["correct"]))
    return r


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    result = verify(parser.parse_args().archive)
    Path("artifacts/colab-v3.json").write_text(json.dumps(result, indent=2) + "\n")
