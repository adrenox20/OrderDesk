"""Record live localhost responses against an isolated demo profile."""

import http.cookiejar
import json
import os
import urllib.request
from pathlib import Path
from uuid import uuid4

client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def post(path, **data):
    request = urllib.request.Request(
        f"http://127.0.0.1:{int(os.environ.get('ORDERDESK_PORT', 8090))}/api/" + path,
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
    )
    with client.open(request, timeout=60) as response:
        return json.loads(response.read().splitlines()[-1])


post("session", customer="alice")
rows = []
pending = None
for q in [
    "Track ORD-1042",
    "Can I return the headphones from it?",
    "Confirm the displayed synthetic return",
    "What does the warranty cover?",
    "Track ORD-2042",
]:
    if q.startswith("Confirm"):
        assert pending["order_id"] == "ORD-1042" and pending["item_id"] == "headphones"
        result = post("confirm", token=pending["token"])
    else:
        result = post("chat", message=q, request_id=str(uuid4()))
    pending = result.get("pending")
    print(result["status"], result["answer"])
    rows.append(
        dict(
            input=q,
            answer=result["answer"],
            backend=result["backend"],
            status=result["status"],
            trace=result["trace"],
        )
    )
Path("artifacts/demo.json").write_text(json.dumps(rows, indent=2) + "\n")
smoke = post("smoke")
print("Smoke checks", smoke["passed"], "/", smoke["scenarios"])
