// The Hello stage: the mascot, large, says what the lesson is about. Beside it stand the lesson's name,
// the question it starts from, and its parts.
// setup: { title: "NAT", source: "Chapter 4", parts: ["One address for the whole home", ...] }
// actions: ask <question>, part <k> (from 0)
"use strict";

class HelloStage {
  constructor(setup, look) { this.setup = setup; this.look = look; this.shown = []; this.question = null; this.mascot = { x: 440, y: 872, size: 560 }; }
  on_part(t, k) { this.shown[k] = t; }
  on_question(t, text) { this.question = [t, text]; }
  where(name) { return name === "parts" ? [1180, 640, 1, 1] : null; }
  draw(p, t) {
    const x = 860, wide = 960, name = p.wrap(this.setup.title, wide, 84, 800, 3), size = name.length > 2 ? 64 : 84, lines = size === 84 ? name : p.wrap(this.setup.title, wide, size, 800, 3); let y = 210;
    const here = this.greeted; lines.forEach(function (l, i) { const q = here ? 1 : easeOut(since(t, .15 + i * .12, .55)); p.text(l, x - (1 - q) * 50, y + i * size * 1.16, { size: size, weight: 800, align: "left", alpha: q, quiet: false }); }); y += lines.length * size * 1.16 - size * .3;
    p.line([[x, y + 8], [x + 150 * (here ? 1 : ease(since(t, .5, .7))), y + 8]], { color: "accent", width: 9 }); y += 62;
    if (this.cover) return;                                 // before the start: the player's buttons stand here
    if (this.question) {
      const q = easeOut(since(t, this.question[0], .5)), long = p.wrap(this.question[1], wide - 90, 40, 700, 9).length > 3, big = long ? 33 : 40, says = p.wrap(this.question[1], wide - 90, big, 700, 4), row = big * 1.3, h = says.length * row + 40;
      if (q > 0) { p.box(x, y + (1 - q) * 18, wide, h, { fill: "soft", line: "accent", width: 3.5, alpha: q, radius: 18 }); says.forEach(function (l, i) { p.text(l, x + 40, y + 20 + (i + .5) * row + (1 - q) * 18, { size: big, weight: 700, align: "left", alpha: q }); }); }
      y += h + 34;
    }
    const parts = this.setup.parts || [], room = 902 - y, step = Math.min(78, room / Math.max(1, parts.length)), self = this;
    parts.forEach(function (s, k) {
      const q = self.shown[k] === undefined ? 0 : easeOut(since(t, self.shown[k], .5)); if (q <= 0) return; const cy = y + step * (k + .5);
      p.box(x, cy - 24, 48, 48, { radius: 24, fill: "accent", line: null, alpha: q, plain: true }); p.text(k + 1, x + 24, cy + 1, { size: 27, weight: 800, color: "on", alpha: q });
      p.text(s, x + 72 + (1 - q) * 40, cy + 1, { size: Math.min(36, step * .56), weight: 600, align: "left", alpha: q, max: wide - 80 });
    });
  }
}
STAGES.hello = HelloStage;

// The Talk stage: Packo tells what needs no animation, with its points as cards beside him (chapter_lessons.py).
// setup: { small: "NAT", title: "Why NAT", parts: ["One address for all", ...] }   actions: part <k>
class TalkStage extends HelloStage {
  draw(p, t) {
    const x = 860, wide = 960, self = this, parts = this.setup.parts || [], name = p.wrap(this.setup.title || "", wide, 58, 800, 2), h = 104, high = 60 + name.length * 68 + 34 + parts.length * (h + 20), come = easeOut(since(t, .1, .5)); let y = Math.max(120, 500 - high / 2);
    p.text(this.setup.small || "", x, y + 16, { size: 28, weight: 650, color: "accent", align: "left", alpha: come, max: wide }); y += 60;
    name.forEach(function (l) { p.text(l, x - (1 - come) * 40, y + 30, { size: 58, weight: 800, align: "left", alpha: come }); y += 68; }); y += 34; let newest = -1; parts.forEach(function (s, k) { if (self.shown[k] !== undefined && t >= self.shown[k] && (newest < 0 || self.shown[k] >= self.shown[newest])) newest = k; });
    parts.forEach(function (s, k) {
      const q = self.shown[k] === undefined ? 0 : since(t, self.shown[k], .55); if (q <= 0) return; const z = spring(q), cy = y + k * (h + 20) + h / 2, on = k === newest, off = (1 - easeOut(q)) * 70, lines = p.wrap(s, wide - 150, 35, 650, 2), row = 40;
      p.c.save(); p.c.translate(x + wide / 2 + off, cy); p.c.scale(.94 + .06 * z, .94 + .06 * z); p.c.translate(-x - wide / 2, -cy); const a = Math.min(1, q * 2.5);
      p.box(x, cy - h / 2, wide, h, { fill: on ? "soft" : "panel", line: on ? "accent" : "panelLine", width: on ? 4 : 3, radius: 18, lift: true, alpha: a }); p.box(x + 26, cy - 24, 48, 48, { radius: 24, fill: "accent", line: null, plain: true, alpha: a }); p.text(k + 1, x + 50, cy + 1, { size: 27, weight: 800, color: "on", alpha: a });
      lines.forEach(function (l, i) { p.text(l, x + 104, cy + (i - (lines.length - 1) / 2) * row + 1, { size: 35, weight: 650, align: "left", alpha: a }); }); p.c.restore();
    });
  }
}
STAGES.talk = TalkStage;
