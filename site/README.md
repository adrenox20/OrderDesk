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
