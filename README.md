# OrderDesk

A local retail support assistant with a conversation test dashboard. Ask about a shipment, follow up about a specific item, then inspect the database lookup, policy evidence and proposed action. All customers, orders and policies are fictional. The demo uses 11 December 2026 as its business date.

## Start here

Open [the recorded v6 demo](OrderDesk-demo.html) for a no-install walkthrough of a return, account isolation, escalation and the benchmark. For live chat, use the private OrderDesk-v6-adapter.zip export. The repository excludes weights and the private training notebook.

### Apple Silicon

With Python 3.12 and the archive next to the repository, run

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python scripts/check_v6.py ../OrderDesk-v6-adapter.zip --install
python scripts/download.py
python -m orderdesk.server
```

Open [OrderDesk](http://127.0.0.1:8090) and choose **Demo guide → Start live walkthrough**. The local server uses v6 on a 4-bit MLX base by default on Apple Silicon. The first model download is about 1.74 GB. To repeat the walkthrough after confirming a return, start with a fresh database path using `--db`.

On other systems use `requirements-peft.txt` in place of the Mac dependencies, install the same export and skip scripts/download.py. The default there is v6 with PEFT, which downloads the full base on first use. CPU mode requires substantial memory. Use `--backend rules` for a no-weights demonstration or `--backend v5` with the previous v4 adapter.

## Latest evaluation

[OrderDesk v6](training/v6/README.md) passed **426/500 first turns (85.2%)** on a fresh set of customer support messages. On the same set, v5 passed 396 and changing only the model weights raised that to 414. Handoffs improved from 112/163 to 136/163 and unsupported requests from 110/139 to 121/139. Tracking lost four passes and returns lost one. The sample emphasizes the two target intents and uses labels without independent human verification.

The Colab comparison predates the refund and tracking fixes. On the Mac, a vague status question went to a specialist in the [first run](artifacts/eval-mac-v6.json). After adding an order-specific tracking rule, the [recheck](artifacts/eval-mac-v6-final.json) passed 60/60 scenarios and 67/67 turns. These are regression checks. The Mac build has no separate 500-message score.

## Experiment history

## Earlier v5 evaluation

[OrderDesk v5](training/v5/README.md) uses the v4 adapter with calibrated confidence and explicit policy and follow-up handling. On 500 new support messages it passed **418/500 first turns (83.6%)**, compared with 371/500 for v4 on the same set. Policy checks improved from 34/50 to 45/50. Low-confidence clarifications fell from 61 to 10 and counted as misses. All 60 synthetic dialogues passed. Use `--backend v5` with the installed v4 adapter.

## Previous evaluation

The [v4 experiment](training/v4/README.md) continued LoRA training on 2,500 real, weakly labeled messages. On 500 new messages, intent accuracy improved from 68.8% to 84.4%. First-turn checks improved from 72.8% to 79.6%, counting 52 low-confidence clarifications as misses. The 90% target remains unmet. V4 is opt-in via `--backend v4` because it passed 56/60 synthetic conversations, down from 60/60 on v3.

## Run the v3 fine-tuned assistant

Open the private **OrderDesk-integrated** notebook on a hosted Colab T4 and run all cells. The final cell starts an Alice session. Try `chat("Where is ORD-1042?")`, then `chat("Return the headphones")`. For the full HTTP interface on a machine with PyTorch and the original v3 archive, use a separate Python environment and run

```sh
python -m pip install -r requirements-peft.txt
python -m orderdesk.v3 ../OrderDesk-v3-adapter.zip
python -m orderdesk.server --backend peft
```

The installer checks the archive hash before extracting the two adapter files. The server downloads the pinned Qwen2.5-3B-Instruct base on first use. CUDA uses FP16. CPU fallback uses FP32 and needs substantial memory. The adapter and the private replay notebook stay outside Git. The same Qwen research license applies.

To rebuild the private notebook, run `python scripts/build_integration.py` with the original archive above and the 56 cleaned messages keyed by tweet ID in `.runtime/test.json`. Keep the generated notebook private because it bundles both inputs. The replay checks the message hashes and exports only predictions by ID and synthetic dialogues.

For a lightweight walkthrough on other platforms run `python -m orderdesk.server --backend rules` with Python 3.12. This mode has no LLM. The [quantized checkpoint](https://huggingface.co/mlx-community/Qwen2.5-3B-Instruct-4bit) is subject to the [Qwen research licence](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE) for non-commercial research and evaluation. Weights are downloaded separately.

## How the conversation works

The original MLX planner sees recent turns. The v6 planner on both platforms scores six intent choices from the latest message and uses application state for follow-ups. Explicit patterns handle common requests and extract identifiers. SQLite queries are scoped to the selected synthetic profile. BM25 ranks versioned policy passages and topic rules select a passage to quote verbatim. Replies use templates and retrieved text. The browser streams workflow events followed by the answer.

A pending return expires after five minutes. Confirmation rechecks eligibility and a unique database constraint prevents duplicate requests. A typed “yes” alone cannot write. Profile selection is for demonstration only. The localhost service has no production authentication, external helpdesk, payments or real pickup integration.

## Reproduce the checks

```sh
python -m pytest -q
ruff check orderdesk tests scripts
python -m orderdesk.evaluation --backend rules --output artifacts/eval-local-rules.json
python -m orderdesk.evaluation --backend v6-mlx --output artifacts/eval-local-model.json
```

Choose a fresh output name for each run. Refresh **Evaluation lab** to see the saved reports. Filter by split or failure, then expand a scenario to inspect expected outcomes, answers and traces. The live five-case check uses temporary databases. Run `python scripts/record.py` with the server running to refresh the transcript. This explicitly confirms one synthetic return for Alice.

The 60 synthetic dialogues contain 67 turns. A dialogue passes if every turn satisfies its declared checks. Cases cover outcome codes and selected source IDs, facts, tool calls, disclosures and write counts. These checks cannot grade all aspects of answer quality. Latencies measure one sequential pass excluding model load and network time.

The first Qwen planner produced malformed JSON and passed 25/36 development cases. Version 2 reduced generation to intent selection and passed 28/36 development and 22/24 held-out cases. The rules baseline passed 34/36 and 15/24 respectively. Version 3 added explicit tracking and return handling after inspecting failures. Treat its entire run as regression evidence because the original held-out cases were already seen. All reports retain failures. The old planner can be inspected in commit 26fb0e8.

## HTTP interface

Start a session with POST /api/session and a JSON customer field of alice or bob. Keep the session cookie. POST /api/chat takes message and a unique request_id and returns NDJSON. POST /api/confirm requires the pending token. POST /api/cancel discards a proposal. GET /api/orders shows the selected profile's orders and receipts. GET /api/evaluations lists saved runs. POST /api/smoke runs the five checks.

## Multilingual intent experiment

The adapter targets only six-way intent recognition. Its input is a single synthetic message with empty conversation state. The test set contains two messages per intent in each of English, Hindi and Hinglish. The score measures exact label agreement after removing surrounding whitespace, case and trailing periods. The app still replies in English. English read-aloud uses a local browser voice when available.

On the tested 8 GB Mac, stop the server before training. Run these commands sequentially after installing and downloading the model.

```sh
python train.py
python compare.py
python compare.py --adapter
python -m orderdesk.server --backend lora
```

Training uses 42 synthetic messages, with six separate validation messages in Hindi. Each of the six intent groups contributes seven training messages and one validation message. The validation split is linguistically skewed. The 36 test messages are separate from both. All examples are author-created and can share vocabulary. No external annotators or customer transcripts were involved.

MLX trains low-rank updates on the last three layers of the frozen four-bit Qwen checkpoint. Prompt masking limits the loss to the answer. Training uses 42 updates, batch size one, seed 17 and learning rate 0.0002. Weights remain in .runtime/adapter locally. Repeating the commands replaces the local adapter and comparison files. Use `--backend mlx` for the original checkpoint. Use Evaluation lab to inspect original predictions next to adapted ones, including invalid labels. These classification scores measure a different task from the 60-dialogue application suite.

**Pilot result.** The original model matched 18/36 labels and the rank-8 adapter matched 6/36. Validation loss decreased from 6.741 to 4.287, but classification got worse. The adapter remains experimental. The sample is too small to isolate the cause. For another training experiment, balance validation by language and reserve new test messages before changing hyperparameters.

Open [the offline walkthrough](OrderDesk-demo.html) in a browser to review saved conversations, failures and paired predictions without installing dependencies. Regenerate it with `python -m scripts.showcase`.

## Hosted GPU experiment with fresh test messages

[Run the self-contained T4 notebook](notebooks/OrderDesk-v2.ipynb) or inspect [all paired predictions](artifacts/colab-v2.json). The [dataset](training/v2/dataset.json) contains 144 original training messages, 288 greeting and politeness variations, 36 validation messages and 72 new test messages. Each test language has four messages for each of six intents. Normalized exact matches were excluded against earlier examples. Several situations are translated across languages. The synthetic sample has limited independence and covers single-turn intent classification only.

We scored the same six next-token choices on Qwen2.5-3B-Instruct before and after LoRA. Validation scores across three epochs were 26, 25 and 28 out of 36. Epoch 3 was selected before test evaluation. The original model scored 35/72 and the adapter 39/72. English improved from 15 to 16, Hinglish from 11 to 12 and Hindi from 9 to 11 out of 24 each. The adapter fixed six errors and introduced two (exploratory exact McNemar p = 0.289). Handoff and policy remained weak at 3/12 and 4/12. Different test sets prevent comparison to earlier pilots. The Mac app retains its original default model.

Run `python scripts/verify_colab.py /path/to/orderdesk-v2.zip` from the project root to check the export against the frozen dataset. The PEFT adapter is for the hosted Transformers workflow. The notebook embeds the dataset and downloads the trained weights plus predictions on completion.

## Public customer-message experiment (v3)

[Training notebook](notebooks/OrderDesk-v3.ipynb) · [Frozen IDs and hashes](training/v3/manifest.json) · [Paired results](artifacts/colab-v3.json)

The Qwen2.5-3B-Instruct LoRA adapter reached **45/56 (80.4%)** on a selected English six-intent challenge. The frozen base scored 36/56 (64.3%). The adapter fixed 12 mistakes and introduced three (exact paired McNemar p = 0.0352). This is a small, deliberately selected sample. The comparison measures single-turn routing only.

| Intent | Base | LoRA |
|---|---:|---:|
| Policy | 3/12 | 9/12 |
| Handoff | 6/12 | 12/12 |
| Track | 8/8 | 7/8 |
| Return | 7/8 | 7/8 |
| Greeting | 8/8 | 8/8 |
| Unsupported | 4/8 | 2/8 |

Six unsupported messages were routed to handoff. The PEFT backend uses the selected adapter. The default Apple Silicon backend still uses MLX.

### Scope checks

The service rejects recognizable off-topic requests before calling the planner and stops model-classified unsupported turns before order lookup. A rejection clears pending confirmation. Explicit human requests still get the specialist response. The six synthetic scope cases now require `unsupported`, no citation, no tool call and no write. Older reports expected `handoff` for those cases.

This is a narrow keyword guard. Mixed topics, unfamiliar domains and paraphrases can still be misrouted. The public examples influenced the guard, so the replay measures regression only.

Training combined 423 keyword-labelled inbound messages from [Customer Support on Twitter](https://www.kaggle.com/datasets/thoughtvector/customer-support-on-twitter) via a [pinned mirror](https://huggingface.co/datasets/abhip1710/twcs), 720 hybrid synthetic [Bitext retail examples](https://huggingface.co/datasets/bitext/Bitext-retail-ecommerce-llm-chatbot-training-dataset) mapped to four intents, and 144 original OrderDesk examples. Handoff and policy were oversampled. Training labels are noisy. Validation used 36 earlier synthetic examples. Epochs scored 28, 29 and 29, so the earliest best checkpoint was epoch two.

The frozen test uses different authors from the public training sample. Candidate posts were keyword-filtered and selected and labelled by the assistant before fitting. There was no independent annotation. Greetings include replies and unsupported examples lean heavily toward air travel. Selection bias, shared phrasing, potential pretraining exposure and the small class sizes limit generalization. The fresh test is separate from the earlier synthetic experiment and scores cannot be compared across those datasets.

Run the self-contained notebook on a hosted T4. It fetches the source records by ID and checks text hashes. To audit the downloaded archive run `python scripts/check_public.py /path/to/orderdesk-v3.zip`. The optional `training/v3/build.py` reconstructs the ID manifest from the original source and the fixed reviewed IDs. The archive contains the PEFT weights and predictions without raw customer posts.

### Integrated T4 results

| Check | Result |
| --- | --- |
| [Public message replay](artifacts/scope-v3.json) | 45/56 raw, 51/56 with the scope guard |
| Unsupported subset | 2/8 raw, 8/8 guarded. The other 48 predictions were unchanged. |
| [Full assistant](artifacts/eval-peft-v3.json) | 59/60 synthetic dialogues, 66/67 turns |
| Test suite | 51 passed, then all 6 HTTP tests repeated with the real PEFT planner passed |

The replay compares the classifier with and without the scope guard, before dialogue rules. It does not measure full chat accuracy. Seven of the eight unsupported posts concerned air travel. The dialogue failure was `policy-03`. “Can opened earbuds be returned?” prompted an order-number request instead of a quote from RET-02. Open **Evaluation lab** and select **eval-peft-v3** for the complete trace.

### Fresh real-message evaluation

The assistant passed **135 of 175 first turns (77.1%)** on a new sample from the [pinned TWCS corpus](https://huggingface.co/datasets/abhip1710/twcs/tree/fd9caf0d5e4b7851b93d21b24cfed06df477a4b3). The raw adapter got 116/175 (66.3%). The target required at least 158 passes. The earlier 51/56 result used messages that influenced the scope guard.

| Expected intent | Raw model correct | Assistant passed |
| --- | ---: | ---: |
| Tracking | 20/24 | 19/24 |
| Returns | 13/18 | 13/18 |
| Policy | 12/18 | 17/18 |
| Handoff | 28/39 | 27/39 |
| Greeting | 31/31 | 31/31 |
| Unsupported | 12/45 | 28/45 |

I used a separate CSV slice (bytes 110000000–139999999), keyword sampling and a seeded shuffle (1771). An AI assistant reviewed 228 candidates and assigned one primary intent to 175 before inference. These are project labels without independent human review. Some requests have multiple plausible routes. The sample excludes v3 authors and normalized duplicate messages from earlier training and evaluation sets. Pretraining exposure is unknown. The selected English messages do not represent production traffic.

Each message starts a new session and database. The [scorer](orderdesk/fresh.py) checks intent, status, required source, verbatim policy grounding, order-number clarification where appropriate, no pending action and zero writes. This measures the first response under fictional store rules. It cannot establish whether a real customer issue was resolved.

The first earbuds patch fixed the policy question but broke a return referring to a previous order. The corrected planner preserves specific references. Both passes produced identical public-message reports. Synthetic results went from [59/60](artifacts/eval-earbuds-first.json) to [60/60 dialogues and 67/67 turns](artifacts/eval-peft-v3-eligibility.json). The T4 rerun also passed 54 automated tests and six HTTP checks repeated with PEFT.

[Locked labels and hashes](evals/fresh.json) · [First pass](artifacts/fresh-first.json) · [Regression replay](artifacts/fresh-final.json)

To replay with the original adapter archive, run `python -m scripts.prepare_fresh /path/to/twcs.csv` from the project root with the pinned CSV, then `python scripts/build_integration.py --fresh`. Run the private `.runtime/OrderDesk-fresh.ipynb` on a hosted T4. Treat this sample as regression data for future changes.
