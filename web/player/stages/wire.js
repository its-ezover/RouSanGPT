// Two stages where time and length are real.
//
// Wire: packets on links, as long as they really are. The front of a packet travels at the speed of
// the signal, its end leaves the sender when the last bit is pushed out. So transmission delay,
// propagation delay and store-and-forward can be seen.
// setup: { rows: [{ label, nodes: [["laptop", "A"], ["router", "R"], ["server", "B"]], trans: 1.6, prop: 1, packets: 1, says: ["8 ms", "5 ms"] }], unit: { per: 5, name: "ms" } }
//        trans may be a list: one time for each link.          actions: go row, say row text
//
// Bus: stations on one cable. A signal spreads in both directions; where two meet, they collide.
// setup: { stations: [["A", 0], ["B", 0.3], ["C", 0.62], ["D", 1]], cross: 3 }     (cross = seconds for the whole cable)
// actions: talk station [seconds], note station text kind
"use strict";

class WireStage {
  constructor(setup, look) {
    this.setup = setup; this.look = look; const n = setup.rows.length, self = this; this.says = [];
    this.rows = setup.rows.map(function (r, k) {
      const links = r.nodes.length - 1, many = r.packets || 1, T = function (l) { return Array.isArray(r.trans) ? r.trans[l] : r.trans; }, start = [];
      for (let p = 0; p < many; p++) { start.push([]); for (let l = 0; l < links; l++) start[p].push(Math.max(l ? start[p][l - 1] + T(l - 1) + r.prop : 0, p ? start[p - 1][l] + T(l) : 0)); }
      return { d: r, links: links, many: many, T: T, start: start, y: n === 1 ? 560 : 300 + (k + .5) * (600 / n), end: start[many - 1][links - 1] + T(links - 1) + r.prop, goes: [] };
    });
  }
  on_go(t, k) { const rows = this.rows; if (k === undefined || k === "all") rows.forEach(function (r) { r.goes.push(t); }); else rows[k].goes.push(t); }      // (again: it is shown once more)
  on_say(t, k, text) { this.says.push([t, k, text]); }
  free() { return [1560, 260]; }
  where(name) { const m = /^row (\d+)$/.exec(name); if (m) return [250, this.rows[+m[1]].y - 90, 1400, 180]; return null; }
  x(r, i) { return 330 + i * (1240 / r.links); }
  draw(p, t) {
    const self = this, unit = this.setup.unit, small = this.rows.length > 2 ? 78 : 104;
    this.rows.forEach(function (r, k) {
      const y = r.y, last = r.goes.filter(function (g) { return t >= g; }).pop(), u = last === undefined ? -1 : t - last;
      if (r.d.label) p.text(r.d.label, 330 - small * .6, y - 104, { size: 32, weight: 700, align: "left", max: 1000 });
      for (let l = 0; l < r.links; l++) p.line([[self.x(r, l) + small * .5, y], [self.x(r, l + 1) - small * .5, y]], { width: 30, color: "line", cap: "butt", plain: true, alpha: .55 });
      for (let q = 0; q < r.many; q++) for (let l = 0; l < r.links; l++) {
        const v = u - r.start[q][l], T = r.T(l); if (v <= 0 || v >= T + r.d.prop) continue;
        const a = self.x(r, l) + small * .5, b = self.x(r, l + 1) - small * .5, front = between(a, b, clamp(v / r.d.prop)), back = between(a, b, clamp((v - T) / r.d.prop));
        p.box(back, y - 21, Math.max(3, front - back), 42, { fill: ["accent", "second", "good", "warn"][q % 4], line: null, radius: 6, plain: true });
        if (front - back > 60) p.text(r.many > 1 ? String(q + 1) : "bits", (front + back) / 2, y + 1, { size: 26, weight: 750, color: "on", quiet: true });
      }
      const told = {};                                       // one word above a router: the packet that goes on, else the one that comes
      r.d.nodes.forEach(function (nd, i) {
        p.icon(nd[0], self.x(r, i), y, small); p.text(nd[1], self.x(r, i), y + small * .72, { size: 27, weight: 650, max: 260 });
        if (i > 0 && i < r.links) for (let q = 0; q < r.many; q++) {         // what the router holds of a packet right now
          const got = clamp((u - r.start[q][i - 1] - r.d.prop) / r.T(i - 1)), gone = clamp((u - r.start[q][i]) / r.T(i)); if (u < 0 || got <= 0 || gone >= 1) continue;
          const w = 104, x = self.x(r, i) - w / 2, yy = y - small * .5 - 54 - (q % 2) * 0; p.box(x, yy, w, 34, { radius: 7, plain: true }); p.box(x + w * gone, yy, w * (got - gone), 34, { fill: ["accent", "second", "good", "warn"][q % 4], line: null, radius: 6, plain: true }); if (got >= 1 || !told[i]) { told[i] = true; p.text(got < 1 ? "wait" : "send on", self.x(r, i), yy - 22, { size: 23, color: "muted" }); }
        }
      });
      if (u >= 0 && unit) { const now = Math.min(u, r.end) * unit.per; p.text((now >= 100 || unit.whole ? Math.round(now) : now.toFixed(1)) + " " + unit.name, 1690, y, { size: 34, weight: 800, align: "left", color: u >= r.end ? "good" : "text", max: 200 }); }
      if (r.d.says && u >= 0) { const T = r.T(0), a = easeOut(since(u, T, .3)), b = easeOut(since(u, T + r.d.prop, .3)); p.text("transmission " + r.d.says[0], 330, y + small * .72 + 52, { size: 27, weight: 650, color: "accent", alpha: a, align: "left" }); if (r.d.says[1]) p.text("propagation " + r.d.says[1], 950, y + small * .72 + 52, { size: 27, weight: 650, color: "second", alpha: b, align: "left" }); }
      const say = self.says.filter(function (s) { return s[1] === k && t >= s[0]; }).pop(); if (say) p.text(say[2], 950, y + 150, { size: 32, weight: 650, color: "warn", alpha: easeOut(since(t, say[0], .4)), max: 1200 });
    });
  }
}
STAGES.wire = WireStage;

class BusStage {
  constructor(setup, look) { this.setup = setup; this.look = look; this.talks = []; this.notes = []; this.y = 620; }
  at(name) { const s = this.setup.stations.find(function (x) { return x[0] === name; }); if (!s) throw new Error('there is no station "' + name + '"'); return 230 + s[1] * 1440; }
  on_talk(t, name, seconds) { this.at(name); this.talks.push({ t: t, name: name, end: t + (seconds || 99) }); }
  on_note(t, name, text, kind) { this.at(name); this.notes.push([t, name, text || "", kind || ""]); }
  free() { return [960, 300]; }
  where(name) { try { const x = this.at(name); return [x - 60, this.y - 230, 120, 120]; } catch (e) { return null; } }
  parts(k, t) {                                             // where on the cable this signal is now
    const speed = 1440 / (this.setup.cross || 3), x = this.at(k.name), a = speed * Math.max(0, t - k.t), b = speed * Math.max(0, t - k.end), lo = 230, hi = 1670; if (t <= k.t) return [];
    return [[Math.max(lo, x - a), Math.max(lo, x - b)], [Math.min(hi, x + b), Math.min(hi, x + a)]].filter(function (z) { return z[1] - z[0] > 1; });
  }
  draw(p, t) {
    const self = this, y = this.y, colors = ["accent", "second", "good", "warn"];
    p.line([[230, y], [1670, y]], { width: 14, plain: true });
    this.setup.stations.forEach(function (s) { const x = self.at(s[0]); p.line([[x, y - 8], [x, y - 110]], { width: 6, plain: true }); });
    const all = this.talks.map(function (k) { return self.parts(k, t); });
    all.forEach(function (parts, i) { parts.forEach(function (z) { p.box(z[0], y - 26 - 0 * i, z[1] - z[0], 52, { fill: colors[i % 4], line: null, radius: 8, plain: true, alpha: .82 }); }); });
    let clash = []; all.forEach(function (A, i) { all.slice(i + 1).forEach(function (B) { A.forEach(function (a) { B.forEach(function (b) { const lo = Math.max(a[0], b[0]), hi = Math.min(a[1], b[1]); if (hi - lo > 4) clash.push([lo, hi]); }); }); }); });
    clash = clash.sort(function (a, b) { return a[0] - b[0]; }).reduce(function (sum, z) { const last = sum[sum.length - 1]; if (last && z[0] - last[1] < 12) last[1] = Math.max(last[1], z[1]); else sum.push(z); return sum; }, []);
    clash.forEach(function (z) { p.box(z[0], y - 32, z[1] - z[0], 64, { fill: "bad", line: null, radius: 8, plain: true }); if (z[1] - z[0] > 170) p.text("collision", (z[0] + z[1]) / 2, y + 1, { size: 30, weight: 800, color: "on" }); });
    this.setup.stations.forEach(function (s) {
      const x = self.at(s[0]), on = self.talks.some(function (k) { return k.name === s[0] && t >= k.t && t < k.end; }); p.icon(s[2] || "laptop", x, y - 165, 112, { on: on }); p.text(s[0], x, y - 245, { size: 32, weight: 750 });
      const n = self.notes.filter(function (k) { return k[1] === s[0] && t >= k[0]; }).pop(); if (n && n[2]) { const q = spring(since(t, n[0], .5)), w = Math.min(420, p.width(n[2], 28, 650) + 40), xx = Math.max(110 + w / 2, Math.min(1810 - w / 2, x)); p.c.save(); p.c.translate(xx, y + 90); p.c.scale(q, q); p.box(-w / 2, -28, w, 56, { fill: NOTE[n[3]] || "panel", line: NOTE[n[3]] ? null : "accent", lift: true }); p.text(n[2], 0, 1, { size: 28, weight: 650, max: w - 24, color: NOTE[n[3]] ? "on" : "text" }); p.c.restore(); }
    });
  }
}
STAGES.bus = BusStage;
