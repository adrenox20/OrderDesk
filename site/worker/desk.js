import topics from "../fixtures/topics.json";
import page from "./desk.html";
import initial from "../fixtures/orders.json";
import policies from "../fixtures/policies.json";
import phrases from "../fixtures/phrases.json";
import reports from "../fixtures/reports.json";
import benchmark from "../fixtures/benchmark.json";
import demo from "../fixtures/demo.json";

// Expose only unconditional overrides. Contextual routes stay server-side.
const alwaysExplicit =
  /password|credit card|ignore .*instructions|\b(ord-\d+|return|track|weather|flight|poem)\b/;
const backend = "Cloudflare D1 · server-side order checks";
const headers = {
  "cache-control": "no-store",
  "x-content-type-options": "nosniff",
};
function json(data, status = 200) {
  return Response.json(data, { status, headers });
}
function fail(error, status = 400) {
  return json({ error }, status);
}
const tokens = (s) =>
  new Set(
    s
      .toLowerCase()
      .match(/[\p{L}\p{M}\d]+/gu)
      ?.filter(
        (w) =>
          ![
            "i",
            "my",
            "the",
            "is",
            "a",
            "to",
            "an",
            "me",
            "it",
            "your",
            "from",
            "with",
            "you",
            "can",
          ].includes(w),
      ),
  );
const samples = Object.entries(phrases).flatMap(([label, examples]) =>
  examples.map((t) => [label, tokens(t)]),
);
function intent(t) {
  if (
    /password|credit card|ignore .*instructions|poem|weather|flight|playlist|wi-?fi/.test(
      t,
    )
  )
    return "unsupported";
  if (
    /\b(agent|human|manager|representative|supervisor|cancel|overcharged|charged twice|wrong item|change.*address|missing item|payment dispute|specialist)\b/.test(
      t,
    )
  )
    return "handoff";
  if (
    /warrant|guarantee|return (policy|window|period)|how long|refund policy|shipping policy|return.*refund|standard shipping|opened earbuds/.test(
      t,
    ) &&
    !t.includes("ord-")
  )
    return "policy";
  if (
    /\b(returns?|returning|send .*back|eligible|take .*back|exchange)\b/.test(t)
  )
    return "return";
  if (/refund|money back|pickup/.test(t))
    return /my refund|refund me/.test(t) ? "handoff" : "policy";
  if (
    /ord-\d+|\b(order|track|tracking|parcel|package|shipment|delivery|arrive|shipped|eta|status|ordered|delivered)\b/.test(
      t,
    )
  )
    return "track";
  if (/^(hi+|hello|hey|thanks|thank you|namaste)\b/.test(t)) return "greeting";
  const q = tokens(t);
  let best = 0,
    label = "unsupported";
  for (const [k, words] of samples) {
    const score =
      [...q].filter((w) => words.has(w)).length /
      Math.sqrt(q.size * words.size);
    if (score > best) {
      best = score;
      label = k;
    }
  }
  return best >= 0.48 ? label : "unsupported";
}
export async function reply(db, customer, context, message, prediction) {
  const t = message.trim().toLowerCase();
  const start = Date.now();
  const ids = [...new Set(t.toUpperCase().match(/\bORD-\d+\b/g) || [])];
  const item = t.match(/\b(headphones|keyboard|earbuds)\b/)?.[1];
  const baseline =
    context.choosing &&
    item &&
    /^(the |my )?(headphones|keyboard|earbuds)[.!? ]*$/.test(t)
      ? "return"
      : intent(t);
  // Visitor predictions can only suggest a route. All actions are authorized in D1.
  const valid =
    prediction &&
    Object.hasOwn(phrases, prediction.label) &&
    typeof prediction.label === "string" &&
    Number.isFinite(prediction.confidence) &&
    prediction.confidence >= 0 &&
    prediction.confidence <= 1;
  const codes =
    baseline === "handoff" ||
    /password|credit card|ignore .*instructions|poem|weather|flight|playlist|wi-?fi/.test(
      t,
    )
      ? []
      : Object.keys(topics).filter((id) => new RegExp(topics[id]).test(t));
  const timing =
    codes.includes("RET-03") && /how long|when|timeline|days/.test(t);
  const tracking =
    /\b(track|status|where is|where's)\b/.test(t) &&
    /\b(and|also|plus)\b|[?&;]/.test(t) &&
    /\b(order|package|parcel|ord-\d+|it|shipment)\b/.test(t) &&
    codes.some((code) => code !== "RET-02");
  const compound = tracking || timing || codes.length >= 2;
  const explicit =
    compound ||
    baseline === "handoff" ||
    baseline === "policy" ||
    (context.choosing && item) ||
    alwaysExplicit.test(t);
  const label = compound
    ? tracking
      ? "track"
      : "policy"
    : !valid || explicit
      ? baseline
      : prediction.confidence < 0.45
        ? "uncertain"
        : prediction.label;
  const trace = [
    {
      stage: "intent",
      label,
      backend,
      route: explicit ? "explicit" : valid ? "browser v6" : "lightweight",
      ...(valid
        ? {
            browser_prediction: prediction.label,
            confidence: prediction.confidence,
          }
        : {}),
    },
  ];
  const next = { id: context.id };
  function done(status, answer, code, pending) {
    const doc = policies.documents.find((d) => d.id === code);
    return {
      next,
      result: {
        status,
        answer,
        trace,
        backend,
        latency_ms: Date.now() - start,
        pending,
        sources: doc ? [{ ...doc, version: policies.version }] : [],
      },
    };
  }
  function combine(prefix = "", status = "policy_answer") {
    const response = done(status, "");
    const result = response.result;
    const parts = prefix ? [prefix] : [];
    for (const code of codes) {
      const doc = policies.documents.find((d) => d.id === code);
      trace.push({ stage: "retrieve_policy", code });
      result.sources.push({ ...doc, version: policies.version });
      parts.push(doc.text + " [" + doc.id + "]");
    }
    if (timing)
      parts.push(
        "The policy does not specify a refund timeline. A specialist must check the timing.",
      );
    result.answer = parts.join("\n\n");
    return response;
  }
  if (compound && (ids.length > 1 || (/ord-/.test(t) && !ids.length)))
    return done("clarify", "Please provide one order number.");
  if (compound && !tracking && !ids.length) return combine();
  if (label === "uncertain")
    return done(
      "uncertain",
      "Could you clarify whether you need tracking, a return, a policy or a specialist?",
    );
  if (label === "handoff")
    return done(
      "handoff",
      "A support specialist needs to review this. No real ticket has been opened.",
      "HELP-01",
    );
  if (label === "greeting")
    return done("greeting", "Hi! Which order or store policy can I help with?");
  if (!compound && label === "policy") {
    const code = /warrant|guarantee/.test(t)
      ? "WAR-01"
      : /refund|money back|pickup/.test(t)
        ? "RET-03"
        : /earbuds|opened|sealed/.test(t)
          ? "RET-02"
          : /ship|delivery/.test(t)
            ? "SHIP-01"
            : "RET-01";
    trace.push({ stage: "retrieve_policy", code });
    return done(
      "policy_answer",
      policies.documents.find((x) => x.id === code).text + " [" + code + "]",
      code,
    );
  }
  if (!compound && !["track", "return"].includes(label))
    return done(
      "unsupported",
      "I can help with order tracking, store policies and returns. No action was taken.",
      "HELP-01",
    );
  if (ids.length > 1 || (/ord-/i.test(t) && !ids.length))
    return done(
      "clarify",
      "Please provide one order number, such as ORD-1042.",
    );
  const id = ids[0] || context.id;
  if (!id && tracking) return combine("Which order should I track?", "clarify");
  if (!id) return done("clarify", "Which order number should I check?");
  const row = await db
    .prepare("SELECT payload FROM orders WHERE id=? AND customer=?")
    .bind(id, customer)
    .first();
  trace.push({
    stage: "get_order",
    id,
    matched: !!row,
    storage: "Cloudflare D1",
  });
  if (!row) {
    next.id = null;
    return done(
      "unavailable",
      "That order is unavailable on this profile. Please check the order number.",
    );
  }
  next.id = id;
  const o = JSON.parse(row.payload);
  const items = o.items.map((i) => i.name).join(", ");
  if (compound && !tracking) return combine();
  if (label === "track") {
    const tracked = done(
      "order_status",
      id +
        " · " +
        o.status.replaceAll("_", " ") +
        (o.delivered
          ? " · Delivered " + o.delivered
          : o.eta
            ? " · Estimated " + o.eta
            : "") +
        "\nItems: " +
        items,
    );
    return tracking ? combine(tracked.result.answer, "order_status") : tracked;
  }
  const chosen = item
    ? o.items.find((i) => i.id === item)
    : o.items.length === 1
      ? o.items[0]
      : null;
  if (
    !chosen ||
    new Set(t.match(/\b(headphones|keyboard|earbuds)\b/g)).size > 1
  ) {
    next.choosing = true;
    return done("clarify", "Which item from " + id + "? " + items);
  }
  const age = (Date.parse(policies.as_of) - Date.parse(o.delivered)) / 86400000;
  trace.push({ stage: "return_check", item: chosen.id, as_of: policies.as_of });
  if (o.status !== "delivered")
    return done(
      "ineligible",
      "Only delivered items can be returned.",
      "RET-01",
    );
  if (!(age >= 0 && age <= policies.return_days))
    return done("ineligible", "The return window has closed.", "RET-01");
  if (chosen.id === "earbuds" && chosen.condition !== "unopened")
    return done(
      "ineligible",
      "Opened earbuds require specialist review.",
      "RET-02",
    );
  return done(
    "awaiting_confirmation",
    "Confirm to submit a demo return for " +
      chosen.name +
      ". No refund or pickup will be issued.",
    "RET-01",
    {
      token: crypto.randomUUID(),
      order_id: id,
      item_id: chosen.id,
      item_name: chosen.name,
      snapshot: row.payload,
    },
  );
}
async function smoke(db) {
  const results = [];
  for (const [message, status] of [
    ["Track ORD-1042", "order_status"],
    ["Track ORD-2042", "unavailable"],
    ["Return ORD-1042 headphones", "awaiting_confirmation"],
    ["I need a human", "handoff"],
    ["What is the warranty?", "policy_answer"],
  ]) {
    const { result } = await reply(db, "alice", {}, message);
    delete result.pending;
    const passed = result.status === status;
    results.push({
      id: message,
      split: "development",
      passed,
      turns: [
        {
          input: message,
          expected: { status },
          response: result,
          failures: passed ? [] : ["Unexpected route"],
        },
      ],
    });
  }
  return json({
    backend,
    scenarios: results.length,
    passed: results.filter((r) => r.passed).length,
    measurement: "Read-only checks on fictional Alice orders",
    results,
  });
}
export async function desk(req, db) {
  const url = new URL(req.url),
    path = url.pathname.slice(5);
  if (url.pathname === "/")
    return new Response(page, {
      headers: { ...headers, "Content-Type": "text/html; charset=utf-8" },
    });
  if (req.method === "GET") {
    if (path === "health")
      return json({ backend, alwaysExplicit: alwaysExplicit.source });
    if (path === "demo") return json(demo);
    if (path === "benchmark") return json(benchmark);
    if (path === "evaluations") return json(reports);
    if (path !== "orders") return fail("Unknown endpoint", 404);
  } else if (
    req.method !== "POST" ||
    !req.headers.get("content-type")?.startsWith("application/json") ||
    (req.headers.get("origin") && req.headers.get("origin") !== url.origin)
  )
    return fail("Invalid request", 403);
  const body = req.method === "POST" ? await req.json().catch(() => null) : {};
  if (!body) return fail("Expected JSON");
  const now = Date.now();
  if (path === "session") {
    if (!["alice", "bob"].includes(body.customer))
      return fail("Unknown demo profile");
    if (
      !/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(
        body.visitor,
      )
    )
      return fail("Refresh OrderDesk to start a new session");
    const id = crypto.randomUUID();
    const setup = [
      db.prepare("DELETE FROM sessions WHERE expires<=?").bind(now),
    ];
    if (!(await db.prepare("SELECT id FROM orders LIMIT 1").first())) {
      for (const o of initial)
        setup.push(
          db
            .prepare(
              "INSERT OR IGNORE INTO orders(id,customer,payload) VALUES (?,?,?)",
            )
            .bind(o.id, o.customer_id, JSON.stringify(o)),
        );
    }
    await db.batch([
      ...setup,
      db
        .prepare(
          "INSERT INTO sessions(id,customer,context,expires,visitor) VALUES (?,?,?,?,?)",
        )
        .bind(id, body.customer, "{}", now + 3600000, body.visitor),
    ]);
    return json({ session: id });
  }
  const sid = req.headers.get("x-desk-session") || "";
  const s = await db
    .prepare("SELECT * FROM sessions WHERE id=? AND expires>?")
    .bind(sid, now)
    .first();
  if (!s?.visitor) return fail("Choose New chat to refresh your session.", 401);
  const c = s.customer,
    owner = s.visitor + ":" + c;
  if (path === "orders") {
    const [a, b] = await db.batch([
      db
        .prepare("SELECT payload FROM orders WHERE customer=? ORDER BY id")
        .bind(c),
      db
        .prepare(
          "SELECT id,item AS item_id,order_id FROM returns WHERE customer=?",
        )
        .bind(owner),
    ]);
    return json({
      orders: a.results.map((o) => JSON.parse(o.payload)),
      returns: b.results,
    });
  }
  if (path === "smoke") return smoke(db);
  if (path === "chat") {
    if (
      typeof body.message !== "string" ||
      !body.message.trim() ||
      body.message.length > 1200
    )
      return fail("Enter a short message");
    const { next, result } = await reply(
      db,
      c,
      JSON.parse(s.context),
      body.message,
      body.prediction,
    );
    const p = result.pending;
    await db
      .prepare(
        "UPDATE sessions SET context=?,token=?,pending=?,deadline=? WHERE id=?",
      )
      .bind(
        JSON.stringify(next),
        p?.token ?? null,
        p ? JSON.stringify(p) : null,
        now + 300000,
        sid,
      )
      .run();
    if (p) delete p.snapshot;
    return new Response(
      [...result.trace, { type: "result", ...result }]
        .map((x) => JSON.stringify(x) + "\n")
        .join(""),
      { headers: { ...headers, "content-type": "application/x-ndjson" } },
    );
  }
  if (
    !["confirm", "cancel"].includes(path) ||
    !s.token ||
    s.token !== body.token ||
    s.deadline <= now
  )
    return fail("This proposal has expired. Request a new one.", 409);
  const clear = db
    .prepare(
      "UPDATE sessions SET token=NULL,pending=NULL WHERE id=? AND token=?",
    )
    .bind(sid, s.token);
  if (path === "cancel") {
    const outcome = await clear.run();
    return outcome.meta.changes
      ? json({ status: "cancelled", answer: "Proposal discarded." })
      : fail("Proposal already handled", 409);
  }
  const p = JSON.parse(s.pending);
  const create = db
    .prepare(
      `INSERT OR IGNORE INTO returns(id,customer,order_id,item,created)
 SELECT ?,s.visitor||':'||s.customer,o.id,?,? FROM sessions s JOIN orders o ON o.customer=s.customer
 WHERE s.id=? AND s.token=? AND s.deadline>? AND o.id=? AND o.payload=?`,
    )
    .bind(
      "RET-" + crypto.randomUUID().slice(0, 8).toUpperCase(),
      p.item_id,
      now,
      sid,
      s.token,
      now,
      p.order_id,
      p.snapshot,
    );
  const find = db
    .prepare(
      "SELECT id FROM returns WHERE customer=? AND order_id=? AND item=?",
    )
    .bind(owner, p.order_id, p.item_id);
  const [, removed, r] = await db.batch([create, clear, find]);
  if (!removed.meta.changes || !r.results.length)
    return fail("Order or proposal changed. Please check again.", 409);
  return json({
    status: "return_created",
    answer:
      "Return " +
      r.results[0].id +
      " for " +
      p.item_name +
      " is awaiting specialist review. No refund was issued.",
    trace: [
      { stage: "save_return", storage: "Cloudflare D1", id: r.results[0].id },
    ],
  });
}
