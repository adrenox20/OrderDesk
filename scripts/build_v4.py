"""Build the private hosted training notebook without publishing the adapter or posts."""

import base64
import json
import zipfile
from pathlib import Path

n = json.loads(Path("notebooks/OrderDesk-v3.ipynb").read_text())
n["metadata"]["colab"]["name"] = "OrderDesk-v4.ipynb"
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


with zipfile.ZipFile(".runtime/v4.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for pattern in [
        "orderdesk/*.py",
        "training/v3/source.py",
        "training/v4/*.py",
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
    z.write("../OrderDesk-v3-adapter.zip", "adapter.zip")
b = base64.b64encode(Path(".runtime/v4.zip").read_bytes()).decode()
cell(
    """#@title Load private snapshot and collect 2,800 distinct real posts
import io,zipfile,base64
payload=(
"""
    + "\n".join(repr(b[i : i + 4000]) for i in range(0, len(b), 4000))
    + """
)
with zipfile.ZipFile(io.BytesIO(base64.b64decode(payload))) as z:z.extractall()
from training.v4.fit import collect,fit
train,valid=collect()"""
)
cell("""#@title Train v4 and select by validation only
planner=fit(train,valid)""")
cell("""#@title Compare both adapters and test the chatbot
from training.v4.score import score
score(planner)""")
cell("""#@title Export adapter and predictions
from google.colab import files
import shutil
files.download(shutil.make_archive("orderdesk-v4","zip","export"))""")
cell("""#@title Check automated tests and repeat HTTP requests with the new model
import pytest
print("Tests",pytest.main(["-q","tests"]))
import test_http
with pytest.MonkeyPatch.context() as mp:
    mp.setattr(test_http,"RulesPlanner",lambda:planner)
    print("HTTP",pytest.main(["-q","tests/test_http.py"]))""")
Path(".runtime/OrderDesk-v4.ipynb").write_text(json.dumps(n))
