// The Board stage: boxes, arrows between them, and the fields of a header. For everything that has
// parts: layers, message formats, two ideas side by side, a family of protocols.
// setup: { boxes: [{ id, text, sub, x, y, w, h, kind, hidden }],            x and y: 0 to 1, the middle of the box
//          header: { bits: 32, rows: [[["version", 4], ["length", 16, "size of the whole datagram"]]] , y, high } }
// actions: move id x y, shift dx ids..., show ids..., hide ids..., light ids... (none = all), arrow a b label kind, send a b label kind, note id text kind, field name text
"use strict";

class BoardStage {
  constructor(setup, look) {
    this.setup = setup; this.look = look; const A = setup.area || [120, 170, 1680, 720], self = this; this.arrows = []; this.sends = []; this.notes = []; this.lights = []; this.told = [];
    this.boxes = (setup.boxes || []).map(function (b) { return Object.assign({}, b, { cx: A[0] + b.x * A[2], cy: A[1] + b.y * A[3], w: b.w || 300, h: b.h || 96, show: new Track(b.hidden ? 0 : 1, .45), px: new Track(A[0] + b.x * A[2], .7), py: new Track(A[1] + b.y * A[3], .7) }); }); this.area = A;
    const h = setup.header; this.fields = [];
    if (h) { const x = h.x || 210, w = h.w || 1500, high = h.high || 78, y = h.y || 210; h.rows.forEach(function (row, r) { let at = 0; row.forEach(function (f) { self.fields.push({ name: f[0], more: f[2] || "", x: x + w * at / h.bits, y: y + r * (high + 8), w: w * f[1] / h.bits, h: high, bits: f[1] }); at += f[1]; }); }); this.under = y + h.rows.length * (high + 8) + 58; }
  }
  box(id) { const b = this.boxes.find(function (x) { return x.id === id; }); if (!b) throw new Error('there is no box "' + id + '"'); return b; }
  on_show(t) { const self = this; [].slice.call(arguments, 1).forEach(function (id) { self.box(id).show.set(t, 1); }); }
  on_hide(t) { const self = this; [].slice.call(arguments, 1).forEach(function (id) { self.box(id).show.set(t, 0); }); }
  on_move(t, id, x, y) { const b = this.box(id); b.px.set(t, this.area[0] + x * this.area[2]); b.py.set(t, this.area[1] + y * this.area[3]); }
  on_shift(t, dx) { const self = this; [].slice.call(arguments, 2).forEach(function (id) { const b = self.box(id); b.px.set(t, b.px.at(1e9) + dx * self.area[2]); }); }      // to the side, for example a register
  place(t) { this.boxes.forEach(function (b) { b.cx = b.px.at(t); b.cy = b.py.at(t); }); }
  on_light(t) { const ids = [].slice.call(arguments, 1), self = this; ids.forEach(function (id) { if (!self.fields.some(function (f) { return f.name === id; })) self.box(id); }); this.lights.push([t, ids]); }
  on_arrow(t, a, b, label, kind) { this.arrows.push({ t: t, a: this.box(a), b: this.box(b), label: label || "", kind: kind || "accent" }); }
  on_send(t, a, b, label, kind) { this.sends.push({ t: t, a: this.box(a), b: this.box(b), label: label || "", kind: kind || "" }); }
  on_note(t, id, text, kind) { this.notes.push([t, this.box(id), text || "", kind || ""]); }
  on_field(t, name, text) { if (!this.fields.some(function (f) { return f.name === name; })) throw new Error('there is no field "' + name + '"'); this.told.push([t, name, text || ""]); this.lights.push([t, [name]]); }
  free() { return [960, 840]; }
  where(name, t) { if (t !== undefined) this.place(t); const b = this.boxes.find(function (x) { return x.id === name; }); if (b) return [b.cx - b.w / 2, b.cy - b.h / 2, b.w, b.h]; const f = this.fields.find(function (x) { return x.name === name; }); return f ? [f.x, f.y, f.w, f.h] : null; }
  // the largest letters with which a text fits into its box, wrapped
  fit(p, text, size, wide, high) { for (; size > 24; size -= 2) if (p.wrap(String(text), wide, size * p.big, 750, 3).length * size * p.big * 1.28 <= high) break; return size; }
  edge(a, b) { const dx = b.cx - a.cx, dy = b.cy - a.cy, s = Math.min((a.w / 2 + 12) / Math.max(1, Math.abs(dx)), (a.h / 2 + 12) / Math.max(1, Math.abs(dy))); return [a.cx + dx * s, a.cy + dy * s]; }
  draw(p, t) {
    this.place(t); const self = this, key = this.lights.filter(function (l) { return t >= l[0]; }).pop(), lit = key && key[1].length ? key[1] : null, q0 = key ? ease(since(t, key[0], .35)) : 0;
    const strong = function (id) { return lit ? lit.indexOf(id) >= 0 ? 1 : 1 - .62 * q0 : 1; };
    this.arrows.forEach(function (a) {
      const q = easeOut(since(t, a.t, .5)) * a.a.show.at(t) * a.b.show.at(t); if (q <= 0) return; const s = self.edge(a.a, a.b), e = self.edge(a.b, a.a), m = [between(s[0], e[0], q), between(s[1], e[1], q)];
      p.line([s, m], { color: a.kind, width: 6, arrow: 22, plain: true }); if (a.label) { const x = (s[0] + e[0]) / 2, y = (s[1] + e[1]) / 2, w = p.width(a.label, 28, 650) + 26; p.box(x - w / 2, y - 23, w, 46, { fill: "bg0", line: null, radius: 10, plain: true, alpha: q }); p.text(a.label, x, y + 1, { size: 28, weight: 650, alpha: q, max: 460 }); }
    });
    this.boxes.forEach(function (b) {
      const v = b.show.at(t); if (v <= .01) return; const on = lit && lit.indexOf(b.id) >= 0, a = v * strong(b.id), z = .85 + .15 * easeOut(v), c = p.c;
      c.save(); c.translate(b.cx, b.cy); c.scale(z, z); const col = b.kind, neon = p.look.finish === "neon";
      p.box(-b.w / 2, -b.h / 2, b.w, b.h, { fill: col && !neon ? col : on ? "soft" : "panel", line: col && !neon ? null : on ? "accent" : col || "panelLine", width: on ? 5 : 3, alpha: a, lift: true });
      const ink = col && !neon ? "on" : "text", size = b.sub ? b.size || 34 : self.fit(p, b.text, b.size || (b.h > 110 ? 40 : 34), b.w - 30, b.h - 8);
      p.text(b.text, 0, b.sub ? -b.h * .17 : 1, { size: size, weight: 750, color: ink, alpha: a, max: b.w - 30, lines: b.sub ? 1 : 3 }); if (b.sub) p.text(b.sub, 0, b.h * .22, { size: 26, weight: 550, color: col && !neon ? "on" : "muted", alpha: a, max: b.w - 26, lines: b.h > 130 ? 2 : 1 }); c.restore();
    });
    this.fields.forEach(function (f) {
      const on = lit && lit.indexOf(f.name) >= 0; p.box(f.x + 3, f.y, f.w - 6, f.h, { fill: on ? "accent" : "panel", line: on ? null : "panelLine", radius: 9, alpha: strong(f.name) }); p.text(f.name, f.x + f.w / 2, f.y + f.h / 2 + 1, { size: 29, weight: 700, max: f.w - 14, lines: f.w < 190 ? 2 : 1, color: on ? "on" : "text", alpha: strong(f.name) });
    });
    const say = this.told.filter(function (x) { return t >= x[0]; }).pop(); if (say && say[2] && key && key[1][0] === say[1]) { const q = easeOut(since(t, say[0], .4)), w = Math.min(1500, p.width(say[2], 34, 650) + 70); p.box(960 - w / 2, this.under - 40 + (1 - q) * 14, w, 80, { fill: "soft", line: "accent", alpha: q }); p.text(say[2], 960, this.under + 1 + (1 - q) * 14, { size: 34, weight: 650, alpha: q, max: w - 40 }); }
    this.sends.forEach(function (s) { const q = (t - s.t) / 1.2; if (q < 0 || q > 1) return; const a = self.edge(s.a, s.b), b = self.edge(s.b, s.a), e = ease(q); p.chip(s.label, between(a[0], b[0], e), between(a[1], b[1], e), { kind: s.kind, alpha: Math.min(1, q * 8, (1 - q) * 8) }); });
    this.notes.forEach(function (n, i) {
      const next = self.notes.slice(i + 1).find(function (x) { return x[1] === n[1]; }), q = spring(since(t, n[0], .5)); if (q <= 0 || !n[2] || next && t >= next[0]) return;
      const b = n[1], w = Math.min(560, p.width(n[2], 28, 650) + 40), x = Math.max(100 + w / 2, Math.min(1820 - w / 2, b.cx)), y = b.cy + b.h / 2 + 44; p.c.save(); p.c.translate(x, y); p.c.scale(q, q); p.box(-w / 2, -28, w, 56, { fill: NOTE[n[3]] || "panel", line: NOTE[n[3]] ? null : "accent", lift: true }); p.text(n[2], 0, 1, { size: 28, weight: 650, max: w - 24, color: NOTE[n[3]] ? "on" : "text" }); p.c.restore();
    });
  }
}
STAGES.board = BoardStage;
