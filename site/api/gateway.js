// Keep the browser on the public app origin and share the existing D1 Worker.
const endpoints = new Set([
  "session",
  "orders",
  "chat",
  "cancel",
  "confirm",
  "smoke",
  "health",
  "demo",
  "benchmark",
  "evaluations",
  "review",
  "review/results",
]);

export default async function gateway(req, res) {
  res.setHeader("Cache-Control", "private, no-store");
  const route = req.query.route;
  if (!endpoints.has(route)) return res.status(404).end();
  if (!["GET", "POST"].includes(req.method)) return res.status(405).end();
  if (
    req.headers.origin &&
    req.headers.origin !== "https://" + req.headers.host
  )
    return res.status(403).end();

  const headers = {};
  for (const name of ["content-type", "x-desk-session", "x-review-key"]) {
    if (req.headers[name]) headers[name] = req.headers[name];
  }
  try {
    const url = new URL("/api/" + route, process.env.ORDERDESK_API_ORIGIN);
    if (url.protocol !== "https:") throw Error();
    const upstream = await fetch(url, {
      method: req.method,
      headers,
      body: req.method === "POST" ? JSON.stringify(req.body) : undefined,
      redirect: "error",
      signal: AbortSignal.timeout(15000),
    });
    if (
      route === "chat" &&
      upstream.headers.get("content-type")?.includes("application/x-ndjson")
    ) {
      res.setHeader("Content-Type", "application/x-ndjson");
      res.status(upstream.status);
      for await (const chunk of upstream.body) res.write(chunk);
      return res.end();
    }
    if (!upstream.headers.get("content-type")?.includes("application/json"))
      throw Error();
    res.status(upstream.status).json(await upstream.json());
  } catch {
    if (res.headersSent) return res.end();
    res
      .status(502)
      .json({ error: "Order service unavailable. Try again shortly." });
  }
}
