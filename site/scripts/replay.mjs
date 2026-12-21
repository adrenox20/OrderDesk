// Run from site/. The private TWCS text pool never enters the public report.
import { build } from "esbuild";
import { readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";
const { outputFiles } = await build({
  entryPoints: ["worker/desk.js"],
  bundle: true,
  write: false,
  loader: { ".html": "text" },
  format: "esm",
});
const { reply } = await import(
  "data:text/javascript;base64," +
    Buffer.from(outputFiles[0].contents).toString("base64")
);
const read = (p) => JSON.parse(readFileSync(p, "utf8"));
const hash = (s) => createHash("sha256").update(s).digest("hex");
const manifest = "../training/v6/test.json";
assert.equal(
  hash(readFileSync(manifest)),
  "d07e15e251bdf1d39fa420565e2257c3bf0a9ebcbced9bc9024179344d9eeeb3",
);
const test = read(manifest),
  predictions = read("../training/v6/results.json");
const messages = new Map(
  read(
    process.argv.slice(2).find((x) => x !== "--check") ||
      "../.runtime/pool6.json",
  ),
);
assert.equal(predictions.length, 500);
assert.equal(new Set(predictions.map((p) => p.id)).size, 500);
const status = {
  handoff: "handoff",
  track: "clarify",
  return: "clarify",
  unsupported: "unsupported",
  policy: "policy_answer",
  greeting: "greeting",
};
const results = [];
for (const p of predictions) {
  const [label, source, digest] = test[p.id],
    text = messages.get(p.id);
  assert.equal(hash(text), digest);
  assert.equal(label, p.label);
  assert.ok(p.new in status && p.confidence >= 0 && p.confidence <= 1);
  async function score(prediction) {
    // Fail closed if a first turn ever needs an order lookup or write.
    const { result: r } = await reply(null, "alice", {}, text, prediction);
    const { label: route, route: basis } = r.trace[0];
    const sources = r.sources.map((s) => s.id);
    const expected = label === "handoff" ? "HELP-01" : source;
    const passed =
      route === label &&
      r.status === status[label] &&
      !!r.answer &&
      !r.pending &&
      (!expected || sources.includes(expected)) &&
      (status[label] !== "clarify" || r.answer.includes("order number")) &&
      (label !== "unsupported" ||
        (r.trace.length === 1 && sources.every((s) => s === "HELP-01")));
    return { route, status: r.status, passed, basis, sources };
  }
  results.push({
    id: p.id,
    label,
    rules: await score(null),
    v6: await score({ label: p.new, confidence: p.confidence }),
  });
}
const report = JSON.stringify(results);
if (process.argv.includes("--check"))
  assert.equal(readFileSync("public/rules-v6.json", "utf8"), report);
else writeFileSync("public/rules-v6.json", report);
for (const label of ["all", ...Object.keys(status)]) {
  const rows = results.filter((r) => label === "all" || r.label === label);
  console.log(
    label,
    rows.length,
    ...["rules", "v6"].map((k) => rows.filter((r) => r[k].passed).length),
    rows.filter((r) => !r.rules.passed && r.v6.passed).length,
    rows.filter((r) => r.rules.passed && !r.v6.passed).length,
  );
}
