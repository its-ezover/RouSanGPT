// The machines behind "Try it yourself" (lab.js): only rules and numbers, no drawing. Every one of
// them works a thing out while the student plays, so nothing in a lab is prepared or faked.
// tests/test_labs.js runs them without a browser.
"use strict";

// "2", "2 and 3", "2, 3 and 4"
const listOf = function (a) { return a.length < 2 ? String(a[0]) : a.slice(0, -1).join(", ") + " and " + a[a.length - 1]; };

// ---------- a sender, a receiver, and a line that loses packets ----------
// kind: "saw" (stop-and-wait), "gbn" (Go-Back-N) or "sr" (selective repeat)
class WindowSim {
  constructor(kind, size, count) {
    this.kind = kind; this.N = kind === "saw" ? 1 : size; this.count = count || 12; this.t = 0; this.way = 1.7; this.gap = .42; this.limit = 5.6;
    this.base = 0; this.next = 0; this.want = 0; this.state = new Array(this.count).fill("free"); this.has = new Array(this.count).fill(false);
    this.timer = {}; this.queue = []; this.last = -9; this.flights = []; this.sent = 0; this.again = 0; this.thrown = 0; this.lostAcks = []; this.doom = { data: 0, ack: 0 }; this.events = []; this.over = false;
  }
  tell(name, text, n) { this.events.push({ t: this.t, name: name, text: text, n: n }); }
  step(dt) { let left = dt; while (left > 1e-6 && !this.over) { const d = Math.min(.04, left); left -= d; this.t += d; this.tick(); } }
  tick() {
    const self = this;
    if (this.t - this.last >= this.gap) {
      while (this.queue.length && this.state[this.queue[0]] === "done") this.queue.shift();
      if (this.queue.length) this.send(this.queue.shift(), true); else if (this.next < this.count && this.next < this.base + this.N) this.send(this.next++, false);
    }
    this.flights.slice().forEach(function (f) {
      if (f.lost !== null) { if (self.t - f.gone > 1.1) self.flights.splice(self.flights.indexOf(f), 1); return; }
      if (f.doom && self.t - f.t0 >= self.way * .5) { self.lose(f); return; }
      if (self.t - f.t0 >= self.way) { self.flights.splice(self.flights.indexOf(f), 1); if (f.kind === "data") self.receive(f.n); else self.acked(f.n); }
    });
    if (this.over) return;
    if (this.kind === "sr") { for (let n = this.base; n < this.next; n++) if (this.state[n] !== "done" && this.t - this.timer[n] >= this.limit) { this.timer[n] = this.t; this.queue.push(n); this.tell("timeout", "The timer of packet " + n + " has run out. Only packet " + n + " goes out again.", n); } }
    else if (this.base < this.next && !this.queue.length && this.t - this.timer.all >= this.limit) {
      this.timer.all = this.t; for (let n = this.base; n < this.next; n++) this.queue.push(n);
      this.tell("timeout", "The timer of packet " + this.base + " has run out. " + (this.queue.length > 1 ? "Packets " + listOf(this.queue) + " go" : "Packet " + this.base + " goes") + " out again.", this.base);
    }
  }
  send(n, again) {
    this.last = this.t; this.sent++; if (again) this.again++; this.state[n] = again ? "again" : "sent"; this.timer[n] = this.t; if (n === this.base) this.timer.all = this.t;
    this.fly("data", n, n);
  }
  fly(kind, n, at) { const f = { kind: kind, n: n, at: at, t0: this.t, lost: null, gone: 0, doom: this.doom[kind] > 0 }; if (f.doom) this.doom[kind]--; this.flights.push(f); }
  place(f) { return f.lost !== null ? f.lost : Math.min(1, (this.t - f.t0) / this.way); }
  lose(f) { if (f.lost !== null) return false; f.lost = this.place(f); f.gone = this.t; if (f.kind === "ack") this.lostAcks.push(f.n); this.tell(f.kind === "ack" ? "lost ack" : "lost", (f.kind === "ack" ? "ACK " : "Packet ") + f.n + " got lost.", f.n); return true; }
  receive(n) {
    if (this.kind === "sr") {
      if (n < this.want || this.has[n]) { this.thrown++; this.tell("double", "The receiver already has " + n + ". It says ACK " + n + " once more.", n); }
      else {
        const first = n === this.want; this.has[n] = true; while (this.has[this.want]) this.want++;
        if (!first) this.tell("keep", "Packet " + n + " came too early. The receiver keeps it, and says ACK " + n + ".", n);
        else if (this.want - n > 1) this.tell("many", "Packet " + n + " is here at last. Now " + listOf(range(n, this.want)) + " are delivered together.", n);
      }
      this.fly("ack", n, n); return;
    }
    if (n === this.want) { this.has[n] = true; this.want++; this.fly("ack", n, n); return; }
    this.thrown++; const say = this.want ? " It says ACK " + (this.want - 1) + " again." : "";
    this.tell(n < this.want ? "double" : "throw", n < this.want ? "The receiver already has " + n + ", so it throws it away." + say : "The receiver waits for " + this.want + ", so it throws " + n + " away." + say, n);
    if (this.want) this.fly("ack", this.want - 1, n);
  }
  acked(a) {
    if (this.kind === "sr") { this.state[a] = "done"; while (this.state[this.base] === "done") this.base++; }
    else if (a >= this.base) {
      const helped = this.lostAcks.filter(function (x) { return x < a; }); if (helped.length) { this.lostAcks = []; this.tell("cumulative", "ACK " + a + " counts for everything up to " + a + ". So the lost ACK " + helped[0] + " did no harm.", a); }
      for (let n = this.base; n <= a; n++) this.state[n] = "done"; this.base = a + 1; this.timer.all = this.t;
    } else this.tell("same ack", "ACK " + a + " again. The sender knows that already, and waits for its timer.", a);
    if (this.base >= this.count) { this.over = true; this.tell("end", "All " + this.count + " packets are there. The sender sent " + this.sent + (this.again ? ", so " + this.again + " went out again." : ": not one too many.")); }
  }
}
function range(a, b) { const out = []; for (let i = a; i < b; i++) out.push(i); return out; }

// ---------- TCP's congestion window: one round trip after the other ----------
// event: "ok" (all ACKs came), "3dup" (three duplicate ACKs) or "timeout"
function nextCwnd(kind, cwnd, th, event) {
  if (event === "ok") return cwnd < th ? { cwnd: Math.min(2 * cwnd, th), th: th, phase: "slow start" } : { cwnd: cwnd + 1, th: th, phase: "congestion avoidance" };
  const half = Math.max(1, Math.floor(cwnd / 2));
  return { cwnd: event === "3dup" && kind === "reno" ? half + 3 : 1, th: half, phase: event === "3dup" && kind === "reno" ? "fast recovery" : "back to slow start" };
}

// ---------- an address and its subnet ----------
const toNumber = function (ip) { const p = String(ip).trim().split("."); if (p.length !== 4 || p.some(function (x) { return !/^\d{1,3}$/.test(x) || +x > 255; })) return null; return p.reduce(function (n, x) { return n * 256 + +x; }, 0); };
const toAddress = function (n) { return [24, 16, 8, 0].map(function (s) { return Math.floor(n / Math.pow(2, s)) % 256; }).join("."); };
function subnetOf(n, prefix) {
  const size = Math.pow(2, 32 - prefix), first = Math.floor(n / size) * size;
  return { network: first, broadcast: first + size - 1, first: first + 1, last: first + size - 2, hosts: Math.max(0, size - 2), mask: Math.pow(2, 32) - size, size: size };
}
const inSubnet = function (n, other, prefix) { return subnetOf(n, prefix).network === subnetOf(other, prefix).network; };

// ---------- Dijkstra, one choice at a time ----------
class RouteSim {
  constructor(links, start) {                                // links: { "uv": 2, ... }
    const self = this; this.links = links; this.names = Object.keys(links).join("").split("").filter(function (x, i, a) { return a.indexOf(x) === i; }).sort(); this.start = start; this.done = [start]; this.D = {}; this.p = {}; this.rows = []; this.changed = []; this.mistakes = 0;
    this.names.forEach(function (x) { self.D[x] = x === start ? 0 : Infinity; self.p[x] = ""; }); this.update(start); this.row();
  }
  cost(a, b) { const c = this.links[a + b]; return c === undefined ? this.links[b + a] : c; }
  row() { this.rows.push({ set: this.done.join(""), D: Object.assign({}, this.D), p: Object.assign({}, this.p), changed: this.changed.slice(), added: this.done[this.done.length - 1] }); }
  open() { const d = this.done; return this.names.filter(function (x) { return d.indexOf(x) < 0; }); }
  best() { const D = this.D; return Math.min.apply(null, this.open().map(function (x) { return D[x]; })); }
  update(w) {
    const self = this; this.changed = [];
    this.open().forEach(function (v) { const c = self.cost(w, v); if (c === undefined) return; const way = self.D[w] + c; if (way < self.D[v]) { self.D[v] = way; self.p[v] = w; self.changed.push(v); } });
  }
  choose(x) {                                                // -> { right, text }
    const self = this;
    if (this.done.indexOf(x) >= 0) return { right: false, text: x + " is already done. Its cost can never get better." };
    const best = this.best(), cheap = this.open().filter(function (v) { return self.D[v] === best; });
    if (this.D[x] !== best) { this.mistakes++; return { right: false, text: (this.D[x] === Infinity ? "We don't know any way to " + x + " yet." : x + " costs " + this.D[x] + ".") + " But " + cheap[0] + " costs only " + best + ". Always take the cheapest one that is left." }; }
    this.done.push(x); this.update(x); this.row(); const news = this.changed.map(function (v) { return v + " now costs " + self.D[v]; });
    return { right: true, over: this.done.length === this.names.length, text: "Right: " + x + " costs " + best + ", and that is final. " + (this.done.length === this.names.length ? "Everybody is done!" : news.length ? "Through " + x + ": " + news.join(", ") + "." : "Nothing gets cheaper through " + x + ".") };
  }
  hop(x) { let v = x; while (this.p[v] && this.p[v] !== this.start) v = this.p[v]; return v; }      // the first step on the way to x
}
// costs for the six routers of the textbook's graph; the same seed gives the same costs
const ROUTE_LINKS = ["uv", "ux", "uw", "vx", "vw", "xw", "xy", "wy", "wz", "yz"];
function routeCosts(random) { const out = {}; ROUTE_LINKS.forEach(function (l) { out[l] = 1 + Math.floor(random() * 9); }); return out; }

// ---------- letters ----------
const letterAt = function (c, k) { const a = c >= "a" && c <= "z" ? 97 : c >= "A" && c <= "Z" ? 65 : 0; return a ? String.fromCharCode(((c.charCodeAt(0) - a + k) % 26 + 26) % 26 + a) : c; };
const caesar = function (text, k) { return text.replace(/[a-z]/gi, function (c) { return letterAt(c, k); }); };
function vigenere(text, key, sign) { const ks = key.toLowerCase().replace(/[^a-z]/g, ""); let i = 0; return !ks ? text : text.replace(/[a-z]/gi, function (c) { return letterAt(c, (sign || 1) * (ks.charCodeAt(i++ % ks.length) - 97)); }); }
function letterCounts(text) { const n = new Array(26).fill(0); text.toLowerCase().replace(/[a-z]/g, function (c) { n[c.charCodeAt(0) - 97]++; }); return n; }

// ---------- RSA with small numbers ----------
const gcd = function (a, b) { while (b) { const r = a % b; a = b; b = r; } return a; };
function power(a, e, n) { let r = 1; a %= n; while (e > 0) { if (e % 2) r = r * a % n; a = a * a % n; e = Math.floor(e / 2); } return r; }
function rsaKeys(p, q, e) {
  const n = p * q, phi = (p - 1) * (q - 1);
  if (p === q) return { n: n, phi: phi, bad: "p and q must be two different primes. Otherwise everybody finds p: it is the square root of n." };
  if (e >= phi) return { n: n, phi: phi, bad: "e must be smaller than phi(n) = " + phi + "." };
  const g = gcd(e, phi); if (g > 1) return { n: n, phi: phi, bad: "e = " + e + " and phi(n) = " + phi + " are both divisible by " + g + ". So e has no inverse, and nobody could decrypt." };
  let d = 1; while (e * d % phi !== 1) d++;
  return { n: n, phi: phi, e: e, d: d };
}

if (typeof module !== "undefined") module.exports = { WindowSim, nextCwnd, toNumber, toAddress, subnetOf, inSubnet, RouteSim, routeCosts, ROUTE_LINKS, caesar, vigenere, letterCounts, gcd, power, rsaKeys, listOf };
