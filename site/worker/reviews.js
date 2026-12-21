import page from "./review.html";
const suite = "dialogues-c3a992c3-v2";
const headers = {
  "Cache-Control": "private, no-store",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "Content-Security-Policy":
    "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'",
};
const json = (value, status = 200) => Response.json(value, { headers, status });
const error = (message, status = 400) => json({ error: message }, status);
async function digest(key) {
  const bytes = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(key),
  );
  return Array.from(new Uint8Array(bytes), (b) =>
    b.toString(16).padStart(2, "0"),
  ).join("");
}
export async function reviews(request, db, adminDigest) {
  const url = new URL(request.url);
  const path = url.pathname;
  if (["/review", "/review/", "/review/results"].includes(path)) {
    if (request.method !== "GET") return error("Use GET", 405);
    return new Response(page, {
      headers: { ...headers, "Content-Type": "text/html; charset=utf-8" },
    });
  }
  if (
    request.headers.has("origin") &&
    request.headers.get("origin") !== url.origin
  )
    return error("Wrong origin", 403);
  const key = request.headers.get("X-Review-Key") || "";
  if (path === "/api/review/results") {
    if (
      request.method !== "GET" ||
      !adminDigest ||
      key.length !== 43 ||
      (await digest(key)) !== adminDigest
    )
      return error("Enter the private dashboard key.", 403);
    const { results } = await db
      .prepare(
        "SELECT reviewer, case_index AS idx,rating,note,updated FROM conversation_reviews WHERE suite=? ORDER BY reviewer,case_index",
      )
      .bind(suite)
      .all();
    return json({
      rows: results.map((row) => ({
        ...row,
        reviewer: row.reviewer.slice(0, 16),
      })),
    });
  }
  if (path !== "/api/review") return error("Unknown route", 404);
  if (
    !/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(
      key,
    )
  )
    return error("Invalid browser key", 401);
  const reviewer = await digest(key);
  if (request.method === "GET") {
    const { results } = await db
      .prepare(
        "SELECT case_index AS idx,rating,note,updated FROM conversation_reviews WHERE suite=? AND reviewer=? ORDER BY case_index",
      )
      .bind(suite, reviewer)
      .all();
    return json({ code: reviewer.slice(0, 8), rows: results });
  }
  if (request.method !== "POST") return error("Use POST", 405);
  if (
    !request.headers.get("content-type")?.startsWith("application/json") ||
    Number(request.headers.get("content-length")) > 4096
  )
    return error("Invalid payload");
  const data = await request.json().catch(() => null);
  if (
    !Number.isInteger(data?.idx) ||
    data.idx < 0 ||
    data.idx >= 100 ||
    typeof data.note !== "string" ||
    data.note.length > 400 ||
    !["Pass", "Miss", "Unsure", null].includes(data.rating)
  )
    return error("Invalid review");
  const { idx, rating } = data;
  if (rating === null) {
    await db
      .prepare(
        "DELETE FROM conversation_reviews WHERE suite=? AND reviewer=? AND case_index=?",
      )
      .bind(suite, reviewer, idx)
      .run();
    return json({ idx, removed: true });
  }
  const note = data.note.trim(),
    updated = Date.now();
  await db
    .prepare(
      `INSERT INTO conversation_reviews(id,suite,reviewer,case_index,rating,note,updated)
 VALUES(?,?,?,?,?,?,?) ON CONFLICT(suite,reviewer,case_index)
 DO UPDATE SET rating=excluded.rating,note=excluded.note,updated=excluded.updated`,
    )
    .bind(crypto.randomUUID(), suite, reviewer, idx, rating, note, updated)
    .run();
  return json({ idx, rating, note, updated });
}
