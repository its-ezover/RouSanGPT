// What Packo does, and when. While it teaches, everything follows from the lesson: the hands know some words
// and are there when they are said, the eyes follow what moves on the stage, a lost packet makes it jump.
// (So it is the same every time, also in a saved video.) While it waits, it has a life of its own: class Life.
"use strict";

// The words that the hands know: [the words, the gesture, how long]. "yes" and "no" are done with the head.
const HANDS = [
  [/^(not|no|never|nobody|nothing|none|cannot|cant|dont|doesnt|wont|isnt|arent|without|impossible)$/, "no", .9],
  [/^(yes|exactly|right|correct|certainly|works|fine|solved|safe)$/, "yes", .8],
  [/^(everybody|everyone|everything|whole|world|internet|together|worldwide|anybody)$/, "wide", 1.5],
  [/^(small|smaller|smallest|little|short|shorter|tiny|few)$/, "small", 1.4],
  [/^(big|bigger|biggest|large|larger|huge|long|longer|far|hundreds|thousands|millions|billions|billion|million|endless)$/, "wide", 1.4],
  [/^(up|higher|highest|grows|grow|rises|faster|increase|increases|doubles|top|above)$/, "up", 1.3],
  [/^(down|lower|falls|fall|slower|half|bottom|below|shrinks|smallest)$/, "down", 1.3],
  [/^(you|your|yours|yourself)$/, "you", 1.2],
  [/^(stop|stops|wait|waits|waiting|full|blocked|busy)$/, "stop", 1.3],
  [/^(secret|private|hidden|hides|silent|quiet)$/, "hush", 1.5],
  [/^first$/, "one", 1.5], [/^(second|two|both)$/, "two", 1.4], [/^(third|three)$/, "three", 1.4], [/^(fourth|four)$/, "four", 1.4],
  [/^(again|back|repeat|repeats|round)$/, "roll", 1.4],
  [/^(here|look|watch|see)$/, "there", 1.4]
];
const COUNT = ["one", "two", "three", "four"];
const wobble = function (n) { return Math.abs(Math.sin(n * 12.9898 + 4.137) * 43758.5453) % 1; };      // the same "chance" for the same n
const backOut = function (q) { q = clamp(q) - 1; return 1 + 2.4 * q * q * q + 1.4 * q * q; };          // it goes a little too far, and comes back

// [[from, to, gesture]] -> what drawMascot wants, at the moment u: they come in quickly and leave softly
function actsAt(list, u) {
  return list.filter(function (a) { return u > a[0] && u < a[1]; }).map(function (a) { return [a[2], u - a[0], backOut((u - a[0]) / .26) * (1 - ease((u - a[1] + .3) / .3))]; });
}

// While it talks, it bounces: one small bounce for every word, higher for the words that carry the meaning, and
// very short words share one with the next. words: [text, from, to] -> [[from, to, height]]
function bounces(words) {
  const out = []; let from = null, high = 0;
  words.forEach(function (w, i) {
    const n = bareWord(w[0]).length, end = Math.min(w[2], w[1] + .16 + .07 * Math.max(2, n)), h = n > 5 ? 7 : n > 3 ? 5.5 : 3.5, next = words[i + 1]; if (from === null) from = w[1]; high = Math.max(high, h);
    if (end - from < .19 && next && next[1] - end < .1) return; const parts = Math.max(1, Math.round((end - from) / .34)), long = (end - from) / parts;
    for (let k = 0; k < parts; k++) out.push([from + k * long, from + (k + 1) * long, high * (k ? .7 : 1)]); from = null; high = 0;
  });
  return out;
}
function bounceAt(list, u) { const b = list.find(function (z) { return u > z[0] && u < z[1]; }); return b ? Math.sin((u - b[0]) / (b[1] - b[0]) * Math.PI) * b[2] : 0; }

// Everything it does in one scene of a lesson. s: the scene of the Film (beats with words, acts, stage), crew: what the author wrote
class Acting {
  constructor(s, crew, first) {
    this.s = s; this.crew = crew; this.first = first; this.hands = []; this.heads = []; this.jolts = []; this.looks = []; this.ends = []; this.said = [].concat.apply([], s.beats.map(function (b) { return bounces(b.words); })); const self = this;
    const taken = crew.gestures.map(function (g) { return [g[0], g[1]]; }).concat(crew.points.map(function (p) { return [p[0], p[1]]; }));
    crew.keeps.forEach(function (k, i) { if (COUNT[i]) { self.hands.push([k[0] - .05, k[0] + 1.5, COUNT[i]]); taken.push([k[0] - .2, k[0] + 1.7]); } });      // it counts what to remember on its fingers
    const free = function (a, b) { return !taken.some(function (z) { return a < z[1] + .1 && b > z[0] - .1; }); }, used = {}; let last = -9, turn = 0;
    s.beats.forEach(function (b, n) {
      const words = b.words; words.forEach(function (w, i) {
        const bare = bareWord(w[0]), at = w[1] - .16, hit = HANDS.find(function (h) { return h[0].test(bare); });       // a hand moves a moment before the word
        if (hit && (hit[1] === "yes" || hit[1] === "no")) { if (!self.heads.length || at - self.heads[self.heads.length - 1][0] > 1.6) self.heads.push([at, hit[1]]); return; }
        if (hit && at - last > 1.3 && at - (used[hit[1]] || -9) > 5 && free(at, at + hit[2])) { self.hands.push([at, at + hit[2], hit[1]]); used[hit[1]] = last = at; }
        else if (bare.length > 5 && i && at - last > 1.9 && free(at, at + 1)) { self.hands.push([at, at + 1.05, ["right", "both", "left", "right"][turn++ % 4]]); last = at; }
      });
      if (words.length) { const e = words[words.length - 1]; if (/\?["')\]]*$/.test(e[0])) self.ends.push([Math.max(b.start, e[2] - 1.1), e[2] + .7]); else if (n % 2) self.heads.push([e[1] - .05, "yes"]); }
    });
    s.acts.forEach(function (a) {
      if (crew.does(a.name)) return; const bad = JSON.stringify(a.args), lost = /"lose":/.test(bad), hurts = lost || a.name === "drop" || a.name === "cut" || a.name === "timeout" || a.name === "throw" || /"bad"/.test(bad);
      self.looks.push([a.t - .12, a.t + (a.name === "send" || a.name === "ack" || a.name === "go" ? 1.7 : 1.2), a]);
      const t = a.t + (lost ? .55 : .1); if (hurts && !self.jolts.some(function (j) { return Math.abs(j - t) < 4.5; })) self.jolts.push(t);
    });
    if (s.stage.mascot) this.jolts = [];
  }
  // where an action happens: a place on the stage, also while a packet travels
  aim(a, u) {
    const s = this.s, crew = this.crew, args = a.args, at = function (name) { return crew.find(s, name, u); }, mid = function (b) { return b ? [b[0] + b[2] / 2, b[1] + b[3] / 2] : null; }, hosts = s.stage.setup && s.stage.setup.hosts;
    try {
      if (s.stage.seen) return mid(a.name === "calc" ? at("calc") : a.name === "fly" ? at("cell " + args[2] + " " + args[3]) : args.length > 1 && +args[1] ? at("cell " + args[0] + " " + args[1]) : at("line " + args[0]));
      if (hosts && typeof args[0] === "number") return mid(at((hosts[args[0]] || [])[1]));
      if (a.name === "send" && s.stage.nodes) { const from = mid(at(args[0])), to = mid(at(args[1])), q = ease((u - a.t) / 1.3); return from && to ? [between(from[0], to[0], q), between(from[1], to[1], q)] : from || to; }
      for (const x of args) if (typeof x === "string") { const b = mid(at(x)); if (b) return b; }
    } catch (e) { /* no such place */ }
    return a.name === "gap" || a.name === "light" ? null : [860, 440];
  }
  // where its eyes want to be at u: a place, or null for the student
  target(u) {
    const p = this.crew.points.filter(function (z) { return u >= z[0] && u < z[1]; }).pop();
    if (p) { const b = this.crew.find(this.s, p[2], u), q = (u - p[0]) / (p[1] - p[0]); return b && (q < .5 || q > .74) ? [b[0] + b[2] / 2, b[1] + b[3] / 2] : null; }      // it looks there, then at you, then there again
    const l = this.looks.filter(function (z) { return u >= z[0] && u < z[1]; }).pop(); if (l) return this.aim(l[2], u);
    return u < .75 && !this.s.stage.mascot ? [420, 90] : null;                                 // a new picture: it looks at the heading first
  }
  gaze(u, x, y, t) {
    const self = this, one = function (v) {
      const at = self.target(v), n = Math.floor((v + 40) / 1.15); if (!at) return [(wobble(n) - .5) * .5, (wobble(n + 7) - .5) * .3];           // small quick movements, never a stare
      const dx = at[0] - x, dy = at[1] - y, d = Math.max(1, Math.hypot(dx, dy)), q = Math.min(1, d / 380); return [dx / d * q, dy / d * q];
    }, a = one(u), b = one(u - .05), c = one(u - .1), d = one(u - .15);
    return [(a[0] + b[0] + c[0] + d[0]) / 4, (a[1] + b[1] + c[1] + d[1]) / 4];
  }
  // where it stands: a drop from above at the very start, three hops from the middle into the corner, and back when it
  // has to tell something. before, after: does it stand in the middle in the scene before, and in the next one?
  place(u) {
    const big = this.s.stage.mascot, home = [W - 172, H - 44, 232]; if (!big) { const q = since(u, .1, .34); return { at: home, hop: q > 0 && q < 1 ? Math.sin(q * Math.PI) * 9 : 0, squash: 0, dust: 0, walk: 0 }; }
    const leaves = since(u, this.s.length - 1.12, 1.05) * (this.after ? 0 : 1), go = leaves || (this.before === false ? 1 - since(u, .05, 1.05) : 0), hops = go * 3, k = Math.min(2, Math.floor(hops)), h = hops - k, e = (k + ease(h) * .85 + h * .15) / 3, out = { at: [between(big.x, home[0], e), between(big.y, home[1], e), between(big.size, home[2], ease(go))], hop: 0, squash: 0, dust: 0, walk: 0 };
    if (go > 0 && go < 1) { out.hop = Math.sin(h * Math.PI) * 34; out.squash = Math.sin(h * Math.PI) * .06 - (h < .12 ? (1 - h / .12) * .1 : 0); out.dust = h < .5 && k ? h * 2 : 0; }
    if (this.first && u < 1 && !this.s.stage.greeted) { const f = Math.min(1, u / .34), d = u - .34; out.hop = (1 - f * f) * 330 + (d > 0 && d < .26 ? Math.sin(d / .26 * Math.PI) * 13 : 0); out.squash = f < 1 ? .09 : d < .12 ? -.17 * Math.sin(d / .12 * Math.PI) : 0; out.dust = d > 0 && d < .5 ? d * 2 : 0; }
    return out;
  }
  // the whole pose at u
  pose(u, t) {
    const s = this.s, crew = this.crew, p = this.place(u), x = p.at[0], y = p.at[1], size = p.at[2], k = size / 200, eyes = [x, y - 83 * k], talking = s.beats.some(function (b) { return u >= b.start && u <= b.end; }) && u < s.length - (s.stage.mascot && !this.after ? 1.1 : 0);
    const key = crew.moods.step(u), prev = crew.moods.keys[Math.max(0, crew.moods.keys.indexOf(key) - 1)][1], out = { x: x, y: y, size: size, t: t, talking: talking, hop: p.hop, squash: p.squash, dust: p.dust, mood: key[1], from: prev, mix: ease(since(u, key[0], .35)), jump: 0, tilt: 0, lean: 0, turn: 0, nod: 0, brow: 0 };
    if (key[1] === "happy" && u - key[0] > 1.5) { out.from = "happy"; out.mood = "glad"; out.mix = ease((u - key[0] - 1.5) / .3); } else if (prev === "happy") out.from = "glad";        // closed happy eyes are for a moment
    out.jump = crew.jumps.reduce(function (m, j) { const q = since(u, j, .5); return q > 0 && q < 1 ? Math.max(m, Math.sin(q * Math.PI)) : m; }, 0);
    out.gaze = this.gaze(u, eyes[0], eyes[1], t); const slow = this.gaze(u - .16, eyes[0], eyes[1], t); out.turn = slow[0] * .75; out.lean = slow[0] * .035; out.brow = Math.max(0, -slow[1]) * 2;
    if (talking) { const b = bounceAt(this.said, u); out.hop += b; out.squash += b * .0035; }
    this.heads.forEach(function (h) { const q = (u - h[0]) / (h[1] === "no" ? .95 : .62); if (q <= 0 || q >= 1) return; const a = Math.sin(q * Math.PI); if (h[1] === "no") { out.turn += Math.sin(q * Math.PI * 4) * .85 * a; out.lean += Math.sin(q * Math.PI * 4) * .02 * a; } else out.nod += Math.sin(q * Math.PI * 2) * a * 1.2; });
    this.ends.forEach(function (e) { const q = Math.min(ease(since(u, e[0], .3)), 1 - ease(since(u, e[1] - .3, .3))); out.brow += 5 * q; out.tilt += .055 * q; });
    if (talking) { const w = [].concat.apply([], s.beats.map(function (b) { return b.words; })).find(function (z) { return u >= z[1] && u < z[2]; }); if (w && w[0].length > 5) out.brow += 2.4 * Math.sin((u - w[1]) / (w[2] - w[1]) * Math.PI); }
    let hands = this.hands, jolt = null; this.jolts.forEach(function (j) { if (u > j && u < j + 1.15) jolt = j; });
    if (jolt !== null) {                                     // something went wrong: it starts, with its hands at its cheeks
      const q = u - jolt; out.jump = Math.max(out.jump, q < .4 ? Math.sin(q / .4 * Math.PI) * .42 : 0); hands = hands.filter(function (h) { return h[0] > jolt + 1.1 || h[1] < jolt; }).concat([[jolt - .02, jolt + 1.12, "ohno"]]);
      if (q < .8) { out.from = q < .4 ? out.mood : "surprised"; out.mood = q < .4 ? "surprised" : "worried"; out.mix = ease(q < .4 ? q / .12 : (q - .4) / .3); } else { out.from = "worried"; out.mix = ease((q - .8) / .3); }
    }
    const point = crew.points.filter(function (z) { return u >= z[0] && u < z[1]; }).pop(), box = point && crew.find(s, point[2], u);
    if (box && jolt === null) { out.point = [box[0] + box[2] / 2, box[1] + box[3] / 2]; out.reach = backOut(since(u, point[0], .3)) * (1 - ease(since(u, point[1] - .3, .3))); out.lean += Math.sign(out.point[0] - x) * .05 * Math.min(1, out.reach); }
    out.acts = out.point ? [] : actsAt(hands.concat(jolt === null ? s.stage.greeted ? crew.gestures.filter(function (g) { return g[2] !== "wave"; }) : crew.gestures : []), u);
    if (s.stage.mascot && !this.after && u > s.length - 1.12) { out.sign = ""; if (out.mood !== "calm") { out.from = out.mood; out.mood = "calm"; out.mix = ease((u - s.length + 1.12) / .3); } }        // on the way to its corner
    const cheer = crew.gestures.filter(function (g) { return g[2] === "cheer"; }).pop(); if (cheer && u > cheer[0]) out.party = u - cheer[0];
    return out;
  }
  draw(pen, u, t, life) {
    const now = this.pose(u, t), was = this.pose(Math.max(0, u - .07), t - .07), k = now.size / 200, top = function (p) { return [p.x / k + (p.lean + p.tilt) * 134 + p.turn * 4, p.y / k - (p.jump * 30 + p.hop)]; }, a = top(now), b = top(was);
    now.drag = [Math.max(-7, Math.min(7, (a[0] - b[0]) * .55)), Math.max(-7, Math.min(7, (a[1] - b[1]) * .4))]; now.mouth = now.talking ? this.crew.mouth(this.s, u) : [0, 0];
    if (life) life.over(now); this.at = now; drawMascot(pen.c, this.crew.look, now);
  }
}

// ---------- while it waits: a pause, a question, the pages of the app ----------
// It breathes, looks around and at the pointer, has small habits, reacts when it is touched, and falls asleep when nobody is there.
const SAYS = {
  poke: ["Hey, that tickles!", "Ping received. I'm here!", "Careful, I get lost easily.", "My checksum is still correct.", "Please don't drop me.", "Yes? I'm listening.", "I'm a packet with a degree."],
  dizzy: ["Stop, everything is spinning!", "Too many packets at once!"], wake: ["Oh! I wasn't sleeping.", "Huh? Did I miss a packet?"], look: ["New clothes! I like them.", "How do I look?", "Oh, this one suits me."]
};
class Life {
  constructor(kind) { this.kind = kind || "page"; this.t = 0; this.list = []; this.next = 1.6; this.base = "calm"; this.mood = null; this.until = 0; this.felt = ""; this.before = "calm"; this.moodAt = -9; this.enter = -9; this.eyes = [0, 0]; this.head = 0; this.want = null; this.wantAt = -99; this.look = [0, 0]; this.lookAt = 0; this.jumps = []; this.pokes = []; this.spin = -9; this.seen = 0; this.asleep = false; this.party = -9; this.heads = []; this.last = [0, 0]; this.drag = [0, 0]; this.push = 0; this.words = null; this.speak = -9; this.told = Math.floor(Math.random() * 7); }
  tell(what) { const list = SAYS[what]; this.words = { text: list ? list[this.told++ % list.length] : what, shown: false }; this.speak = this.t + .4 + .045 * this.words.text.length; }      // a few words for the bubble (packoSays)
  set(mood, seconds) { this.mood = mood; this.until = this.t + (seconds || 1e9); }        // a mood for a while; this.base is the one it has anyway
  act(name, seconds) { this.list = this.list.filter(function (a) { return a[1] > this.t; }, this); this.list.forEach(function (a) { a[1] = Math.min(a[1], this.t + .3); }, this); this.list.push([this.t, this.t + (seconds || 1.5), name]); this.next = Math.max(this.next, this.t + (seconds || 1.5) + 1.2); }
  awake() { if (this.asleep) { this.asleep = false; this.set("surprised", .8); this.next = this.t + 4; this.jumps.push(this.t); this.act("wave", 1.6); this.tell("wake"); } this.seen = this.t; }
  pointer(dx, dy) { this.want = [dx, dy]; this.wantAt = this.t; this.awake(); }                      // where the pointer is, seen from its eyes: -1 to 1
  listen(dx, dy) { this.pointer(dx, dy); this.next = Math.max(this.next, this.t + 2.5); this.list.forEach(function (a) { if (a[2] === "juggle" || a[2] === "read") a[1] = Math.min(a[1], this.t + .3); }, this); }      // somebody writes: it puts its things away
  shake(d) { this.push = Math.max(-26, Math.min(26, this.push + d * .35)); if (!this.asleep) this.seen = this.t; }      // the page under its feet moves: cap and hands come later
  dress() { this.spin = this.t; this.jumps.push(this.t); this.set("happy", 2); this.act("wide", 1.5); this.tell("look"); }                 // a new look
  poke() {
    const slept = this.asleep; this.awake(); if (!slept) this.tell("poke"); this.pokes = this.pokes.filter(function (p) { return this.t - p < 3; }, this).concat([this.t]); const n = this.pokes.length;
    if (n > 5) { this.pokes = []; this.dizzy = this.t; this.set("worried", 2.6); this.act("ohno", 2.2); this.tell("dizzy"); return; }
    this.jumps.push(this.t); this.set("happy", 2); if (n === 3) this.spin = this.t; this.act(["wave", "both", "clap", "thumb", "cheer"][(n - 1) % 5], 1.4);
  }
  right() { this.set("happy", 3.2); this.act("clap", 1.7); this.jumps.push(this.t, this.t + .5); this.party = this.t; }
  wrong() { this.set("calm", 3); this.heads.push([this.t, "no"]); this.act("shrug", 1.3); }
  habit() {                                                 // something small, by chance
    const r = Math.random(), quiet = this.t - this.seen, some = { ask: ["think", "read", "look", "hips", "cap", "read"], page: ["look", "juggle", "read", "look", "cap", "dance", "hop", "hips"], cover: ["right", "look", "cap", "right", "hop"] }[this.kind] || ["look", "cap", "hips", "look", "hop", "both"];
    if (quiet > 24 && r < .4) return this.act("yawn", 2.2); const what = some[Math.floor(Math.random() * some.length)];
    if (what === "look") { this.look = [r < .5 ? -.9 : .9, (Math.random() - .5) * .8]; this.lookAt = this.t + 1.1; this.next = this.t + 2; } else if (what === "hop") { this.jumps.push(this.t); this.next = this.t + 2; } else this.act(what, { think: 2.6, hips: 2.6, dance: 2.4, juggle: 4.6, read: 5.2, right: 1.9 }[what] || 1.4);
  }
  step(t) {
    const dt = Math.max(0, Math.min(.1, t - this.t)); this.t = t; if (!this.seen) this.seen = t;
    if (!this.asleep && t - this.seen > (this.kind === "page" ? 55 : 80)) { this.asleep = true; this.set("asleep"); this.list = []; }
    const feels = this.mood && t < this.until ? this.mood : this.base === "happy" ? "glad" : this.base; if (feels !== this.felt) { this.before = this.felt || feels; this.felt = feels; this.moodAt = this.before === feels ? -9 : t; }
    if (!this.asleep && t > this.next) { this.next = t + 2.2 + Math.random() * 3.4; this.habit(); }
    const near = this.want && t - this.wantAt < 3.5, n = Math.floor(t / 1.3), to = this.asleep ? [0, .3] : t < this.lookAt ? this.look : near ? this.want : [(wobble(n) - .5) * .55, (wobble(n + 9) - .5) * .35];
    for (let i = 0; i < 2; i++) this.eyes[i] += (to[i] - this.eyes[i]) * Math.min(1, dt * 17); this.head += (this.eyes[0] - this.head) * Math.min(1, dt * 6);
    this.dt = dt; return this;
  }
  // puts its life into a pose (of Acting, or an empty one)
  over(p) {
    const t = this.t, self = this; p.t = t; if (!this.busy) p.talking = this.kind === "talk" || t < this.speak; if (!this.busy) p.mouth = p.talking ? [Math.abs(Math.sin(t * 10.5)) * (.35 + .3 * Math.sin(t * 2.3)), Math.abs(Math.sin(t * 3.1)) * .6] : [0, 0]; p.gaze = this.eyes.slice(); p.turn = this.head * .8; p.lean = this.head * .04 + Math.sin(t * .55) * .014; p.tilt = Math.sin(t * .8) * .012; p.point = null; p.hop = 0; p.squash = 0; if (p.talking && !this.busy) { const q = t * 2.6; p.hop = Math.abs(Math.sin(q * Math.PI)) * (6 + 6 * wobble(Math.floor(q))); } p.dust = 0; p.nod = 0; p.brow = Math.max(0, -this.eyes[1]) * 3; p.party = t - this.party;
    p.mood = this.felt; p.from = this.before; p.mix = ease(since(t, this.moodAt, .35));
    const e = t - this.enter; if (e < .9) { const f = Math.min(1, e / .34), d = e - .34; p.hop = (1 - f * f) * 330 + (d > 0 && d < .26 ? Math.sin(d / .26 * Math.PI) * 13 : 0); p.squash = f < 1 ? .09 : d < .12 ? -.17 * Math.sin(d / .12 * Math.PI) : 0; p.dust = d > 0 && d < .5 ? d * 2 : 0; }
    p.acts = actsAt(this.list, t); p.jump = 0; this.jumps = this.jumps.filter(function (j) { return t - j < .8; }); this.jumps.forEach(function (j) { const q = (t - j) / .46; if (q > 0 && q < 1) p.jump = Math.max(p.jump, Math.sin(q * Math.PI)); else if (q >= 1 && q < 1.35) { p.squash = -.1 * Math.sin((q - 1) / .35 * Math.PI); p.dust = (q - 1) / .35; } });
    this.heads.forEach(function (h) { const q = (t - h[0]) / .95; if (q <= 0 || q >= 1) return; const a = Math.sin(q * Math.PI); if (h[1] === "no") p.turn += Math.sin(q * Math.PI * 4) * .9 * a; else p.nod += Math.sin(q * Math.PI * 3) * a * 1.3; });
    const s = (t - this.spin) / .55; p.spin = s > 0 && s < 1 ? ease(s) : 0; p.dizzy = this.dizzy && t - this.dizzy < 2.4 ? 1 : 0; if (p.dizzy) p.tilt += Math.sin(t * 9) * .08;
    const top = [(p.lean + p.tilt) * 134 + p.turn * 4, -(p.jump * 30 + p.hop)], d = this.dt || .016; for (let i = 0; i < 2; i++) { const v = (top[i] - self.last[i]) * (.07 / Math.max(.01, d)) * .5; self.drag[i] += (Math.max(-7, Math.min(7, v)) - self.drag[i]) * Math.min(1, d * 14); self.last[i] = top[i]; } this.push *= Math.exp(-d * 9); p.drag = [self.drag[0], Math.max(-8, Math.min(8, self.drag[1] + this.push))];
    return p;
  }
}

// Its words in a bubble, for as long as it takes to read them. x, y: the top of its head on the canvas (0 to 1).
// side: the bubble stands beside its head, not above it
function packoSays(life, box, canvas, x, y, side) {
  const w = life && life.words; if (!w || w.shown || !box) return; w.shown = true; [].forEach.call(box.querySelectorAll(".packo-says"), function (n) { n.remove(); }); if (getComputedStyle(box).position === "static") box.style.position = "relative";
  const b = document.createElement("div"), r = canvas.offsetParent === box ? { left: canvas.offsetLeft, top: canvas.offsetTop, width: canvas.offsetWidth, height: canvas.offsetHeight } : canvas.getBoundingClientRect(), o = canvas.offsetParent === box ? { left: 0, top: 0, width: box.offsetWidth } : box.getBoundingClientRect(), left = r.left - o.left + r.width * x, right = !side && left > o.width * .55; b.className = "packo-says" + (side ? " side" : right ? " r" : ""); b.textContent = w.text; b.style.top = r.top - o.top + r.height * y + "px"; b.style[right ? "right" : "left"] = Math.max(2, (right ? o.width - left : left) - (side ? 0 : 26)) + "px"; if (side) b.style.maxWidth = Math.max(120, o.width - left - 6) + "px"; box.appendChild(b);
  setTimeout(function () { b.classList.add("gone"); setTimeout(function () { b.remove(); }, 300); }, 1100 + 60 * w.text.length);
}
