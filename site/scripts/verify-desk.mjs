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
assert.match(await (await fetch(base)).text(), /Message OrderDesk/);
await api("orders", undefined, 401);
await start("alice");
assert.equal((await api("orders")).orders.length, 5);
assert.equal((await chat("Track ORD-2042")).status, "unavailable");
assert.equal((await chat("Track ORD-1042")).status, "order_status");
const first = (await chat("Can I return the headphones from it?")).pending;
await api("cancel", { token: first.token });
await api("confirm", { token: first.token }, 409);
for (let i = 0; i < 2; i++) {
  const { token } = (await chat("Return ORD-1042 headphones")).pending;
  await api("confirm", { token });
  await api("confirm", { token }, 409);
}
await start("alice");
assert.equal((await api("orders")).returns.length, 1);
assert.equal((await api("smoke", {})).passed, 5);
await start("bob");
assert.equal((await api("orders")).returns.length, 0);
assert.equal((await api("orders")).orders.length, 1);
assert.equal((await chat("Track ORD-1042")).status, "unavailable");
console.log(
  "Passed session, profile isolation, follow-up, discard, replay, persistence, uniqueness and five smoke cases.",
);

visitor = crypto.randomUUID();
await start("alice");
assert.equal((await api("orders")).returns.length, 0);
const result = await api("chat", {
  message: "Could you help me find it?",
  prediction: { label: "track", confidence: 0.92 },
});
assert.equal(result.status, "clarify");
assert.equal(result.trace[0].route, "browser v6");
assert.equal(
  (
    await api("chat", {
      message: "another question",
      prediction: { label: "return", confidence: 0.32 },
    })
  ).status,
  "uncertain",
);
console.log("Visitor isolation and browser intent integration passed.");

await start("alice");
const compound = await chat("Track ORD-1042 and explain your warranty");
assert.equal(compound.status, "order_status");
assert.match(compound.answer, /2026-12-03/);
assert.match(compound.answer, /WAR-01/);
assert.equal(
  (await chat("Track ORD-2042 and explain your warranty")).status,
  "unavailable",
);
const timing = await chat(
  "Can I return opened earbuds and how long will my refund take?",
);
assert.deepEqual(
  timing.sources.map((s) => s.id),
  ["RET-02", "RET-03"],
);
assert.match(timing.answer, /does not specify a refund timeline/);
assert.ok(!timing.pending);
assert.equal(
  (await chat("I need a human for a warranty and shipping question")).status,
  "handoff",
);
assert.equal(
  (await chat("Write a poem about warranty and shipping")).status,
  "unsupported",
);
console.log("Compound questions, citations, scope and profile checks passed.");
const pattern = new RegExp((await api("health")).alwaysExplicit);
assert.equal(pattern.test("where is my parcel?"), false);
for (const message of [
  "Track ORD-1042",
  "Can I return opened earbuds and how long will my refund take?",
  "Write a poem",
]) {
  assert.ok(pattern.test(message.toLowerCase()));
  const withModel = await api("chat", {
    message,
    prediction: { label: "greeting", confidence: 0.99 },
  });
  const withoutModel = await chat(message);
  assert.equal(withModel.trace[0].route, "explicit");
  assert.equal(withModel.answer, withoutModel.answer);
  assert.equal(withModel.status, withoutModel.status);
}
console.log("Explicit routes match with and without predictions.");
