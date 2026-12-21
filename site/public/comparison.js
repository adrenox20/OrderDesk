"use strict";
function renderComparison(root) {
  const el = (id) => root.getElementById(id);
  function add(parent, tag, text, cls = "") {
    const node = document.createElement(tag);
    node.textContent = text;
    node.className = cls;
    parent.append(node);
    return node;
  }
  const outcome = (r) =>
    r.rules.passed
      ? r.v6.passed
        ? "both"
        : "loss"
      : r.v6.passed
        ? "gain"
        : "neither";
  const passes = (rows, k) => rows.filter((r) => r[k].passed).length;
  function render(rows) {
    const box = el("summary");
    box.replaceChildren();
    for (const [k, title] of [
      ["rules", "Rules only"],
      ["v6", "Rules + v6"],
    ]) {
      const n = passes(rows, k),
        pct = ((100 * n) / rows.length).toFixed(1) + "%";
      const row = add(box, "div", "", "row");
      add(row, "strong", title);
      add(row, "b", pct + " · " + n + "/" + rows.length);
      const bar = add(add(box, "div", "", "track"), "div", "");
      bar.id = k;
      bar.style.width = pct;
    }
    const count = (k) => rows.filter((r) => outcome(r) === k).length;
    const diff = count("gain") - count("loss");
    add(
      box,
      "strong",
      "+" +
        ((diff * 100) / rows.length).toFixed(1) +
        " percentage points · " +
        diff +
        " extra passes",
      "win",
    );
    add(
      box,
      "p",
      count("gain") +
        " fixed · " +
        count("loss") +
        " regressions · " +
        count("both") +
        " both passed · " +
        count("neither") +
        " both missed",
    );
    for (const label of [
      "handoff",
      "unsupported",
      "track",
      "return",
      "policy",
      "greeting",
    ]) {
      const part = rows.filter((r) => r.label === label),
        tr = add(el("groups"), "tr", "");
      add(tr, "th", label);
      for (const k of ["rules", "v6"])
        add(tr, "td", passes(part, k) + "/" + part.length);
      const delta = passes(part, "v6") - passes(part, "rules");
      add(tr, "td", (delta > 0 ? "+" : "") + delta, delta < 0 ? "loss" : "win");
    }
    let start = 0;
    function draw() {
      const selected = rows.filter((r) => outcome(r) === el("filter").value);
      const end = Math.min(start + 8, selected.length);
      el("count").textContent =
        start +
        1 +
        "–" +
        end +
        " of " +
        selected.length +
        " · predicted intents";
      el("cases").replaceChildren();
      for (const r of selected.slice(start, end)) {
        const tr = add(el("cases"), "tr", "");
        add(tr, "th", r.id);
        add(tr, "td", r.label);
        for (const k of ["rules", "v6"])
          add(
            tr,
            "td",
            r[k].route + (r[k].passed ? " ✓" : " ×"),
            r[k].passed ? "win" : "loss",
          );
      }
      el("prev").disabled = !start;
      el("next").disabled = end === selected.length;
    }
    el("filter").onchange = () => {
      start = 0;
      draw();
    };
    el("prev").onclick = () => {
      start -= 8;
      draw();
    };
    el("next").onclick = () => {
      start += 8;
      draw();
    };
    draw();
  }
  fetch("/rules-v6.json")
    .then((r) => r.json())
    .then(render)
    .catch(() => {
      el("summary").textContent =
        "Could not load the saved results. Reload to retry.";
    });
}
if (document.getElementById("groups")) renderComparison(document);
