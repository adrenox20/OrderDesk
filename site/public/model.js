"use strict";
let loadStart, loadTime;
let worker = null,
  resolveModel = null,
  ready = false;
const toggle = document.getElementById("load-model"),
  statusLine = document.getElementById("model-status");
function unload(text) {
  worker?.terminate();
  worker = null;
  ready = false;
  toggle.textContent = "Load v6";
  statusLine.textContent = text;
  if (resolveModel) {
    resolveModel(null);
    resolveModel = null;
  }
}
toggle.onclick = () => {
  if (worker) {
    unload("Lightweight mode");
    return;
  }
  loadStart = performance.now();
  statusLine.textContent = "Preparing Qwen…";
  toggle.textContent = "Cancel download";
  try {
    worker = new Worker("/v6/worker.mjs", { type: "module" });
    worker.onerror = () =>
      unload("Browser model unavailable. Lightweight mode active.");
    worker.onmessage = ({ data: { type, value } }) => {
      if (type === "status") statusLine.textContent = value;
      if (type === "error") unload(value + " Using lightweight mode.");
      if (type === "ready") {
        loadTime = Math.round(performance.now() - loadStart);
        ready = true;
        toggle.textContent = "Unload v6";
        statusLine.textContent = "v6 ready · local inference";
      }
      if (type === "result") {
        statusLine.textContent =
          "v6 · " +
          value.label +
          " · " +
          Math.round(100 * value.confidence) +
          "% confidence";
        resolveModel(value);
        resolveModel = null;
      }
    };
  } catch {
    unload("Web workers unavailable. Lightweight mode active.");
    return;
  }
  worker.postMessage({ type: "load" });
};
function predictIntent(message) {
  if (!ready) return null;
  statusLine.textContent = "Classifying with v6…";
  return new Promise((resolve) => {
    resolveModel = resolve;
    worker.postMessage({ type: "predict", message });
  });
}
