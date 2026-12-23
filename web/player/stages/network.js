// The Network stage: devices, links, packets that travel, tables, queues, a sending window and a
// chart. setup: { nodes: [{ id, icon, x, y, label, size }], links: [["a", "b", "label"]],
//                window: true, chart: { values, threshold, title, unit } }
// x and y go from 0 to 1 over the free part of the picture.
"use strict";

class NetworkStage {
  constructor(setup, look) {
    this.setup = setup; this.look = look; this.nodes = {}; this.order = []; this.links = []; this.flights = []; this.notes = []; this.tables = {}; this.drops = []; this.rules = [];
    const few = (setup.nodes || []).length <= 4 && !setup.chart && !setup.window;
    const area = setup.area || (setup.chart || setup.window ? [130, 300, 1500, 300] : [150, 250, 1560, 600]); this.area = area;
    (setup.nodes || []).forEach(function (n) {
      this.nodes[n.id] = { id: n.id, icon: n.icon || "host", label: n.label === undefined ? n.id : n.label, x: area[0] + n.x * area[2], y: area[1] + n.y * area[3], size: n.size || (n.icon === "cloud" ? 280 : few ? 164 : 118),
        show: new Track(n.hidden ? 0 : 1, .5), on: new Track(0, .3), queue: new Track(0, .35), room: n.queue || 0, busy: false };
      this.order.push(n.id);
    }, this);
    (setup.links || []).forEach(function (l) { this.links.push({ a: l[0], b: l[1], label: l[2] || "", on: new Track(0, .3), show: new Track(1, .4), cut: new Track(0, .4), wide: l[3] || 7 }); }, this);
    this.order.forEach(function (id) { const n = this.nodes[id], half = n.size * (n.icon === "cloud" ? .62 : .5) + 34; n.x = Math.max(half, Math.min(W - half, n.x)); }, this);
    this.pipe = setup.pipe ? this.links[0] : null;
    this.win = setup.window ? { n: new Track(setup.window === true ? 1 : setup.window, .45), sent: [], acked: [] } : null;
    this.chart = setup.chart ? { v: setup.chart, grow: [], line: new Track(setup.chart.threshold || 0, .5), show: new Track(setup.chart.hidden ? 0 : 1, .5), marks: [], phases: [], insets: [], bars: !!setup.chart.bars } : null;
    this.slots = new Track(0, .5);
  }
  node(id) { const n = this.nodes[id]; if (!n) throw new Error('there is no device "' + id + '"'); return n; }
  link(a, b) { const l = this.links.find(function (k) { return (k.a === a && k.b === b) || (k.a === b && k.b === a); }); return l; }
  path(from, to) {                                       // over the links, the fewest hops
    this.node(from); this.node(to);
    const seen = {}, wait = [[from]]; seen[from] = 1;
    while (wait.length) { const p = wait.shift(), e = p[p.length - 1]; if (e === to) return p; this.links.forEach(function (l) { const o = l.a === e ? l.b : l.b === e ? l.a : null; if (o && !seen[o]) { seen[o] = 1; wait.push(p.concat([o])); } }); }
    return [from, to];
  }
  // ---- what can happen ----
  on_show(t) { const ids = [].slice.call(arguments, 1); ids.forEach(function (id) { this.node(id).show.set(t, 1); }, this); }
  on_hide(t) { const ids = [].slice.call(arguments, 1); ids.forEach(function (id) { this.node(id).show.set(t, 0); }, this); }
  on_light(t) { const ids = [].slice.call(arguments, 1); this.order.forEach(function (id) { this.nodes[id].on.set(t, ids.indexOf(id) >= 0 ? 1 : 0); }, this); this.links.forEach(function (l) { l.on.set(t, ids.indexOf(l.a + "-" + l.b) >= 0 || ids.indexOf(l.b + "-" + l.a) >= 0 ? 1 : 0); }); }
  // send from to label { kind, count, gap, time, lose: 0..1 (where on the way), keep }
  on_send(t, from, to, label, opts) {
    const o = Object.assign({ count: 1, gap: .16, time: 1.15 }, opts), way = o.via || this.path(from, to), first = o.first;
    for (let k = 0; k < o.count; k++) this.flights.push({ t: t + k * o.gap, way: way, time: o.time * Math.max(1, way.length - 1), label: first !== undefined ? String(first + k) : label || "", kind: o.kind || "", lose: o.lose === true ? .55 : o.lose || 0, h: o.h || (this.setup.window ? 46 : 54), lane: o.kind === "ack" ? 1 : -1 });
    if (this.win && o.kind !== "ack") for (let k = 0; k < o.count; k++) this.win.sent.push(t + k * o.gap);
  }
  on_broadcast(t, from, label, opts) { this.links.forEach(function (l) { const o = l.a === from ? l.b : l.b === from ? l.a : null; if (o && !(opts && opts.except === o)) this.on_send(t, from, o, label, opts); }, this); }
  on_note(t, id, text, kind) { this.notes.push({ t: t, id: id, text: text || "", kind: kind || "" }); }
  on_table(t, id, title, head, rows) { this.tables[id] = { t: t, title: title, head: head, rows: (rows || []).map(function (r) { return { t: t, cells: r }; }), mark: [] }; }
  on_row(t, id, cells) { if (!this.tables[id]) throw new Error("no table at " + id); this.tables[id].rows.push({ t: t, cells: cells }); }
  on_mark(t, id, row) { this.tables[id].mark.push([t, row]); }
  on_queue(t, id, n) { this.node(id).queue.set(t, n); }
  on_drop(t, id, label) { this.drops.push({ t: t, id: id, label: label || "" }); }
  on_cut(t, a, b) { const l = this.link(a, b); if (!l) throw new Error("no link " + a + "-" + b); l.cut.set(t, 1); }
  on_window(t, n) { this.win.n.set(t, n); }
  // one round trip: n segments go out, n ACKs come back (the window grows by one with each when grow)
  on_round(t, n, first, opts) {
    const o = Object.assign({ time: 1.0, gap: Math.min(.16, .9 / n), grow: true }, opts), ids = this.order, a = ids[0], b = ids[ids.length - 1], start = this.win ? this.win.n.last : 0;
    this.on_send(t, a, b, "", { count: n, first: first, gap: o.gap, time: o.time });
    const back = t + o.time + .12;
    if (o.acks !== false) {
      this.on_send(back, b, a, "ACK", { kind: "ack", count: n, gap: o.gap, time: o.time, h: 42 });
      if (this.win && o.grow) for (let k = 0; k < n; k++) this.win.n.set(back + o.time + k * o.gap, start + k + 1);
      if (this.win) for (let k = 0; k < n; k++) this.win.acked.push(back + o.time + k * o.gap);
    }
  }
  on_rule(t, text) { this.rules.push([t, text]); }
  // chart n: the curve grows to point n (in `length` seconds); chart hide / show
  on_chart(t, upto, length) {
    if (upto === "hide" || upto === "show") { this.chart.show.set(t, upto === "show" ? 1 : 0); return; }
    const g = this.chart.grow; g.push({ t: t, len: length || .5, from: g.length ? g[g.length - 1].to : 0, to: upto });
  }
  on_threshold(t, v) { this.chart.line.set(t, v); }
  on_event(t, round, text, kind, length) { this.chart.marks.forEach(function (m) { if (m.round === round && m.end > t + .25) m.end = t + .25; }); if (text) this.chart.marks.push({ t: t, round: round, text: text, kind: kind || "bad", end: length ? t + length : 1e9 }); }
  // phase from to name: a coloured part of the chart.    slots n: empty places for segments in the pipe
  on_phase(t, from, to, text, color) { this.chart.phases.push({ t: t, from: from, to: to, text: text, color: color || (this.chart.phases.length % 2 ? "violet" : "good") }); }
  on_slots(t, n) { this.slots.set(t, n); }
  // inset dup | timeout | "": a small window in the chart with what the sender sees after a loss
  on_inset(t, kind) { this.chart.insets.push([t, kind || ""]); }
  free() { return this.chart ? (this.order.length ? [1610, 700] : [1610, 390]) : [1560, 300]; }

  where(name, t) {
    if (this.nodes[name]) { const n = this.nodes[name], s = n.size, named = n.label && n.icon !== "cloud", w = named ? Math.max(s, Math.min(270, String(n.label).length * 16.5) + 8) : s; return [n.x - w / 2, n.y - s / 2, w, named ? s * (n.icon === "router" || n.icon === "switch" ? 1 : 1.12) + 30 : s]; }      // with its name
    if (name === "slot" && this.pipe) { const e = this.ends(this.nodes[this.pipe.a], this.nodes[this.pipe.b]); return [e[0][0] + 70, e[0][1] - 25, 108, 50]; }
    if (name === "window" && this.win) return [130, 176, 330, 84];
    if (name === "chart" && this.chart) { const g = this.plot(); return [g.x - 40, g.y(g.top) - 62, g.w + 60, g.h + 96]; }
    if (name === "threshold" && this.chart) { const g = this.plot(); return [g.x, g.y(this.chart.line.at(t)) - 14, g.w, 28]; }
    if (/^round \d+$/.test(name) && this.chart) { const g = this.plot(), r = +name.slice(6); return [g.px(r) - 30, g.y(this.chart.v.values[r - 1]) - 30, 60, 60]; }
    if (this.tables[name.replace(/^table /, "")]) { const b = this.tableBox(name.replace(/^table /, "")); return b; }
    return null;
  }
  at(n, link, side) { return [n.x, n.y]; }
  ends(a, b, lane) {                                     // where a link leaves its two devices
    const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, ra = a.size * (a.icon === "router" ? .5 : .56), rb = b.size * (b.icon === "router" ? .5 : .56), off = (lane || 0) * (this.pipe ? 24 : 0);
    return [[a.x + dx / d * ra, a.y + dy / d * ra + off], [b.x - dx / d * rb, b.y - dy / d * rb + off]];
  }

  draw(p, t) {
    const self = this;
    if (this.pipe) this.drawPipe(p, t);
    else this.links.forEach(function (l) {
      const a = self.nodes[l.a], b = self.nodes[l.b], v = Math.min(a.show.at(t), b.show.at(t)); if (v <= 0) return;
      const e = self.ends(a, b), on = l.on.at(t), cut = l.cut.at(t);
      p.line(e, { color: cut > .5 ? "bad" : on > .5 ? "accent" : "line", width: l.wide + on * 3, alpha: v * (1 - cut * .4), dash: cut > .5 ? [14, 14] : null });
      const mx = (e[0][0] + e[1][0]) / 2, my = (e[0][1] + e[1][1]) / 2;
      if (l.label) { const flat = Math.abs(e[1][1] - e[0][1]) < 60; if (flat) p.text(l.label, mx, my - 26, { size: 28, color: "muted", alpha: v }); else { const w = p.width(l.label, 28, 550) + 18; p.box(mx - w / 2, my - 19 * p.big, w, 38 * p.big, { fill: "bg0", line: null, radius: 8, alpha: v, plain: true }); p.text(l.label, mx, my, { size: 28, color: "muted", alpha: v }); } }      // on a sloping line, the words get a place of their own
      const c0 = l.label ? .24 : Math.abs(e[1][0] - e[0][0]) < 40 ? .8 : .5; if (cut > 0) p.cross(between(e[0][0], e[1][0], c0), between(e[0][1], e[1][1], c0), 24, cut);      // beside the words of the link
    });
    this.flights.forEach(function (f) { self.drawFlight(p, t, f); });
    this.order.forEach(function (id) { self.drawNode(p, t, self.nodes[id]); });
    this.drops.forEach(function (d) {
      const q = since(t, d.t, 1.1), n = self.nodes[d.id]; if (q <= 0 || t > d.t + 2.2) return;
      const y = n.y + n.size * .3 + 150 * q * q, x = n.x + 40 * q, a = 1 - since(t, d.t + 1.5, .6);
      p.chip(d.label || " ", x, y, { kind: "bad", h: 48, turn: q * .7, alpha: a }); p.cross(x + 56, y, 17, since(t, d.t + .35, .35));
    });
    Object.keys(this.tables).forEach(function (id) { self.drawTable(p, t, id); });
    if (this.win) this.drawWindow(p, t);
    if (this.chart) this.drawChart(p, t);
    this.rules.forEach(function (r, i) {
      const next = self.rules[i + 1], q = easeOut(since(t, r[0], .4)) * (next ? 1 - since(t, next[0], .25) : 1); if (q <= 0) return;
      const w = p.width(r[1], 36, 650) + 60, at = self.corner(w, self.words(p)), x = at[0], y = at[1] - (1 - q) * 14; p.box(x, y, w, 76, { alpha: q, lift: true }); p.text(r[1], x + w / 2, y + 39, { size: 36, weight: 650, alpha: q, max: w - 40 });
    });
  }
  // The place that a device needs, with its name and its queue: [x, y, w, h]
  room(n) { const r = this.where(n.id), up = n.room ? 118 : 0; return [r[0], r[1] - up, r[2], r[3] + up]; }
  hits(x, y, w, h, but) { const self = this; return this.order.reduce(function (sum, id) { if (id === but) return sum; const r = self.room(self.nodes[id]), a = Math.min(x + w, r[0] + r[2]) - Math.max(x, r[0]), b = Math.min(y + h, r[1] + r[3]) - Math.max(y, r[1]); return a > 4 && b > 4 ? sum + a * b : sum; }, 0); }
  // Where the rule stands: in the corner, or, when a device is there, where it covers nothing
  corner(w, others) {
    const self = this; let best = [1770 - w, 176], low = this.chart ? 0 : 1e9;
    if (low) [[1770 - w, 176], [1770 - w, 112], [960 - w / 2, 176], [960 - w / 2, 112], [150, 176], [1770 - w, 790], [960 - w / 2, 790], [150, 790]].forEach(function (c, i) { const h = self.hits(c[0] - 8, c[1] - 8, w + 16, 92) + self.covers(c[0] - 8, c[1] - 8, w + 16, 92, others) + i; if (h < low) { low = h; best = c; } });
    return best;
  }
  // The places of the words on the links: [x, y, w, h]
  words(p) {
    const self = this;
    return this.links.filter(function (l) { return l.label; }).map(function (l) { const e = self.ends(self.nodes[l.a], self.nodes[l.b]), w = p.width(l.label, 28, 550) + 18, flat = Math.abs(e[1][1] - e[0][1]) < 60; return [(e[0][0] + e[1][0]) / 2 - w / 2, (e[0][1] + e[1][1]) / 2 - (flat ? 45 : 19), w, 38]; });
  }
  // How much of a box lies on others
  covers(x, y, w, h, others) { return others.reduce(function (sum, o) { const a = Math.min(x + w, o[0] + o[2]) - Math.max(x, o[0]), b = Math.min(y + h, o[1] + o[3]) - Math.max(y, o[1]); return a > 4 && b > 4 ? sum + a * b : sum; }, 0); }
  // The place of every note, worked out once: it also keeps away from the tables, and from the notes that stand there at the same time
  places(p) {
    if (this.placed && this.placed.big === p.big) return;
    const self = this, notes = this.notes.slice().sort(function (a, b) { return a.t - b.t; }); this.placed = { big: p.big };
    notes.forEach(function (n, i) { const next = notes.slice(i + 1).find(function (m) { return m.id === n.id; }); n.end = next ? next.t : 1e9; n.at = null; });
    notes.forEach(function (n) {
      if (!n.text || !self.nodes[n.id]) return;
      n.w = Math.min(430, p.width(n.text, 30, 600) + 48);
      const others = notes.filter(function (m) { return m !== n && m.at && m.t < n.end && n.t < m.end; }).map(function (m) { return [m.at[0] - m.w / 2 - 6, m.at[1] - 34, m.w + 12, 68]; });
      Object.keys(self.tables).forEach(function (id) { others.push(self.tableBox(id)); });
      n.at = self.beside(self.nodes[n.id], n.w, others.concat(self.words(p)));
    });
  }
  // The middle of a note: above its device, or, when it would cover another one, below or beside it
  beside(n, w, others) {
    const x = Math.max(74 + w / 2, Math.min(W - 74 - w / 2, n.x)), above = n.y - n.size * .5 - (n.room ? 150 : 34) - 29, r = this.where(n.id), self = this;
    let best = [x, above], low = 1e9;
    [[x, above], [x, r[1] + r[3] + 38], [r[0] + r[2] + w / 2 + 14, n.y], [r[0] - w / 2 - 14, n.y]].forEach(function (c, i) { const out = c[0] - w / 2 < 60 || c[0] + w / 2 > W - 60 || c[1] > 850 || c[1] < 176 ? 1e6 : 0, h = self.hits(c[0] - w / 2, c[1] - 30, w, 60, i ? "" : n.id) + self.covers(c[0] - w / 2, c[1] - 30, w, 60, others) + out + i; if (h < low) { low = h; best = c; } });
    return best;
  }
  drawNode(p, t, n) {
    const v = n.show.at(t); if (v <= .01) return;
    const on = n.on.at(t), z = .8 + .2 * easeOut(v) + on * .04;
    if (n.icon !== "none") p.icon(n.icon, n.x, n.y, n.size, { on: on > .5, scale: z, alpha: v });      // "none": only its name
    const inside = n.icon === "cloud" || n.icon === "none"; if (n.label) p.text(n.label, n.x, n.y + (inside ? 0 : n.size * (n.icon === "router" || n.icon === "switch" ? .5 : .62)) + (inside ? 4 : 14), { size: 30, weight: 650, alpha: v, max: 270, halo: n.icon === "cloud" ? null : p.look.bg[0] });
    if (n.room) {                                           // its queue: boxes above it
      const k = n.queue.at(t), w = 34, x0 = n.x - n.room * (w + 5) / 2, y0 = n.y - n.size * .5 - 66;
      p.box(x0 - 9, y0 - 9, n.room * (w + 5) + 13, 56, { radius: 8, alpha: v, plain: true });
      for (let i = 0; i < n.room; i++) { const q = clamp(k - i); if (q > 0) p.box(x0 + i * (w + 5), y0 + (1 - q) * -20, w, 38, { radius: 5, fill: k > n.room - .5 ? "bad" : "accent", line: null, alpha: q * v, plain: true }); }
      p.text("queue", n.x, y0 - 28, { size: 24, color: "muted", alpha: v });
    }
    let note = null; this.notes.forEach(function (x) { if (x.id === n.id && t >= x.t) note = x; });
    if (note && note.text) {
      this.places(p); const q = spring(since(t, note.t, .5)), w = note.w, at = note.at;
      p.c.save(); p.c.translate(at[0], at[1]); p.c.scale(q, q);
      p.box(-w / 2, -30, w, 60, { fill: NOTE[note.kind] || "panel", line: NOTE[note.kind] ? null : "accent", lift: true }); p.text(note.text, 0, 1, { size: 30, max: w - 30, color: NOTE[note.kind] ? "on" : "text" }); p.c.restore();
    }
  }
  drawFlight(p, t, f) {
    const q = (t - f.t) / f.time; if (q < 0 || q > 1.0001 && !f.lose) return;
    const hops = f.way.length - 1, at = Math.min(q, f.lose ? f.lose : 1) * hops, k = Math.min(hops - 1, Math.floor(at)), part = ease(at - k) * .5 + (at - k) * .5;
    const e = this.ends(this.nodes[f.way[k]], this.nodes[f.way[k + 1]], f.lane), x = between(e[0][0], e[1][0], part), y = between(e[0][1], e[1][1], part);
    if (f.lose && q >= f.lose) {
      const g = t - (f.t + f.lose * f.time), a = 1 - since(g, 1.1, .5); if (a <= 0) return;
      p.chip(f.label, x, y + 60 * Math.min(1, g) * Math.min(1, g), { kind: "bad", h: f.h, turn: Math.min(1, g) * .5, alpha: a }); p.cross(x, y - 6, 26, g / .35, "bad"); return;
    }
    const a = Math.min(1, q * 12, (1 - q) * 12 + .2);
    if (this.pipe) { const d = Math.sign(e[1][0] - e[0][0]); for (let i = 1; i < 5; i++) p.box(x - d * (i * 15 + 22) - 8, y - f.h * .2, 16, f.h * .4, { fill: f.kind === "ack" ? "good" : "accent", line: null, alpha: a * (.32 - i * .06), radius: 5, plain: true }); }
    p.chip(f.label, x, y, { kind: f.kind, h: f.h, alpha: a });
  }
  drawPipe(p, t) {
    const a = this.nodes[this.pipe.a], b = this.nodes[this.pipe.b], e = this.ends(a, b), v = Math.min(a.show.at(t), b.show.at(t));
    p.box(e[0][0] - 4, e[0][1] - 62, e[1][0] - e[0][0] + 8, 124, { radius: 62, fill: "soft", line: "line", alpha: v });
    const n = this.slots.at(t), room = Math.max(4, Math.ceil(n)), w = 108, x0 = e[0][0] + 70, step = (e[1][0] - e[0][0] - 140 - w) / (room - 1);
    for (let i = 0; i < Math.ceil(n); i++) { const q = easeOut(clamp(n - i)); p.box(x0 + i * step - (1 - q) * 60, e[0][1] - 25, w, 50, { radius: 10, fill: null, line: "accent", width: 3.5, dash: [11, 8], alpha: v * q, plain: true }); }
  }
  drawWindow(p, t) {
    const n = this.win.n.at(t), whole = Math.round(n), used = this.win.sent.filter(function (x) { return x <= t; }).length - this.win.acked.filter(function (x) { return x <= t; }).length;
    p.text("cwnd", 130, 196, { size: 30, weight: 700, color: "muted", align: "left" }); p.text(String(whole), 238, 194, { size: 58, weight: 850, align: "left", color: "accent" }); p.text("MSS", 244 + p.width(String(whole), 58, 850), 204, { size: 26, color: "muted", align: "left" });
    const x0 = 130, y0 = 238, w = Math.min(50, 1100 / Math.max(1, whole) - 8);
    for (let i = 0; i < Math.ceil(n); i++) {
      const q = clamp(n - i), full = i < used;
      p.box(x0 + i * (w + 8), y0 + (1 - q) * 12, w, 38, { radius: 8, alpha: q, fill: full ? "accent" : null, line: "accent", width: 2.5, dash: full ? null : [7, 6], plain: true });
    }
  }
  plot() {
    const v = this.chart.v, n = v.values.length, top = v.top || Math.max.apply(null, v.values.concat([v.threshold || 0])) * 1.12, x = 210, y = 668, w = v.wide || 1140, big = !this.order.length, h = big ? 600 : 232;
    if (big) return { x: 210, w: w, h: h, n: n, top: top, px: function (r) { return 210 + (r - .5) / n * w; }, y: function (k) { return 860 - k / top * h; } };
    return { x: x, w: w, h: h, n: n, top: top, px: function (r) { return x + (n === 1 ? .5 : (r - .5) / n) * w; }, y: function (k) { return y + h - k / top * h; } };
  }
  drawChart(p, t) {
    const c = this.chart, g = this.plot(), v = c.show.at(t), self = this; if (v <= 0) return;
    let upto = 0; c.grow.forEach(function (s) { if (t >= s.t) upto = between(s.from, s.to, s.len > .6 ? since(t, s.t, s.len) : ease(since(t, s.t, s.len))); });
    p.c.save(); p.c.globalAlpha *= v;
    p.text(c.v.title || "cwnd in each round trip", g.x, g.y(g.top) - 36, { size: 27, color: "muted", align: "left" });
    const ticks = Math.min(4, Math.floor(g.top)), nice = [1, 2, 5, 10, 20, 25, 50, 100, 200].find(function (k) { return g.top / k <= 5; }), by = c.v.labels || g.top > 30 ? nice : Math.max(1, Math.round(g.top / 4));
    for (let k = 0; k <= g.top; k += by) { p.line([[g.x, g.y(k)], [g.x + g.w, g.y(k)]], { width: 2, alpha: .6, plain: true }); p.text(k, g.x - 18, g.y(k), { size: 24, color: "muted", align: "right" }); }
    const each = g.n > 12 ? 2 : 1;
    for (let r = 1; r <= g.n; r += each) p.text(c.v.labels ? c.v.labels[r - 1] : r, g.px(r), g.y(0) + 28, { size: c.v.labels ? 30 : 24, weight: c.v.labels ? 700 : 500, color: "muted", max: g.w / g.n * each - 8 });
    p.text(c.v.unit === undefined ? "round trips" : c.v.unit, g.x + g.w + 26, g.y(0) + 28, { size: 24, color: "muted", align: "left" });
    c.phases.forEach(function (f) {                      // it opens from left to right, its name stands where the curve is not
      const q = ease(since(t, f.t, .8)); if (q <= 0) return; const a = g.px(f.from), b = a + (g.px(f.to) - a) * q, low = Math.min.apply(null, c.v.values.slice(f.from - 1, f.to));
      p.c.save(); p.c.globalAlpha *= p.look.finish === "neon" ? .2 : .13; p.c.fillStyle = p.color(f.color); p.c.fillRect(a, g.y(g.top), b - a, g.h); p.c.restore();
      p.text(f.text, (a + b) / 2, low > g.top * .25 ? g.y(0) - 30 : g.y(g.top) + 32, { size: 27, weight: 700, color: f.color, alpha: since(t, f.t + .35, .5), max: g.px(f.to) - a - 12 });
    });
    const th = c.line.at(t);
    if (th > 0) { p.line([[g.x, g.y(th)], [g.x + g.w, g.y(th)]], { color: "warn", width: 4, dash: [16, 12] }); p.text("ssthresh = " + Math.round(th), g.x + g.w + 16, g.y(th), { size: 27, weight: 700, color: "warn", align: "left" }); }
    const val = function (r) { const a = Math.floor(r), q = r - a, x = c.v.values; return a >= x.length ? x[x.length - 1] : a < 1 ? x[0] * q : between(x[a - 1], x[Math.min(a, x.length - 1)], q); };
    const also = c.v.also;                                // a second curve: { values, name }, and "name" for the first one
    if (also && upto >= 1) {
      const n = Math.floor(upto), pts = also.values.slice(0, n).map(function (x, i) { return [g.px(i + 1), g.y(x)]; });
      if (pts.length > 1) p.line(pts, { color: "warn", width: 4, alpha: .75 });
      pts.forEach(function (q) { p.box(q[0] - 7, q[1] - 7, 14, 14, { radius: 7, fill: "warn", line: null, plain: true }); });
      [[c.v.name, "accent"], [also.name, "warn"]].forEach(function (x, i) {      // the names, in the corner
        p.box(g.x + g.w - 300, g.y(0) - 98 + i * 44, 24, 24, { radius: 12, fill: x[1], line: null, plain: true }); p.text(x[0], g.x + g.w - 262, g.y(0) - 85 + i * 44, { size: 28, weight: 700, color: "text", align: "left" });
      });
    }
    if (c.bars) for (let r = 1; r <= Math.ceil(upto); r++) { const q = easeOut(clamp(upto - r + 1)), h = (g.y(0) - g.y(c.v.values[r - 1])) * q, w = Math.min(84, g.w / g.n * .6); p.box(g.px(r) - w / 2, g.y(0) - h, w, h, { fill: "accent", line: null, radius: 8 }); p.text(c.v.values[r - 1], g.px(r), g.y(0) - h - 26, { size: 32, weight: 750, alpha: q }); }
    else if (upto >= 1) {
      const pts = []; for (let r = 1; r <= Math.floor(upto); r++) pts.push([g.px(r), g.y(c.v.values[r - 1])]);
      if (upto > Math.floor(upto) && upto < g.n) pts.push([g.px(upto), g.y(val(upto))]);
      if (pts.length > 1) p.line(pts, { color: "accent", width: 7 });
      for (let r = 1; r <= Math.floor(upto); r++) { const b = c.marks.some(function (m) { return m.round === r && m.kind === "bad" && t >= m.t; }); p.box(g.px(r) - 10, g.y(c.v.values[r - 1]) - 10, 20, 20, { radius: 10, fill: b ? "bad" : "accent", line: "bg0", width: 3, plain: true }); }
      const e = Math.floor(upto); if (!also) p.text(c.v.values[e - 1], g.px(e), g.y(c.v.values[e - 1]) - 32, { size: 34, weight: 800 });
    }
    c.marks.forEach(function (m) { const q = spring(since(t, m.t, .5)) * (1 - ease(since(t, m.end - .25, .25))); if (q <= 0) return; const x = g.px(m.round), y = g.y(c.v.values[m.round - 1]) - 96; p.c.save(); p.c.translate(x, y); p.c.scale(q, q); const w = p.width(m.text, 27, 700) + 36; p.box(-w / 2, -26, w, 52, { fill: m.kind, line: null }); p.text(m.text, 0, 1, { size: 27, weight: 700, color: "on" }); p.c.restore(); });
    this.drawInset(p, t, g);
    p.c.restore();
  }
  drawInset(p, t, g) {
    const all = this.chart.insets, k = all.filter(function (x) { return t >= x[0]; }).length - 1; if (k < 0) return;
    const next = all[k + 1], now = all[k][1] ? all[k] : null, u = t - all[k][0];
    if (!now) { const old = all[k - 1]; if (!old || !old[1] || u > .4) return; return this.insetBox(p, t, old, 1 - ease(u / .4)); }
    this.insetBox(p, t, now, k && all[k - 1][1] ? 1 : easeOut(since(t, now[0], .45)), next);
  }
  insetBox(p, t, inset, q) {
    const c = p.c, x = 850, y = 588, w = 560, h = 250, u = t - inset[0], dup = inset[1] === "dup", a = x + 104, b = x + w - 104, says = ["100", "120", "135", "141"];
    c.save(); c.globalAlpha *= q; c.translate(0, (1 - q) * 18); p.box(x, y, w, h, { lift: true, radius: 18 });
    p.icon("laptop", x + 54, y + 92, 74, {}); p.icon("server", x + w - 54, y + 92, 68, {});
    p.line([[a, y + 66], [b, y + 66]], { width: 3, alpha: .5 }); p.line([[a, y + 134], [b, y + 134]], { width: 3, alpha: .5 });
    says.forEach(function (name, i) {                      // the segments go right: with "dup" only the first is lost, with "timeout" all are
      const s = .35 + i * .42, v = (u - s) / 1.5, lost = !dup || i === 0, stop = dup ? (lost ? .3 : 1) : .12 + i * .25; if (v <= 0) return;
      const at = Math.min(v, stop), px = between(a, b, at), hit = u - s - stop * 1.5, gone = lost ? 1 - since(hit, dup ? .5 : 1.5, .5) : 1 - since(v, .94, .06), fall = lost && hit > 0 && dup ? 40 * Math.min(1, hit * 1.4) : 0; if (gone <= 0) return;
      p.chip(name, px, y + 66 + fall, { h: 42, kind: lost && hit >= 0 ? "bad" : "", alpha: gone * Math.min(1, v * 8) }); if (lost && hit >= 0) p.cross(px, y + 66 + fall, 20, hit * 5);
    });
    if (dup) {
      let n = 0; for (let i = 1; i < 4; i++) { const s = .35 + i * .42 + 1.6, v = (u - s) / 1.4; if (v >= 1) n++; if (v > 0 && v < 1) p.chip("ACK 100", between(b, a, v), y + 134, { h: 42, kind: "ack", alpha: Math.min(1, v * 8, (1 - v) * 8) }); }
      p.text(["segment 100 gets lost", "ACK 100: send me 100", "ACK 100 again", "three times ACK 100"][n], x + w / 2, y + 208, { size: 28, weight: 700, max: w - 40, color: n === 3 ? "warn" : "text" });
    } else {
      const turn = clamp((u - .2) / 2.3); p.clock(x + w / 2, y + 134, 30, turn, turn >= 1 ? "bad" : "warn"); p.text(turn >= 1 ? "no ACK at all: timeout" : "waiting for an ACK", x + w / 2, y + 208, { size: 28, weight: 700, max: w - 40, color: turn >= 1 ? "bad" : "text" });
    }
    c.restore();
  }
  tableBox(id) {
    const T = this.tables[id], n = this.nodes[id], h = 96 + T.rows.length * 52, below = n.y < 520;
    T.cols = T.cols || T.head.map(function (x, i) { return Math.max(150, 20.5 * Math.max.apply(null, [String(x).length * .8].concat(T.rows.map(function (r) { return String(r.cells[i]).length; }))) + 44); });      // each column as wide as its longest word
    const w = Math.max(T.cols.reduce(function (a, b) { return a + b; }, 0), T.title.length * 17 + 40);
    return [Math.max(100, Math.min(1780 - w, n.x - w / 2)), below ? n.y + n.size * .5 + 70 : n.y - n.size * .5 - 40 - h, w, h];
  }
  drawTable(p, t, id) {
    const T = this.tables[id], q = easeOut(since(t, T.t, .5)); if (q <= 0) return;
    const b = this.tableBox(id), sum = T.cols.reduce(function (x, y) { return x + y; }, 0), wide = T.cols.map(function (c) { return c * b[2] / sum; }), mid = wide.map(function (c, i) { return b[0] + wide.slice(0, i).reduce(function (x, y) { return x + y; }, 0) + c / 2; }), shown = T.rows.filter(function (r) { return t >= r.t; }).length;
    p.box(b[0], b[1], b[2], 96 + Math.max(1, shown) * 52, { alpha: q, lift: true });
    p.text(T.title, b[0] + b[2] / 2, b[1] + 26, { size: 27, weight: 700, alpha: q, max: b[2] - 24 });
    T.head.forEach(function (h, i) { p.text(h, mid[i], b[1] + 66, { size: 24, color: "muted", alpha: q, max: wide[i] - 16 }); });
    let mark = -1; T.mark.forEach(function (m) { if (t >= m[0]) mark = m[1]; });
    T.rows.forEach(function (r, k) { const a = easeOut(since(t, r.t, .4)); if (a <= 0) return; const y = b[1] + 114 + k * 52; if (k === mark) p.box(b[0] + 8, y - 24, b[2] - 16, 48, { fill: "soft", line: "warn", radius: 8, plain: true }); r.cells.forEach(function (c, i) { p.text(c, mid[i] - (1 - a) * 30, y, { size: 29, weight: 650, alpha: a * q, max: wide[i] - 16 }); }); });
  }
}
STAGES.network = NetworkStage;
