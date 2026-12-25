// Packo's stickers in the chat, like the ones that friends send: one big pose, two or three fat words and a prop, cut
// out with a border. stickers.py decides when there is one, this file draws it: paintSticker(c, pixels, pose, words, t, look).
// It moves for a few seconds when it comes into view, then it stands still (a laptop's battery is not for stickers).
// And class Peek: Packo behind the message box, who reads along while you write.
"use strict";

const STICKER = 360, STICKER_ENDS = 6;                        // drawn on 360 x 360; after so many seconds it stands still
const pop = function (t, at, long) { return t < at ? 0 : backOut((t - at) / (long || .32)); };
const TAU = Math.PI * 2;

// z: the tools of one drawing. z.c: the context, z.L: the look, z.C: the mascot's colours, z.t: the time, z.m: where the mascot stands
class StickerPen {
  constructor(c, look, t, m) { this.c = c; this.L = look.finish === "neon" ? look : Object.assign({}, look, { warn: "#f6ab1f", good: "#31b36a", bad: "#e5484d", violet: "#8f63e0" }); this.C = mascotColors(look); this.t = t; this.m = m; this.k = m.size / 200; this.neon = look.finish === "neon"; this.edge = this.C.edge; this.paper = this.neon ? "#1c0f45" : "#ffffff"; }
  // a shape with the thick edge of a sticker. path(c) draws it
  shape(path, paint, wide) { const c = this.c; c.beginPath(); path(c); if (paint) { c.fillStyle = paint; c.fill(); } if (wide !== 0) { c.strokeStyle = this.edge; c.lineWidth = wide || 5; c.lineJoin = c.lineCap = "round"; c.stroke(); } }
  box(x, y, w, h, r, paint, wide) { this.shape(function (c) { roundBox(c, x, y, w, h, r); }, paint, wide); }
  disc(x, y, r, paint, wide) { this.shape(function (c) { c.arc(x, y, r, 0, TAU); }, paint, wide); }
  line(points, color, wide) { const c = this.c; c.strokeStyle = color; c.lineWidth = wide; c.lineCap = c.lineJoin = "round"; c.beginPath(); points.forEach(function (p) { c.lineTo(p[0], p[1]); }); c.stroke(); }
  at(x, y, turn, size, draw) { const c = this.c; if (size <= 0) return; c.save(); c.translate(x, y); if (turn) c.rotate(turn); c.scale(size, size); draw.call(this, c); c.restore(); }
  spot(x, y) { return [this.m.x + x * this.k, this.m.y - (this.m.up || 0) + y * this.k]; }       // a place on the mascot's body
  fist(x, y) { const p = this.spot(x, y); this.disc(p[0], p[1], 11.5 * this.k, this.C.hand, 3.4); }
  // a disc behind the scene, with rays that turn slowly
  rays(color, x, y, r) {
    const c = this.c, t = this.t, pale = this.neon ? mix(color, "#0a0619", .72) : mix(color, "#ffffff", .7), dark = this.neon ? mix(color, "#0a0619", .45) : mix(color, "#ffffff", .42); r = (r || 142) * pop(t, 0, .4); if (r <= 0) return;
    c.save(); c.beginPath(); c.arc(x || 180, y || 206, r, 0, TAU); c.fillStyle = pale; c.fill(); c.clip(); c.translate(x || 180, y || 206); c.rotate(t * .22); c.fillStyle = dark;
    for (let i = 0; i < 9; i++) { c.beginPath(); c.moveTo(0, 0); c.arc(0, 0, r + 4, i * TAU / 9, (i + .5) * TAU / 9); c.fill(); } c.restore(); this.disc(x || 180, y || 206, r, null, 5);
  }
  stars(list, color) { const t = this.t, self = this; list.forEach(function (s, i) { const q = pop(t, .35 + i * .12); if (q > 0) { star(self.c, s[0], s[1], (s[2] + 3) * q + Math.sin(t * 5 + i * 2) * 1.5, self.edge); star(self.c, s[0], s[1], s[2] * q * .82 + Math.sin(t * 5 + i * 2) * 1.5, color || self.L.warn); } }); }
}

function heart(c, x, y, r) { c.moveTo(x, y + r * .9); c.bezierCurveTo(x - r * 1.5, y - r * .1, x - r * .85, y - r * 1.15, x, y - r * .38); c.bezierCurveTo(x + r * .85, y - r * 1.15, x + r * 1.5, y - r * .1, x, y + r * .9); c.closePath(); }
function flame(c, x, y, w, h, t, n) { const a = Math.sin(t * 9 + n * 2.1) * w * .16, b = h * (1 + Math.sin(t * 11 + n * 3.7) * .07); c.moveTo(x - w / 2, y); c.bezierCurveTo(x - w * .72, y - b * .42, x - w * .1 + a, y - b * .55, x + a, y - b); c.bezierCurveTo(x + w * .18 + a, y - b * .62, x + w * .74, y - b * .4, x + w / 2, y); c.closePath(); }

// What stands on each sticker. mood and acts: the mascot's (names of POSES, from and to in seconds). back, front: what is drawn behind and before it
const STICKERS = {
  hello: { ink: "accent", mood: "glad", acts: [["wave", .4, 9]], rise: true, words: -.09, back: function (z) { z.rays(z.L.accent); z.stars([[52, 168, 12], [314, 176, 15], [300, 292, 9]]); } },
  go: { ink: "second",
    mood: "happy", acts: [["up", .5, 9]], words: -.07, m: { x: 186, y: 306, size: 186, lean: .1 }, hop: function (t) { const q = (t - 1.2) % 1.7; return t > 1.2 && q < .5 ? Math.sin(q / .5 * Math.PI) * 24 : 0; },
    back: function (z) { const t = z.t; z.rays(z.L.second); for (let i = 0; i < 6; i++) { const q = (t * 1.5 + i * .37) % 1, y = 170 + i * 27; z.line([[92 - q * 74, y], [92 - q * 74 + 34 + i % 3 * 12, y]], fade(z.neon ? z.C.rim[i % 3] : z.edge, Math.sin(q * Math.PI)), 6); } },
    front: function (z) {                                     // a skateboard
      const up = z.m.up || 0, tip = up ? -up * .008 : 0; z.at(184, 318 - up, tip, 1, function (c) { z.shape(function () { c.moveTo(-96, -20); c.quadraticCurveTo(-84, -4, -62, -4); c.lineTo(62, -4); c.quadraticCurveTo(84, -4, 96, -20); }, null, 17); c.strokeStyle = z.neon ? z.C.header[0] : z.L.warn; c.lineWidth = 8; c.stroke();
        [-52, 52].forEach(function (x) { z.disc(x, 12, 11, z.paper); c.save(); c.translate(x, 12); c.rotate(z.t * 14); z.line([[-5, 0], [5, 0]], z.edge, 3.4); c.restore(); }); });
    }
  },
  right: { ink: "good",
    mood: "happy", acts: [["thumb", .3, 9]], words: -.08, jump: [.25], party: .35, back: function (z) { z.rays(z.L.good); },
    front: function (z) { const t = z.t; z.at(292, 176, .1 + Math.sin(t * 2.4) * .05, pop(t, .5), function (c) { z.shape(function () { for (let i = 0; i < 24; i++) { const r = i % 2 ? 33 : 40, a = i * TAU / 24; c.lineTo(Math.cos(a) * r, Math.sin(a) * r); } c.closePath(); }, z.L.good); const q = clamp((t - .72) / .25), p = [[-17, 1], [-5, 14], [18, -13]]; if (q > 0) z.line(q < .4 ? [p[0], [p[0][0] + 12 * q / .4, p[0][1] + 13 * q / .4]] : [p[0], p[1], [p[1][0] + 23 * (q - .4) / .6, p[1][1] - 27 * (q - .4) / .6]], z.neon ? "#05010d" : "#ffffff", 9); }); }
  },
  streak: { ink: "#f2742d",
    mood: "happy", acts: [["cheer", .3, 9]], words: -.05, jump: [.3, 1.5, 2.7, 3.9], party: .4,
    back: function (z) {
      const t = z.t, up = pop(t, .05, .5), hot = z.neon ? ["#ff3df0", "#ffb300", "#fff3a8"] : ["#f2542d", "#ff9f2e", "#ffe27a"]; if (up <= 0) return;
      [[84, 92, 150], [276, 92, 158], [128, 100, 214], [236, 100, 206], [182, 116, 238]].forEach(function (f, i) { z.shape(function (c) { flame(c, f[0], 338, f[1], f[2] * up, t, i); }, hot[0]); }); [[92, 58, 104], [268, 58, 108], [134, 66, 160], [230, 66, 152], [182, 80, 184]].forEach(function (f, i) { z.shape(function (c) { flame(c, f[0], 338, f[1], f[2] * up, t, i + 2); }, hot[1], 0); }); [[112, 40, 78], [250, 40, 72], [182, 50, 118]].forEach(function (f, i) { z.shape(function (c) { flame(c, f[0], 338, f[1], f[2] * up, t, i + 5); }, hot[2], 0); });
    }
  },
  sixseven: { ink: "accent", mood: "happy", acts: [["sixseven", .2, 99]], words: -.05, long: 14, m: { x: 180, y: 338, size: 168 }, back: function (z) { z.rays(z.L.accent); },
    front: function (z) {                                     // a big 6 and a big 7, each goes up and down with its hand
      const t = z.t, s = t < .2 ? 0 : Math.sin((t - .2) * 9.5);
      [["6", 56, 1, z.L.second], ["7", 304, -1, z.neon ? "#ff3df0" : "#f2742d"]].forEach(function (n, i) {
        z.at(n[1], 190 - s * n[2] * 36, -n[2] * .14, pop(t, .25 + i * .2) * (1 + Math.max(0, s * n[2]) * .18), function (c) {
          c.font = "900 108px Inter, 'Segoe UI', Arial, sans-serif"; c.textAlign = "center"; c.textBaseline = "middle"; c.lineJoin = "round"; c.strokeStyle = z.neon ? "#0a0619" : z.edge; c.lineWidth = 16; c.strokeText(n[0], 0, 0); c.fillStyle = n[3]; c.fillText(n[0], 0, 0);
        });
      });
    }
  },
  wrong: { ink: "warn",
    mood: "glad", acts: [["shrug", .3, 9]], words: .06, m: { x: 146, y: 338, size: 200 }, back: function (z) { z.rays(z.L.warn, 186); },
    front: function (z) {                                     // the dart sits beside the middle
      const t = z.t, q = pop(t, .25), hit = clamp((t - .75) / .16), shake = t > .91 ? Math.sin((t - .91) * 60) * Math.exp(-(t - .91) * 6) * .16 : 0, red = z.neon ? "#ff2a6d" : "#e5484d";
      z.at(290, 246, 0, q, function (c) { z.line([[-20, 40], [-32, 92]], z.edge, 9); z.line([[20, 40], [32, 92]], z.edge, 9); [[50, red], [36, z.paper], [22, red], [8.5, z.paper]].forEach(function (r, i) { z.disc(0, 0, r[0], r[1], i ? 3 : 5); }); });
      if (t > .75) z.at(290 + 20 + (1 - hit) * 90, 246 - 18 - (1 - hit) * 110, -.88 + shake, 1, function (c) { z.line([[0, 0], [46, 0]], z.edge, 9); z.line([[0, 0], [44, 0]], z.neon ? "#e8f7ff" : "#cfd6e2", 3.6); z.shape(function () { c.moveTo(38, 0); c.lineTo(54, -13); c.lineTo(70, -13); c.lineTo(58, 0); c.lineTo(70, 13); c.lineTo(54, 13); c.closePath(); }, z.L.accent, 4); });
    }
  },
  half: { ink: "good",
    mood: "happy", acts: [["cheer", 1.3, 9]], words: -.06, m: { x: 180, y: 300, size: 176 }, jump: [1.25, 2.6, 3.9],
    back: function (z) { z.rays(z.L.good, 180, 190, 132); },
    front: function (z) {
      const t = z.t, q = ease(clamp((t - .3) / .9)) * .5, c = z.c; z.box(24, 302, 312, 34, 17, z.paper); c.save(); roundBox(c, 26.5, 304.5, 307, 29, 14.5); c.clip(); c.fillStyle = z.L.good; c.fillRect(24, 300, 312 * q, 40); c.fillStyle = "rgba(255,255,255,.35)"; for (let i = -1; i < 9; i++) { const x = 24 + i * 30 + (t * 26) % 30; if (x < 24 + 312 * q - 8) { c.beginPath(); c.moveTo(x, 336); c.lineTo(x + 14, 302); c.lineTo(x + 24, 302); c.lineTo(x + 10, 336); c.fill(); } } c.restore();
      z.line([[322, 302], [322, 222]], z.edge, 8); const wave = Math.sin(t * 4) * 4; z.shape(function () { c.moveTo(322, 224); c.quadraticCurveTo(300, 216 + wave, 274, 226); c.lineTo(274, 262); c.quadraticCurveTo(300, 252 + wave, 322, 262); c.closePath(); }, z.L.warn);
    }
  },
  "break": { ink: "warn",
    mood: "glad", acts: [["hold", .2, 9]], words: .05, back: function (z) { z.rays(z.neon ? "#ffb300" : "#e2a03f"); },
    front: function (z) {                                     // a cup of tea with mint
      const t = z.t, p = z.spot(58, -62), cup = z.neon ? "#4a37a0" : "#ffffff", tea = z.neon ? "#ffb300" : "#c9691f"; z.at(p[0] + 14, p[1], .03 + Math.sin(t * 1.6) * .03, 1.1 * pop(t, .3), function (c) {
        for (let i = 0; i < 3; i++) { const q = (t * .42 + i / 3) % 1, x = -17 + i * 17, path = function (wide, color) { c.strokeStyle = color; c.lineWidth = wide; c.lineCap = "round"; c.beginPath(); c.moveTo(x, -34 - q * 26); c.bezierCurveTo(x + 10, -45 - q * 26, x - 10, -54 - q * 26, x + 2, -66 - q * 26); c.stroke(); }; c.save(); c.globalAlpha = Math.sin(q * Math.PI); path(9, z.edge); path(4.5, z.neon ? "#8ffbff" : "#ffffff"); c.restore(); }
        z.shape(function () { c.moveTo(28, -14); c.bezierCurveTo(58, -20, 56, 22, 22, 18); }, null, 17); c.strokeStyle = cup; c.lineWidth = 7; c.stroke();
        z.shape(function () { c.moveTo(-34, -24); c.bezierCurveTo(-34, 14, -24, 32, 0, 32); c.bezierCurveTo(24, 32, 34, 14, 34, -24); c.closePath(); }, cup); c.save(); c.globalAlpha = z.neon ? .9 : 1; c.strokeStyle = z.neon ? "#ff3df0" : z.L.accent; c.lineWidth = 6; c.beginPath(); c.moveTo(-29, 3); c.quadraticCurveTo(0, 13, 29, 3); c.stroke(); c.restore();
        z.shape(function () { c.ellipse(0, -24, 34, 10.5, 0, 0, TAU); }, tea); [[-9, -27, -1.1], [6, -28, -.5]].forEach(function (l) { c.save(); c.translate(l[0], l[1]); c.rotate(l[2]); z.shape(function () { c.ellipse(0, 0, 5.4, 10.5, 0, 0, TAU); }, z.neon ? "#39ff14" : "#4fae4a", 3); c.restore(); });
      }); z.fist(50, -52);
    }
  },
  done: { ink: "warn",
    mood: "happy", acts: [["cheer", .3, 9]], words: -.05, m: { x: 180, y: 338, size: 178 }, jump: [.35, 2.4, 4.4], party: .5, toss: .6,
    back: function (z) { z.rays(z.L.warn, 180, 214, 138); }, front: function (z) { z.stars([[48, 214, 16], [318, 220, 14], [60, 306, 10], [304, 310, 12]]); }
  },
  exam: { ink: "bad",
    mood: "surprised", acts: [["one", .4, 9]], words: -.04, m: { x: 180, y: 340, size: 178 }, still: true,
    back: function (z) {
      const t = z.t, c = z.c, red = z.neon ? "#ff2a6d" : "#e5484d", p = z.spot(0, -176), q = pop(t, .1, .4); z.rays(red, 180, 214, 138);
      if (q > 0) { c.save(); c.beginPath(); c.arc(180, 214, 136, 0, TAU); c.clip(); c.translate(p[0], p[1] - 14); c.rotate((t - STICKER_ENDS) * 3.4 + .22); [0, Math.PI].forEach(function (a) { c.fillStyle = fade(z.neon ? "#ffb300" : "#ffd84d", .75); c.beginPath(); c.moveTo(0, 0); c.arc(0, 0, 260, a - .3, a + .3); c.fill(); }); c.restore(); }
    },
    front: function (z) {                                     // a warning light on its cap
      const t = z.t, p = z.spot(0, -168), red = z.neon ? "#ff2a6d" : "#e5484d"; z.at(p[0], p[1], 0, pop(t, .15), function (c) { z.shape(function () { c.moveTo(-25, 0); c.lineTo(-25, -22); c.arc(0, -22, 25, Math.PI, 0); c.lineTo(25, 0); c.closePath(); }, Math.sin((t - STICKER_ENDS) * 6.8 - 1) > 0 ? mix(red, "#ffffff", .35) : red); c.fillStyle = "rgba(255,255,255,.6)"; c.beginPath(); c.ellipse(-11, -27, 4, 9, .5, 0, TAU); c.fill(); z.box(-33, -3, 66, 13, 5, z.neon ? "#4a37a0" : "#39414f"); });
      z.at(74, 270, -.16 + Math.sin(t * 3) * .03, pop(t, .45), function (c) { z.box(-30, -40, 60, 78, 6, z.paper); for (let i = 0; i < 3; i++) { z.box(-21, -27 + i * 22, 10, 10, 2, i < 2 ? z.L.good : z.paper, 2.6); z.line([[-4, -22 + i * 22], [20 - i * 5, -22 + i * 22]], z.neon ? "#8aa5c8" : "#8b94a3", 4.5); } });
    }
  },
  study: { ink: "accent",
    mood: "proud", acts: [["lift", .25, 9]], words: -.04, m: { x: 180, y: 340, size: 168 }, hop: function (t) { return t > .9 ? Math.max(0, Math.sin((t - .9) * 3.2)) * 5 : 0; },
    back: function (z) { z.rays(z.L.accent, 180, 222, 132); },
    front: function (z) {                                     // it lifts two heavy books
      const t = z.t, q = pop(t, .25, .4), p = z.spot(0, -186 - Math.max(0, Math.sin((t - .9) * 3.2)) * 4), c = z.c, bend = Math.sin(t * 6.4) * 2.5; if (q <= 0) return; z.shape(function () { c.moveTo(p[0] - 118, p[1] + bend); c.quadraticCurveTo(p[0], p[1] - 8 - bend, p[0] + 118, p[1] + bend); }, null, 11); c.strokeStyle = z.neon ? "#b9aeff" : "#cfd6e2"; c.lineWidth = 4; c.stroke();
      [-1, 1].forEach(function (d) { z.at(p[0] + d * 118, p[1] + bend, 0, q, function () { z.box(-17, -34, 34, 68, 6, d < 0 ? z.L.accent : z.L.second); z.box(-10, -28, 20, 56, 3, z.paper, 3); [-14, -4, 6].forEach(function (y) { z.line([[-4, y], [4, y]], z.edge, 3); }); }); }); z.fist(-86, -186); z.fist(86, -186);
    }
  },
  idea: { ink: "violet",
    mood: "thinking", acts: [["lens", .3, 9]], words: .05, back: function (z) { z.rays(z.L.violet || z.L.accent); },
    front: function (z) {                                     // a lens before one eye: the eye behind it is huge
      const t = z.t, q = pop(t, .35), look = Math.sin(t * 1.3) * 4, p = z.spot(27, -86), h = z.spot(74, -50); if (q <= 0) return; z.line([[p[0] + 22, p[1] + 20], [h[0] + 4, h[1] + 4]], z.edge, 15); z.line([[p[0] + 22, p[1] + 20], [h[0] + 4, h[1] + 4]], z.neon ? "#ff3df0" : z.L.warn, 7);
      z.at(p[0], p[1], 0, q, function (c) { z.disc(0, 0, 35, z.neon ? "#0b1d4a" : "#ffffff", 12); c.strokeStyle = z.neon ? "#b9aeff" : z.L.warn; c.lineWidth = 5; c.beginPath(); c.arc(0, 0, 35, 0, TAU); c.stroke(); const shut = blinkAt(t, 3); c.save(); c.scale(1, 1 - shut * .9); c.fillStyle = z.C.ink; c.beginPath(); c.ellipse(look, 1, 17, 22, 0, 0, TAU); c.fill(); c.fillStyle = "#ffffff"; c.beginPath(); c.arc(look + 6, -8, 6.5, 0, TAU); c.fill(); c.beginPath(); c.arc(look - 6, 9, 3, 0, TAU); c.fill(); c.restore(); c.strokeStyle = "rgba(255,255,255,.75)"; c.lineWidth = 5; c.beginPath(); c.arc(0, 0, 25, -2.6, -1.8); c.stroke(); }); z.fist(74, -50);
    }
  },
  thanks: { ink: "#f0709a",
    mood: "happy", acts: [["heart", .2, 9]], words: -.07, back: function (z) { z.rays(z.neon ? "#ff3df0" : "#f0709a"); const t = z.t; for (let i = 0; i < 5; i++) { const q = (t * .34 + i * .2) % 1, x = [58, 300, 84, 280, 318][i] + Math.sin(q * 6 + i) * 8; if (t > .4) z.at(x, 316 - q * 176, Math.sin(t * 2 + i) * .2, Math.sin(q * Math.PI) * (.8 + i % 3 * .16), function (c) { z.shape(function () { heart(c, 0, 0, 13); }, z.neon ? "#ff4df2" : "#ff6b8f", 4); }); } },
    front: function (z) { const t = z.t, p = z.spot(0, -40), beat = 1 + Math.max(0, Math.sin(t * 5.4)) * .1; z.at(p[0], p[1], 0, pop(t, .3) * beat, function (c) { z.shape(function () { heart(c, 0, 0, 27); }, z.neon ? ramp(c, -20, -24, 20, 24, ["#ff9bf8", "#ff2a6d"]) : "#f0375f"); c.fillStyle = "rgba(255,255,255,.65)"; c.beginPath(); c.ellipse(-13, -11, 4.5, 7.5, .6, 0, TAU); c.fill(); }); z.fist(-33, -37); z.fist(33, -37); }
  },
  night: { ink: "#ffd84d",
    mood: "asleep", acts: [], words: -.05, m: { x: 180, y: 326, size: 176 }, still: true,
    back: function (z) {
      const c = z.c, t = z.t, r = 140 * pop(t, 0, .4), x = 180, y = 212; if (r <= 0) return; z.disc(x, y, r, ramp(c, 0, y - r, 0, y + r, z.neon ? ["#1a0b4a", "#05010d"] : ["#1c2a5e", "#46579f"])); z.at(92, 176, -.25, pop(t, .2), function () { z.shape(function () { c.arc(0, 0, 34, .55, 4.9); c.quadraticCurveTo(-12, 2, 29, 17.7); c.closePath(); }, "#ffe08a"); });
      [[268, 142, 7], [292, 196, 9], [246, 176, 4.5], [60, 232, 6]].forEach(function (s, i) { star(c, s[0], s[1], s[2] * pop(t, .3 + i * .1) * (1 + Math.sin(t * 2.4 + i * 2) * .2), "#fff3b8"); }); z.box(70, 236, 220, 96, 34, z.neon ? "#4a37a0" : "#ffffff");       // a pillow
    },
    front: function (z) {                                     // under the blanket
      const c = z.c, t = z.t, y = 292 - Math.sin(t * 1.1) * 3.5, a = z.neon ? ["#6a2bd0", "#ff3df0", "#00f0ff"] : [z.L.accent, z.L.second, z.L.warn]; c.save(); c.beginPath(); roundBox(c, 38, y, 284, 62, 20); c.fillStyle = a[0]; c.fill(); c.clip(); for (let i = 0; i < 7; i++) { c.fillStyle = a[i % 2 ? 1 : 0]; c.fillRect(38 + i * 41, y, 41, 70); c.fillStyle = a[2]; c.beginPath(); c.arc(58 + i * 41, y + 42, 6, 0, TAU); c.fill(); } c.restore(); z.box(38, y, 284, 62, 20, null); z.box(32, y - 9, 296, 24, 12, z.neon ? "#e8dcff" : "#ffffff"); [-46, 46].forEach(function (x) { z.disc(180 + x, y - 6, 11, z.C.hand, 3.4); });
    }
  },
  bye: { ink: "accent",
    mood: "happy", acts: [["wave", .4, 9]], words: -.07, m: { x: 180, y: 296, size: 178 }, rise: true, back: function (z) { z.rays(z.L.accent, 180, 214, 138); z.shape(function (c) { c.moveTo(62, 238); c.lineTo(180, 158); c.lineTo(298, 238); c.closePath(); }, z.neon ? "#2a1a72" : mix(z.L.warn, "#ffffff", .3)); },
    front: function (z) {                                     // it goes home by post, as a packet does
      const c = z.c, b = z.neon ? "#4a37a0" : mix(z.L.warn, "#ffffff", .55); z.shape(function () { c.moveTo(62, 240); c.lineTo(180, 306); c.lineTo(298, 240); c.lineTo(298, 330); c.quadraticCurveTo(298, 338, 290, 338); c.lineTo(70, 338); c.quadraticCurveTo(62, 338, 62, 330); c.closePath(); }, b); z.shape(function () { c.moveTo(62, 336); c.lineTo(156, 292); c.moveTo(298, 336); c.lineTo(204, 292); }, null); z.at(180, 306, 0, pop(z.t, .5), function () { z.disc(0, 0, 17, z.neon ? "#ff2a6d" : "#d8433b"); z.shape(function () { heart(c, 0, 1, 7); }, "#ffffff", 0); });
    }
  },
  ready: { ink: "second",
    mood: "happy", acts: [["hold", .2, 9]], words: -.05, m: { x: 146, y: 338, size: 196 }, jump: [1.0], party: 1.0, back: function (z) { z.rays(z.L.second); },
    front: function (z) {                                     // the clapper board of a film
      const t = z.t, shut = t < .75 ? 1 : Math.max(0, 1 - (t - .75) / .1), open = shut * .55 + Math.max(0, Math.sin((t - 3) * 9)) * (t > 3 && t < 3.35 ? .4 : 0), p = z.spot(62, -60), dark = z.neon ? "#120a33" : "#2f3542"; z.at(p[0] + 56, p[1] + 14, .08, pop(t, .25), function (c) {
        z.box(-58, -34, 116, 78, 8, dark); z.shape(function () { c.moveTo(-14, -14); c.lineTo(22, 8); c.lineTo(-14, 30); c.closePath(); }, z.neon ? "#39ff14" : z.L.warn, 4); const bar = function (y) { z.box(-58, y, 116, 21, 5, "#ffffff"); c.save(); roundBox(c, -56, y + 2, 112, 17, 4); c.clip(); c.fillStyle = dark; for (let i = -1; i < 6; i++) { c.beginPath(); c.moveTo(-58 + i * 26, y + 21); c.lineTo(-46 + i * 26, y); c.lineTo(-33 + i * 26, y); c.lineTo(-45 + i * 26, y + 21); c.fill(); } c.restore(); z.box(-58, y, 116, 21, 5, null); };
        bar(-44); c.save(); c.translate(-54, -46); c.rotate(-open); c.translate(54, 46); bar(-65); c.restore(); }); z.fist(60, -56);
    }
  },
  oops: { ink: "bad",
    mood: "worried", acts: [["ohno", .15, 9]], words: .05, m: { x: 180, y: 322, size: 184 }, back: function (z) { z.rays(z.L.bad, 180, 210, 138); },
    front: function (z) {                                     // somebody pulled the cable
      const t = z.t, c = z.c, q = pop(t, .1), far = 30 + Math.sin(t * 2.2) * 5, y = 322; if (q <= 0) return; [-1, 1].forEach(function (d) { const x = 180 + d * far; z.shape(function () { c.moveTo(180 + d * 164, 340); c.bezierCurveTo(180 + d * 126, 296, 180 + d * 118, y + 8, x + d * 30, y); }, null, 15); c.strokeStyle = z.neon ? z.C.rim[d < 0 ? 0 : 2] : z.L.accent; c.lineWidth = 6; c.stroke(); z.box(Math.min(x + d * 2, x + d * 40), y - 15, 38, 30, 7, z.neon ? "#4a37a0" : "#dfe4ec"); [-7, 7].forEach(function (k) { if (d < 0) z.line([[x, y + k], [x + 13, y + k]], z.edge, 6); }); });
      if (Math.sin(t * 7) > -.2) z.at(182, y - 30, t % .3 > .15 ? .2 : -.15, 1, function () { z.shape(function () { c.moveTo(4, -20); c.lineTo(-11, 3); c.lineTo(-1, 3); c.lineTo(-5, 21); c.lineTo(12, -4); c.lineTo(2, -4); c.closePath(); }, z.neon ? "#39ff14" : "#ffd21f", 4); });
    }
  }
};

// The words: fat letters with a thick edge that jump in one after the other. In one line or two, as big as they fit
function stickerWords(z, text, turn, top, ink) {
  const c = z.c, t = z.t, arabic = /[\u0600-\u06ff]/.test(text), words = text.split(" "), font = function (n) { return "900 " + n + "px Inter, 'Segoe UI', 'Noto Sans Arabic', 'Noto Kufi Arabic', Tahoma, Arial, sans-serif"; }; c.save(); c.textAlign = "center"; c.textBaseline = "alphabetic"; c.direction = arabic ? "rtl" : "ltr"; c.font = font(100);
  const long = function (s) { return c.measureText(s).width; }, all = long(text); let lines = [text];
  if (words.length > 1 && all > 560) { let best = 1e9; for (let i = 1; i < words.length; i++) { const a = words.slice(0, i).join(" "), b = words.slice(i).join(" "), w = Math.max(long(a), long(b)); if (w < best) { best = w; lines = [a, b]; } } }
  const size = Math.min(lines.length > 1 ? 54 : 70, 318 / Math.max.apply(null, lines.map(long)) * 100), high = size * (arabic ? 1.12 : .93), paint = z.neon ? ["#ffffff", "#7df6ff", "#ff6bf4"] : z.L.finish === "glass" ? ["#f3ffdf", "#8be04a", "#2f9a2a"] : z.L.finish === "chrome" ? ["#ffffff", "#ff9be0", "#a566ff"] : null, edge = z.neon ? "#0a0619" : z.edge;
  c.translate(180, top + (lines.length > 1 ? 0 : 14)); c.rotate(turn || 0); let n = 0; const glyphs = [];
  lines.forEach(function (line, k) {
    c.font = font(size); const wide = long(line), y = size * .78 + k * high, parts = arabic ? line.split(" ") : line.split(""); let x = arabic ? wide / 2 : -wide / 2;
    parts.forEach(function (p) { const w = long(p), gap = arabic ? long(" ") : 0; if (p.trim()) glyphs.push({ p: p, x: arabic ? x - w / 2 : x + w / 2, y: y, n: n++, w: w }); x += arabic ? -(w + gap) : w; });
  });
  [0, 1, 2].forEach(function (layer) {
    glyphs.forEach(function (g) {
      const q = pop(t, .12 + g.n * (arabic ? .12 : .035), .34), beat = t > 1.4 ? Math.max(0, Math.sin((t - 1.4) * 4.4 - g.n * .45)) * 3.2 : 0; if (q <= 0) return; c.save(); c.translate(g.x, g.y - size * .36 - beat); c.rotate(arabic ? 0 : (g.n % 2 ? .035 : -.035)); c.scale(q, q); c.font = font(size); c.lineJoin = "round";
      const y = size * .36; if (layer === 0) { c.strokeStyle = c.fillStyle = edge; c.lineWidth = size * .24; c.strokeText(g.p, 0, y + size * .055); c.strokeText(g.p, 0, y); }
      else if (layer === 1) { c.fillStyle = paint ? ramp(c, 0, y - size * .74, 0, y + size * .02, paint) : mix(ink, "#ffffff", z.L.dark ? .06 : .16); c.fillText(g.p, 0, y); }
      else if (!arabic) { c.save(); c.beginPath(); c.rect(-g.w, y - size * .8, g.w * 2, size * .37); c.clip(); c.fillStyle = "rgba(255,255,255," + (paint ? .28 : .2) + ")"; c.fillText(g.p, 0, y); c.restore(); }
      c.restore();
    });
  });
  c.restore();
}

function stickerScene(c, pose, say, t, look) {
  const S = STICKERS[pose] || STICKERS.hello, m = Object.assign({ x: 180, y: 338, size: 190 }, S.m), z = new StickerPen(c, look, t, m), list = S.acts.map(function (a) { return [a[1], a[2], a[0]]; }), jump = (S.jump || []).reduce(function (h, j) { const q = (t - j) / .5; return q > 0 && q < 1 ? Math.max(h, Math.sin(q * Math.PI)) : h; }, 0), up = S.rise ? (1 - backOut(t / .4)) * 120 : 0;
  m.up = (S.hop ? S.hop(t) : 0) + jump * 30 * z.k; const talk = t > .15 && t < 1.1, toss = S.toss === undefined ? -1 : ((t - S.toss) % 2.05) / 1.25, fly = t > (S.toss || 0) && toss > 0 && toss < 1 ? toss : 0;
  if (S.back) S.back(z);
  c.save(); if (S.rise && up > 1) { c.beginPath(); c.rect(0, 0, 360, 342); c.clip(); }
  drawMascot(c, look, { x: m.x, y: m.y + up, size: m.size, t: t, mood: S.mood, lean: m.lean || 0, hop: m.up / z.k, acts: actsAt(list, t), mouth: talk ? [Math.abs(Math.sin(t * 13)) * .75, .2] : S.mood === "asleep" || S.still || S.mood === "worried" ? [0, 0] : [0, 0], gaze: [0, 0], floor: false, sign: "", capLift: fly ? Math.sin(fly * Math.PI) * 6.5 : 0, capTurn: fly ? fly * TAU : 0, squash: t < .5 ? Math.sin(clamp(t / .5) * Math.PI) * .06 : 0 });
  c.restore(); if (S.front) S.front(z);
  if (say) stickerWords(z, say, S.words, S.at || 18, z.L[S.ink] || S.ink);
}

const _cut = {};
// Draws a sticker on a canvas of n x n pixels: the scene, cut out with a border around everything
function paintSticker(c, n, pose, say, t, look) {
  const sheet = function (name) { const s = _cut[name] = _cut[name] || document.createElement("canvas"); if (s.height !== n) s.width = s.height = n; const g = s.getContext("2d"); g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = "source-over"; g.clearRect(0, 0, n, n); return g; };
  const neon = look.finish === "neon", chrome = look.finish === "chrome", a = sheet("scene"), z = n / STICKER, shrink = .93, scene = function (g) { g.save(); g.setTransform(z * shrink, 0, 0, z * shrink, n * (1 - shrink) / 2, n * (1 - shrink) / 2); stickerScene(g, pose, say, t, look); g.restore(); };
  if (neon) lights.on = false; scene(a); lights.on = true;          // (the border follows the shapes, not their glow)
  const ring = function (r, paint, shadow) { const b = sheet("ring"); for (let i = 0; i < 20; i++) b.drawImage(_cut.scene, Math.cos(i * TAU / 20) * r * z, Math.sin(i * TAU / 20) * r * z); b.globalCompositeOperation = "source-in"; b.fillStyle = typeof paint === "function" ? paint(b) : paint; b.fillRect(0, 0, n, n); c.save(); if (shadow) { c.shadowColor = "rgba(0,0,0,.3)"; c.shadowBlur = 7 * z; c.shadowOffsetY = 3 * z; } c.drawImage(_cut.ring, 0, 0); c.restore(); };
  c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, n, n);
  if (neon) { ring(9.5, function (b) { return ramp(b, 0, 0, n, n, ["#00f0ff", "#8a5bff", "#ff3df0"]); }); ring(7, "#0a0619"); a.clearRect(0, 0, n, n); scene(a); }
  else if (chrome) { ring(10, function (b) { return ramp(b, 0, 0, n, n, ["#ff8fdc", "#8ad8ff", "#c9a2ff", "#ffe48a"]); }, true); ring(6.5, "#ffffff"); }
  else ring(8.5, "#ffffff", true);
  c.drawImage(_cut.scene, 0, 0); const S = STICKERS[pose] || STICKERS.hello, m = S.m || {}, thrown = t - (S.party === undefined ? 1e9 : S.party); if (thrown > 0 && thrown < 2.2) { c.setTransform(z, 0, 0, z, (m.x || 180) * z, (m.y || 338) * z); confetti(c, look, thrown); c.setTransform(1, 0, 0, 1, 0, 0); }
}

// ---------- in the chat ----------
// A sticker is a message of its own. fresh: it has just come, so it moves when it comes into view; an old one stands
// still. A tap plays it again.
function stickerView(sticker, fresh) {
  const c = document.createElement("canvas"), n = Math.round(188 * Math.min(2, Math.max(1.5, window.devicePixelRatio || 1))); c.width = c.height = n; c.className = "sticker"; c.setAttribute("role", "img"); c.setAttribute("aria-label", "Packo: " + sticker.say); c.title = "Play it again"; let from = null, last = 0, seen = null;
  const ends = (STICKERS[sticker.pose] || {}).long || STICKER_ENDS;
  const draw = function (t) { paintSticker(c.getContext("2d"), n, sticker.pose, sticker.say, t, pageLook()); };
  const run = function (now) { if (from === null) return; const t = (now - from) / 1000; if (t > ends || !c.isConnected) { from = null; draw(ends); return; } if (!document.hidden && now - last > 30) { last = now; draw(Math.max(0, t)); } requestAnimationFrame(run); };
  const play = function () { if (calmMotion()) return; const on = from !== null; from = performance.now(); if (!on) requestAnimationFrame(run); };
  draw(fresh && !calmMotion() ? 0 : ends); onLook(c, function () { if (from === null) draw(ends); }); c.onclick = play;
  if (document.fonts) document.fonts.load("900 40px Inter").then(function () { if (from === null && (!fresh || calmMotion())) draw(ends); }).catch(function () {});
  if (fresh && window.IntersectionObserver) { seen = new IntersectionObserver(function (e) { if (e[0].isIntersecting) { seen.disconnect(); setTimeout(play, 120); } }, { threshold: .55 }); seen.observe(c); } else if (fresh) setTimeout(play, 200);
  return c;
}

// Packo behind the message box, for as long as you are in the chat. It reads along while you write, thinks while the
// answer comes, is glad about it, and ducks when you scroll up to read. On a wide screen it stands beside the box.
class Peek {
  constructor(bar, chat) {
    const self = this, c = this.canvas = document.createElement("canvas"), b = this.touch = document.createElement("button"); this.bar = bar; this.chat = chat; this.on = false; this.up = 0; this.busy = this.reading = false; this.dots = 0; this.woke = 0; this.start = performance.now(); let last = 0;
    this.life = new Life("page"); this.life.next = 5; c.className = "peek"; c.setAttribute("aria-hidden", "true"); b.type = "button"; b.className = "peek-touch"; b.title = "Packo"; b.setAttribute("aria-label", "Packo, the mascot"); b.onclick = function () { self.wake(); self.life.poke(); self.draw(); }; bar.appendChild(c); bar.appendChild(b);
    const look = function (x, y) { const r = c.getBoundingClientRect(), dx = x - r.left - r.width * self.mid, dy = y - r.top - r.height * .5, d = Math.hypot(dx, dy) || 1, q = Math.min(1, d / 190); return [dx / d * q, dy / d * q]; };
    window.addEventListener("pointermove", function (e) { if (self.on && e.pointerType !== "touch") { self.wake(); const v = look(e.clientX, e.clientY); self.life.pointer(v[0], v[1]); } }, { passive: true });
    bar.addEventListener("input", function (e) { const f = e.target; if (!self.on || !f || f.tagName !== "TEXTAREA") return; self.wake(); const r = f.getBoundingClientRect(), v = look(r.left + Math.min(r.width, 14 + 8 * (String(f.value).split("\n").pop().length % 90)), r.top + r.height / 2); self.life.listen(v[0], v[1]); }, true);
    chat.addEventListener("scroll", function () { self.reading = !self.beside && chat.scrollHeight - chat.scrollTop - chat.clientHeight > 90; }, { passive: true }); window.addEventListener("resize", function () { self.size(); });
    const run = function (now) { const quiet = now / 1000 - self.woke; if (self.on && !document.hidden && c.offsetParent && !calmMotion() && now - last > (self.moving || self.busy || quiet < 12 ? 32 : self.life.asleep ? 160 : 80)) { last = now; self.draw(); } requestAnimationFrame(run); }; requestAnimationFrame(run); onLook(c, function () { if (self.on) { self.life.dress(); self.draw(); } }); this.size();
  }
  wake() { this.woke = performance.now() / 1000; }
  size() {
    const wide = this.beside = this.chat.clientWidth >= this.bar.offsetWidth + 2 * 146, z = Math.min(2, window.devicePixelRatio || 1), box = wide ? [136, 184] : [168, window.innerWidth < 600 ? 94 : 110]; this.box = box; this.z = z; this.tall = wide ? 132 : window.innerWidth < 600 ? 96 : 114; this.mid = wide ? .5 : .66; const c = this.canvas; c.width = box[0] * z; c.height = box[1] * z; c.style.width = box[0] + "px"; c.style.height = box[1] + "px"; [c, this.touch].forEach(function (n) { n.classList.toggle("beside", wide); }); if (wide) this.reading = false; this.chat.classList.toggle("with-peek", this.on && !wide); this.draw();
  }
  show(on) { if (this.on === !!on) return; this.on = !!on; this.wake(); this.size(); this.canvas.hidden = this.touch.hidden = !this.on; if (on) { this.up = 0; this.life.t = (performance.now() - this.start) / 1000; this.life.seen = this.life.t; this.life.asleep = false; this.life.set("happy", 1.6); this.life.act("wave", 1.8); if (this.beside) this.life.enter = this.life.t; } this.draw(); }
  think(on) { this.wake(); this.life.awake(); this.busy = !!on; this.life.base = on ? "thinking" : "calm"; if (on) { this.life.act("think", 2.8); this.life.next = this.life.t + 3; } else this.life.list.forEach(function (a) { a[1] = Math.min(a[1], this.life.t + .3); }, this); this.draw(); }
  // what it makes of an answer
  got(reply) { const l = this.life; this.wake(); if (!this.on) return; if (reply.graded === "right") l.right(); else if (reply.graded === "wrong") l.wrong(); else { l.set("happy", 1.8); l.jumps.push(l.t); l.act(["thumb", "both", "right"][l.told++ % 3], 1.5); l.look = [-.7, -.8]; l.lookAt = l.t + 2; } this.draw(); }
  fail() { this.wake(); this.life.set("worried", 4); this.life.act("ohno", 2.4); this.draw(); }
  draw() {
    if (!this.on || !this.box) return; const c = this.canvas.getContext("2d"), z = this.z, w = this.box[0], h = this.box[1], t = (performance.now() - this.start) / 1000, l = this.life, still = calmMotion(), k = this.tall / 200, peep = this.reading && !this.busy ? (t % 7 > 5.6 ? 82 : 134) : 40;
    const want = this.beside ? 0 : peep, dt = Math.min(.1, t - (this.was || t)); this.was = t; if (still) this.low = want; else { if (this.low === undefined || this.up === 0) { this.low = this.beside ? 0 : 190; this.up = 1; } this.low += (want - this.low) * Math.min(1, dt * 9); } this.moving = Math.abs(want - this.low) > .6;
    c.setTransform(z, 0, 0, z, 0, 0); c.clearRect(0, 0, w, h); const p = still ? { t: 1, mood: l.mood || l.base } : l.step(t).over({}); p.x = w * this.mid; p.y = this.beside ? h - 8 : h + this.low * k; p.size = this.tall; if (this.busy) p.sign = ""; drawMascot(c, pageLook(), p);
    this.dots += ((this.busy ? 1 : 0) - this.dots) * (still ? 1 : Math.min(1, dt * 8)); if (this.dots > .03) this.cloud(c, this.beside ? 32 : p.x - 60 * k - 25, this.beside ? 36 : 40, this.dots, t);
    packoSays(l, this.bar, this.canvas, this.mid, this.beside ? .2 : .2);
  }
  cloud(c, x, y, q, t) {                                       // three dots in a thought cloud
    const look = pageLook(), neon = look.finish === "neon", C = mascotColors(look), dot = function (a, b, r) { c.beginPath(); c.arc(a, b, r, 0, TAU); c.fill(); c.stroke(); }; c.save(); c.translate(x, y); c.scale(q, q); c.fillStyle = neon ? "#120a33" : "#ffffff"; c.strokeStyle = neon ? C.rim[1] : C.edge; c.lineWidth = 2; roundBox(c, -23, -13, 46, 24, 12); c.fill(); c.stroke(); dot(20, 16, 3.6); dot(26, 23, 2.2); for (let i = 0; i < 3; i++) { c.fillStyle = look.accent; c.beginPath(); c.arc(-11 + i * 11, -1 - Math.max(0, Math.sin(t * 6 - i * .9)) * 4, 3.3, 0, TAU); c.fill(); } c.restore();
  }
}
