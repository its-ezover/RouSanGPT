// The mascot without a browser: its poses, what it does in a lesson, and its own life while it waits.
//   node tests/test_packo.js
"use strict";
const fs = require("fs"), path = require("path"), vm = require("vm"), root = path.join(__dirname, "..", "web", "player");
let failed = 0;
function check(what, ok, got) { if (!ok) failed++; console.log((ok ? "ok    " : "FAIL  ") + what + (ok || got === undefined ? "" : "\n        got: " + JSON.stringify(got))); }

// a pretend canvas: it takes every command, and notes numbers that are none
const wrong = [];
const pen = new Proxy({ globalAlpha: 1, font: "" }, { get: function (o, name) {
  if (name === "measureText") return function (s) { return { width: String(s).length * 10 }; };
  if (name === "createLinearGradient" || name === "createRadialGradient") return function () { return { addColorStop: function () {} }; };
  if (name in o) return o[name];
  return function () { for (const a of arguments) if (typeof a === "number" && !isFinite(a)) wrong.push(String(name)); };
}, set: function (o, name, v) { if (typeof v === "number" && !isFinite(v)) wrong.push(String(name)); o[name] = v; return true; } });

const page = vm.createContext({ console: console, Math: Math, performance: { now: function () { return Date.now(); } } });
["looks", "mascot", "acting", "engine", "stages/timeline", "stages/board", "stages/table", "stages/terminal", "stages/hello", "stickers"].forEach(function (f) { vm.runInContext(fs.readFileSync(path.join(root, f + ".js"), "utf8"), page, { filename: f + ".js" }); });
const run = function (code) { return vm.runInContext(code, page); };
page.pen = pen;

// ---------- the poses ----------
run(`for (const look of ["minimal", "classic", "aero", "cybercore", "y2k"]) for (const dark of [false, true]) for (const pose in POSES) for (const t of [0, .2, .7, 1.4])
  drawMascot(pen, lookOf(look, dark), { x: 100, y: 200, size: 180, t: t, mood: "calm", from: "happy", mix: .5, acts: [[pose, t, 1]], gaze: [-1, 1], turn: -1, drag: [5, -5], jump: t / 2, dust: t / 2, party: t, spin: t / 2 })`);
check("poses: all of them can be drawn in every look", !wrong.length, wrong.slice(0, 5));
check("poses: every gesture that the hands know exists", run(`HANDS.every(function (h) { return h[1] === "yes" || h[1] === "no" || !!POSES[h[1]]; }) && COUNT.every(function (n) { return !!POSES[n]; })`));
check("poses: at rest, a gesture comes in softly and goes out softly", run(`(function () { const a = actsAt([[1, 3, "wave"]], 1.02)[0][2], b = actsAt([[1, 3, "wave"]], 2)[0][2], c = actsAt([[1, 3, "wave"]], 2.95)[0][2]; return a < .5 && Math.abs(b - 1) < .01 && c < .2 && !actsAt([[1, 3, "wave"]], 3.1).length; })()`));

// ---------- the stickers of the chat ----------
run(`for (const look of ["minimal", "classic", "aero", "cybercore", "y2k"]) for (const dark of [false, true]) for (const pose in STICKERS) for (const t of [0, .2, .6, 1.3, 3.1, 6]) stickerScene(pen, pose, t < 1 ? "HEY!" : t < 4 ? "CHAPTER DONE!" : "خلصنا الشابتر!", t, lookOf(look, dark))`);
check("stickers: all of them can be drawn in every look, at every moment", !wrong.length, wrong.slice(0, 5));
check("stickers: every pose exists", run(`Object.keys(STICKERS).every(function (k) { const s = STICKERS[k]; return MOODS[s.mood] && s.acts.every(function (a) { return POSES[a[0]]; }); })`));

// ---------- in a lesson ----------
page.lesson = { title: "T", scenes: [
  { title: "", stage: "hello", setup: { title: "T", parts: [] }, beats: [{ say: "You open your laptop. How does it work?", do: [["wave"]] }] },
  { title: "A loss", stage: "timeline", setup: { hosts: [["laptop", "Client"], ["server", "Server"]] }, beats: [
    { say: "The first message goes out. Everybody sees it.", do: [["send", "hello", "@goes"]] },
    { say: "The next one never arrives, because it is lost.", do: [["send", "again", { lose: true }, "@next"]] },
    { say: "That is not good.", do: [] }] },
  { title: "Remember", stage: "timeline", setup: { hosts: [["laptop", "Client"]] }, beats: [{ say: "One thing.", do: [["keep", "One"]] }, { say: "Two things.", do: [["keep", "Two"]] }] }] };
run(`var film = new Film(lesson, lookOf("minimal", false)), acting = film.scenes[1].acting, words = [].concat.apply([], film.scenes[1].beats.map(function (b) { return b.words; }))`);
check("lesson: nothing is wrong with it", !run("film.problems.length"), run("film.problems"));
const at = function (word) { return run(`words.find(function (w) { return bareWord(w[0]) === "${word}"; })[1]`); }, hands = run("acting.hands"), near = function (name, word) { return hands.some(function (h) { return h[2] === name && Math.abs(h[0] - at(word)) < .3; }); };
check("lesson: the hand shows one finger at \"first\"", near("one", "first"), hands);
check("lesson: and opens wide at \"everybody\"", near("wide", "everybody"), hands);
check("lesson: it shakes its head at \"never\"", run("acting.heads").some(function (h) { return h[1] === "no" && Math.abs(h[0] - at("never")) < .3; }));
const jolt = run("acting.jolts");
check("lesson: it starts when the packet is lost", jolt.length === 1 && jolt[0] > at("next"), jolt);
check("lesson: and holds its cheeks", run(`acting.pose(acting.jolts[0] + .5, 9).acts.some(function (a) { return a[0] === "ohno"; })`));
check("lesson: its eyes follow the message", run(`(function () { const a = acting.looks[0][2], p = acting.aim(a, a.t + .2), q = acting.aim(a, a.t + .8); return p && q && p[0] < q[0]; })()`));
check("lesson: it counts what to remember on its fingers", run("film.scenes[2].acting.hands.map(function (h) { return h[2]; }).filter(function (n) { return n === 'one' || n === 'two'; }).length") >= 2);
check("lesson: the same moment always looks the same", run("JSON.stringify(acting.pose(3.3, 5)) === JSON.stringify(acting.pose(3.3, 5))"));
check("lesson: at the start it drops in from above", run("film.scenes[0].acting.pose(.05, .05).hop > 150 && film.scenes[0].acting.place(1.2).hop < 1"));
const b = run(`(function () { const list = acting.said, talk = words.reduce(function (n, w) { return n + w[2] - w[1]; }, 0); let gap = true, top = 0, last = 0, step = 0;
  for (let u = 0; u < film.scenes[1].length; u += .01) { const h = bounceAt(list, u); top = Math.max(top, h); step = Math.max(step, Math.abs(h - last)); last = h; if (h && !words.some(function (w) { return u > w[1] - .11 && u < w[2] + .01; })) gap = false; }
  return { perSecond: list.length / talk, inWords: gap, top: top, step: step, order: list.every(function (z, i) { return z[1] > z[0] && (!i || z[0] >= list[i - 1][1] - 1e-6); }) }; })()`);
check("lesson: it bounces softly while it talks, with the words, and stands still in a pause", b.perSecond > 1.5 && b.perSecond < 5.5 && b.inWords && b.top > 4 && b.top < 9 && b.step < 1.6 && b.order, b);
run(`for (let t = 0; t < film.length; t += .05) film.draw(pen, t, { captions: true })`);
check("lesson: every picture of it can be drawn", !wrong.length, wrong.slice(0, 5));

// ---------- on its own ----------
const life = run(`(function () {
  const l = new Life("page"), seen = {}, bad = []; l.base = "happy"; let t = 0, slept = 0, woke = false;
  const go = function (seconds) { for (let k = 0; k < seconds * 25; k++) { t += .04; const p = l.step(t).over({ x: 100, y: 200, size: 180, t: 1, mood: "calm" }); drawMascot(pen, lookOf("aero", false), p); p.acts.forEach(function (a) { seen[a[0]] = 1; });
    ["turn", "lean", "tilt", "jump", "hop", "squash", "nod", "mix"].forEach(function (n) { if (!isFinite(p[n])) bad.push(n); }); if (l.asleep) slept++; } };
  for (let k = 0; k < 20; k++) { go(12); l.pointer(Math.random() * 2 - 1, .3); } const habits = Object.keys(seen).length, awake = !slept; go(90); const asleep = l.asleep; l.pointer(.4, .1); go(.2); woke = !l.asleep && l.felt === "surprised";
  l.poke(); go(.2); const poked = l.list.length > 0; for (let k = 0; k < 6; k++) l.poke(); go(.3); const dizzy = l.over({}).dizzy === 1; go(4); l.right(); go(.1); const glad = l.felt === "happy" && l.over({}).party < 1;
  return { habits: habits, awake: awake, asleep: asleep, woke: woke, poked: poked, dizzy: dizzy, glad: glad, bad: bad.slice(0, 5) };
})()`);
check("alone: it has at least four small habits", life.habits >= 4, life);
check("alone: it stays awake while somebody is there, and falls asleep later", life.awake && life.asleep, life);
check("alone: it wakes up with a start", life.woke, life);
check("alone: it reacts when it is touched, and gets dizzy when that is too much", life.poked && life.dizzy, life);
check("alone: it is glad about a right answer", life.glad, life);
const says = run(`(function () { const l = new Life("page"); l.step(1); l.poke(); const one = l.words; l.step(4); l.poke(); const two = l.words; l.dress(); const spin = l.spin === l.t, look = l.words; l.shake(60); const push = l.push; l.step(9); l.over({}); l.step(9.1); l.over({});
  return { one: one.text, two: two.text, look: SAYS.look.includes(look.text), spin: spin, pushed: push > 5, calm: Math.abs(l.push) < push, short: [].concat(SAYS.poke, SAYS.dizzy, SAYS.wake, SAYS.look).every(function (w) { return w.length < 44; }) }; })()`);
check("alone: it says something when it is touched, and not the same again", says.one && says.two && says.one !== says.two && says.short, says);
check("alone: it turns around in a new look", says.spin && says.look, says);
check("alone: its cap comes later when the page is scrolled", says.pushed && says.calm, says);
check("alone: the packets it juggles go from hand to hand and never meet", run(`(function () { for (let t = 0; t < 8; t += .02) { const b = [0, 1, 2].map(function (i) { return juggled(t, i); }); for (let i = 0; i < 3; i++) for (let j = 0; j < i; j++) if (Math.hypot(b[i][0] - b[j][0], b[i][1] - b[j][1]) < 14) return false; } return true; })()`));
check("alone: all its numbers are numbers", !life.bad.length && !wrong.length, [life.bad, wrong.slice(0, 5)]);

console.log(failed ? "\n" + failed + " failed" : "\nall good"); process.exit(failed ? 1 : 0);
