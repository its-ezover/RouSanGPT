// The machines behind the labs of information security (lab3.js): only rules and numbers, no drawing.
// tests/test_labs.js runs them without a browser.
"use strict";

// ---------- who may do what with a file ----------
// mode: 0o640. who: { owner, group }. what: "r", "w" or "x". Linux asks once: owner? group? others? The first yes decides
function whoAreYou(who) { return who.owner ? "owner" : who.group ? "group" : "others"; }
function mayI(mode, who, what) { const shift = { owner: 6, group: 3, others: 0 }[whoAreYou(who)]; return !!((mode >> shift) & { r: 4, w: 2, x: 1 }[what]); }
function letters(mode) { let s = ""; [6, 3, 0].forEach(function (k) { const d = (mode >> k) & 7; s += (d & 4 ? "r" : "-") + (d & 2 ? "w" : "-") + (d & 1 ? "x" : "-"); }); return s; }

// ---------- a text goes into a box of 12 bytes ----------
// The frame: the box, a canary if there is one, the frame pointer, the return address. A text ends with a zero byte
const FRAME = { box: 12, canary: 8, pointer: 8, back: 8 };
function copyText(text, o) {
  const parts = [["box", FRAME.box]].concat(o.canary ? [["canary", FRAME.canary]] : [], [["pointer", FRAME.pointer], ["back", FRAME.back]]), bytes = [], cut = o.counts ? text.slice(0, FRAME.box - 1) : text, data = cut.split("").concat(["0"]);
  parts.forEach(function (p) { for (let k = 0; k < p[1]; k++) { const n = bytes.length; bytes.push({ part: p[0], now: n < data.length ? (n === data.length - 1 ? "\\0" : data[n]) : null }); } });
  const hit = function (name) { return bytes.some(function (b) { return b.part === name && b.now !== null; }); };
  return { bytes: bytes, cut: cut.length < text.length, hits: { canary: hit("canary"), pointer: hit("pointer"), back: hit("back") }, end: hit("canary") ? "canary" : hit("back") ? "crash" : hit("pointer") ? "luck" : "fine", more: Math.max(0, data.length - bytes.length) };
}

// ---------- a name goes into a sentence of the database ----------
const STAFF = [["Sara", 201], ["Omar", 118], ["Huda", 305], ["O'Brien", 204]];
// way "glue": the text is glued into the sentence. "gap": the sentence is finished first, and the text comes on its own
function askStaff(name, way) {
  const head = "SELECT room FROM staff WHERE name = '", tail = "'"; const find = function (n) { return STAFF.filter(function (s) { return s[0].toLowerCase() === n.trim().toLowerCase(); }); };
  if (way === "gap") return { sql: [["SELECT room FROM staff WHERE name = ?", "cmd"]], rows: find(name), error: "", outside: "" };
  const at = name.indexOf("'"); if (at < 0) return { sql: [[head, "cmd"], [name, "data"], [tail, "cmd"]], rows: find(name), error: "", outside: "" };
  const rest = name.slice(at + 1) + tail; return { sql: [[head, "cmd"], [name.slice(0, at), "data"], ["'", "cmd"], [rest, "bad"]], rows: [], error: "ERROR: syntax error near \"" + rest.trim().split(/\s/)[0] + "\"", outside: rest };
}

// ---------- two machines, one account ----------
// Each machine looks, and then pays and writes. lock: the second one waits until the first is finished
class BankSim {
  constructor(lock) { this.lock = !!lock; this.account = 100; this.paid = 0; this.at = [0, 0]; this.saw = [null, null]; this.log = []; }
  can(k) { if (this.at[k] > 1) return false; return !(this.lock && this.at[k] === 0 && this.at[1 - k] === 1); }
  step(k) {
    if (!this.can(k)) return null; let e;
    if (this.at[k] === 0) { this.saw[k] = this.account; e = { who: k, what: "look", n: this.account }; } else if (this.saw[k] >= 100) { this.paid += 100; this.account = this.saw[k] - 100; e = { who: k, what: "pay", n: this.account }; } else e = { who: k, what: "refuse", n: this.account };
    this.at[k]++; this.log.push(e); return e;
  }
  get over() { return this.at[0] > 1 && this.at[1] > 1; }
  get lost() { return this.paid + this.account - 100; }
}
// all orders of the four steps: [[0,0,1,1], ...] and which of them lose money
function bankOrders() { const out = []; for (let m = 0; m < 16; m++) { const o = [0, 1, 2, 3].map(function (b) { return m >> b & 1; }); if (o.reduce(function (a, b) { return a + b; }, 0) === 2) { const s = new BankSim(false); o.forEach(function (k) { s.step(k); }); out.push({ order: o, lost: s.lost }); } } return out; }

// ---------- a picture and the modes of a cipher ----------
// A small toy cipher: blocks of 4 points, 2 bits each, four rounds (Feistel). It shows what the modes do, and protects nothing
const PIC = ["........................", ".........####...........", "......##########........", "...################.....", "......##########..#.....", ".....oooooooooooo.#.....", ".....o++++++++++o.#.....", ".....o+##++++##+o.......", ".....o+##++++##+o.......", ".....o++++++++++o.......", ".....o++#++++#++o.......", ".....o+++####+++o.......", ".....o++++++++++o.......", ".....oooooooooooo.......", ".......##....##.........", "........................"].reduce(function (out, r) { const row = [].concat.apply([], r.split("").map(function (c) { const v = ".+o#".indexOf(c); return [v, v]; })); return out.concat([row, row]); }, []);      // every point twice as large: 48 x 32
const mixHalf = function (v, k) { let h = (v * 167 + k * 89 + 41) & 255; h ^= h >> 3; h = h * 53 & 255; h ^= h >> 4; return h & 15; };
function toyBlock(b, back) { let l = b >> 4, r = b & 15; for (let k = 0; k < 4; k++) { const i = back ? 3 - k : k; if (back) { const x = l; l = r ^ mixHalf(l, 60 + i * 37); r = x; } else { const x = r; r = l ^ mixHalf(r, 60 + i * 37); l = x; } } return l << 4 | r; }
const packed = function (points) { const out = []; for (let i = 0; i < points.length; i += 4) out.push(points.slice(i, i + 4).reduce(function (a, p) { return a << 2 | p; }, 0)); return out; }, unpacked = function (blocks) { return [].concat.apply([], blocks.map(function (b) { return [3, 2, 1, 0].map(function (k) { return b >> k * 2 & 3; }); })); };
function toyMode(points, mode, back) {
  let last = 0x5a; return unpacked(packed(points).map(function (b, n) {
    if (mode === "ecb") return toyBlock(b, back); if (mode === "ctr") return b ^ toyBlock((n * 151 + 23 ^ n >> 5) & 255, false); if (back) { const p = toyBlock(b, true) ^ last; last = b; return p; } last = toyBlock(b ^ last, false); return last;
  }));
}
const allPoints = function () { return [].concat.apply([], PIC); };

if (typeof module !== "undefined") module.exports = { whoAreYou, mayI, letters, copyText, FRAME, askStaff, STAFF, BankSim, bankOrders, toyMode, toyBlock, PIC, allPoints };
