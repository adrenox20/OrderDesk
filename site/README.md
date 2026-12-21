# Run the web demo locally

Use Node.js 22 or 24. From this directory, start a local Worker and apply the D1 schema to a development database.

```sh
npm ci
npm run db:local
npm run dev
```

Open http://127.0.0.1:8797. The placeholder database ID keeps production configuration out of this checkout. For your own deployment, bind DB to your own D1 database and apply the migrations there.

In a second terminal in this directory, run the adapter checks and exercise the local HTTP endpoints.

```sh
npm test
npm run test:live
node scripts/test-adapter.mjs --live
```

The last command checks the public Hugging Face download. The HTTP tests simulate browser intent predictions and exercise order access, confirmation and replay. To try actual inference, choose **Load v6** in a desktop browser. See the [browser runtime notes](inference/README.md) for memory and cache behavior.

## Conversation and voice tests

With the local preview running, use `node scripts/dialogues.mjs --check` to compare the current Worker to all 100 recorded dialogues. Run `node scripts/test-voice.mjs` to check simulated dictation without granting microphone access. See the [validation guide](../docs/validation.md) for review instructions, benchmark details and known gaps.

## Independent reviews

The public page at /review assigns each browser a random key stored in localStorage. The server stores its SHA-256 digest, case index, rating, optional note, timestamp and suite version. Starting a review assigns 10 distinct cases in one database write. Cases with the fewest combined ratings and active reservations come first, with fewer completed ratings breaking ties before a random draw. A reservation lasts 30 minutes from the last load or rating. A returning browser keeps the same set even after expiry, so overlap is possible. The organizer counts actual ratings for coverage. A unique index prevents duplicate ratings from the same browser for one case. No automated verdicts are included in the reviewer fixture. The public benchmark is still accessible separately. For a new suite, regenerate review-cases.json and change the suite identifier before collecting ratings.

For local organizer access, generate a random key with Python's secrets.token_urlsafe(32), keep it private and store only its SHA-256 hex digest as REVIEW_ADMIN_DIGEST in the ignored .dev.vars file. Use the same secret binding on your own deployment. Enter the original key at /review/results. Without the digest, results access stays disabled. Never put a key in a share link or commit it. Run node scripts/test-reviews.mjs with the local preview up to verify persistence and isolation.

## Vercel deployment

Deploy this directory with the Other preset. Set ORDERDESK_API_ORIGIN to the HTTPS origin of the deployed D1 Worker in the production environment. The build serves the public assets and both HTML pages on Vercel. The gateway forwards only supported API paths and passes through the newline-delimited chat stream. Keep the Worker running for orders and reviews. The organizer key stays with the organizer.

When changing domains, share the new link with new reviewers. Existing reviewers should finish at the original URL because browser storage is scoped to the domain.
