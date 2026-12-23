// The Timeline stage: two or more computers, time goes down. Messages cross as arrows, get lost,
// start timers; the sending window slides over the numbers on top.
// setup: { hosts: [["laptop", "sender"], ["server", "receiver"]], window: { size: 4, count: 10 }, got: true }
"use strict";

class TimelineStage {
  constructor(setup, look) {
    this.setup = setup; this.look = look;
    const n = setup.hosts.length, left = setup.left || (n > 3 ? 230 : n > 2 ? 300 : 430), right = setup.right || (n > 3 ? 1590 : n > 2 ? 1500 : 1290);
    this.x = setup.hosts.map(function (h, i) { return n === 1 ? (left + right) / 2 : left + i * (right - left) / (n - 1); });
    this.top = setup.window || setup.got ? 452 : 330; this.bottom = 912; this.cur = this.x.map(function () { return 40; }); this.msgs = []; this.notes = []; this.timers = []; this.scroll = [[-1e9, 0]]; this.lights = []; this.flashes = [];
    const w = setup.window; this.win = w ? { base: new Track(0, .5), size: w.size, count: w.count || 10, first: w.first || 0, state: [] } : null;
    if (this.win) for (let k = 0; k < this.win.count; k++) this.win.state.push([[-1e9, "free"]]);
    this.got = setup.got ? { list: [], drops: [] } : null; this.slope = setup.slope || 96; this.gap = setup.gap || 50; this.time = setup.time || .85;
  }
  follow(t, y) { const need = Math.max(0, y - (this.bottom - this.top) + 36), last = this.scroll[this.scroll.length - 1][1]; if (need > last) this.scroll.push([t, need]); }
  scrolled(t) { let s = 0; for (let i = 1; i < this.scroll.length; i++) s += (this.scroll[i][1] - this.scroll[i - 1][1]) * ease(since(t, this.scroll[i][0], .6)); return s; }
  // send label { from, to, kind, lose, seq, small }: seq colours the number in the window
  on_send(t, label, opts) {
    const o = Object.assign({ from: 0, to: 1 }, opts), ya = this.cur[o.from] + (o.near ? 26 : this.gap), yb = Math.max(ya + this.slope, this.cur[o.to] + 26);
    this.cur[o.from] = ya; if (!o.lose) this.cur[o.to] = yb;
    this.msgs.push({ t: t, time: o.time || this.time, from: o.from, to: o.to, ya: ya, yb: yb, label: label, kind: o.kind || "", lose: o.lose ? (o.lose === true ? .5 : o.lose) : 0, below: o.below || "" });
    if (this.win && o.seq !== undefined) this.win.state[o.seq - this.win.first].push([t, o.again ? "again" : "sent"]);
    this.follow(t + .2, yb);
  }
  on_ack(t, label, opts) { this.on_send(t, label, Object.assign({ from: 1, to: 0, kind: "ack", near: true }, opts)); }
  on_window(t, base) { if (this.win) { this.win.base.set(t, base - this.win.first); for (let k = this.win.first; k < base; k++) this.win.state[k - this.win.first].push([t, "done"]); } }
  on_got(t, label) { this.got.list.push([t, String(label)]); }
  on_throw(t, label) { this.got.drops.push([t, String(label)]); }
  on_timer(t, host, label) { const last = this.notes.filter(function (n) { return n.host === host; }).pop(); if (last && last.y > this.cur[host] - 62) this.cur[host] = last.y + 62; this.timers.push({ t: t, host: host, y: this.cur[host], label: label, end: 0 }); }
  on_timeout(t, text) { const m = this.timers.filter(function (x) { return !x.end; })[0]; if (!m) throw new Error("no timer is running"); m.end = t; m.text = text || "timeout"; const low = this.msgs.filter(function (x) { return x.lose; }).map(function (x) { return x.ya + (x.yb - x.ya) * x.lose + 26; }); m.y2 = Math.max(m.y + 70, Math.max.apply(null, this.cur.concat(low)) - 20); this.cur[m.host] = m.y2 + 8; this.follow(t, m.y2 + 40); }
  on_stop(t) { const m = this.timers.filter(function (x) { return !x.end; })[0]; if (m) { m.end = t; m.text = ""; m.y2 = this.cur[m.host]; } }
  on_note(t, host, text, kind) { let y = this.cur[host]; const last = this.msgs[this.msgs.length - 1]; if (last && !this.msgs.some(function (m) { return m.from === host || m.to === host; })) y = Math.max(y, last.ya); if (y === undefined) throw new Error("the computers have numbers here, 0 is the first: " + host); this.notes.push({ t: t, host: host, text: text, kind: kind || "", y: y }); this.follow(t, y + 22); }
  on_gap(t, px) { this.cur = this.cur.map(function (c) { return Math.max.apply(null, this) + (px || 40); }, this.cur); }
  on_light(t, k) { this.lights.push([t, k]); }
  on_flash(t, from, to, gap) { for (let k = from; k <= to; k++) this.flashes.push([t + (k - from) * (gap || .22), k]); }      // numbers of the window, one by one
  finish() {
    const all = this; this.notes.forEach(function (n) { all.timers.forEach(function (m) { if (m.host === n.host && n.t >= m.t && (!m.end || n.t < m.end) && Math.abs(n.y - m.y) < 62) n.y = m.y + 62; }); });      // a note never covers the clock
    this.bundle();
  }
  bundle() {                                              // messages sent close together: their boxes stand side by side, not on top of each other
    let run = []; const self = this, place = function () { const n = run.length; run.forEach(function (m, i) { m.at = n === 1 ? .5 : .5 + (i - (n - 1) / 2) * Math.min(.16, .62 / n); if (m.lose && n > 1) m.lose = m.at; }); run = []; };
    [0, 1, 2, 3].forEach(function (from) { self.msgs.filter(function (m) { return m.from === from; }).forEach(function (m) { if (run.length && m.ya - run[run.length - 1].ya > 48) place(); run.push(m); }); place(); });
  }
  // The names of the messages never lie on top of each other: a name slides along its arrow until it has room
  room(p) {
    if (this.roomFor === p.big) return; this.roomFor = p.big; const self = this, set = [], h = 46 * p.big + 5;
    this.notes.forEach(function (n) { if (!n.text) return; const w = Math.min(330, p.width(n.text, 28, 650) + 40); set.push([n.host ? self.x[n.host] + 36 : self.x[0] - 36 - w, n.y - 29, w, 58]); });      // and the notes are in the way, too
    this.msgs.slice().sort(function (a, b) { return a.ya - b.ya; }).forEach(function (m) {
      const xa = self.x[m.from], xb = self.x[m.to], far = Math.abs(xb - xa), w = Math.min(far - 50, Math.max(46 * p.big * 1.15, p.width(m.label, 26, 750) + 46 * p.big * .7)) + 6, first = m.lose || m.at || .5, edge = Math.min(.5, (w / 2 + 14) / far);
      const at = function (q) { return [between(xa, xb, q) - w / 2, between(m.ya, m.yb, q) - h / 2, w, h]; }, cost = function (q) { const a = at(q); return set.reduce(function (sum, b) { const x = Math.min(a[0] + a[2], b[0] + b[2]) - Math.max(a[0], b[0]), y = Math.min(a[1] + a[3], b[1] + b[3]) - Math.max(a[1], b[1]); return x > 0 && y > 0 ? sum + Math.min(x, y) * 10 : sum; }, Math.abs(q - first) * 20); };
      let best = first, low = cost(first); if (!m.lose && low > 0) for (let q = edge; q <= 1 - edge + .001; q += .02) { const c = cost(q); if (c < low - .01) { low = c; best = q; } }
      if (!m.lose) m.at = best; set.push(at(best));
    });
  }
  free() { return [1560, 620]; }
  where(name, t) {
    const s = this.scrolled(t), host = this.setup.hosts.findIndex(function (h) { return h[1] === name; });
    if (host >= 0) { if (this.setup.hosts.length > 2) { const wide = Math.max(130, name.length * 15 + 20); return [this.x[host] - wide / 2, this.top - 152, wide, 136]; } const w = Math.min(270, name.length * 17.5 + 22); return [this.x[host] - 60 - (host ? 0 : w), this.top - 142, 120 + w, 100]; }      // with its name beside it
    if (name === "window" && this.win) return [this.cell(this.win.base.at(t)) - 4, 186, this.win.size * 74 - 2, 66];
    if (/^number \d+$/.test(name) && this.win) return [this.cell(+name.slice(7) - this.win.first), 190, 66, 58];
    const m = this.msgs.filter(function (x) { return x.label === name && t >= x.t - .1; }).pop();
    if (m) { const q = clamp((t - m.t) / m.time), stop = m.lose || m.at || .5, x = between(this.x[m.from], this.x[m.to], Math.min(q, stop)), y = this.top + between(m.ya, m.yb, Math.min(q, stop)) - s; return [x - 50, y - 26, 100, 52]; }
    return null;
  }
  cell(i) { const w = this.win.count * 74 - 8; return (this.x[0] + this.x[this.x.length - 1]) / 2 - w / 2 + i * 74; }
  draw(p, t) {
    this.room(p); const self = this, s = this.scrolled(t), c = p.c, top = this.top;
    if (this.win) this.drawWindow(p, t);
    c.save(); c.beginPath(); c.rect(0, top - 14, W, this.bottom - top + 60); c.clip();
    const low = Math.max(this.bottom - top + 60, 0);
    this.x.forEach(function (x) { p.line([[x, top - 10], [x, top + low]], { width: 5, plain: true }); });
    this.timers.forEach(function (m) {
      if (t < m.t) return;
      const side = m.host ? 1 : -1, x = self.x[m.host] + side * 92, y = top + m.y - s, done = m.end && t >= m.end, stopped = done && !m.text, q = done ? 1 : m.end ? (t - m.t) / (m.end - m.t) : (t - m.t) / 12 % 1;
      if (stopped) { const a = 1 - since(t, m.end, .4); if (a <= 0) return; c.save(); c.globalAlpha *= a; }
      if (done && m.text) { const y2 = top + m.y2 - s; if (y2 < top + 14) { return; } p.line([[x, y + 32], [x, between(y + 32, y2, ease(since(t, m.end, .4)))]], { color: "warn", width: 5, dash: [12, 10] }); const z = spring(since(t, m.end + .2, .5)); if (z > 0) { c.save(); c.translate(x - side * -10, y2 + 2); c.scale(z, z); const w = p.width(m.text, 28, 750) + 36; p.box(side < 0 ? -w + 60 : -60, -26, w, 52, { fill: "warn", line: null }); p.text(m.text, side < 0 ? -w / 2 + 60 : w / 2 - 60, 1, { size: 28, weight: 750, color: "on" }); c.restore(); } }
      p.clock(x, y, 32, clamp(q), done ? "bad" : "warn");
      if (m.label && y > top) p.text(m.label, x + side * 46, y, { size: 27, color: "muted", align: side < 0 ? "right" : "left", max: 200 });
      if (stopped) c.restore();
    });
    this.msgs.forEach(function (m) {
      const q = (t - m.t) / m.time; if (q < 0) return;
      const xa = self.x[m.from], xb = self.x[m.to], ya = top + m.ya - s, yb = top + m.yb - s, end = m.lose ? m.lose : 1, f = Math.min(end, ease(q) * .4 + clamp(q) * .6), x = between(xa, xb, f), y = between(ya, yb, f), col = m.lose && q > end ? "bad" : m.kind === "ack" ? "good" : m.kind === "second" ? "second" : m.kind === "warn" ? "warn" : "accent";
      if (yb < top - 40) return;
      const old = 1 - .4 * since(t, m.t + 3.2, 1), chip = 1 - .12 * since(t, m.t + 3.2, 1);
      if (f > .02) p.line([[xa, ya], [x, y]], { color: col, width: 5, arrow: !m.lose && q >= 1 ? 20 : false, alpha: old });
      const stop = m.at || .5, lx = m.lose ? x : between(xa, xb, Math.min(f, stop)), ly = m.lose ? y : between(ya, yb, Math.min(f, stop)), seen = clamp((ly - top - 4) / 16); if (seen <= 0) return;      // (scrolled away: no half words at the top)
      if (chip < 1) p.chip(m.label, lx, ly, { fill: "bg0", h: 46, size: 26, max: Math.abs(xb - xa) - 50, quiet: true, alpha: seen });      // nothing shines through an old message
      const wide = p.chip(m.label, lx, ly, { kind: m.lose && q > end ? "bad" : m.kind, h: 46, size: 26, alpha: chip * seen, max: Math.abs(xb - xa) - 50 });
      if (m.lose && q > end) p.cross(x + (xb > xa ? 1 : -1) * (wide / 2 + 30), y + 6, 20, (q - end) * m.time / .35);
      if (m.below && q > .4) p.text(m.below, between(xa, xb, .5), between(ya, yb, .5) + 40, { size: 24, color: "muted", alpha: since(q, .4, .3) * old, max: Math.abs(xb - xa) - 60, halo: p.look.bg[0] });
    });
    this.notes.forEach(function (n) {
      const q = easeOut(since(t, n.t, .4)); if (q <= 0 || !n.text || top + n.y - s < top + 14 || self.notes.some(function (m) { return m.host === n.host && m.t > n.t && t > m.t + .3 && Math.abs(m.y - n.y) < 46; })) return;      // a newer one took its place
      const side = n.host ? 1 : -1, x = self.x[n.host] + side * (36 + (1 - q) * 20), y = top + n.y - s;
      const w = Math.min(330, p.width(n.text, 28, 650) + 40), old = 1 - .12 * since(t, n.t + 5, 1);
      p.box(side > 0 ? x : x - w, y - 26, w, 52, { alpha: q * old, fill: NOTE[n.kind] || "panel", line: NOTE[n.kind] ? null : "panelLine" }); p.text(n.text, side > 0 ? x + w / 2 : x - w / 2, y + 1, { size: 28, weight: 650, max: w - 24, alpha: q * old, color: NOTE[n.kind] ? "on" : "text" });
    });
    c.restore();
    if (this.setup.hosts.length > 2) this.setup.hosts.forEach(function (h, i, all) {        // many computers: the names stand above them
      const lit = self.lights.length ? self.lights.filter(function (l) { return t >= l[0]; }).map(function (l) { return l[1]; }).pop() === i : false;
      p.icon(h[0], self.x[i], top - 62, 88, { on: lit }); p.text(h[1], self.x[i], top - 128, { size: 28, weight: 700, max: (self.x[1] - self.x[0]) - 24 });
    }); else this.setup.hosts.forEach(function (h, i) { p.icon(h[0], self.x[i], top - 92, 92, { on: self.lights.length ? self.lights.filter(function (l) { return t >= l[0]; }).map(function (l) { return l[1]; }).pop() === i : false }); p.text(h[1], self.x[i] + (i ? 64 : -64), top - 92, { size: 32, weight: 700, align: i ? "left" : "right", max: 260 }); });
    if (this.got) this.drawGot(p, t);
  }
  drawWindow(p, t) {
    const w = this.win, b = w.base.at(t), y = 190, self = this;
    for (let i = 0; i < w.count; i++) {
      let st = "free", at = -1e9; w.state[i].forEach(function (k) { if (t >= k[0]) { st = k[1]; at = k[0]; } });
      const x = this.cell(i), inside = i >= b - .5 && i < b + w.size - .5, flash = this.flashes.reduce(function (m, f) { return f[1] === i + w.first ? Math.max(m, Math.sin(Math.PI * since(t, f[0], .5))) : m; }, 0), pop = 1 + .16 * Math.sin(Math.PI * since(t, at, .4)) + flash * .22;
      p.c.save(); p.c.translate(x + 33, y + 29); p.c.scale(pop, pop);
      const fill = st === "done" ? "good" : st === "sent" ? "accent" : st === "again" ? "warn" : null;
      p.box(-33, -29, 66, 58, { radius: 10, fill: fill || (inside ? "panel" : null), line: fill ? null : flash > .05 ? "accent" : "line", width: 2.5 + flash * 3, alpha: fill || inside ? 1 : .55, plain: !fill });
      p.text(i + w.first, 0, 1, { size: 32, weight: 750, color: fill ? "on" : inside ? "text" : "muted", alpha: fill || inside ? 1 : .7 }); p.c.restore();
    }
    p.box(this.cell(b) - 9, y - 9, w.size * 74 + 10, 76, { fill: null, line: "warn", width: 6, radius: 15 });
    p.text("window N = " + w.size, this.cell(b) + w.size * 37 - 4, y + 90, { size: 27, weight: 700, color: "warn" });
  }
  drawGot(p, t) {
    const x0 = this.x[this.x.length - 1] + 110, y0 = 210, g = this.got;
    p.text(this.setup.got === true ? "delivered" : this.setup.got, x0, y0 - 24, { size: 26, color: "muted", align: "left" });
    let i = 0; g.list.forEach(function (d) { const q = spring(since(t, d[0], .5)); if (t < d[0]) return; p.chip(d[1], x0 + 30 + (i % 6) * 62, y0 + 22 + Math.floor(i / 6) * 58, { kind: "ack", h: 48, w: 54, scale: q }); i++; });
    if (!i) p.text("nothing yet", x0, y0 + 20, { size: 26, color: "muted", align: "left", quiet: true });
    g.drops.forEach(function (d) { const q = since(t, d[0], 1.3); if (q <= 0 || q >= 1) return; p.chip(d[1], x0 + 60 + q * 60, 560 + q * q * 260, { kind: "bad", h: 48, w: 54, turn: q * 2, alpha: 1 - since(q, .7, .3) }); });
  }
}
STAGES.timeline = TimelineStage;
