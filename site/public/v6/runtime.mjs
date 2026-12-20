import { Tokenizer } from "./tokenizers.mjs";
const baseURL =
  "https://huggingface.co/mlx-community/Qwen2.5-3B-Instruct-4bit/resolve/4f83f8f146fdf28b512a06562b671d7af4fab457/model.safetensors";
export const adapterURL =
  "https://huggingface.co/adrenox12/OrderDesk-v6-Qwen2.5-3B-LoRA/resolve/9a2eccd5502d2a484ea317d15da16f4f7aa45101/adapter_model.safetensors";
const expectedSHA =
  "42cd8713b368a6e9cd3b6d034746601287d8ce21c160141072b514d4b86bafc6";
export async function fetchAdapter(read) {
  const response = await read(adapterURL);
  if (!response.ok) throw Error("Hugging Face adapter unavailable");
  const bytes = new Uint8Array(await response.arrayBuffer());
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  const hex = Array.from(digest, (b) => b.toString(16).padStart(2, "0")).join(
    "",
  );
  if (hex !== expectedSHA)
    throw Error("OrderDesk v6 adapter checksum mismatch");
  return bytes;
}
const bytes = 1736293090;
const labels = [
  "track",
  "return",
  "policy",
  "handoff",
  "greeting",
  "unsupported",
];
const system =
  "Select one support intent. Answer with one letter only. A track shipment, B return a specific purchase, C general store policy, D human help or order changes, E greetings or thanks, F unrelated or unsafe request.";
function offsets(buf, start, length) {
  const n = Number(new DataView(buf, start, 8).getBigUint64(0, true));
  if (n > 500000 || n > length - 8) throw Error("Invalid checkpoint");
  const data = JSON.parse(
    new TextDecoder().decode(new Uint8Array(buf, start + 8, n)),
  );
  return (key, optional = false) => {
    if (!data[key] && optional) return 0;
    const [a, b] = data[key].data_offsets;
    if (a < 0 || b > length - 8 - n || b <= a)
      throw Error("Invalid tensor " + key);
    return start + 8 + n + a;
  };
}
export async function load(read, progress) {
  const asset = async (name) => {
    const r = await read("/v6/" + name);
    if (!r.ok) throw Error("Missing " + name);
    return r;
  };
  const wasm = await (await asset("qwen.wasm")).arrayBuffer();
  const {
    instance: { exports: m },
  } = await WebAssembly.instantiate(wasm, {
    env: {
      expf: Math.exp,
      cosf: Math.cos,
      sinf: Math.sin,
      progress: (i) => progress("Layer " + i + " of 36"),
    },
  });
  const tokenizer = new Tokenizer(
    await (await asset("tokenizer.json")).json(),
    await (await asset("tokenizer_config.json")).json(),
  );
  progress("Loading v6 from Hugging Face…");
  const adapter = await fetchAdapter(read);
  const start = (m.heap() + 63) & ~63,
    at = Math.ceil((start + bytes) / 64) * 64;
  m.memory.grow(
    Math.ceil((at + adapter.length - m.memory.buffer.byteLength) / 65536),
  );
  const buf = m.memory.buffer,
    view = new Uint8Array(buf);
  view.set(adapter, at);
  const stream = await read(baseURL);
  if (!stream.ok) throw Error("Qwen download unavailable");
  const reader = stream.body.getReader();
  let size = 0,
    last = -1;
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    if (size + value.length > bytes) throw Error("Unexpected model size");
    view.set(value, start + size);
    size += value.length;
    const pct = Math.floor((size * 100) / bytes);
    if (pct !== last) {
      progress("Loading Qwen · " + pct + "%");
      last = pct;
    }
  }
  if (size !== bytes) throw Error("Incomplete model");
  const base = offsets(buf, start, bytes),
    lora = offsets(buf, at, adapter.length);
  function matrix(index, name, tuned = false) {
    const path = "base_model.model." + name + ".lora_";
    m.mat(
      index,
      base(name + ".weight"),
      base(name + ".scales"),
      base(name + ".biases"),
      base(name + ".bias", true),
      tuned ? lora(path + "A.weight") : 0,
      tuned ? lora(path + "B.weight") : 0,
    );
  }
  m.init();
  matrix(0, "model.embed_tokens");
  for (let i = 0; i < 36; i++) {
    const p = "model.layers." + i + ".";
    m.norm(i * 2, base(p + "input_layernorm.weight"));
    m.norm(i * 2 + 1, base(p + "post_attention_layernorm.weight"));
    ["q", "k", "v", "o", "gate", "up", "down"].forEach((proj, j) =>
      matrix(
        1 + i * 7 + j,
        p + (j < 4 ? "self_attn." : "mlp.") + proj + "_proj",
        i >= 28 && (j === 0 || j === 2),
      ),
    );
  }
  m.norm(72, base("model.norm.weight"));
  const encode = (t) => tokenizer.encode(t, { add_special_tokens: false }).ids;
  new Int32Array(buf, m.answers(), 6).set(
    Array.from("ABCDEF", (x) => encode(x)[0]),
  );
  const prefix = encode(
    "<|im_start|>system\n" + system + "<|im_end|>\n<|im_start|>user\n",
  );
  const tokens = new Int32Array(buf, m.tokens(), 192);
  function run(ids, offset) {
    if (ids.length + offset > 192) throw Error("Shorten this message for v6");
    tokens.set(ids);
    return [...new Float32Array(buf, m.run(offset, ids.length), 6)];
  }
  run(prefix, 0);
  return (message) => {
    const ids = encode(
      message.replaceAll("<|", "< |") + "<|im_end|>\n<|im_start|>assistant\n",
    );
    const logits = run(ids, prefix.length);
    const max = Math.max(...logits);
    if (!Number.isFinite(max)) throw Error("Prediction failed");
    return {
      label: labels[logits.indexOf(max)],
      confidence:
        1 / logits.reduce((s, x) => s + Math.exp((x - max) / 0.95), 0),
    };
  };
}
