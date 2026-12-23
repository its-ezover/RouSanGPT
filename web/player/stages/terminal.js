// The Terminal stage: a command is typed letter by letter, and the computer answers. Also for the command line of a
// router and for Python.
// setup: { title: "Terminal", prompt: "$" }
// actions: type <command> [prompt], out <line>, mark <line> [kind], light <line>, note <line> <text> [kind], clear
//          (lines count from 1, also after "clear"; “ and ” stand for the normal quotation mark)
"use strict";

class TerminalStage {
  constructor(setup, look) { this.setup = setup; this.look = look; this.pages = [{ from: 0, lines: [] }]; this.now = []; this.marks = []; this.notes = []; }
  page() { return this.pages[this.pages.length - 1]; }
  add(t, text, prompt, long) { const line = { t: t, text: String(text).replace(/[“”]/g, '"'), prompt: prompt, long: long }; this.page().lines.push(line); this.now.push([t, line]); }
  on_type(t, text, prompt) { this.add(t, text, prompt === undefined ? this.setup.prompt === undefined ? "$" : this.setup.prompt : prompt, Math.min(1.7, .2 + String(text).length / 32)); }
  on_out(t, text) { this.add(t, text, null, .3); }
  on_clear(t) { this.pages.push({ from: t, lines: [] }); }
  line(n) { const l = this.page().lines[n - 1]; if (!l) throw new Error("the terminal has no line " + n); return l; }
  on_mark(t, n, kind) { this.marks.push([t, this.line(n), kind || "accent"]); this.now.push([t, this.line(n)]); }
  on_light(t, n) { this.now.push([t, n ? this.line(n) : null]); }
  on_note(t, n, text, kind) { this.notes.push([t, this.line(n), text, kind || ""]); }
  font(size, weight) { return (weight || 500) + " " + size + "px ui-monospace, 'JetBrains Mono', 'Cascadia Code', 'DejaVu Sans Mono', Menlo, Consolas, monospace"; }
  // the largest letters with which every line of this page fits
  layout(p, page) {
    if (page.plan && page.plan.big === p.big) return page.plan; const area = this.setup.area || [130, 168, 1660, 700], notes = this.notes, lines = page.lines, long = Math.max.apply(null, lines.map(function (l) { const n = notes.find(function (x) { return x[1] === l; }); return (l.prompt ? l.prompt.length + 1 : 0) + l.text.length + (n ? n[2].length + 5 : 0); }).concat([34]));
    const size = Math.max(23, Math.min(40, (area[2] - 90) / long / .602, (area[3] - 110) / Math.max(4, lines.length) / 1.5)), row = size * 1.5, h = Math.max(300, lines.length * row + 118);
    page.plan = { big: p.big, x: area[0], y: area[1] + (area[3] - h) * .4, w: area[2], h: h, size: size, row: row }; return page.plan;
  }
  where(name) { const a = /^line (\d+)$/.exec(name), g = this.page().plan; return a && g ? [g.x + 40, g.y + 76 + (a[1] - 1) * g.row, Math.min(g.w - 80, 700), g.row] : name === "terminal" && g ? [g.x, g.y, g.w, g.h] : null; }
  free() { return [1500, 700]; }
  draw(p, t) {
    const self = this; let k = this.pages.length - 1; while (k > 0 && this.pages[k].from > t) k--; const page = this.pages[k], g = this.layout(p, page), c = p.c, char = g.size * .602, dark = "#12151d";
    p.box(g.x, g.y, g.w, g.h, { fill: dark, line: this.look.dark ? "panelLine" : "#12151d", width: 3, radius: 18, lift: true, plain: true });
    ["#ff6b60", "#f7bd3e", "#3fc650"].forEach(function (col, i) { c.save(); c.globalAlpha *= .9; c.fillStyle = col; c.beginPath(); c.arc(g.x + 34 + i * 30, g.y + 32, 9, 0, 7); c.fill(); c.restore(); });
    p.text(this.setup.title || "Terminal", g.x + g.w / 2, g.y + 33, { size: 25, weight: 600, color: "#a9b1c4", quiet: true });
    const at = this.now.filter(function (n) { return t >= n[0]; }), cur = at.length ? at[at.length - 1] : null;
    page.lines.forEach(function (l, i) {
      const q = since(t, l.t, l.long); if (t < l.t) return; const y = g.y + 76 + (i + .5) * g.row, x = g.x + 42, first = l.prompt ? l.prompt.length + 1 : 0, shown = l.prompt === null ? l.text : l.text.slice(0, Math.round(l.text.length * q)), a = l.prompt === null ? easeOut(q) : 1;
      if (cur && cur[1] === l) { const b = easeOut(since(t, cur[0], .3)); p.box(g.x + 22, y - g.row / 2 + 2, g.w - 44, g.row - 4, { fill: "#232a3a", line: null, radius: 8, alpha: b, plain: true }); }
      const m = self.marks.filter(function (x) { return x[1] === l && t >= x[0]; }).pop(); if (m) { const b = easeOut(since(t, m[0], .35)); p.box(g.x + 22, y - g.row / 2 + 2, g.w - 44, g.row - 4, { fill: null, line: { good: "#4fd07a", bad: "#ff7b72", warn: "#f7bd3e" }[m[2]] || "#7aa2ff", width: 3.5, radius: 8, alpha: b, plain: true }); }
      c.save(); c.globalAlpha *= a; c.font = self.font(g.size, l.prompt === null ? 500 : 650); c.textBaseline = "middle"; c.textAlign = "left";
      if (l.prompt) { c.fillStyle = "#5fd38d"; c.fillText(l.prompt, x, y, l.prompt.length * char + 2); } c.fillStyle = l.prompt === null ? m && m[2] === "bad" ? "#ff9d96" : m && m[2] === "good" ? "#7be3a2" : "#c3cad9" : "#ffffff"; const tx = x + first * char; c.fillText(shown, tx, y, Math.max(1, shown.length * char * 1.01));
      if (p.log && a > .55 && shown) { const z = c.getTransform(); p.log.push({ text: shown, size: g.size * z.d, max: g.w - 70, wide: first * char + shown.length * char, box: [z.a * tx + z.e, z.d * (y - g.size / 2) + z.f, z.a * shown.length * char, z.d * g.size] }); } c.restore();
      if (l.prompt !== null && i === page.lines.filter(function (x) { return x.t <= t; }).length - 1 && (q < 1 || Math.floor(t * 1.9) % 2 === 0)) { c.save(); c.fillStyle = "#e8ecf5"; c.fillRect(tx + shown.length * char + 3, y - g.size * .52, char * .55, g.size * 1.04); c.restore(); }
      const n = self.notes.filter(function (x) { return x[1] === l && t >= x[0]; }).pop(); if (n && n[2]) { const b = easeOut(since(t, n[0], .4)), nx = tx + l.text.length * char + 34 + (1 - b) * 24; p.text("← " + n[2], nx, y, { size: Math.max(24, g.size * .86), weight: 700, align: "left", alpha: b, color: { good: "#7be3a2", bad: "#ff9d96", warn: "#f7bd3e" }[n[3]] || "#9db8ff", max: g.x + g.w - nx - 20 }); }
    });
  }
}
STAGES.terminal = TerminalStage;
