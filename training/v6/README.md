# Handoff and unsupported requests

The chatbot passed 426 of 500 first turns. A pass required the expected response type, the appropriate evidence and exact policy quotation where applicable, and no pending action or database write. Six uncertain replies counted as failures. This measures routing and response checks, not customer satisfaction or completed conversations.

| Expected intent | Messages | v5 | New weights with v5 routing | v6 |
|---|---:|---:|---:|---:|
| Handoff | 163 | 112 | 125 | 136 |
| Unsupported | 139 | 110 | 120 | 121 |
| Tracking | 65 | 54 | 50 | 50 |
| Returns | 53 | 42 | 41 | 41 |
| Greeting | 59 | 58 | 58 | 58 |
| Policy | 21 | 20 | 20 | 20 |
| Total | 500 | 396 | 414 | 426 |

Raw intent accuracy rose from 398 to 422 correct. Replaying the classifier predictions through v5 separated the effect of training from changes to escalation priority and nonretail handling. Across the full systems, 38 failures became passes and eight passes became failures. The biggest remaining issue is unnecessary escalation. Twelve unsupported requests, eight returns and seven tracking messages went to a human. Next, independently label examples on both sides of those boundaries before training again.

## Data and selection

We used [Customer Support on Twitter](https://huggingface.co/datasets/abhip1710/twcs/tree/fd9caf0d5e4b7851b93d21b24cfed06df477a4b3). The [training manifest](train.json) includes 750 new handoffs (300 payment disputes, 250 requests for a person, 200 retail interventions) and 750 new unsupported messages (245 software, 145 connectivity, 210 travel, 150 media). Another 640 examples came from v4 training, 160 per remaining intent. Rules combine action and domain cues and filter conflicts. A post-run audit of 80 examples still found noise, including praise mistaken for a request for an agent and a cancellation fee complaint categorized as travel.

The [test manifest](test.json) was frozen before training. From 634 shuffled candidates, the first 500 eligible messages were retained after excluding prior training and evaluation IDs, authors and normalized text. Labels were assigned with AI assistance and conflict review, without independent human verification. Selection cues overlap routing terms and 302 cases target the two focus classes. This is a challenge set. Production traffic may differ and base-model pretraining exposure is unknown.

On a free Colab T4, we continued the v4 Qwen2.5-3B-Instruct rank-8 LoRA used by v5 for three epochs (409,600 trainable parameters, AdamW, learning rate 0.000045, batch size 12). [Validation](metrics.json) used the old v5 set and counted each focus class twice. Epoch three won that objective despite scoring 423 correct overall against 426 for epoch two. Temperature stayed at 0.95 and the confidence cutoff at 0.45.

## Verification

[Per-message results](results.json) preserve the first run. The [original synthetic run](../../artifacts/eval-v6.json) passed 59/60 scenarios. A question about automatic refunds triggered clarification. After adding an explicit refund policy route, the [recheck](../../artifacts/eval-v6-regression.json) passed 60/60 scenarios and 67/67 turns. The fresh score predates this change. The original run also passed 68 automated tests and six HTTP checks with the adapter.

Install the public release from the repository root with the PEFT dependencies installed.

```sh
python scripts/install_v6.py
python -m orderdesk.server --backend v6
```

Use `--from-hub` on the installer to fetch the pinned Hugging Face files. Both paths check the same weight and configuration hashes. Run `python -m pytest tests/test_release.py` with the development dependencies to verify the saved results offline.

The original Colab notebook and intermediate exports are private. The training builder in scripts/build_v6.py depends on earlier local inputs. The public files support inference and auditing the saved predictions, but reproducing training from scratch requires those inputs.
