# OrderDesk v5 · Policy routing and confidence calibration

V5 keeps the v4 LoRA weights. It identifies explicit requests and item choices before applying the low-confidence fallback. Retrieval still has to supply the selected passage. Attempts to bypass account restrictions or switch identity in an order request receive a generic refusal before a lookup. This service-level check applies to all backends.

## Paired first-turn results

| Expected intent | Messages | Raw adapter | V4 chat | V5 chat |
| --- | ---: | ---: | ---: | ---: |
| Greeting | 67 | 67 | 66 | 66 |
| Handoff | 122 | 92 | 80 | 91 |
| Policy | 50 | 39 | 34 | 45 |
| Return | 62 | 51 | 44 | 54 |
| Tracking | 62 | 53 | 49 | 55 |
| Unsupported | 137 | 105 | 98 | 107 |
| Total | 500 | 407 | 371 | 418 |

V5 gained 52 passes and lost five. A low-confidence clarification counts as a miss in both versions. V4 requested 61 and v5 requested 10. Of the 500 v5 turns, 212 used explicit rules, 36 stopped at the scope check and 252 used model routing. The policy figure measures first-turn status, source and quotation checks. It cannot tell whether fictional store policy fully answers a question about another retailer.

The largest remaining error groups were handoff (31 misses) and unsupported (30). Seventeen handoff messages got an order-number clarification. Thirteen unsupported messages went to a specialist. Exceeding 90% would have required 451 passes.

## How the data was separated

- The old v4 test set became development data. A [spot audit](audit.json) changed four primary labels and excluded seven ambiguous cases without editing the old results. Temperature fitting used 246 messages. A separate 247 determined the threshold, of which 102 reached the model after routing.
- Temperature 0.95 barely changed the fit loss (0.442985 to 0.442982). The [threshold sweep](calibration.json) charged 1 for a wrong model prediction and 0.6 for a clarification, with at most 5% clarifications on eligible validation inputs. The selected threshold was 0.45. This cost is a design choice. The paired comparison measures the combined system changes.
- [Candidate selection](pool.py) used bytes 400000000–489999999 from the [pinned TWCS source](https://huggingface.co/datasets/abhip1710/twcs/tree/fd9caf0d5e4b7851b93d21b24cfed06df477a4b3). An AI assistant assigned a primary intent using message excerpts and reviewed potential conflicts, including billing disputes and refund timing. The [610 candidates](candidates.json) were labeled and shuffled before scoring. The first 500 eligible messages were frozen after excluding previously used authors and normalized duplicates across project splits. There was no independent human review. Keyword sampling, shared vocabulary with routing rules and ambiguous single turns limit generalization. Pretraining overlap is unknown.
- Both versions saw the same first messages with separate synthetic Alice sessions. V4 replayed the uncalibrated adapter predictions. V5 ran its calibrated path. [Scoring](evaluate.py) requires the expected route and status, specified citations, exact policy quotes, order-number requests where appropriate, and no write or pending proposal. These are single turns, not customer resolution rates.

## Regression and reproduction

The [unchanged 60 scenarios](../../artifacts/eval-v5.json) passed all 67 turns. The two identity cases, sealed-earbuds policy case and contextual item selection all passed. Colab also passed 62 automated tests and a separate six HTTP checks with the model.

[Locked holdout](test.json) · [Per-message results](results.json)

Run the private OrderDesk-v5 notebook on a T4 to reproduce. It includes private inputs, the adapter and a snapshot of the source. Keep the notebook outside public distribution. The workspace builder uses the private caches and installed v4 adapter. Verify the downloaded export with `python scripts/check_v5.py /path/to/orderdesk-v5.zip`. On a machine with the v4 adapter installed per the [v4 instructions](../v4/README.md), run `python -m orderdesk.server --backend v5`. The local PEFT backend loads Qwen on that machine. The hosted experiment needs no local model loading.
