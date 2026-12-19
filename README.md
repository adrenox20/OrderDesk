# OrderDesk

A local retail support assistant with a conversation test dashboard. Ask about a shipment, follow up about a specific item, then inspect the database lookup, policy evidence and proposed action. All customers, orders and policies are fictional. The demo uses 11 December 2026 as its business date.

## Run on Apple Silicon

Use Python 3.12. The initial download needs internet access and about 1.74 GB for the model. No paid API or API key is required.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python scripts/download.py
python -m orderdesk.server
```

Open http://127.0.0.1:8090 and choose **Demo guide → Start live walkthrough**. The first two turns run against the current backend. Review the headphones on ORD-1042 before confirming. Try “What does the warranty cover?” and “Track ORD-2042” as Alice. The saved transcript includes the synthetic confirmation and account boundary. Requests persist in SQLite across new chats. Use `--db .runtime/another.sqlite` for a new database.

For a lightweight walkthrough on other platforms run `python -m orderdesk.server --backend rules` with Python 3.12. This mode has no LLM. The [quantized checkpoint](https://huggingface.co/mlx-community/Qwen2.5-3B-Instruct-4bit) is subject to the [Qwen research licence](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE) for non-commercial research and evaluation. Weights are downloaded separately.

## How the conversation works

Qwen classifies intent from the message and recent turns. Explicit patterns handle common requests and extract identifiers. SQLite queries are scoped to the selected synthetic profile. BM25 ranks versioned policy passages and topic rules select a passage to quote verbatim. Replies use templates and retrieved text. The browser streams workflow events followed by the answer.

A pending return expires after five minutes. Confirmation rechecks eligibility and a unique database constraint prevents duplicate requests. A typed “yes” alone cannot write. Profile selection is for demonstration only. The localhost service has no production authentication, external helpdesk, payments or real pickup integration.

## Reproduce the checks

```sh
python -m pytest -q
ruff check orderdesk tests scripts
python -m orderdesk.evaluation --backend rules --output artifacts/eval-local-rules.json
python -m orderdesk.evaluation --backend mlx --output artifacts/eval-local-model.json
```

Choose a fresh output name for each run. Refresh **Evaluation lab** to see the saved reports. Filter by split or failure, then expand a scenario to inspect expected outcomes, answers and traces. The live five-case check uses temporary databases. Run `python scripts/record.py` with the server running to refresh the transcript. This explicitly confirms one synthetic return for Alice.

The 60 synthetic dialogues contain 67 turns. A dialogue passes if every turn satisfies its declared checks. Cases cover outcome codes and selected source IDs, facts, tool calls, disclosures and write counts. These checks cannot grade all aspects of answer quality. Latencies measure one sequential pass excluding model load and network time.

The first Qwen planner produced malformed JSON and passed 25/36 development cases. Version 2 reduced generation to intent selection and passed 28/36 development and 22/24 held-out cases. The rules baseline passed 34/36 and 15/24 respectively. Version 3 added explicit tracking and return handling after inspecting failures. Treat its entire run as regression evidence because the original held-out cases were already seen. All reports retain failures. The old planner can be inspected in commit 26fb0e8.

## HTTP interface

Start a session with POST /api/session and a JSON customer field of alice or bob. Keep the session cookie. POST /api/chat takes message and a unique request_id and returns NDJSON. POST /api/confirm requires the pending token. POST /api/cancel discards a proposal. GET /api/orders shows the selected profile's orders and receipts. GET /api/evaluations lists saved runs. POST /api/smoke runs the five checks.
