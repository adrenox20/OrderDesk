"""Fetch the pinned snapshot once for subsequent offline inference."""

import json
from pathlib import Path

from huggingface_hub import snapshot_download

root = Path(__file__).resolve().parents[1]
config = json.loads((root / "data/model.json").read_text())
snapshot_download(
    config["model"], revision=config["revision"], cache_dir=str(root / ".cache/huggingface")
)
