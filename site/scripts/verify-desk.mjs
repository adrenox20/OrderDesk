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
