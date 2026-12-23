// The Packet stage: a message goes down the layers of a device, gets a header at each one, crosses
// the devices of its path and is unpacked on the other side. Below, the packet as it is now, large.
// setup: { devices: [{ id, icon, label, layers: ["application", ..., "physical"] }], message: "GET /index.html" }
"use strict";

const LAYER_COLOR = { application: "accent", transport: "good", network: "warn", link: "violet", physical: "muted" };

class PacketStage {
  constructor(setup, look) {
    this.setup = setup; this.look = look; const n = setup.devices.length, self = this;
    this.base = 676; this.lh = 62; this.lw = Math.min(250, 1400 / n - 60);
    this.dev = setup.devices.map(function (d, i) { return { id: d.id, icon: d.icon, label: d.label || d.id, layers: d.layers, x: 260 + (n === 1 ? 600 : i * (1330 / (n - 1))) }; });
    const at = setup.start || [this.dev[0].id, this.dev[0].layers[0]];
    this.pos = [[-1e9, this.place(at[0], at[1])]]; this.here = at; this.heads = []; this.names = []; this.reads = []; this.lit = []; this.notes = []; this.asks = []; this.covers = []; this.shown = new Track(setup.hidden ? 0 : 1, .4); this.body = new Track(setup.message || "message", .3);
  }
  device(id) { const d = this.dev.find(function (x) { return x.id === id; }); if (!d) throw new Error('there is no device "' + id + '"'); return d; }
  place(id, layer) { const d = this.device(id), k = d.layers.indexOf(layer); if (k < 0) throw new Error(id + " has no " + layer + " layer"); return [d.x, this.base - (d.layers.length - 1 - k) * this.lh - this.lh / 2]; }
  on_show(t) { this.shown.set(t, 1); }
  // go device layer: down or up inside the device, or along the wire to the next one
  on_go(t, id, layer, time) {
    const to = this.place(id, layer), from = this.pos[this.pos.length - 1][1], way = [];
    if (id !== this.here[0]) { const y = this.base + 44; way.push([from[0], y], [to[0], y]); }
    way.push(to);
    let a = from, total = 0; const legs = way.map(function (b) { const d = Math.max(60, Math.hypot(b[0] - a[0], b[1] - a[1])); a = b; total += d; return [b, d]; });
    let u = t; const whole = time || Math.min(2.2, .5 + total / 900);
    const last = this.pos[this.pos.length - 1]; if (last.length > 2 && last[2] > t) u = last[2];
    legs.forEach(function (l) { const dt = whole * l[1] / total; this.pos.push([u, l[0], u + dt]); u += dt; }, this);
    this.lit.push([u - .1, id, layer]); this.here = [id, layer];
  }
  // stray: the packet tries its luck on the wire as it is, and gets stuck half way. home: back to where it was
  on_stray(t) {
    const from = this.place(this.here[0], this.here[1]), next = this.dev[this.dev.findIndex(function (d) { return d.id === this.here[0]; }, this) + 1], y = this.base + 44; if (!next) throw new Error("there is no device to go to");
    this.pos.push([t, [from[0], y], t + .7], [t + .7, [(from[0] + next.x) / 2, y], t + 1.7]);
  }
  on_home(t) { const to = this.place(this.here[0], this.here[1]); this.pos.push([t, [to[0], this.base + 44], t + .8], [t + .8, to, t + 1.4]); this.asks.push([t, ""]); }
  on_lost(t, text) { this.asks.push([t, text]); }          // a question over the packet that is stuck
  on_envelope(t, n) { this.covers.push([t, n || 1]); }     // empty envelopes around the message: what it still needs
  on_wrap(t, key, name, layer) { this.heads.push({ key: key, name: name || key, layer: layer || this.here[1], t: t, end: 1e9 }); }
  on_unwrap(t) { const h = this.heads.filter(function (x) { return x.end > 1e8; }).pop(); if (!h) throw new Error("there is no header to take off"); h.end = t; }
  on_name(t, text) { this.names.push([t, text]); }
  on_read(t, key, length) { this.reads.push([t, t + (length || 2.2), key]); }
  on_note(t, id, text) { this.notes.push([t, id, text || ""]); }
  free() { return [960, 420]; }
  now(t) { return this.heads.filter(function (h) { return t >= h.t && t < h.end + .35; }); }
  spot(t) { let p = this.pos[0][1]; for (let i = 1; i < this.pos.length; i++) { const k = this.pos[i]; if (t < k[0]) break; const a = this.pos[i - 1][1], q = ease(clamp((t - k[0]) / (k[2] - k[0]))); p = [between(a[0], k[1][0], q), between(a[1], k[1][1], q)]; } return p; }
  where(name, t) {
    const d = this.dev.find(function (x) { return x.id === name; }); if (d) return [d.x - 60, this.base - d.layers.length * this.lh - 122, 120, 96];
    if (name === "packet") { const b = this.big(t), e = b[b.length - 1]; return [b[0].x, 796, e.x + e.w - b[0].x, 88]; }
    const h = this.big(t).find(function (x) { return x.key === name; }); if (h) return [h.x, 794, h.w, 92];
    const m = /^(\S+) (\w+)$/.exec(name); if (m) { const p = this.place(m[1], m[2]); return [p[0] - this.lw / 2, p[1] - this.lh / 2, this.lw, this.lh]; }
    return null;
  }
  big(t) {                                                // the pieces of the large packet, outermost first
    const list = this.now(t).slice().reverse(), out = []; let total = 0; const self = this;
    list.forEach(function (h) { const q = easeOut(since(t, h.t, .45)) * (1 - ease(since(t, h.end, .35))); out.push({ key: h.key, name: h.name, layer: h.layer, w: 196 * q, q: q }); total += 196 * q; });
    out.push({ key: "message", name: this.body.at(t), layer: "application", w: 400, q: 1, body: true }); total += 400;
    let x = 900 - total / 2; out.forEach(function (o) { o.x = x; x += o.w; }); return out;
  }
  draw(p, t) {
    const self = this, c = p.c, lit = this.lit.filter(function (l) { return t >= l[0]; }).pop() || [0].concat(this.setup.start || [this.dev[0].id, this.dev[0].layers[0]]), wire = this.base + 44;
    p.line([[this.dev[0].x, wire], [this.dev[this.dev.length - 1].x, wire]], { width: 7 });
    this.dev.forEach(function (d) {
      const n = d.layers.length, top = self.base - n * self.lh;
      p.line([[d.x, self.base], [d.x, wire]], { width: 7 });
      p.icon(d.icon, d.x, top - 74, 96, { on: lit[1] === d.id }); p.text(d.label, d.x, top - 142, { size: 30, weight: 700, max: 300 });
      d.layers.forEach(function (l, k) { const on = lit[1] === d.id && lit[2] === l, y = top + k * self.lh; p.box(d.x - self.lw / 2, y + 3, self.lw, self.lh - 6, { fill: on ? "soft" : "panel", line: on ? LAYER_COLOR[l] || "accent" : "panelLine", width: on ? 5 : 2.5, radius: 10 }); p.text(l, d.x - self.lw / 2 + 18, y + self.lh / 2 + 1, { size: 26, weight: 650, align: "left", color: on ? "text" : "muted", max: self.lw - 34 }); });
      const note = self.notes.filter(function (x) { return x[1] === d.id && t >= x[0]; }).pop();
      if (note && note[2]) { const q = spring(since(t, note[0], .5)), w = Math.min(400, p.width(note[2], 28, 650) + 40); c.save(); c.translate(d.x, top - 202); c.scale(q, q); p.box(-w / 2, -28, w, 56, { lift: true, line: "accent" }); p.text(note[2], 0, 1, { size: 28, weight: 650, max: w - 24 }); c.restore(); }
    });
    // the small packet on its way
    const v = this.shown.at(t), at = this.spot(t), heads = this.now(t).slice().reverse(), u = 20; let w = 34 + heads.length * u, x = at[0] + this.lw / 2 - w - 12; if (v > 0) {
      c.save(); c.globalAlpha *= v; p.box(x - 5, at[1] - 21, w + 10, 42, { fill: "bg0", line: "text", width: 3, radius: 8, plain: true });
      heads.forEach(function (h) { p.box(x, at[1] - 16, u - 3, 32, { fill: LAYER_COLOR[h.layer] || "warn", line: null, radius: 3, plain: true }); x += u; }); p.box(x, at[1] - 16, 34, 32, { fill: "accent", line: null, radius: 3, plain: true }); c.restore();
      // the large one
      const pieces = this.big(t), left = pieces[0].x, right = pieces[pieces.length - 1].x + pieces[pieces.length - 1].w, name = this.names.filter(function (n) { return t >= n[0]; }).pop(), read = this.reads.filter(function (r) { return t >= r[0] && t < r[1]; }).pop();
      const ask = this.asks.filter(function (a) { return t >= a[0]; }).pop();
      if (ask && ask[1]) { const q = spring(since(t, ask[0], .5)), aw = p.width(ask[1], 34, 700) + 56, mx = at[0] + this.lw / 2 - 12 - (34 + heads.length * u) / 2; c.save(); c.translate(mx, at[1] - 84); c.scale(q, q); p.box(-aw / 2, -34, aw, 68, { lift: true, line: "warn", width: 4, radius: 18 }); p.text(ask[1], 0, 2, { size: 34, weight: 700, max: aw - 30 }); c.restore(); }
      this.covers.forEach(function (e, k) {
        const wrapped = self.heads.length ? self.heads[0].t : 1e9; if (t < e[0] || t > wrapped + .4) return;
        for (let i = 0; i < e[1]; i++) { const past = k ? self.covers[k - 1][1] : 0; if (i < past) continue; const q = easeOut(since(t, e[0] + (i - past) * .45, .5)) * (1 - ease(since(t, wrapped, .4))), g = 22 + i * 17; if (q <= 0) continue; c.save(); c.globalAlpha *= q; c.setLineDash([16, 11]); c.lineWidth = 4; c.strokeStyle = p.color(["good", "warn", "violet"][i % 3]); roundBox(c, left - 10 - g * q, 794 - g * q, right - left + 20 + 2 * g * q, 92 + 2 * g * q, 18 + g * .6); c.stroke(); c.restore(); }
      });
      c.save(); c.globalAlpha *= v;
      if (name) { const q = easeOut(since(t, name[0], .4)); p.text(name[1], (left + right) / 2, 768 - (1 - q) * 12, { size: 34, weight: 750, color: "accent", alpha: q }); }
      p.box(left - 10, 794, right - left + 20, 92, { fill: "panel", line: "line", lift: true, radius: 16 });
      pieces.forEach(function (o) {
        if (o.w < 4) return; const on = read && read[2] === o.key, neon = p.look.finish === "neon", col = LAYER_COLOR[o.layer] || "accent";
        c.save(); roundBox(c, o.x + 2, 802, o.w - 4, 76, 9); c.clip();
        p.box(o.x + 2, 802, o.w - 4, 76, { fill: neon ? fade(p.color(col), .22) : col, line: neon ? col : null, radius: 9, plain: true });
        p.text(o.name, o.x + o.w / 2, 841, { size: 27, weight: 700, color: neon ? "text" : "on", max: 176 + (o.body ? 200 : 0), alpha: o.q, lines: o.body ? 1 : 2 }); c.restore();
        if (on) p.ring([o.x + 10, 812, o.w - 20, 56], ease(since(t, read[0], .3)) * (1 - ease(since(t, read[1] - .3, .3))));
      });
      c.restore();
    }
  }
}
STAGES.packet = PacketStage;
