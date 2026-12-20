// Exercise the same handlers as the browser without recording real audio.
import { readFileSync } from "node:fs";
import vm from "node:vm";
import assert from "node:assert/strict";
const code = readFileSync(
  new URL("../public/tools.js", import.meta.url),
  "utf8",
);
let last;
class Speech {
  start() {
    last = this;
  }
  abort() {
    this.aborted = true;
  }
  say(transcript) {
    this.onresult({ results: [[{ transcript }]] });
  }
}
function setup(available = true) {
  const nodes = {};
  const $ = (id) =>
    (nodes[id] ??= {
      value: "",
      focus() {},
      addEventListener(name, fn) {
        this[name] = fn;
      },
    });
  const window = { SpeechRecognition: available ? Speech : null };
  vm.runInNewContext(code, {
    window,
    $,
    document: { querySelectorAll: () => [], querySelector: $ },
  });
  return [$("dictate"), $("voice-note"), $("message"), window];
}
assert.equal(setup(false)[0].hidden, true);
const [button, note, input, win] = setup();
button.onclick();
last.say("Track");
last.say("Track order 10");
last.say("Track order 1 0 4 2");
last.onend();
assert.equal(input.value, "Track ORD-1042");
button.onclick();
last.onerror({ error: "not-allowed" });
last.onend();
assert.match(note.textContent, /blocked/);
button.onclick();
win.stopDictation();
last.say("old conversation");
assert.equal(last.aborted, true);
assert.equal(input.value, "Track ORD-1042");
button.onclick();
last.say("a".repeat(1201));
last.onend();
assert.match(note.textContent, /too long/);
button.onclick();
input.input();
last.say("late result");
assert.equal(input.value, "Track ORD-1042");
console.log(
  "Dictation fallback, editing, cancellation, length and permission checks passed.",
);

input.value = "Please";
button.onclick();
last.say("track");
last.onresult({
  results: [[{ transcript: "track order" }], [{ transcript: "1042" }]],
});
last.onend();
assert.equal(input.value, "Please track ORD-1042");
