import { load, adapterURL } from "./runtime.mjs";
let classify;
const send = (type, value) => postMessage({ type, value });
async function read(name) {
  if (name === adapterURL)
    return fetch(name, { credentials: "omit", referrerPolicy: "no-referrer" });
  if (name.startsWith("/")) return fetch(name);
  // Never cache a message, an API response, or a partial model under this key.
  let cache;
  try {
    cache = await caches.open("orderdesk-qwen4-1");
    const saved = await cache.match(name);
    if (saved) return saved;
  } catch {}
  if (cache) {
    try {
      const response = await fetch(name, { credentials: "omit" });
      if (!response.ok) throw Error("Download unavailable");
      const reader = response.body.getReader();
      let size = 0,
        prev = -1;
      const body = new ReadableStream({
        async pull(controller) {
          const { done, value } = await reader.read();
          if (done) {
            if (size !== 1736293090)
              controller.error(Error("Incomplete model"));
            else controller.close();
            return;
          }
          size += value.length;
          const pct = Math.floor((100 * size) / 1736293090);
          if (pct !== prev) {
            send("status", "Downloading · " + pct + "%");
            prev = pct;
          }
          controller.enqueue(value);
        },
      });
      await cache.put(name, new Response(body));
      return await cache.match(name);
    } catch {
      throw Error(
        "Could not download or cache Qwen. Check free storage and network.",
      );
    }
  }
  return fetch(name, { credentials: "omit" });
}
onmessage = async ({ data }) => {
  try {
    if (data.type === "load") {
      classify = await load(read, (value) => send("status", value));
      send("ready");
    } else send("result", classify(data.message));
  } catch (e) {
    send("error", e.message || "Model unavailable");
  }
};
