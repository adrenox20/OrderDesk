import assert from "node:assert/strict";
import { adapterURL, fetchAdapter } from "../public/v6/runtime.mjs";
assert.match(
  adapterURL,
  /^https:\/\/huggingface\.co\/adrenox12\/OrderDesk-v6-Qwen2\.5-3B-LoRA\/resolve\/[a-f0-9]{40}\/adapter_model\.safetensors$/,
);
await assert.rejects(
  fetchAdapter(async () => new Response("missing", { status: 404 })),
  /unavailable/,
);
await assert.rejects(
  fetchAdapter(async () => new Response("invalid")),
  /checksum mismatch/,
);
console.log("Missing and altered adapters rejected");
if (process.argv.includes("--live")) {
  const bytes = await fetchAdapter(fetch);
  assert.equal(bytes.length, 1642616);
  console.log("Verified public Hugging Face adapter");
}
