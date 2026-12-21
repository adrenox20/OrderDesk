import assert from "node:assert/strict";
const base = "http://127.0.0.1:8797";
const a = crypto.randomUUID(),
  b = crypto.randomUUID();
async function call(
  key,
  body,
  expected = 200,
  path = "/api/review",
  origin = base,
) {
  const r = await fetch(base + path, {
    method: body ? "POST" : "GET",
    headers: {
      "X-Review-Key": key,
      "Content-Type": "application/json",
      Origin: origin,
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  assert.equal(r.status, expected, path);
  assert.match(r.headers.get("cache-control"), /no-store/);
  return r.json();
}
const page = await (await fetch(base + "/review")).text();
assert.match(page, /Did the assistant get it right/);
const cases = await (await fetch(base + "/review-cases.json")).json();
assert.equal(cases.length, 100);
assert.ok(
  cases.every((r) => Object.keys(r).sort().join() === "first,open,q,second"),
);
const keys = [a, b, ...Array.from({ length: 8 }, () => crypto.randomUUID())];
const sets = await Promise.all(keys.map((k) => call(k)));
const ids = sets.flatMap((s) => s.indices);
assert.ok(sets.every((s) => s.indices.length === 10));
assert.equal(new Set(ids).size, 100);
assert.deepEqual((await call(a)).indices, sets[0].indices);
const record = {
  idx: sets[0].indices[0],
  rating: "Miss",
  note: "local test only",
};
await call("", null, 401);
await call(a, null, 403, "/api/review/results");
await call(a, record, 403, "/api/review", "https://example.org");
for (const invalid of [
  { idx: -1 },
  { idx: 100 },
  { rating: "Agree" },
  { note: "X".repeat(401) },
])
  await call(a, { ...record, ...invalid }, 400);
await call(b, record, 403);
await call(a, record);
assert.equal((await call(a)).rows[0].note, record.note);
assert.deepEqual((await call(b)).rows, []);
await call(b, { ...record, idx: sets[1].indices[0], rating: "Pass", note: "" });
await call(a, { ...record, rating: "Unsure" });
const me = await call(a);
assert.equal(me.rows.length, 1);
assert.equal(me.rows[0].rating, "Unsure");
assert.equal((await call(b)).rows[0].rating, "Pass");
if (process.argv.includes("--admin")) {
  const { rows } = await call(
    "1".padStart(43, "0"),
    null,
    200,
    "/api/review/results",
  );
  assert.equal(rows.filter((r) => r.reviewer.startsWith(me.code)).length, 1);
}
await call(a, { ...record, rating: null });
assert.equal((await call(b)).rows.length, 1);
await call(b, { ...record, idx: sets[1].indices[0], rating: null });
assert.deepEqual((await call(a)).rows, []);
console.log(
  "Review persistence, updates, isolation, validation, dashboard access and removal passed.",
);
