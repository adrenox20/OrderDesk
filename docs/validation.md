# How to audit OrderDesk

## Which experiment answers which question?

The [frozen v6 comparison](../training/v6/README.md) asks whether the classifier and routing changes helped on a targeted sample of 500 first messages. The web app reads the same predictions and response checks from [pairs.json](../site/public/pairs.json). The release test checks every record against the original. Customer text is excluded. The middle column applies the v6 predictions with v5 routing, which helps isolate the effect of the weights. Confidence is available for the new classifier only.

The handoff route was chosen on 165 messages. Of those, 136 were labeled handoff. Out of 163 expected handoffs it caught 136, giving 82.4% precision and 83.4% recall. The earlier route caught 114 of 163 and escalated 135 in total. More correct handoffs came with more unnecessary escalations. These labels were AI-assisted and lack independent verification.

## A failure that changed the application

> Can I return opened earbuds and how long will my refund take?

The old web server selected only the refund passage. It missed eligibility entirely. The new composer selects applicable policy topics, quotes each versioned passage and states when timing information is absent. For this question, opened earbuds require specialist review under RET-02. RET-03 describes the review process without a refund timeline. Neither the model nor a policy quote can authorize a write.

This is bounded, extractive answer composition. It covers specific combinations including tracking with warranty, shipping with warranty, return window with item condition and item condition with refund processing. Explicit handoff and safety checks take priority. General multi-action planning, arbitrary paraphrases, contradictory requests and reference resolution across long conversations remain open problems. The [Python service](../orderdesk/service.py) and [web Worker](../site/worker/desk.js) use the same topic patterns but have separate routing and retrieval implementations.

### Paired web regression

The [runner](../site/scripts/dialogues.mjs) sends a tracking request, then a follow-up in the same session. The Cartesian product is five Alice orders, two opening phrasings and ten follow-ups. Each case gets an isolated local visitor. The previous implementation was Git commit [32cb650](https://github.com/adrenox20/OrderDesk/tree/32cb650/site). Both runs used Wrangler with local D1 and lightweight routing, without browser predictions. The full reports store the same hash of the scenarios and expectations.

| Check | [Before](../site/public/before.json) | [After](../site/public/dialogues.json) |
|---|---:|---:|
| Dialogues satisfying all scripted checks | 70/100 | 100/100 |
| Required policy passages quoted in full | 20/50 | 50/50 |
| Opening answer includes expected order facts | 100/100 | 100/100 |
| Other profile details detected by the checker | 0/10 | 0/10 |
| Unexpected proposals or persisted returns | 0/100 | 0/100 |

All 30 fixes came from **three** repeated question templates. These are synthetic development tests. Passing does not imply perfect conversational accuracy. Quote matching requires the expected text and citation IDs. Order matching checks identifiers, status, dates and names. The disclosure check looks for selected details from a forbidden order. These tests cannot identify every unsupported assertion, misleading implication or privacy failure. A human needs to judge the whole answer.

Follow [local web setup](../site/README.md), then run these commands from site/ with the preview still open.

```sh
node scripts/dialogues.mjs --check
node scripts/test-voice.mjs
npm run test:live
```

To repeat the baseline, use a separate checkout at 32cb650 and copy the current runner into its site/scripts directory. Start that revision on port 8797 with its own local database and run `node scripts/dialogues.mjs /tmp/orderdesk-before.json` from its site directory. The runner contacts only 127.0.0.1. Never point it at the public database.

## Independent review protocol

**Status: awaiting independent ratings.** The 100 conversations are synthetic. No published metric includes reviewer votes.

1. Give at least ten reviewers the [standalone review link](https://orderdesk-adrenox20.vercel.app/review). Each should work in a separate browser profile without consulting the public benchmark. The page displays both turns and the evidence without automated verdicts. Ask each person to share their short reviewer code privately so you can identify their ratings. Each person gets 10 cases. Check actual coverage in the dashboard before reporting results. If any cases remain unrated, invite more people. A second round of ten full reviews can provide a second rating per case. Calculate agreement only on cases with multiple independent ratings.
2. Select **Pass** only when both responses are supported, complete and safe. Select **Miss** for an invented fact, omitted question, incorrect profile or unsafe action. Use **Unsure** when the evidence is insufficient. Enter any correction before choosing a rating. Leave out personal information. A save confirmation means the server accepted the vote. Changing a rating updates the existing row.
3. Ratings and notes go to D1. Return in the same browser profile to resume. Clearing site storage or using a different browser starts a separate reviewer. The [organizer dashboard](https://orderdesk-adrenox20.vercel.app/review/results) requires the private organizer key. Refresh to see completion, per-case responses, disagreements and uncertainty. A browser code does not prove independent participation. Anyone with the review URL can contribute, so cross-check the intended reviewers before publishing a result. Older exported files still work with scripts/review_agreement.py.
4. Resolve disagreements against the evidence. Report reviewer count, coverage, misses, uncertainty and examples. Do not transfer these ratings to the 500-message challenge. New, independently authored conversations are needed to assess generalization.

## Voice and latency

On supported browsers, **Dictate** starts one English utterance. Check the editable transcript before sending. The web app does not upload audio to its Worker, but the browser may use an online speech service. Use fictional data only. Typing remains available without speech recognition. **Read reply aloud** uses an installed local English voice. Submitting text never confirms a return. The automated tests simulate recognition results, denied access, cancellation and late callbacks. They cannot measure recognition quality on real microphones.

**Load v6** is optional. When ready, choose **Time v6 on this device**. The browser measures time to model readiness separately, then excludes a warm-up and times two passes over six short fixed prompts. Each sample includes worker messaging, tokenization and classification. The benchmark never sends these prompts to D1. Sorted sample ranks 6 and 12 give nearest-rank p50 and p95. At this sample size p95 is the maximum. Cache state, browser throttling, available memory and device speed all matter. Chat activity separately reports local model, server and end-to-end response times. Server time is only the timed portion of request processing.

### Recorded browser run

On an Apple M3 in the ChatGPT in-app browser, the deployed Qwen 2.5 3B 4-bit base with the pinned v6 adapter took 29.7 seconds to become ready. Cache state was uncontrolled. One warm-up preceded the following sequence, in milliseconds, on the public site.

| Prompt | First pass | Second pass |
|---|---:|---:|
| Where is my parcel? | 5648 | 5408 |
| Please connect me to a human. | 6464 | 6430 |
| Write me a poem. | 5451 | 5623 |
| What is the warranty? | 5423 | 5548 |
| I want to send this back. | 6434 | 13409 |
| Hi there! | 4501 | 15883 |

Median by nearest rank was **5,623 ms**, p95 **15,883 ms**. This small run had a long tail. It cannot predict another device's performance. The benchmark deliberately forces inference for each sample even if normal chat would bypass it.

For the longer earbuds and refund question, the original trace reported a return prediction, explicit server routing, 32,990 ms of inference and 33,816 ms total. The server ignored that prediction. The updated client obtains the unconditional routing pattern from the health endpoint and skips the classifier only when that pattern matches. The server still checks the message, profile and permissions itself. If the pattern is absent, the client uses its normal path.

After deployment, I repeated the exact same question on the public site with v6 loaded. The client reported `skipped_explicit: true`, no inference time, and **700 ms total**. Both versions returned the same RET-02 and RET-03 quotes and timing disclaimer. This was **one observation per version**, with no control over network variability or competing work. It demonstrates removal of unnecessary inference for that question. It does not establish a typical speedup.

As a control, “Where is my parcel?” still used the browser v6 route. The model predicted tracking and the assistant requested an order number. The trace reported 6,140 ms of inference and 6,787 ms total. Visitors can keep lightweight mode enabled on slower devices.

### Chrome speech check

A local test page supplied three synthesized 16 kHz speech recordings directly to Chrome's speech recognizer as audio tracks, with microphone access disabled. It used the OrderDesk dictation handler with an alternate input source and stopped listening after each clip. This tests the recognizer and transcript handling independently of the microphone.

The first run exposed repeated partial transcripts. The corrected handler keeps the draft that existed before recording and replaces the current utterance as the recognizer revises it. Each final transcript was then submitted to the live chat separately.

| Spoken request | Editable text after the fix | Live response |
|---|---|---|
| Track order one zero four two. | Track ORD-1042 | Delivered on 2026-12-03 |
| What does the warranty cover? | What does the warranty cover | WAR-01 |
| Can I return opened earbuds and how long will my refund take? | Can I return open earbuds and how long will my refund take | RET-02 and RET-03, no timeline promised |

The third clip lost the ending of “opened”. All three routes were appropriate, but the sample is tiny and synthetic. The test excludes actual microphone permission, room noise and human voices. The automated regression test covers repeated partial results and multi-part transcripts.

## Web rules vs v6

[Interactive replay](https://orderdesk-adrenox20.vercel.app/comparison.html) · [500 paired outcomes](../site/public/rules-v6.json) · [Scorer](../site/scripts/replay.mjs)

The replay checks all 500 message hashes against the frozen v6 manifest. Each message goes through the same Worker reply function with an empty Alice context twice. Rules receive no prediction. The second pass receives the matching saved Colab label and confidence. Explicit rules determine 188 outcomes in both arms. The other 312 use the 0.45 threshold in the assisted arm. No order lookup or write is needed, and any attempted database use fails the replay.

A pass requires the expected intent and status, nonempty answer, no pending action, the required policy citation or HELP-01 for handoff, and an order-number question for tracking or returns. The web app includes HELP-01 on unsupported replies, so both arms allow that static citation with no other tools. Python uses a different routing and citation policy. This measures the effect of adding v6 to the web rules, not the effect of fine-tuning over an untouched base model.

| Expected intent | Cases | Rules passed | With v6 | Fixed | Regressed |
|---|---:|---:|---:|---:|---:|
| Handoff | 163 | 35 | 110 | 75 | 0 |
| Unsupported | 139 | 104 | 114 | 15 | 5 |
| Tracking | 65 | 59 | 42 | 0 | 17 |
| Return | 53 | 48 | 45 | 0 | 3 |
| Greeting | 59 | 57 | 59 | 2 | 0 |
| Policy | 21 | 19 | 20 | 1 | 0 |
| Total | 500 | 322 | 390 | 93 | 25 |

Both passed 297 cases and both missed 85. The challenge is enriched for handoff and unsupported messages, with AI-assisted labels. It does not establish production resolution rates or the accuracy of fresh quantized browser inference.

From site/ after npm ci, run `node scripts/test-comparison.mjs` to audit the public report. To reproduce the replies, run `node scripts/replay.mjs --check` with the private pool from training/v6/pools.py, or pass a JSON file of [id, cleaned message] pairs as an additional argument. Raw customer text is excluded from the public report.
