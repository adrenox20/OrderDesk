"""Build the private hosted training notebook without publishing the adapter or posts."""

import base64
import json
import zipfile
from pathlib import Path

n = json.loads(Path("notebooks/OrderDesk-v3.ipynb").read_text())
n["metadata"]["colab"]["name"] = "OrderDesk-v6.ipynb"
setup = n["cells"][1]
n["cells"] = [setup]


def cell(s):
    n["cells"].append(
        dict(
            cell_type="code",
            metadata={"cellView": "form"},
            source=s.splitlines(True),
            outputs=[],
            execution_count=None,
        )
    )


with zipfile.ZipFile(".runtime/v6.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for pattern in [
        "orderdesk/*.py",
        "training/v3/source.py",
        "training/v4/select_test.py",
        "training/v4/manifest.json",
        "training/v5/evaluate.py",
        "training/v5/candidates.json",
        "training/v5/pool.py",
        "training/v5/test.json",
        "training/v5/calibration.json",
        "training/v6/*.py",
        "training/v6/candidates.json",
        ".runtime/v6candidates.json",
        ".runtime/v5candidates.json",
        ".runtime/v4/adapter_config.json",
        ".runtime/v4/adapter_model.safetensors",
        "training/v4/test.json",
        "data/*.json",
        "artifacts/colab-v3.json",
        "evals/cases.json",
        ".runtime/block.json",
        ".runtime/v4test.json",
        "tests/*.py",
        "train.py",
        "training/*.json",
        "web/*",
        "pyproject.toml",
    ]:
        for p in Path(".").glob(pattern):
            z.write(p)

b = base64.b64encode(Path(".runtime/v6.zip").read_bytes()).decode()
cell(
    """#@title Verify earlier authors and freeze first 500 eligible posts
import io,zipfile,base64
payload=(
"""
    + "\n".join(repr(b[i : i + 4000]) for i in range(0, len(b), 4000))
    + """
)
with zipfile.ZipFile(io.BytesIO(base64.b64decode(payload))) as z:z.extractall()
from training.v6.prepare import prepare
from training.v6.run import fit,score
train,dev=prepare()"""
)
cell("""#@title Continue LoRA training and select using the old v5 development set
planner=fit(train,dev)""")
cell("""#@title Compare v5, new weights alone and v6 on frozen messages
score(planner)""")
cell("""#@title Save anonymized evaluation
import shutil
from google.colab import files
files.download(shutil.make_archive("orderdesk-v6","zip","export"))""")
cell("""#@title Check automated tests and repeat HTTP requests with the new model
import pytest
print("Tests",pytest.main(["-q","tests"]))
import test_http
with pytest.MonkeyPatch.context() as mp:
    mp.setattr(test_http,"RulesPlanner",lambda:planner)
    print("HTTP",pytest.main(["-q","tests/test_http.py"]))""")
Path(".runtime/OrderDesk-v6.ipynb").write_text(json.dumps(n))
