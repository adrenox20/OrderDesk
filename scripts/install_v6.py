"""Verify and install the published v6 adapter without loading the base model."""

import argparse
import hashlib
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "site/public/v6/OrderDesk-v6.zip"
URL = (
    "https://huggingface.co/adrenox12/OrderDesk-v6-Qwen2.5-3B-LoRA/"
    "resolve/9a2eccd5502d2a484ea317d15da16f4f7aa45101/"
)
FILES = {
    "adapter_config.json": "c0b4f3344940336f32a2531f09aea0fcc1b3410ca72c67d00a084e4eeef98753",
    "adapter_model.safetensors": "42cd8713b368a6e9cd3b6d034746601287d8ce21c160141072b514d4b86bafc6",
}


def install(target: Path, from_hub: bool = False) -> None:
    files = {}
    if from_hub:
        for name in FILES:
            with urllib.request.urlopen(URL + name, timeout=60) as response:
                files[name] = response.read(2_000_000)
    else:
        with ZipFile(BUNDLE) as bundle:
            files = {name: bundle.read(name) for name in FILES}
    for name, digest in FILES.items():
        if hashlib.sha256(files[name]).hexdigest() != digest:
            raise ValueError(f"Checksum mismatch for {name}")
    files["metrics.json"] = (ROOT / "training/v6/metrics.json").read_bytes()
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if all(
            (target / key).is_file() and (target / key).read_bytes() == data
            for key, data in files.items()
        ):
            return
        raise FileExistsError(f"Refusing to overwrite different files in {target}")
    with TemporaryDirectory(dir=target.parent) as temp:
        stage = Path(temp) / "v6"
        stage.mkdir()
        for name, data in files.items():
            (stage / name).write_bytes(data)
        stage.rename(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--from-hub",
        action="store_true",
        help="Download the pinned Hugging Face release instead of using the bundled ZIP",
    )
    args = parser.parse_args()
    install(ROOT / ".runtime/v6", args.from_hub)
    print("Verified OrderDesk v6 in .runtime/v6")
