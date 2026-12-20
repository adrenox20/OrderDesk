"use strict";
let sessionId = "";
let alwaysExplicit;
let visitor = crypto.randomUUID();
try {
  visitor = localStorage.getItem("orderdesk-visitor") || visitor;
  localStorage.setItem("orderdesk-visitor", visitor);
} catch {}
const $ = (id) => document.getElementById(id);
function add(parent, tag, text, cls = "") {
  const n = document.createElement(tag);
  n.textContent = text;
  n.className = cls;
  parent.append(n);
  return n;
}
async function api(path, data) {
  const r = await fetch("/api/" + path, {
    method: data ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      "X-Desk-Session": sessionId,
    },
    body: data ? JSON.stringify(data) : undefined,
  });
  if (!r.ok) throw Error((await r.json()).error);
  if (path !== "chat") return r.json();
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) throw Error("Connection ended. Please retry.");
    buffer += value;
    const lines = buffer.split("\n");
    buffer = lines.pop();
    for (const line of lines) {
      const e = JSON.parse(line);
      if (e.type === "result") return e;
      trace(e);
      $("progress").textContent = e.description || e.stage.replaceAll("_", " ");
    }
  }
}
function trace(e) {
  const { stage, type, ...data } = e;
  const n = add($("trace"), "div", "", "trace-event");
  add(n, "strong", stage.replaceAll("_", " "));
  add(n, "pre", JSON.stringify(data, null, 2));
}
function bubble(text, who = "assistant") {
  const n = add($("messages"), "div", "", "bubble " + who);
  add(n, "strong", who === "user" ? "YOU" : "ORDERDESK", "speaker");
  n.append(text);
  $("messages").scrollTop = $("messages").scrollHeight;
  return n;
}
let busy = false,
  runs = [];
async function guarded(fn) {
  if (busy) return;
  busy = true;
  const controls = document.querySelectorAll(
    "#desk button,#profile,#start-demo,#run-smoke",
  );
  controls.forEach((b) => (b.disabled = true));
  try {
    await fn();
  } catch (e) {
    bubble(e.message);
    $("smoke-status").textContent = e.message;
  } finally {
    busy = false;
    controls.forEach((b) => (b.disabled = false));
    $("progress").textContent = "";
    $("messages").scrollTop = $("messages").scrollHeight;
  }
}
async function orders() {
  const d = await api("orders");
  $("orders").replaceChildren();
  $("order-count").textContent = d.orders.length;
  for (const o of d.orders) {
    const n = add($("orders"), "button", "", "order");
    n.dataset.state = o.status;
    n.dataset.product = o.items[0]?.id;
    add(n, "strong", o.id);
    add(n, "span", o.items.map((i) => i.name || i.id).join(", "));
    add(n, "em", o.status.replaceAll("_", " "));
    n.onclick = () => send("Where is " + o.id + "?");
  }
  $("returns").textContent =
    d.returns.map((r) => r.id + " · " + r.item_id).join(" / ") ||
    "No requests created.";
}
async function reset() {
  window.stopDictation?.();
  $("message").value = "";
  sessionId = (await api("session", { visitor, customer: $("profile").value }))
    .session;
  $("messages").replaceChildren();
  $("trace").replaceChildren();
  $("sources").replaceChildren();
  await orders();
}
function display(r) {
  document.querySelectorAll(".confirmation").forEach((n) => n.remove());
  const n = bubble(r.answer);
  if (r.latency_ms)
    add(
      n,
      "small",
      r.latency_ms + " ms · " + r.status.replaceAll("_", " "),
      "meta",
    );
  $("sources").replaceChildren();
  for (const s of r.sources || []) {
    const d = add($("sources"), "details", "", "source");
    add(d, "summary", s.id + " · " + s.title);
    add(d, "p", s.text);
    add(d, "small", "Version " + s.version);
  }
  if (r.pending) {
    const box = add(n, "div", "", "confirmation");
    add(
      box,
      "div",
      r.pending.order_id + " · " + r.pending.item_name,
      "confirm-line",
    );
    for (const action of ["confirm", "cancel"])
      add(
        box,
        "button",
        action === "confirm" ? "Confirm return" : "Discard",
        action === "confirm" ? "primary" : "quiet",
      ).onclick = () =>
        guarded(async () => {
          const res = await api(action, { token: r.pending.token });
          display(res);
          for (const e of res.trace || []) trace(e);
          await orders();
        });
  }
}
async function turn(message) {
  $("trace").replaceChildren();
  $("message").value = "";
  bubble(message, "user");
  const started = performance.now();
  const skip = ready && alwaysExplicit?.test(message.trim().toLowerCase());
  if (skip)
    statusLine.textContent = "v6 ready · explicit route, inference skipped";
  const prediction = skip ? null : await predictIntent(message);
  const localMs = performance.now() - started;
  const r = await api("chat", {
    message,
    prediction,
    request_id: crypto.randomUUID(),
  });
  display(r);
  trace({
    stage: "Browser timing",
    total_ms: Math.round(performance.now() - started),
    skipped_explicit: Boolean(skip),
    inference_ms: prediction ? Math.round(localMs) : null,
    server_ms: r.latency_ms,
  });
  return r;
}
function send(text) {
  if (text.trim()) guarded(() => turn(text));
}
$("chat-form").onsubmit = (e) => {
  e.preventDefault();
  send($("message").value);
};
$("message").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    send(e.target.value);
  }
};
document
  .querySelectorAll("[data-prompt]")
  .forEach((n) => (n.onclick = () => send(n.dataset.prompt)));
$("reset").onclick = $("profile").onchange = () => guarded(reset);
function view(id) {
  document
    .querySelectorAll(".view")
    .forEach((v) => v.classList.toggle("hidden", v.id !== id));
  document
    .querySelectorAll(".nav")
    .forEach((n) => n.classList.toggle("active", n.dataset.view === id));
  $("heading").textContent = {
    desk: "Order support",
    eval: "Conversation quality",
    guide: "Live walkthrough",
  }[id];
  $("view-label").textContent = id.toUpperCase();
  if (id === "eval") loadRuns();
  window.scrollTo(0, 0);
}
document
  .querySelectorAll(".nav")
  .forEach((n) => (n.onclick = () => view(n.dataset.view)));
$("start-demo").onclick = () =>
  guarded(async () => {
    view("desk");
    $("profile").value = "alice";
    await reset();
    await turn("Track ORD-1042");
    await turn("Can I return the headphones from it?");
  });
async function loadRuns() {
  runs = await api("evaluations");
  runs.sort((a, b) => b.created_at.localeCompare(a.created_at));
  choose();
}
function choose() {
  $("run-select").replaceChildren();
  runs.forEach(
    (r, i) =>
      (add(
        $("run-select"),
        "option",
        (r.label || r.backend) + " · " + r.scenarios + " cases",
      ).value = i),
  );
  render();
}
function render() {
  const r = runs[+$("run-select").value];
  if (!r) return;
  const rows = r.results.filter(
    (x) =>
      $("split-filter").value === "all" || x.split === $("split-filter").value,
  );
  $("metrics").replaceChildren();
  const times = rows
    .flatMap((x) => x.turns.map((t) => t.response.latency_ms))
    .sort((a, b) => a - b);
  function pct(q) {
    if (!times.length) return "—";
    const p = q * (times.length - 1),
      i = Math.floor(p);
    return (times[i] + (times[Math.ceil(p)] - times[i]) * (p - i)).toFixed(2);
  }
  for (const [k, v] of [
    [
      "Scenarios passed",
      rows.filter((x) => x.passed).length + " / " + rows.length,
    ],
    ["Turns checked", times.length],
    ["Median · ms", pct(0.5)],
    ["p95 · ms", pct(0.95)],
  ]) {
    const n = add($("metrics"), "div", "", "metric");
    add(n, "span", k);
    add(n, "strong", v);
  }
  $("run-note").textContent = r.backend + " · " + r.measurement;
  $("eval-list").replaceChildren();
  for (const x of rows) {
    if (
      $("result-filter").value !== "all" &&
      x.passed !== ($("result-filter").value === "pass")
    )
      continue;
    const d = add($("eval-list"), "details", "", "case"),
      s = add(d, "summary", "");
    add(
      s,
      "span",
      x.passed ? "PASS" : "FAIL",
      "badge " + (x.passed ? "" : "fail"),
    );
    add(s, "strong", x.id);
    add(s, "span", x.split, "split");
    for (const t of x.turns) {
      const n = add(d, "div", "", "case-content");
      add(n, "strong", t.input);
      add(n, "p", t.response.answer);
      add(
        n,
        "p",
        "Expected " +
          t.expected.status +
          " · received " +
          t.response.status +
          " · " +
          t.response.latency_ms +
          " ms",
      );
      add(n, "p", t.failures.join(" / "), "failure");
      add(n, "pre", JSON.stringify(t.response.trace, null, 2));
    }
  }
  if (!$("eval-list").children.length)
    add($("eval-list"), "p", "No matching scenarios.");
}
for (const id of ["run-select", "result-filter", "split-filter"])
  $(id).onchange = render;
$("refresh-eval").onclick = loadRuns;
$("run-smoke").onclick = () =>
  guarded(async () => {
    $("smoke-status").textContent = "Running five scenarios…";
    const r = await api("smoke", {});
    runs.unshift({ ...r, label: "Live smoke check" });
    $("split-filter").value = $("result-filter").value = "all";
    choose();
    $("smoke-status").textContent =
      r.passed + " of 5 passed. Results stay in this tab until refreshed.";
  });
guarded(async () => {
  const h = await api("health");
  $("backend").textContent = "Ask about your demo orders";
  $("backend").title = h.backend;
  if (h.alwaysExplicit) alwaysExplicit = new RegExp(h.alwaysExplicit);
  $("connection").textContent = "Cloudflare D1 · online";
  await reset();
  const demo = await api("demo");
  $("recorded-demo").replaceChildren();
  for (const t of demo) {
    add($("recorded-demo"), "strong", t.input);
    add($("recorded-demo"), "p", t.answer, "bubble assistant");
  }
});
