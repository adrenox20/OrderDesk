"""Export a standalone reviewer walkthrough from captured artifacts."""

import json
from html import escape
from pathlib import Path


def read(name):
    return json.loads(Path(f"artifacts/{name}.json").read_text())


base, tuned = read("intent-base"), read("intent-lora")
run = read("eval-mlx-v3")
page = """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>OrderDesk | Review</title>
<style>body{background:#f4f5ef;color:#20372f;font:16px/1.55 system-ui;margin:5% auto;padding:0 6%;max-width:900px}h1{font-size:clamp(42px,8vw,84px);line-height:1;margin:28px 0;letter-spacing:-.06em}h2{margin-top:48px}small{letter-spacing:.1em}article,details{background:white;padding:18px 22px;margin:10px 0;border-radius:12px;overflow-wrap:anywhere}summary{cursor:pointer;font-weight:600}b{color:#275d47}p{white-space:pre-wrap}header{background:#1d3029;color:#eff6d5;padding:30px;border-radius:20px}em{color:#95382b}</style><header><small>CONVERSATIONAL AI / LOCAL INFERENCE</small><h1>OrderDesk</h1>Explore a recorded customer conversation, inspect four failed scenarios and compare two models. This offline review uses saved results from fictional orders.</header><h2>01 / A return with confirmation</h2>"""
for turn in read("demo"):
    page += f"<article><b>{escape(turn['input'])}</b><p>{escape(turn['answer'])}</p><small>{escape(turn['status'])}</small></article>"
page += "<h2>02 / What failed?</h2><p>56 of 60 regression scenarios passed after revisions. The team had already inspected these cases. Expand each failure to review the checks.</p>"
for r in run["results"]:
    if not r["passed"]:
        page += f"<details><summary>{escape(r['id'])}</summary>"
        for t in r["turns"]:
            page += f"<b>{escape(t['input'])}</b><p>{escape(t['response']['answer'])}</p><em>{escape(' / '.join(t['failures']))}</em>"
        page += "</details>"
page += "<h2>03 / Did fine-tuning help?</h2><p>Raw intent recognition, before application rules. Each group contains 12 synthetic messages. Scores show original → LoRA.</p>"
for lang in ["English", "Hindi", "Hinglish"]:
    pairs = [
        (a, b) for a, b in zip(base["rows"], tuned["rows"], strict=True) if a["language"] == lang
    ]
    scores = [sum(p[i]["correct"] for p in pairs) for i in range(2)]
    page += f"<details><summary>{lang} · {scores[0]}/12 → {scores[1]}/12</summary>"
    for a, b in pairs:
        assert a["message"] == b["message"]
        page += f"<p><b>{escape(a['message'])}</b><br>Expected {a['expected']} · {escape(a['prediction'])} → {escape(b['prediction'])}</p>"
    page += "</details>"
Path("OrderDesk-demo.html").write_text(page + "</html>")
