"""Export a standalone reviewer walkthrough from captured artifacts."""

import json
from html import escape
from pathlib import Path

from orderdesk.benchmark import summary


def read(name):
    return json.loads(Path(f"artifacts/{name}.json").read_text())


run = read("eval-mac-v6-final")
page = """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>OrderDesk | Review</title>
<style>body{background:#f4f5ef;color:#20372f;font:16px/1.55 system-ui;margin:5% auto;padding:0 6%;max-width:900px}h1{font-size:clamp(42px,8vw,84px);line-height:1;margin:28px 0;letter-spacing:-.06em}h2{margin-top:48px}small{letter-spacing:.1em}article,details{background:white;padding:18px 22px;margin:10px 0;border-radius:12px;overflow-wrap:anywhere}summary{cursor:pointer;font-weight:600}b{color:#275d47}p{white-space:pre-wrap}header{background:#1d3029;color:#eff6d5;padding:30px;border-radius:20px}em{color:#95382b}</style><header><small>V6 / RECORDED DEMO</small><h1>OrderDesk</h1>Follow a return from order lookup to confirmation. These saved replies came from Qwen 3B with the v6 adapter on Apple Silicon. Orders are fictional.</header><h2>01 / A return with confirmation</h2>"""
for turn in read("demo"):
    page += f"<article><b>{escape(turn['input'])}</b><p>{escape(turn['answer'])}</p><small>{escape(turn['status'])}</small></article>"
page += "<h2>02 / When to involve a person</h2>"
cases = {r["id"]: r["turns"][0] for r in run["results"]}
for key in ("handoff-01", "scope-01", "policy-06", "track-04"):
    t = cases[key]
    page += f"<details><summary>{escape(t['input'])}</summary><p>{escape(t['response']['answer'])}</p></details>"
page += f"""<p>The Mac build passed {run["passed"]}/{run["scenarios"]} synthetic scenarios after a tracking fix. Its first run sent the last question to a specialist. The earlier Colab build asked for clarification on the refund question.</p>
<h2>03 / Did fine-tuning help?</h2><p>Saved Colab results on the same 500 public support messages. The middle column isolates the new weights with the old routing logic.</p>
<article><table style="width:100%;text-align:left;font-size:clamp(11px,2vw,16px)"><tr><th>Intent</th><th>v5</th><th>Weights only</th><th>v6</th></tr>"""
for group in summary():
    page += f"<tr><th>{group['label'].title()}</th>"
    for key in ("v5", "weights_only", "v6"):
        page += f"<td>{group[key]}/{group['total']}</td>"
    page += "</tr>"
page += """</table></article><p>First replies passed 85.2% of checks, up from 79.2%. Tracking and returns slipped. The sample emphasizes handoffs and unsupported requests, and labels lack independent human review. The 4-bit Mac model was evaluated separately on synthetic conversations.</p></html>"""
Path("OrderDesk-demo.html").write_text(page)
