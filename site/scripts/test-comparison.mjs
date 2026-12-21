import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const read = (path) => JSON.parse(readFileSync(new URL(path, import.meta.url)));
const rows = read("../public/rules-v6.json");
const test = read("../../training/v6/test.json");
assert.equal(rows.length, 500);
assert.equal(new Set(rows.map((r) => r.id)).size, 500);
for (const r of rows) {
  assert.equal(r.label, test[r.id][0]);
  if (r.rules.basis === "explicit") assert.deepEqual(r.rules, r.v6);
  for (const result of [r.rules, r.v6]) {
    assert.deepEqual(Object.keys(result).sort(), [
      "basis",
      "passed",
      "route",
      "sources",
      "status",
    ]);
    if (result.passed) assert.equal(result.route, r.label);
  }
}
const count = (f) => rows.filter(f).length;
assert.equal(
  count((r) => r.rules.basis === "explicit"),
  188,
);
assert.equal(
  count((r) => r.rules.passed),
  322,
);
assert.equal(
  count((r) => r.v6.passed),
  390,
);
assert.equal(
  count((r) => r.v6.passed && !r.rules.passed),
  93,
);
assert.equal(
  count((r) => !r.v6.passed && r.rules.passed),
  25,
);
