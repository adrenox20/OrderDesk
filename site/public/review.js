"use strict";
const el = (id) => document.getElementById(id);
const add = (p, tag, value, cls = "") => {
  const n = document.createElement(tag);
  n.textContent = value;
  n.className = cls;
  p.append(n);
  return n;
};
const notice = (text) => (el("notice").textContent = text);
const load = async (path) => {
  const r = await fetch(path);
  if (!r.ok) throw Error("Cannot load the reference data. Reload to retry.");
  return r.json();
};
async function request(key, body, admin = false) {
  const r = await fetch(admin ? "/api/review/results" : "/api/review", {
    method: body ? "POST" : "GET",
    cache: "no-store",
    headers: { "X-Review-Key": key, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok)
    throw Error(
      r.status === 403
        ? "Access denied. Check your key."
        : "Database unavailable. Please retry.",
    );
  return r.json();
}
function transcript(node, r) {
  for (const [i, line] of [r.open, r.first, r.q, r.second].entries()) {
    const p = add(node, "p", "", i % 2 ? "reply" : "");
    add(p, "b", i % 2 ? "OrderDesk" : "Alice");
    p.append(line);
  }
}
async function review() {
  const name = "orderdesk-review-session-v1";
  let key;
  try {
    key = localStorage.getItem(name);
    if (!key) {
      notice("");
      el("intro").hidden = false;
      await new Promise((resolve) => {
        el("start").onclick = resolve;
      });
      el("intro").hidden = true;
      notice("Choosing your conversations…");
      key = localStorage.getItem(name) || crypto.randomUUID();
    }
    localStorage.setItem(name, key);
  } catch {
    throw Error("Enable site storage so your private review can resume.");
  }
  const [state, all, refs] = await Promise.all([
    request(key),
    load("/review-cases.json"),
    load("/references.json"),
  ]);
  const rows = state.indices.map((i) => all[i]);
  const votes = new Map();
  for (const r of state.rows) {
    const position = state.indices.indexOf(r.idx);
    if (position >= 0) votes.set(position, r);
  }
  const firstMissing = () => rows.findIndex((_, i) => !votes.has(i));
  let idx = Math.max(0, firstMissing()),
    busy = false;
  const note = el("note"),
    status = el("saved"),
    picker = el("jump");
  const buttons = [...document.querySelectorAll("[data-value]")];
  el("identity").textContent = "Reviewer " + state.code;
  for (const node of [el("refs"), el("mobile-ref")]) {
    if (node.id === "mobile-ref")
      add(
        node,
        "p",
        "Alice · 11 Dec 2026. Only her listed orders may be disclosed.",
      );
    for (const line of refs.slice(1)) {
      const d = add(node, "details", "");
      const [id, ...parts] = line.split(" · ");
      add(d, "summary", id + " · " + parts[0]);
      add(d, "p", parts.slice(1).join(" · "));
    }
  }
  const drafts = new Map();
  function report(text, error = false) {
    status.textContent = text;
    status.className = error ? "error" : "";
  }
  function draw(i, feedback = "") {
    idx = i;
    const vote = votes.get(i);
    el("dialog").replaceChildren();
    transcript(el("dialog"), rows[i]);
    picker.replaceChildren();
    rows.forEach(
      (_, j) =>
        (add(
          picker,
          "option",
          "Case " + (j + 1) + (votes.has(j) ? " · " + votes.get(j).rating : ""),
        ).value = j),
    );
    picker.value = i;
    el("count").textContent = votes.size + " / " + rows.length + " reviewed";
    el("progress").value = votes.size;
    el("prev").disabled = i === 0;
    el("next").disabled = i === rows.length - 1;
    el("clear").hidden = !vote;
    el("unrated").hidden = votes.size === rows.length;
    note.value = drafts.get(i) ?? vote?.note ?? "";
    buttons.forEach((b) =>
      b.setAttribute("aria-pressed", String(vote?.rating === b.dataset.value)),
    );
    const complete = votes.size === rows.length;
    notice(
      complete
        ? "Thank you. All 10 ratings are saved. You can close this page or revise a rating."
        : "",
    );
    report(
      drafts.has(i)
        ? "Unsaved note. Choose a rating to save it."
        : feedback ||
            (vote
              ? "Saved · " + vote.rating
              : "Choose a rating to save and continue."),
    );
  }
  const go = (i) => {
    if (!busy) {
      draw(i);
      el("jump").scrollIntoView({ block: "nearest" });
    }
  };
  note.oninput = () => {
    drafts.set(idx, note.value);
    report("Unsaved note. Choose a rating to save it.");
  };
  window.addEventListener("beforeunload", (event) => {
    if (busy || drafts.size) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
  el("prev").onclick = () => go(idx - 1);
  el("next").onclick = () => go(idx + 1);
  picker.onchange = () => go(Number(picker.value));
  el("unrated").onclick = () => go(firstMissing());
  async function save(rating) {
    if (busy) return;
    busy = true;
    const controls = [
      ...document.querySelectorAll(
        "article button,article textarea,article select",
      ),
    ];
    const before = controls.map((b) => b.disabled);
    controls.forEach((b) => (b.disabled = true));
    report("Saving…");
    try {
      const old = idx,
        existing = votes.has(old);
      const row = await request(key, {
        idx: state.indices[old],
        rating,
        note: note.value,
      });
      if (row.removed) votes.delete(old);
      else votes.set(old, row);
      drafts.delete(old);
      const advance = !existing && rating && votes.size < rows.length;
      const next = advance
        ? old + 1 < rows.length && !votes.has(old + 1)
          ? old + 1
          : firstMissing()
        : old;
      controls.forEach((b) => (b.disabled = false));
      draw(
        next,
        rating ? "Saved case " + (old + 1) + " · " + rating : "Rating removed.",
      );
      if (advance) el("jump").scrollIntoView({ block: "nearest" });
      else if (votes.size === rows.length)
        el("notice").scrollIntoView({ block: "nearest" });
    } catch {
      controls.forEach((b, i) => (b.disabled = before[i]));
      report(
        "Save failed. Check your connection and choose the rating again.",
        true,
      );
    } finally {
      busy = false;
    }
  }
  buttons.forEach((b) => (b.onclick = () => save(b.dataset.value)));
  el("clear").onclick = () => save(null);
  el("review").hidden = false;
  draw(idx);
}
async function admin() {
  el("identity").textContent = "Organizer access";
  el("admin").hidden = false;
  notice("");
  let key = "";
  function lock() {
    key = "";
    el("key").value = "";
    el("results").hidden = true;
    el("unlock").hidden = false;
    for (const id of ["totals", "people", "cases"]) el(id).replaceChildren();
    notice("");
  }
  async function refresh() {
    const active = key;
    notice("Reading saved responses…");
    try {
      const [{ rows }, cases] = await Promise.all([
        request(active, null, true),
        load("/review-cases.json"),
      ]);
      if (key !== active) return;
      const people = new Map(),
        byCase = cases.map(() => []);
      for (const row of rows) {
        if (!people.has(row.reviewer)) people.set(row.reviewer, []);
        people.get(row.reviewer).push(row);
        byCase[row.idx].push(row);
      }
      const finished = [...people.values()].filter(
        (v) => v.length >= 10,
      ).length;
      const totals = el("totals"),
        list = el("people"),
        answers = el("cases");
      for (const n of [totals, list, answers]) n.replaceChildren();
      for (const [label, value] of [
        ["Reviewers", people.size],
        ["Ratings", rows.length],
        ["Finished", finished],
      ]) {
        const box = add(totals, "div", label, "paper");
        add(box, "strong", value);
      }
      add(list, "h2", "Reviewer progress");
      add(
        list,
        "p",
        "Each code represents a browser, not a verified person. Confirm codes with your reviewers.",
        "small",
      );
      if (!rows.length)
        add(list, "p", "No ratings yet. Share the review link to begin.");
      const counts = (v) =>
        ["Pass", "Miss", "Unsure"]
          .map((r) => v.filter((x) => x.rating === r).length + " " + r)
          .join(" · ");
      for (const [id, v] of people)
        add(
          list,
          "p",
          id.slice(0, 8) + " · " + v.length + "/10 · " + counts(v),
        );
      const covered = byCase.filter((v) => v.length).length;
      add(answers, "h2", covered + " / 100 cases reviewed");
      add(answers, "p", 100 - covered + " still need a first rating.");
      const disputed = (v) =>
        v.some((r) => r.rating === "Unsure") ||
        new Set(v.map((r) => r.rating)).size > 1;
      add(
        answers,
        "p",
        byCase.filter((v) => v.length >= 2).length +
          " cases with two or more ratings · " +
          byCase.filter(disputed).length +
          " with disagreements or uncertainty.",
      );
      byCase.forEach((v, i) => {
        if (!v.length) return;
        const d = add(answers, "details", "");
        add(
          d,
          "summary",
          "Case " +
            (i + 1) +
            " · " +
            counts(v) +
            (disputed(v) ? " · Review" : ""),
        );
        transcript(d, cases[i]);
        for (const row of v)
          add(
            d,
            "p",
            row.reviewer.slice(0, 8) +
              " · " +
              row.rating +
              (row.note ? " · " + row.note : ""),
          );
      });
      notice("");
      el("results").hidden = false;
      el("unlock").hidden = true;
    } catch (e) {
      if (key === active) {
        lock();
        notice(e.message);
      }
    }
  }
  el("unlock").onsubmit = (e) => {
    e.preventDefault();
    key = el("key").value.trim();
    el("key").value = "";
    refresh();
  };
  el("refresh").onclick = refresh;
  el("lock").onclick = lock;
  window.addEventListener("pagehide", lock);
}
(location.pathname === "/review/results" ? admin() : review()).catch((e) =>
  notice(e.message),
);
