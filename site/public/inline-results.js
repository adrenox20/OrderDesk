"use strict";
(() => {
  const panel = document.getElementById("comparison");
  const summary = panel.querySelector("summary");
  const report = document
    .getElementById("inline-report")
    .attachShadow({ mode: "open" });
  async function loadReport() {
    report.textContent = "Loading results…";
    try {
      const response = await fetch("/comparison.html");
      if (!response.ok) throw Error();
      const doc = new DOMParser().parseFromString(
        await response.text(),
        "text/html",
      );
      const style = doc.querySelector("style");
      style.textContent =
        style.textContent.replaceAll(":root", ":host") +
        ":host {display:block;color:#34261e;font:16px/1.5 system-ui;--rust:#a93922;--line:#dfd3c4;--muted:#716052}";
      report.replaceChildren(
        doc.querySelector("link[rel=stylesheet]"),
        style,
        doc.querySelector("main"),
      );
      renderComparison(report);
    } catch {
      report.innerHTML =
        '<a href="/comparison.html">Open comparison report</a>';
    }
  }
  panel.ontoggle = () => {
    if (panel.open && !report.childNodes.length) loadReport();
    if (!panel.open && location.hash === "#comparison")
      history.replaceState(null, "", location.pathname + location.search);
  };
  function show() {
    view("desk");
    panel.open = true;
    summary.focus({ preventScroll: true });
    panel.scrollIntoView({ block: "start" });
  }
  for (const link of document.querySelectorAll('a[href="#comparison"]'))
    link.addEventListener("click", show);
  if (location.hash === "#comparison") show();
  document.getElementById("close-results").onclick = () => {
    panel.open = false;
    summary.focus();
    panel.scrollIntoView({ block: "start" });
  };
})();
