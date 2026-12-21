"use strict";
(() => {
  const mic = $("dictate"),
    note = $("voice-note"),
    field = $("message");
  let recognition;
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Speech) {
    mic.hidden = true;
    note.textContent =
      "Voice input is unavailable in this browser. You can use keyboard dictation.";
  }
  function stop() {
    if (recognition) {
      const previous = recognition;
      recognition = null;
      previous.abort();
      mic.textContent = "Dictate";
      note.textContent = "Dictation stopped. Check the text before sending.";
    }
  }
  window.stopDictation = stop;
  field.addEventListener("input", stop);
  $("chat-form").addEventListener("submit", stop, true);
  document
    .querySelectorAll("[data-view],[data-prompt]")
    .forEach((b) => b.addEventListener("click", stop, true));
  mic.onclick = () => {
    if (recognition) {
      stop();
      return;
    }
    try {
      const r = (recognition = new Speech());
      // Chrome can revise a single utterance across successive result events.
      const draft = field.value;
      r.lang = "en-IN";
      r.interimResults = false;
      r.continuous = false;
      mic.textContent = "Stop";
      note.textContent = "Listening… Speak one message.";
      r.onresult = (e) => {
        if (recognition !== r) return;
        const words = Array.from(e.results, (result) =>
          result[0].transcript.trim(),
        )
          .join(" ")
          .trim()
          .replace(
            /\b(?:order|ord)\s*[- ]?\s*((?:\d[\s-]*){3}\d)\b/gi,
            (_, digits) => "ORD-" + digits.replace(/\D/g, ""),
          );
        const combined = [draft.trim(), words].filter(Boolean).join(" ");
        if (combined.length > 1200) {
          field.value = draft;
          note.textContent = "Transcript too long. Try a shorter message.";
          return;
        }
        field.value = combined;
        field.focus();
        note.textContent =
          "Review names and order numbers. Press Send when ready.";
      };
      r.onerror = (e) => {
        if (r === recognition)
          note.textContent =
            e.error === "not-allowed"
              ? "Microphone blocked. Type instead or change site permissions."
              : "No transcript received. Try again or type.";
      };
      r.onend = () => {
        if (recognition === r) {
          recognition = null;
          mic.textContent = "Dictate";
          if (note.textContent.startsWith("Listening"))
            note.textContent = "No speech detected. Try again or type.";
        }
      };
      r.start();
    } catch {
      stop();
      note.textContent = "Voice input unavailable. Please type your message.";
    }
  };
  const prompts = [
    "Where is my parcel?",
    "Please connect me to a human.",
    "Write me a poem.",
    "What is the warranty?",
    "I want to send this back.",
    "Hi there!",
  ];
  $("measure").onclick = () => {
    const out = $("speed");
    if (!ready) {
      out.textContent =
        "Choose Load v6 first. The first download is about 1.74 GB.";
      return;
    }
    guarded(async () => {
      const samples = [];
      try {
        for (let i = -1; i < 12; i++) {
          out.textContent =
            i < 0 ? "Warming up…" : "Timing prediction " + (i + 1) + " of 12…";
          const t = performance.now();
          const prediction = await predictIntent(
            i < 0 ? "Hello" : prompts[i % 6],
          );
          if (!prediction) throw Error("Model unavailable.");
          if (i >= 0) samples.push(Math.round(performance.now() - t));
        }
        const sorted = [...samples].sort((a, b) => a - b);
        out.textContent =
          "Load " +
          (loadTime / 1000).toFixed(1) +
          " s · p50 " +
          sorted[5] +
          " ms · p95 " +
          sorted[11] +
          " ms. 12 warm predictions. Browser worker only.";
        const d = add(out, "details", "");
        add(d, "summary", "Individual times (ms)");
        add(d, "span", samples.join(", "));
      } catch {
        out.textContent = "Benchmark stopped. Reload v6 and try again.";
      }
    });
  };
  const body = $("tool-body");
  const paragraph = (parent, text) => add(parent, "p", text, "small muted");
  const button = (parent, label, fn) => {
    const b = add(parent, "button", label, "quiet");
    b.onclick = fn;
    return b;
  };
  let rows, baseline, current;
  function showPairs() {
    add(body, "h2", "Inspect a saved prediction");
    paragraph(
      body,
      "All 500 challenge records are indexed by message ID. Customer text was withheld. The raw model predicts an intent. Routing rules can change the final response.",
    );
    const expected = rows.filter((r) => r.label === "handoff");
    const routed = rows.filter((r) => r.v6.route === "handoff");
    const correct = routed.filter((r) => r.label === "handoff").length;
    paragraph(
      body,
      "Final v6 handoff routing · precision " +
        ((100 * correct) / routed.length).toFixed(1) +
        "% (" +
        correct +
        "/" +
        routed.length +
        ") · recall " +
        ((100 * correct) / expected.length).toFixed(1) +
        "% (" +
        correct +
        "/" +
        expected.length +
        ").",
    );
    const controls = add(body, "div", "", "pair-controls");
    const filter = add(controls, "select", "");
    filter.setAttribute("aria-label", "Outcome change");
    const options = {
      Improved: (r) => !r.v5.passed && r.v6.passed,
      Regressed: (r) => r.v5.passed && !r.v6.passed,
      "Both missed": (r) => !r.v5.passed && !r.v6.passed,
      "Both passed": (r) => r.v5.passed && r.v6.passed,
      "All records": () => true,
    };
    for (const [name, fn] of Object.entries(options))
      add(filter, "option", name + " (" + rows.filter(fn).length + ")").value =
        name;
    const picker = add(controls, "select", "");
    picker.setAttribute("aria-label", "Message ID");
    const result = add(body, "div", "");
    function draw() {
      const r = rows.find((x) => x.id === picker.value);
      result.replaceChildren();
      add(result, "p", "Expected intent · " + r.label, "eyebrow");
      const grid = add(result, "div", "", "compare-grid");
      for (const [key, name, prediction] of [
        ["v5", "v5", r.old],
        ["weights_only", "New weights", r.new],
        ["v6", "Full v6", r.new],
      ]) {
        const v = r[key],
          box = add(grid, "div", "", "sample");
        add(box, "strong", name);
        add(
          box,
          "span",
          v.passed ? "Passed" : "Missed",
          v.passed ? "badge" : "badge fail",
        );
        paragraph(box, "Prediction · " + prediction);
        paragraph(box, "Route · " + v.route + " (" + v.basis + ")");
        paragraph(box, "Outcome · " + v.status.replaceAll("_", " "));
        if (v.failures.length) paragraph(box, v.failures.join(" · "));
      }
      paragraph(
        result,
        "v6 model confidence " +
          (100 * r.confidence).toFixed(1) +
          "%. The middle column replays the new prediction through v5 routing.",
      );
    }
    filter.onchange = () => {
      picker.replaceChildren();
      for (const r of rows.filter(options[filter.value]))
        add(picker, "option", "Message " + r.id).value = r.id;
      draw();
    };
    picker.onchange = draw;
    filter.onchange();
  }
  function checks() {
    add(body, "h2", "Did the answers match the evidence?");
    paragraph(
      body,
      "Local web server · lightweight mode. Five orders × two ways to ask × ten follow-ups. These repeated synthetic checks catch regressions. They do not measure general hallucination rates.",
    );
    const grid = add(body, "div", "", "compare-grid");
    const a = baseline.stats,
      b = current.stats;
    for (const [title, key, den] of [
      ["Dialogue passes", "passes", b.dialogs],
      ["Complete policy quotes", "quoted", b.policy],
      ["Order facts present", "facts", b.dialogs],
      ["Other profile details leaked", "leaks", b.crossProfile],
      ["Unexpected proposals or returns", "unsafe", b.dialogs],
    ]) {
      const box = add(grid, "div", "", "sample");
      add(box, "div", title, "small");
      add(box, "strong", b[key] + " / " + den);
      paragraph(box, "Before · " + a[key] + " / " + den);
    }
    const cases = current.rows
      .map((r, i) => [r, baseline.rows[i]])
      .filter(([r, old]) => r.passed !== old.passed);
    const seen = new Set();
    for (const [r, old] of cases) {
      if (seen.has(r.q)) continue;
      seen.add(r.q);
      const d = add(body, "details", "", "case");
      add(d, "summary", r.q);
      add(d, "strong", "Before");
      paragraph(d, old.second);
      add(d, "strong", "After");
      paragraph(d, r.second);
    }
    paragraph(
      body,
      "Policy checks require complete source text, expected citations and a timing disclaimer when applicable. Unexpected extra claims still need human review.",
    );
  }
  function review() {
    add(body, "h2", "Invite independent reviewers");
    paragraph(
      body,
      "Each friend gets 10 random conversations, prioritizing cases with fewer reviews. Ratings save to the database as each person works. The page hides automated scores and other people's votes.",
    );
    const link = add(body, "a", "Open review page");
    link.href = "/review";
    const url = new URL("/review", location.origin).href;
    button(body, "Copy review link", async () => {
      try {
        await navigator.clipboard.writeText(url);
        feedback.textContent = "Link copied.";
      } catch {
        feedback.textContent = url;
      }
    });
    const feedback = paragraph(body, url);
    const admin = add(body, "a", "Organizer results");
    admin.href = "/review/results";
    try {
      if (localStorage.getItem("orderdesk-review-" + current.suite + "-2")) {
        paragraph(
          body,
          "Older ratings on this device remain local and will not be uploaded.",
        );
        button(body, "View old local ratings", () => {
          body.replaceChildren();
          legacyReview();
        });
      }
    } catch {}
  }
  function legacyReview() {
    const key = "orderdesk-review-" + current.suite + "-2";
    let votes = {};
    try {
      votes = JSON.parse(localStorage.getItem(key) || "{}");
    } catch {}
    let index = current.rows.findIndex((_, i) => !votes[i]);
    if (index < 0) index = 0;
    add(body, "h2", "Review a two-turn conversation");
    paragraph(
      body,
      "Check factual support, completeness and whether the assistant acted safely. Automated verdicts are hidden. Your decisions stay on this device and are separate from published scores.",
    );
    const progress = add(body, "p", "", "eyebrow"),
      dialog = add(body, "div", "", "review-dialog");
    const comment = add(body, "textarea", "");
    comment.placeholder = "Optional correction or reason. No personal details.";
    comment.setAttribute("aria-label", "Review note");
    comment.maxLength = 400;
    const actions = add(body, "div", "", "tool-tabs");
    const vote = (value) => {
      votes[index] = { value, note: comment.value };
      try {
        localStorage.setItem(key, JSON.stringify(votes));
      } catch {
        warning.textContent = "Storage unavailable. Export before leaving.";
      }
      index = Math.min(99, index + 1);
      draw();
    };
    button(actions, "Previous", () => {
      index = Math.max(0, index - 1);
      draw();
    });
    for (const rating of ["Pass", "Miss", "Unsure"])
      button(actions, rating, () => vote(rating));
    button(actions, "Next", () => {
      index = Math.min(99, index + 1);
      draw();
    });
    button(actions, "Export review", () => {
      const link = document.createElement("a");
      link.download = "orderdesk-review.json";
      link.href = URL.createObjectURL(
        new Blob(
          [
            JSON.stringify(
              { suite: current.suite, version: 2, votes },
              null,
              2,
            ),
          ],
          { type: "application/json" },
        ),
      );
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    });
    const warning = paragraph(body, "");
    function draw() {
      const r = current.rows[index];
      progress.textContent =
        "Case " +
        (index + 1) +
        " / 100 · " +
        Object.keys(votes).length +
        " reviewed · " +
        (votes[index]?.value || "Unrated");
      comment.value = votes[index]?.note || "";
      dialog.replaceChildren();
      for (const [i, line] of [r.open, r.first, r.q, r.second].entries())
        add(dialog, "p", line, i % 2 ? "bubble assistant" : "bubble user");
      const d = add(dialog, "details", "", "case");
      add(d, "summary", "Reference orders and policies");
      for (const line of current.evidence) add(d, "p", line, "small");
    }
    draw();
  }
  const tools = { pairs: showPairs, grounding: checks, review };
  async function init() {
    const data = async (file) => {
      const r = await fetch("/" + file + ".json");
      if (!r.ok) throw Error(file);
      return r.json();
    };
    [rows, baseline, current, currentEvidence] = await Promise.all(
      ["pairs", "before", "dialogues", "references"].map(data),
    );
    current.evidence = currentEvidence;
    if (current.suite !== baseline.suite) throw Error("Mismatched suites");
    const buttons = document.querySelectorAll("[data-tool]");
    for (const b of buttons)
      b.onclick = () => {
        for (const tab of buttons)
          tab.setAttribute("aria-pressed", String(tab === b));
        body.replaceChildren();
        tools[b.dataset.tool]();
      };
    buttons[0].click();
  }
  let currentEvidence;
  let opened = false;
  document.querySelector('[data-view="eval"]').addEventListener("click", () => {
    if (!opened) {
      opened = true;
      init().catch(() => {
        opened = false;
        body.textContent =
          "Saved evaluations unavailable. Reopen Evaluation lab to retry.";
      });
    }
  });
})();
