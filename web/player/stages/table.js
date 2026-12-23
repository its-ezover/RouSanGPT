// The Table stage: a worked example, line by line, the way you write it in an exercise. A value appears when
// it is said, a number flies to its next place, and the calculation of the moment stands under the table.
// setup: { columns: ["a", "b"], rows: [["710", "310"], ...] }      ("_" in bits is an empty place)
//        the line "table <kind> | input | ..." of an animation takes both from the app's own calculators
// actions: row line, cell line column, fly line column to-line to-column, mark line column kind, light line,
//          note line text kind, calc text kind                       (lines and columns count from 1)
"use strict";

class TableStage {
  constructor(setup, look) {
    this.setup = setup; this.look = look; this.now = []; this.flights = []; this.marks = []; this.notes = []; this.calcs = []; this.plan = null;
    this.seen = setup.rows.map(function (r) { return r.map(function () { return Infinity; }); });
  }
  spot(r, c) { if (!this.setup.rows[r - 1] || this.setup.rows[r - 1][c - 1] === undefined) throw new Error("the table has no line " + r + " with a column " + c); }
  appear(t, r, c) { this.spot(r, c); this.seen[r - 1][c - 1] = Math.min(this.seen[r - 1][c - 1], t); }
  on_row(t, r) { this.spot(r, 1); const self = this; this.setup.rows[r - 1].forEach(function (v, c) { self.appear(t + c * .16, r, c + 1); }); this.now.push([t, r - 1]); }
  // Values that no action has shown: they appear now, so that nothing of a table is lost. Gives back what they are
  forgotten(t) {
    const self = this, out = [];
    this.setup.rows.forEach(function (r, i) { r.forEach(function (v, c) { if (v === "" || v === null || self.seen[i][c] !== Infinity) return; self.seen[i][c] = t; out.push(v); }); }); return out;
  }
  on_cell(t, r, c) { this.appear(t, r, c); this.now.push([t, r - 1]); }
  on_fly(t, r, c, r2, c2) { this.spot(r, c); this.appear(t + .7, r2, c2); this.flights.push([t, r - 1, c - 1, r2 - 1, c2 - 1]); this.now.push([t + .35, r2 - 1]); }
  on_mark(t, r, c, kind) { this.spot(r, c); this.marks.push([t, r - 1, c - 1, kind || "accent"]); }
  on_light(t, r) { this.now.push([t, r ? r - 1 : -1]); }
  on_note(t, r, text, kind) { this.spot(r, 1); this.notes.push([t, r - 1, text, kind || ""]); }
  on_calc(t, text, kind) { this.calcs.push([t, text || "", kind || ""]); }
  bits(v) { return /^[01_ ]{4,}$/.test(v); }
  wide(p, v, size) { return this.bits(v) ? v.length * size * p.big * .66 : p.width(v, size, 650); }
  // where everything stands: the largest letters with which the whole table fits
  layout(p) {
    if (this.plan && this.plan.big === p.big) return this.plan;
    const self = this, S = this.setup, n = S.rows.length, A = S.area || [140, 172, 1640, 722], room = A[3] - (this.calcs.length ? 122 : 0), noteWide = this.notes.reduce(function (m, x) { return Math.max(m, p.width(x[2], 28, 650) + 60); }, 0);
    let high = Math.min(108, (room - 62) / n), size = Math.min(54, high * .58), cols, total;
    for (; ; size -= 1) {
      cols = S.columns.map(function (name, c) { return Math.max(p.width(name, Math.max(24, size * .72), 700), Math.max.apply(null, S.rows.map(function (r) { return self.wide(p, r[c] || "", size); }))) + 54; });
      total = cols.reduce(function (a, b) { return a + b; }, 0); if (total + noteWide <= A[2] || size <= 24) break;
    }
    const spare = Math.min(130, Math.max(0, (A[2] - noteWide - total) / cols.length * .55)); cols = cols.map(function (w) { return w + spare; }); total += spare * cols.length;
    const used = 62 + n * high, y0 = A[1] + Math.max(0, (room - used) * .4), x0 = A[0] + (A[2] - total - noteWide) / 2; let x = x0;
    const mid = cols.map(function (w) { const m = x + w / 2; x += w; return m; });
    this.plan = { big: p.big, x0: x0, y0: y0, high: high, size: size, cols: cols, mid: mid, total: total, under: y0 + used + 60 }; return this.plan;
  }
  cell(r, c) { const L = this.plan; return [L.mid[c] - L.cols[c] / 2 + 6, L.y0 + 62 + r * L.high + 3, L.cols[c] - 12, L.high - 6]; }
  free() { return [1500, 700]; }
  where(name) {
    if (!this.plan) return null; const a = /^(line|cell) (\d+)(?: (\d+))?$/.exec(name), L = this.plan;
    if (a && a[1] === "line") return [L.x0, L.y0 + 62 + (a[2] - 1) * L.high, L.total, L.high]; if (a) return this.cell(a[2] - 1, a[3] - 1);
    return name === "calc" ? [560, L.under - 40, 800, 80] : null;
  }
  value(p, v, x, y, size, o) {
    if (!this.bits(v)) { p.text(v === "-" ? "–" : v, x, y, Object.assign({ size: size, weight: 650 }, o)); return; }
    const step = size * p.big * .66, left = x - (v.length - 1) * step / 2;                              // bits stand exactly under each other
    v.split("").forEach(function (b, i) { if (b !== "_" && b !== " ") p.text(b, left + i * step, y, Object.assign({ size: size, weight: 700, quiet: true }, o)); });
  }
  draw(p, t) {
    const self = this, S = this.setup, L = this.layout(p), at = this.now.filter(function (n) { return t >= n[0]; }), cur = at.length ? at[at.length - 1][1] : -1;
    let k = at.length - 1; while (k > 0 && at[k - 1][1] === cur) k--; const came = at.length ? at[k][0] : 0, was = k > 0 ? at[k - 1][1] : -1, q = ease(since(t, came, .35));
    const band = function (r, a) { if (r >= 0 && a > .01) p.box(L.x0 - 8, L.y0 + 62 + r * L.high + 3, L.total + 16, L.high - 6, { fill: "soft", line: null, radius: 12, alpha: a, plain: true }); };
    band(was, 1 - q); band(cur, q);
    S.columns.forEach(function (name, c) { p.text(name, L.mid[c], L.y0 + 26, { size: Math.max(24, L.size * .72), weight: 700, color: "muted", max: L.cols[c] - 10 }); });
    p.line([[L.x0, L.y0 + 56], [L.x0 + L.total, L.y0 + 56]], { color: "line", width: 3, plain: true });
    S.rows.forEach(function (row, r) {
      row.forEach(function (v, c) {
        if (v === "") return;
        const a = easeOut(since(t, self.seen[r][c], .4)), rest = (1 - a) * easeOut(since(t, .1 + r * .07 + c * .03, .5));      // a soft bar stands where a value will come
        if (rest > .01) { const w = Math.max(18, Math.min(L.cols[c] * .42, 150)), h = Math.min(14, L.high * .2); p.box(L.mid[c] - w / 2, L.y0 + 62 + (r + .5) * L.high - h / 2, w, h, { fill: r === cur ? "line" : "soft", line: null, radius: h / 2, alpha: rest * (r === cur ? .9 : .8), plain: true }); }
        if (a <= 0) return;
        self.value(p, v, L.mid[c], L.y0 + 62 + (r + .5) * L.high + 1 + (1 - a) * 12, L.size, { alpha: a * (r === cur ? 1 : .86), max: L.cols[c] - 16 });
      });
    });
    this.marks.forEach(function (m) { const z = spring(since(t, m[0], .5)); if (z <= 0) return; const b = self.cell(m[1], m[2]), c = p.c; c.save(); c.translate(b[0] + b[2] / 2, b[1] + b[3] / 2); c.scale(z, z); p.box(-b[2] / 2, -b[3] / 2, b[2], b[3], { fill: null, line: m[3], width: 5, radius: 14 }); c.restore(); });
    this.flights.forEach(function (f) { const w = (t - f[0]) / .7; if (w < 0 || w > 1) return; const e = ease(w), x = between(L.mid[f[2]], L.mid[f[4]], e), y = L.y0 + 62 + (between(f[1], f[3], e) + .5) * L.high - Math.sin(Math.PI * e) * 16; p.chip(S.rows[f[1]][f[2]], x, y, { h: Math.min(60, L.high - 8), size: Math.min(34, L.size) }); });
    this.notes.forEach(function (n) { const z = easeOut(since(t, n[0], .4)); if (z <= 0 || !n[2] || self.notes.some(function (m) { return m[1] === n[1] && m[0] > n[0] && t >= m[0]; })) return; const w = p.width(n[2], 28, 650) + 40, x = L.x0 + L.total + 24 + (1 - z) * 20, y = L.y0 + 62 + (n[1] + .5) * L.high; p.box(x, y - 26, w, 52, { fill: n[3] || "panel", line: n[3] ? null : "accent", alpha: z }); p.text(n[2], x + w / 2, y + 1, { size: 28, weight: 650, color: n[3] ? "on" : "text", alpha: z, max: w - 20 }); });
    const said = this.calcs.filter(function (c) { return t >= c[0]; }).pop(); if (!said || !said[1]) return;
    const z = easeOut(since(t, said[0], .4)), w = Math.min(1500, p.width(said[1], 40, 700) + 80); p.box(960 - w / 2, L.under - 42 + (1 - z) * 14, w, 84, { fill: said[2] || "soft", line: said[2] ? null : "accent", alpha: z }); p.text(said[1], 960, L.under + 1 + (1 - z) * 14, { size: 40, weight: 700, alpha: z, max: w - 40, color: said[2] ? "on" : "text" });
  }
}
STAGES.table = TableStage;
