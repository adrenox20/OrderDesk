# OrderDesk v4 evaluation

The v3 adapter received three more epochs of LoRA training on 2,500 real customer messages from the [pinned TWCS mirror](https://huggingface.co/datasets/abhip1710/twcs/tree/fd9caf0d5e4b7851b93d21b24cfed06df477a4b3). The base Qwen2.5-3B-Instruct weights stayed frozen. Training used 409,600 trainable parameters, batches of 12, AdamW at 0.000075 and a hosted Colab T4.

## Split and selection

Training and validation use keyword-based weak labels. Validation uses 50 messages per class. The starting adapter matched 198/300. Epochs 1–3 matched 218, 239 and 231. The second epoch won before any test scoring. See [training IDs and hashes](manifest.json) and [validation log](metrics.json).

The [500 test labels](test.json) were fixed before training. A separate byte range of TWCS supplied keyword-filtered candidates. An AI assistant selected and assigned primary intents using candidate groups and message excerpts. There was no independent human annotation. The selectors share vocabulary with the weak labeling rules, and ambiguous messages can have several defensible interpretations. Authors and normalized texts were excluded across the new splits and earlier project examples where available. Base-model pretraining overlap is unknown. These are first-turn challenge results on selected messages from one source. They do not estimate production resolution rates.

## Paired results

| Intent | Training | Test | v3 intent | v4 intent | v3 chat | v4 chat | v4 clarifications |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tracking | 430 | 81 | 65 | 71 | 63 | 67 | 7 |
| Returns | 267 | 53 | 48 | 50 | 42 | 41 | 3 |
| Policy | 186 | 58 | 35 | 37 | 50 | 42 | 11 |
| Handoff | 665 | 114 | 84 | 89 | 78 | 79 | 18 |
| Greeting | 260 | 65 | 65 | 65 | 64 | 64 | 0 |
| Unsupported | 692 | 129 | 47 | 110 | 67 | 105 | 13 |
| Total | 2,500 | 500 | 344 | 422 | 364 | 398 | 52 |

The [first-turn report](test-results.json) records both adapters on the same messages. A pass requires correct intent and response status, no write or pending proposal, and required evidence or clarification wording. General policy answers must quote the cited passages. The earlier chatbot and the no-fallback comparison were replayed from saved model predictions using the same service and scoring rules. The new chatbot gained 55 passes and lost 21.

The top softmax score among six letters is uncalibrated. Below the fixed 0.55 threshold the assistant asks for clarification before accessing tools. All 52 such requests count as failed first turns. Disabling that check in a diagnostic replay gives 427/500. Of the 52 clarifications, 23 prevented a failing response and 29 replaced a passing response. This trade-off needs validation on conversations with subsequent turns. No threshold was chosen on the test set.

The [synthetic suite](../../artifacts/eval-peft-v4.json) passed 56/60 dialogues and 63/67 turns. Two cross-account attempts received a refusal or clarification instead of the expected unavailable status. Neither disclosed the order. A sealed-earbuds policy question and a short item selection both triggered clarification. Keep v4 opt-in. Future changes require another holdout.

## Reproduction

The private Colab notebook contains the original inputs, excludes local databases and runs the training, evaluation and export. Keep it private. The exported adapter uses the base model's research license. To inspect the archive and install it locally from the project root use a separate environment with the PEFT dependencies.

```sh
python -m pip install -r requirements-peft.txt
python scripts/check_v4.py ../OrderDesk-v4-adapter.zip --install
python -m orderdesk.server --backend v4
```

The v4 loader restores the original FP32 adapter tensors after PEFT initialization. This reproduced all 500 labels and confidence scores within 0.00001 on the hosted T4.

For the original workspace, run `python scripts/build_v4.py` to rebuild the private notebook using the v3 archive, private block list and test texts. The selection scripts require the original local caches and the 310000000–399999999 byte slice of the pinned CSV. To repeat the diagnostic comparisons with the private test text available, run `python -m training.v4.compare training/v4/test-results.json`. Raw posts and weights are excluded from Git.
