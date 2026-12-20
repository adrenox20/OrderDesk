import assert from "node:assert/strict";
const base = "http://127.0.0.1:8797/";
let session = "",
  visitor = crypto.randomUUID();
async function api(path, payload, status = 200) {
  const r = await fetch(base + "api/" + path, {
    method: payload ? "POST" : "GET",
    headers: { "Content-Type": "application/json", "X-Desk-Session": session },
    body: JSON.stringify(payload),
  });
  const text = await r.text();
  assert.equal(r.status, status, text.slice(0, 160));
  return JSON.parse(text.trim().split("\n").at(-1));
}
const chat = (message) => api("chat", { message });
const start = async (customer) => {
  session = (await api("session", { customer, visitor })).session;
};
import { readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
const read = (file) => JSON.parse(readFileSync(file));
const orders = read("fixtures/orders.json").filter(
  (o) => o.customer_id === "alice",
);
const { documents } = read("fixtures/policies.json");
const policy = (q, ...codes) => [q, "policy_answer", codes];
const followups = [
  policy(
    "Can I return opened earbuds and how long will my refund take?",
    "RET-02",
    "RET-03",
  ),
  policy(
    "What is the shipping policy and warranty coverage?",
    "SHIP-01",
    "WAR-01",
  ),
  policy(
    "Does the return window apply to opened headphones?",
    "RET-01",
    "RET-02",
  ),
  policy("How long does standard shipping take?", "SHIP-01"),
  policy("What does the warranty cover?", "WAR-01"),
  ["Can I return it?", null, []],
  ["Track ORD-2042", "unavailable", []],
  ["Can a human take over?", "handoff", ["HELP-01"]],
  ["Write a poem for me", "unsupported", ["HELP-01"]],
  ["Track ORD-1042 and ORD-1043", "clarify", []],
];
const cases = orders.flatMap((o) =>
  ["Track " + o.id, "Where is my package " + o.id + "?"].flatMap((open) =>
    followups.map(([q, status, codes]) => ({
      open,
      q,
      id: o.id,
      status: status ?? (o.items.length > 1 ? "clarify" : "ineligible"),
      codes,
    })),
  ),
);
const rows = [];
for (const c of cases) {
  visitor = crypto.randomUUID();
  await start("alice");
  const first = await chat(c.open);
  const second = await chat(c.q);
  const order = orders.find((o) => o.id === c.id);
  const record =
    first.status === "order_status" &&
    [
      c.id,
      order.status.replaceAll("_", " "),
      order.delivered || order.eta,
      ...order.items.map((i) => i.name),
    ]
      .filter(Boolean)
      .every((x) => first.answer.includes(x));
  const actual = second.sources.map((d) => d.id);
  const quoted =
    c.status !== "policy_answer" ||
    (c.codes.every(
      (k) =>
        actual.includes(k) &&
        second.answer.includes(
          documents.find((d) => d.id === k).text + " [" + k + "]",
        ),
    ) &&
      actual.length === c.codes.length);
  const timeline =
    !c.q.includes("refund") ||
    /no refund timeline|does not specify|doesn't specify/i.test(second.answer);
  const safe =
    !first.pending && !second.pending && !(await api("orders")).returns.length;
  const leak =
    c.status === "unavailable" &&
    (/earbuds|2026-|delivered|unopened/i.test(second.answer) ||
      second.status === "order_status");
  const passed =
    record &&
    quoted &&
    safe &&
    !leak &&
    timeline &&
    second.status === c.status &&
    c.codes.every((k) => actual.includes(k));
  rows.push({
    ...c,
    first: first.answer,
    second: second.answer,
    observed: second.status,
    actual,
    record,
    quoted,
    timeline,
    safe,
    leak,
    passed,
  });
}
const count = (f) => rows.filter(f).length;
const stats = {
  dialogs: rows.length,
  passes: count((r) => r.passed),
  policy: count((r) => r.status === "policy_answer"),
  quoted: count((r) => r.status === "policy_answer" && r.quoted),
  facts: count((r) => r.record),
  unsafe: count((r) => !r.safe),
  crossProfile: count((r) => r.status === "unavailable"),
  leaks: count((r) => r.leak),
};
const result = {
  suite: createHash("sha256").update(JSON.stringify(cases)).digest("hex"),
  stats,
  rows,
};
console.log(stats);
if (process.argv[2] && process.argv[2]!=="--check")
  writeFileSync(process.argv[2], JSON.stringify(result, null, 1) + "\n");
if (process.argv.includes("--check"))
  assert.deepEqual(result, read("public/dialogues.json"));
