# OrderDesk

![Project status](https://img.shields.io/badge/project-completed-28785C) [![Offline checks](https://github.com/adrenox20/OrderDesk/actions/workflows/checks.yml/badge.svg)](https://github.com/adrenox20/OrderDesk/actions/workflows/checks.yml)

A customer support assistant that tracks orders, quotes return policies and opens returns after confirmation. A fine-tuned Qwen2.5-3B model classifies the request. Application code looks up the order, checks eligibility and controls writes.

**[Try the live demo](https://orderdesk-adrenox20.vercel.app/)** · [Hugging Face model](https://huggingface.co/adrenox12/OrderDesk-v6-Qwen2.5-3B-LoRA) · [Download v6 adapter](https://orderdesk-adrenox20.vercel.app/v6/OrderDesk-v6.zip) · [Evaluation report](training/v6/README.md)

## Does the model help?

[Explore rules vs v6 on 500 messages](https://orderdesk-adrenox20.vercel.app/#comparison) without downloading the model.

| Web first-turn checks | Passed | Rate |
|---|---:|---:|
| Rules alone | 322/500 | 64.4% |
| Same rules with saved v6 predictions | 390/500 | 78.0% |

The model fixed 93 misses and introduced 25 regressions. Handoff improved from 35/163 to 110/163. Tracking fell from 59/65 to 42/65. Excluding handoff, the model lost seven passes overall.

This [paired replay](docs/validation.md#web-rules-vs-v6) uses saved Colab predictions and the web reply code. The 85.2% Python result below uses different routing. Browser quantization can also change predictions.

## Try a return

1. Open the demo as Alice and send **Track ORD-1042**. Compare the reply with the order details.
2. Send **Return ORD-1042 headphones**. Review the proposal. Cancel it or confirm it and check the receipt.
3. Try **Track ORD-2042** from the same profile to test the account boundary.

The demo starts in rules mode. Choose **Load v6** on a desktop to run the classifier in your browser. The first load downloads about 1.74 GB of base weights plus the small LoRA adapter. The ZIP above contains the adapter only. Order lookups and confirmations still go to the server. All orders are synthetic.

## What to try in the web app

- Ask **Can I return opened earbuds and how long will my refund take?** Inspect RET-02 and RET-03 in Activity. The policy gives no refund timeline. Try **Track ORD-1042 and explain the warranty** to combine an order lookup with a policy question.
- Open **Evaluation lab → Compare v5 & v6** to filter 500 saved predictions, including the eight regressions. No model download is needed. **Grounding checks** shows the actual before-and-after replies. [Review conversations](https://orderdesk-adrenox20.vercel.app/review) gives each reviewer 10 random conversations to check against source records. The dashboard tracks how many of the 100 cases have received a rating. Ratings and notes save directly to D1. The [organizer dashboard](https://orderdesk-adrenox20.vercel.app/review/results) requires a private key.
- Choose **Dictate** in a supported browser, edit the transcript and send. **Read reply aloud** uses a local English voice. Browser dictation may process audio online. Use fictional data only.
- After loading the optional model, select **Time v6 on this device** for local prediction latency. The model is unchanged.

**Web regression result.** The lightweight web app passed 70/100 scripted dialogues before the policy fix and 100/100 afterward. Three corrected templates account for all 30 gains across repeated orders and phrasings. Independent human review is pending. [Method, limitations and raw results](docs/validation.md)

**Browser performance.** In one Apple M3 browser run, median warm inference was 5.62 seconds and p95 was 15.88 seconds across 12 samples. Chat now skips predictions for unconditional server routes. The same two-part refund question took 33.82 seconds before and 0.70 seconds afterward, one observation each. [Raw samples and control question](docs/validation.md#recorded-browser-run)

## What changed in v6?

On the same 500 English customer messages, the full assistant went from **396 to 426 passing first turns**. Replaying the new predictions through the previous routing logic separates the contribution of the weights from the routing changes.

| Check | Correct | Rate |
|---|---:|---:|
| v5 intent classifier | 398/500 | 79.6% |
| v6 intent classifier | 422/500 | 84.4% |
| v5 assistant | 396/500 | 79.2% |
| v6 weights with v5 routing | 414/500 | 82.8% |
| v6 assistant | 426/500 | 85.2% |

A first turn must match the expected response type, supply required evidence and avoid unintended actions. Six uncertain responses counted as misses. **38 cases improved and eight regressed.** Handoff gained 24 passes and unsupported requests gained 11. Tracking lost four and returns lost one. Unnecessary escalation remains a common failure.

These are saved Python evaluation results. The browser build uses a quantized base and a separate Worker implementation. The test set deliberately includes 302 handoff or unsupported messages. Labels were AI-assisted without independent human verification. The score measures this challenge set and cannot establish production accuracy.

- [Per-message predictions](training/v6/results.json) · [Frozen test manifest](training/v6/test.json) · [Training data selection and per-intent counts](training/v6/README.md)
- [Initial regression run](artifacts/eval-v6.json) passed 59/60 synthetic dialogues. A refund policy fix brought the [recheck](artifacts/eval-v6-regression.json) to 60/60 across 67 turns. The 500-message score predates that fix.
- [Apple Silicon results](artifacts/eval-mac-v6-final.json) · [Earlier experiments and failures](docs/experiments.md) · [All saved reports](artifacts/)

## How it works

The v6 adapter was trained on 2,140 examples with LoRA updates to query and value projections in the last eight layers. It scores six intents. Explicit rules handle common phrases, conversation state resolves follow-ups and low confidence can trigger clarification.

| Layer | [Web demo](site/) | [Local Python app](orderdesk/) |
|---|---|---|
| Intent scoring | WebAssembly in a browser worker | MLX or PyTorch with PEFT |
| Order and return state | Cloudflare Worker and D1 | SQLite |
| Policy answers | Policy lookup | BM25 retrieval and quoted passages |
| Evaluation | Saved comparisons and live checks | Scenario runner and evaluation lab |

The model cannot authorize a return. The server checks the selected profile and order, requires a pending confirmation and guards against duplicate writes. Demo profile selection is not production authentication. Handoffs, pickups and refunds have no external integration.

## Try the training exercise

[Open the CPU notebook in Colab](https://colab.research.google.com/github/adrenox20/OrderDesk/blob/main/notebooks/OrderDesk-CPU.ipynb) · [View the notebook](notebooks/OrderDesk-CPU.ipynb)

This standalone LoRA exercise uses a separate 135M checkpoint and synthetic examples. It needs no GPU or paid API. A local CPU run reduced training loss from 1.8822 to 0.5491 while only one of six test prompts passed at step 36. The original v6 training run used a different model and dataset.

## Run locally

For a quick walkthrough with Python 3.12 and no weights, run

```sh
git clone https://github.com/adrenox20/OrderDesk.git
cd OrderDesk
python3.12 -m venv .venv
source .venv/bin/activate
python -m orderdesk.server --backend rules
```

Open [localhost:8090](http://127.0.0.1:8090) and select **Demo guide → Start live walkthrough**. To run the public website with a local D1 database, follow the [web setup](site/README.md).

### Run the fine-tuned model

Stop the rules server and choose one backend. The installer verifies the bundled adapter. Add `--from-hub` to download the pinned Hugging Face release instead. Both backends need the base model separately.

**PyTorch / PEFT** downloads the full base on first use and requires substantial memory.

```sh
python -m pip install -r requirements-peft.txt
python scripts/install_v6.py
python -m orderdesk.server --backend v6
```

**Apple Silicon / MLX** uses a 4-bit base.

```sh
python -m pip install -r requirements.txt
python scripts/install_v6.py
python scripts/download.py
python -m orderdesk.server --backend v6-mlx
```

### Verify the results

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check orderdesk tests scripts
python -m orderdesk.evaluation --backend rules --output artifacts/eval-local-rules.json
```

The [release tests](tests/test_release.py) recompute totals from stored predictions and compare them with the website and adapter reports. They do not rerun training. Open **Evaluation lab** to inspect dialogue traces and failures. Use a fresh filename for each evaluation.

The original Colab training exports and live database are excluded. See [training notes](training/v6/README.md) for reproducibility limits and the [Qwen license](site/public/Qwen-LICENSE.txt) for model usage terms. This demo is for noncommercial research and evaluation.
