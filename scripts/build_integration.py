"""Package a private, self-contained Colab replay. Never publish the generated notebook."""

import argparse
import base64
import json
import textwrap
import zipfile
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--fresh", action="store_true")
fresh = parser.parse_args().fresh
name = "OrderDesk-fresh.ipynb" if fresh else "OrderDesk-integrated.ipynb"
notebook = json.loads(Path("notebooks/OrderDesk-v3.ipynb").read_text())
notebook["metadata"]["colab"]["name"] = name
setup = "".join(notebook["cells"][1]["source"])
notebook["cells"] = []


def cell(code):
    notebook["cells"].append(
        dict(
            cell_type="code",
            source=code.splitlines(True),
            execution_count=None,
            outputs=[],
            metadata={"cellView": "form"},
        )
    )


cell("#@title Prepare free GPU runtime\n" + setup)
archive = Path(".runtime/integration.zip")
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
    for pattern in [
        "orderdesk/*.py",
        "tests/*.py",
        "data/*.json",
        "web/*",
        "evals/cases.json",
        "training/v3/manifest.json",
        "training/*.json",
        "artifacts/colab-v3.json",
        "train.py",
        "pyproject.toml",
        ".runtime/test.json",
    ]:
        for p in Path(".").glob(pattern):
            z.write(p)
    if fresh:
        z.write("evals/fresh.json")
        z.write(".runtime/fresh.json")
    z.write("../OrderDesk-v3-adapter.zip", "adapter.zip")
parts = "\n".join(
    repr(s) for s in textwrap.wrap(base64.b64encode(archive.read_bytes()).decode(), 4000)
)
cell(
    """#@title Load private OrderDesk snapshot and verified LoRA weights
import base64, io, zipfile
payload = (
"""
    + parts
    + """
)
with zipfile.ZipFile(io.BytesIO(base64.b64decode(payload))) as z:
    z.extractall()
from orderdesk.v3 import install, V3Planner
install("adapter.zip")
planner = V3Planner()
print("Adapter ready")"""
)
if fresh:
    cell("""#@title Score frozen real messages
from orderdesk.fresh import evaluate
evaluate(planner)""")
cell("""#@title Replay public intent checks, retail dialogues and HTTP tests
from orderdesk.replay import verify
verify(planner)""")
cell("""#@title Download evaluation reports
import shutil
from google.colab import files
files.download(shutil.make_archive("orderdesk-integration","zip","reports"))""")
cell("""#@title Try chat interactively by calling chat("your message") in a new cell
from orderdesk.service import Desk, Session
from orderdesk.store import Store
from pathlib import Path
desk = Desk(Store(Path("demo.sqlite")), planner)
session = Session("alice")
def chat(message):
    print(desk.chat(session,message)["answer"])
chat("Where is ORD-1042?")""")
if fresh:
    for cell_data in notebook["cells"]:
        cell_data["source"] = [
            line.replace("orderdesk-integration", "orderdesk-fresh") for line in cell_data["source"]
        ]
(Path(".runtime") / name).write_text(json.dumps(notebook))
