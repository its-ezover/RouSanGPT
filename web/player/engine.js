// The drawing engine of the lessons. A lesson is drawn live on a canvas while the voice talks.
//
// One rule makes everything else easy: draw(t) always gives the same picture for the same t. So
// pausing, going back, jumping to a sentence and saving as a video all work by themselves.
//
//   const film = new Film(lesson, look);     film.length            seconds
//   film.draw(ctx, t);                       film.sentenceAt(t)     { scene, beat, words }
//
// A lesson has scenes, a scene has beats: what the voice says and what happens while it says it.
// "@word" in an action means: exactly when that word is said (see actionTime).
"use strict";

const W = 1920, H = 1080;
const STAGES = {};                       // name -> class, filled by stages/*.js

// ---------- time ----------
const clamp = function (q) { return q < 0 ? 0 : q > 1 ? 1 : q; };
const ease = function (q) { q = clamp(q); return q < .5 ? 4 * q * q * q : 1 - Math.pow(-2 * q + 2, 3) / 2; };
const easeOut = function (q) { q = clamp(q); return 1 - Math.pow(1 - q, 3); };
const spring = function (q) { q = clamp(q); return q === 0 || q === 1 ? q : Math.pow(2, -9 * q) * Math.sin((q * 9 - .75) * 2.0944) + 1; };
const since = function (t, start, length) { return clamp((t - start) / (length || .5)); };
const between = function (a, b, q) { return a + (b - a) * q; };
// "2^9 - 2" is written with a small high 9, as in a book
const POWERS = { 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹", n: "ⁿ", i: "ⁱ", m: "ᵐ", k: "ᵏ", b: "ᵇ", e: "ᵉ", d: "ᵈ", "-": "⁻", "+": "⁺", ".": "·" };
const raised = function (text) {          // "2^8" becomes 2⁸, "2^(m-1)" becomes 2ᵐ⁻¹; what can't be raised stays as it is
  return String(text).replace(/\^(-?\d+(?:\.\d+)?|[nimkbed]\b|\([\dnimkbed+-]+\))/g, function (m, e) { return e.replace(/[()]/g, "").replace(/./g, function (d) { return POWERS[d]; }); });
};

// A value that changes at given moments: keys [[t, value], ...], each change takes `length` s
class Track {
  constructor(value, length) { this.keys = [[-1e9, value]]; this.length = length || .5; }
  set(t, value) { this.keys.push([t, value]); return this; }
  get last() { return this.keys[this.keys.length - 1][1]; }
  at(t) {
    let k = this.keys.length - 1;
    while (k > 0 && this.keys[k][0] > t) k--;
    const key = this.keys[k];
    if (k === 0) return key[1];
    const q = ease((t - key[0]) / this.length), a = this.keys[k - 1][1], b = key[1];
    if (q >= 1) return b;
    if (typeof b === "number" && typeof a === "number") return between(a, b, q);
    if (Array.isArray(b) && Array.isArray(a) && typeof b[0] === "number") return b.map(function (v, i) { return between(a[i], v, q); });
    return q < .5 ? a : b;
  }
  step(t) { let k = this.keys.length - 1; while (k > 0 && this.keys[k][0] > t) k--; return this.keys[k]; }   // [since, value]
}

// ---------- the pen: everything a stage draws with, in the colours of the look ----------
class Pen {
  // big: larger words for a small picture. geometricPrecision: without it some computers round the width of every
  // letter to whole pixels, and a word is then wider there than its place
  constructor(ctx, look, big) { this.c = ctx; this.look = look; this.log = null; this.big = big || 1; ctx.textRendering = "geometricPrecision"; }
  color(name) { return this.look[name] || name; }
  font(size, weight) { return (weight || 600) + " " + size + "px " + this.look.font; }
  // text that never runs out of its place: opts.max = the most width; it shrinks down to 70%, then breaks into lines
  text(str, x, y, opts) {
    const o = opts || {}, c = this.c;
    str = raised(str);
    if (!str) return 0;
    let size = (o.size || 34) * this.big;
    c.save();
    c.font = this.font(size, o.weight);
    let w = c.measureText(str).width;
    if (o.max && w * .82 > o.max && o.two) { c.restore(); return this.text(str, x, y, Object.assign({}, o, { size: o.two, two: 0, lines: 2 })); }      // much too long for one line: two smaller ones
    if (o.max && w > o.max) {
      if (o.lines > 1) {
        const lines = this.wrap(str, o.max, size, o.weight, o.lines);
        const lh = size * 1.28, top = y - (o.base === "top" ? 0 : (lines.length - 1) * lh * (o.base === "bottom" ? 1 : .5));
        c.restore();
        const self = this;
        lines.forEach(function (l, i) { self.text(l, x, top + i * lh, Object.assign({}, o, { lines: 1, base: o.base === "top" ? "top" : o.base })); });
        return o.max;
      }
      size = Math.max(size * .7, size * o.max / w);
      c.font = this.font(size, o.weight); w = c.measureText(str).width;
    }
    c.textAlign = o.align || "center"; c.textBaseline = { top: "top", bottom: "alphabetic" }[o.base] || "middle";
    c.globalAlpha *= o.alpha === undefined ? 1 : o.alpha;
    if (o.halo) { c.strokeStyle = o.halo; c.lineWidth = size * .28; c.lineJoin = "round"; c.strokeText(str, x, y); }
    c.fillStyle = this.color(o.color || "text");
    c.fillText(str, x, y);
    if (this.log && c.globalAlpha > .55 && !o.quiet) {
      const m = c.getTransform(), left = x - (c.textAlign === "center" ? w / 2 : c.textAlign === "right" ? w : 0);
      const top = y - (c.textBaseline === "top" ? 0 : c.textBaseline === "middle" ? size * .5 : size * .8);
      this.log.push({ text: str, size: size * Math.hypot(m.c, m.d), max: o.max || 0, wide: w, box: [m.a * left + m.e, m.d * top + m.f, m.a * w, m.d * size] });
    }
    c.restore();
    return w;
  }
  wrap(str, max, size, weight, most) {
    this.c.font = this.font(size, weight);
    const out = [""], words = raised(str).split(" ");
    for (const w of words) {
      const next = out[out.length - 1] ? out[out.length - 1] + " " + w : w;
      if (this.c.measureText(next).width <= max || !out[out.length - 1] || out.length >= (most || 9)) out[out.length - 1] = next; else out.push(w);
    }
    return out;
  }
  width(str, size, weight) { this.c.save(); this.c.font = this.font(size * this.big, weight); const w = this.c.measureText(raised(str)).width; this.c.restore(); return w; }
  box(x, y, w, h, o) {
    const c = this.c, L = this.look; o = o || {};
    const r = o.radius === undefined ? Math.min(L.radius, h / 2) : o.radius;
    c.save();
    if (o.alpha !== undefined) c.globalAlpha *= o.alpha;
    if (o.lift && L.finish !== "neon") { c.save(); c.shadowColor = L.dark ? "rgba(0,0,0,.45)" : "rgba(30,40,70,.13)"; c.shadowBlur = 24; c.shadowOffsetY = 8; c.fillStyle = L.dark ? "#000" : "#fff"; roundBox(c, x, y, w, h, r); c.fillStyle = this.color(o.fill || "panel"); c.fill(); c.restore(); }
    roundBox(c, x, y, w, h, r);
    if (o.fill !== null) {
      c.fillStyle = this.color(o.fill || "panel"); c.fill();
      if (L.finish === "glass" && !o.plain) { const g = c.createLinearGradient(0, y, 0, y + h); g.addColorStop(0, "rgba(255,255,255,.55)"); g.addColorStop(.48, "rgba(255,255,255,.12)"); g.addColorStop(.5, "rgba(255,255,255,0)"); c.fillStyle = g; c.fill(); }
      if (L.finish === "chrome" && !o.plain) { const g = c.createLinearGradient(x, y, x + w, y + h); g.addColorStop(0, "rgba(255,255,255,.5)"); g.addColorStop(.5, "rgba(255,255,255,0)"); g.addColorStop(1, "rgba(255,255,255,.28)"); c.fillStyle = g; c.fill(); }
    }
    if (o.line !== null) {
      if (o.dash) c.setLineDash(o.dash);
      if (L.finish === "neon" && !o.plain) { c.strokeStyle = fade(this.color(o.line || "panelLine"), .3); c.lineWidth = (o.width || 2.5) + 6; c.stroke(); }
      c.strokeStyle = this.color(o.line || "panelLine"); c.lineWidth = o.width || 2.5; c.stroke();
    }
    c.restore();
  }
  // a packet, a segment, a message: a small box with a name. kind: "" (data), "ack", "bad", "soft"
  chip(label, x, y, o) {
    o = o || {};
    const size = o.size || (o.h || 52) * .5, h = (o.h || 52) * this.big, w = o.w || Math.min(o.max || 1e9, Math.max(h * 1.15, this.width(label, size, 750) + h * .7));
    const fill = { ack: "good", bad: "bad", second: "second", warn: "warn", soft: "soft" }[o.kind] || o.fill || "accent", c = this.c;
    c.save(); c.translate(x, y); if (o.turn) c.rotate(o.turn); if (o.scale !== undefined) c.scale(o.scale, o.scale); if (o.alpha !== undefined) c.globalAlpha *= o.alpha;
    if (this.look.finish === "neon") this.box(-w / 2, -h / 2, w, h, { fill: mix(this.color("bg0"), this.color(fill), .24), line: fill, width: 3, radius: 4 });
    else this.box(-w / 2, -h / 2, w, h, { fill: fill, line: null, radius: Math.min(this.look.radius * .7, h * .32) });
    if (!o.quiet) this.text(label, 0, h * .03, { size: size, weight: 750, max: w - 12, color: this.look.finish === "neon" ? "text" : o.kind === "soft" ? "text" : "on" });
    c.restore();
    return w;
  }
  line(points, o) {
    const c = this.c; o = o || {};
    c.save(); if (o.alpha !== undefined) c.globalAlpha *= o.alpha; if (o.dash) { c.setLineDash(o.dash); c.lineDashOffset = o.offset || 0; }
    c.lineCap = o.cap || "round"; c.lineJoin = "round"; c.beginPath();
    points.forEach(function (p, i) { if (i) c.lineTo(p[0], p[1]); else c.moveTo(p[0], p[1]); });
    if (this.look.finish === "neon" && !o.plain) { c.strokeStyle = fade(this.color(o.color || "line"), .25); c.lineWidth = (o.width || 4) + 7; c.stroke(); }
    c.strokeStyle = this.color(o.color || "line"); c.lineWidth = o.width || 4; c.stroke();
    if (o.arrow) {
      const a = points[points.length - 2], b = points[points.length - 1], an = Math.atan2(b[1] - a[1], b[0] - a[0]), z = o.arrow === true ? 18 : o.arrow;
      c.setLineDash([]); c.fillStyle = this.color(o.color || "line"); c.beginPath(); c.moveTo(b[0], b[1]);
      c.lineTo(b[0] - z * Math.cos(an - .45), b[1] - z * Math.sin(an - .45)); c.lineTo(b[0] - z * Math.cos(an + .45), b[1] - z * Math.sin(an + .45)); c.closePath(); c.fill();
    }
    c.restore();
  }
  // a cross where something is lost, a tick where something is right (q: 0..1 draws itself)
  cross(x, y, r, q, color) { const a = clamp(q * 2), b = clamp(q * 2 - 1); if (a) this.line([[x - r, y - r], [x - r + 2 * r * a, y - r + 2 * r * a]], { color: color || "bad", width: r * .38 }); if (b) this.line([[x + r, y - r], [x + r - 2 * r * b, y - r + 2 * r * b]], { color: color || "bad", width: r * .38 }); }
  tick(x, y, r, q, color) { const a = clamp(q * 2.4), b = clamp((q - .4) / .6), p = [x - r, y], m = [x - r * .3, y + r * .7], e = [x + r, y - r * .75]; this.line([p, [between(p[0], m[0], a), between(p[1], m[1], a)]], { color: color || "good", width: r * .36 }); if (b) this.line([m, [between(m[0], e[0], b), between(m[1], e[1], b)]], { color: color || "good", width: r * .36 }); }
  clock(x, y, r, q, color) {
    const c = this.c; this.box(x - r, y - r, 2 * r, 2 * r, { radius: r, fill: "panel", line: color || "warn", width: 4 });
    c.save(); c.fillStyle = this.color(color || "warn"); c.globalAlpha *= .3; c.beginPath(); c.moveTo(x, y); c.arc(x, y, r - 5, -Math.PI / 2, -Math.PI / 2 + q * Math.PI * 2); c.closePath(); c.fill(); c.restore();
    this.line([[x, y], [x + Math.sin(q * Math.PI * 2) * r * .62, y - Math.cos(q * Math.PI * 2) * r * .62]], { color: color || "warn", width: 5, plain: true });
  }
  ring(b, q, color) { const s = 1 + (1 - q) * .25, pad = 14; this.box(b[0] - pad - (s - 1) * b[2] / 2, b[1] - pad - (s - 1) * b[3] / 2, b[2] * s + pad * 2, b[3] * s + pad * 2, { fill: null, line: color || "warn", width: 6, radius: Math.min(26, b[3] / 2 + pad), alpha: q }); }
  icon(kind, x, y, size, o) { drawIcon(this, kind, x, y, size, o || {}); }
}

// ---------- device icons: one hand, every look ----------
function drawIcon(p, kind, x, y, s, o) {
  const c = p.c, L = p.look, on = o.on, edge = on ? "accent" : "muted", body = on ? "soft" : "panel", w = Math.max(3, s * .034);
  const b = function (x0, y0, w0, h0, r, fill) { p.box(x0 * s, y0 * s, w0 * s, h0 * s, { radius: r * s, fill: fill || body, line: edge, width: w }); };
  const l = function (pts, color, width) { p.line(pts.map(function (q) { return [q[0] * s, q[1] * s]; }), { color: color || edge, width: width || w, plain: true }); };
  const dot = function (x0, y0, r, color) { c.fillStyle = p.color(color || "good"); c.beginPath(); c.arc(x0 * s, y0 * s, r * s, 0, 7); c.fill(); };
  c.save(); c.translate(x, y); if (o.scale !== undefined) c.scale(o.scale, o.scale); if (o.alpha !== undefined) c.globalAlpha *= o.alpha;
  if (kind === "laptop" || kind === "host") { b(-.38, -.36, .76, .52, .05); b(-.31, -.29, .62, .38, .02, "soft"); p.box(-.5 * s, .19 * s, s, .09 * s, { radius: .045 * s, fill: edge, line: null, plain: true }); }
  else if (kind === "server") { [-.42, -.13, .16].forEach(function (y0, i) { b(-.32, y0, .64, .25, .05); dot(-.2, y0 + .125, .035, i === 1 && o.busy ? "warn" : "good"); l([[-.05, y0 + .125], [.22, y0 + .125]]); }); }
  else if (kind === "router") {
    c.save(); c.scale(1, .62); c.fillStyle = p.color(body); c.strokeStyle = p.color(edge); c.lineWidth = w * 1.15; c.beginPath(); c.arc(0, 0, .5 * s, 0, 7); c.fill(); c.stroke(); c.restore();
    [0, 1, 2, 3].forEach(function (k) { const a = k * Math.PI / 2 + Math.PI / 4, dx = Math.cos(a), dy = Math.sin(a) * .62; p.line([[dx * .1 * s, dy * .1 * s], [dx * .36 * s, dy * .36 * s]], { color: on ? "accent" : "text", width: w * 1.1, arrow: s * .11, plain: true }); });
  } else if (kind === "switch") { b(-.5, -.2, 1, .4, .06); [-.32, -.11, .1, .31].forEach(function (x0, i) { b(x0 - .075, -.06, .15, .17, .02, "bg0"); dot(x0, -.13, .022, "good"); }); }
  else if (kind === "cloud") { c.fillStyle = p.color(body); c.strokeStyle = p.color(edge); c.lineWidth = w; c.beginPath(); c.moveTo(-.3 * s, .22 * s); c.bezierCurveTo(-.62 * s, .22 * s, -.6 * s, -.16 * s, -.32 * s, -.14 * s); c.bezierCurveTo(-.26 * s, -.44 * s, .14 * s, -.46 * s, .2 * s, -.18 * s); c.bezierCurveTo(.56 * s, -.24 * s, .62 * s, .22 * s, .3 * s, .22 * s); c.closePath(); c.fill(); c.stroke(); }
  else if (kind === "phone") { b(-.2, -.42, .4, .84, .07); b(-.15, -.33, .3, .6, .02, "soft"); dot(0, .345, .03, edge); }
  else if (kind === "browser") { b(-.46, -.36, .92, .72, .06); l([[-.46, -.19], [.46, -.19]]); [-.37, -.28, -.19].forEach(function (x0, i) { dot(x0, -.275, .03, ["bad", "warn", "good"][i]); }); }
  else if (kind === "database") { c.fillStyle = p.color(body); c.strokeStyle = p.color(edge); c.lineWidth = w; [.26, 0, -.26].forEach(function (y0) { c.beginPath(); c.ellipse(0, (y0 + .1) * s, .34 * s, .11 * s, 0, 0, Math.PI); c.lineTo(-.34 * s, (y0 - .1) * s); c.lineTo(.34 * s, (y0 - .1) * s); c.lineTo(.34 * s, (y0 + .1) * s); c.fill(); c.stroke(); c.beginPath(); c.ellipse(0, (y0 - .1) * s, .34 * s, .11 * s, 0, 0, 7); c.fill(); c.stroke(); }); }
  else if (kind === "person") { dot(0, -.24, .17, edge); c.fillStyle = p.color(edge); c.beginPath(); c.arc(0, .36 * s, .34 * s, Math.PI, 0); c.fill(); }
  else if (kind === "firewall") { b(-.4, -.36, .8, .72, .03); [-.12, .12].forEach(function (y0) { l([[-.4, y0], [.4, y0]]); }); l([[0, -.36], [0, -.12]]); l([[-.2, -.12], [-.2, .12]]); l([[.2, -.12], [.2, .12]]); l([[0, .12], [0, .36]]); }
  else if (kind === "printer") { b(-.24, -.42, .48, .34, .02, "soft"); b(-.42, -.14, .84, .4, .06); b(-.26, .08, .52, .34, .02, "soft"); dot(.3, -.03, .035, "good"); }
  else if (MORE_ICONS[kind]) MORE_ICONS[kind]({ c: c, p: p, s: s, w: w, b: b, l: l, dot: dot, on: on, edge: edge, body: body,
    shape: function (pts, fill, line) { c.beginPath(); pts.forEach(function (q, i) { if (i) c.lineTo(q[0] * s, q[1] * s); else c.moveTo(q[0] * s, q[1] * s); }); c.closePath(); c.fillStyle = p.color(fill || body); c.fill(); if (line !== null) { c.strokeStyle = p.color(line || edge); c.lineWidth = w; c.lineJoin = "round"; c.stroke(); } },
    arc: function (x0, y0, r, from, to, color, width) { c.beginPath(); c.arc(x0 * s, y0 * s, r * s, from, to); c.strokeStyle = p.color(color || edge); c.lineWidth = width || w * 1.2; c.lineCap = "round"; c.stroke(); } });
  else b(-.4, -.3, .8, .6, .08);
  c.restore();
}

// The special ones: each says at once what it is. i has the pens of drawIcon
const MORE_ICONS = {
  pc(i) { i.b(-.44, -.42, .88, .6, .05); i.b(-.37, -.35, .74, .46, .02, "soft"); i.l([[0, .18], [0, .32]], i.edge, i.w * 1.6); i.b(-.24, .32, .48, .08, .04); },
  attacker(i) {                                                 // a hood, and two red eyes
    i.c.beginPath(); i.c.moveTo(-.42 * i.s, .42 * i.s); i.c.bezierCurveTo(-.4 * i.s, .1 * i.s, -.34 * i.s, .04 * i.s, -.28 * i.s, -.08 * i.s); i.c.bezierCurveTo(-.3 * i.s, -.36 * i.s, -.1 * i.s, -.46 * i.s, 0, -.46 * i.s); i.c.bezierCurveTo(.1 * i.s, -.46 * i.s, .3 * i.s, -.36 * i.s, .28 * i.s, -.08 * i.s); i.c.bezierCurveTo(.34 * i.s, .04 * i.s, .4 * i.s, .1 * i.s, .42 * i.s, .42 * i.s); i.c.closePath(); i.c.fillStyle = i.p.color(i.edge); i.c.fill();
    i.c.beginPath(); i.c.ellipse(0, -.15 * i.s, .17 * i.s, .2 * i.s, 0, 0, 7); i.c.fillStyle = i.p.color("panel"); i.c.fill(); i.dot(-.07, -.15, .034, "bad"); i.dot(.07, -.15, .034, "bad");
  },
  wifi(i) { i.b(-.4, .08, .8, .28, .06); [-.24, -.1].forEach(function (x) { i.dot(x, .22, .035, "good"); }); i.l([[.24, .08], [.24, -.1]]); i.dot(-.02, -.02, .045, i.edge); [.15, .28, .41].forEach(function (r) { i.arc(-.02, -.02, r, -Math.PI * .75, -Math.PI * .25); }); },
  tower(i) { i.l([[-.24, .44], [0, -.2]]); i.l([[.24, .44], [0, -.2]]); i.l([[-.17, .25], [.17, .25]]); i.l([[-.1, .06], [.1, .06]]); i.l([[-.17, .25], [.1, .06]]); i.dot(0, -.24, .06, i.edge); [.18, .32].forEach(function (r) { i.arc(0, -.24, r, -Math.PI * .25, Math.PI * .25); i.arc(0, -.24, r, Math.PI * .75, Math.PI * 1.25); }); },
  satellite(i) { i.c.save(); i.c.rotate(-.5); i.b(-.13, -.17, .26, .34, .04); [[-.48, -.1], [.2, -.1]].forEach(function (q) { i.b(q[0], q[1], .28, .2, .02, "soft"); i.l([[q[0] + .14, q[1]], [q[0] + .14, q[1] + .2]]); }); i.l([[-.2, 0], [-.13, 0]]); i.l([[.13, 0], [.2, 0]]); i.c.restore(); i.arc(.1, .2, .1, .1, Math.PI * .6); i.arc(.1, .2, .21, .1, Math.PI * .6); },
  house(i) { i.b(-.32, -.06, .64, .46, .03); i.shape([[-.44, -.02], [0, -.42], [.44, -.02]], "soft"); i.b(-.08, .14, .16, .26, .02, "bg0"); },
  building(i) { i.b(-.3, -.44, .6, .86, .03); [-.32, -.14, .04].forEach(function (y) { [-.2, -.05, .1].forEach(function (x) { i.p.box(x * i.s, y * i.s, .1 * i.s, .1 * i.s, { radius: .01 * i.s, fill: i.edge, line: null, plain: true }); }); }); i.b(-.08, .22, .16, .2, .02, "bg0"); },
  bank(i) { i.shape([[-.44, -.16], [0, -.42], [.44, -.16]], "soft"); [-.32, -.12, .08, .28].forEach(function (x) { i.b(x - .02, -.13, .09, .38, .01); }); i.b(-.44, .27, .88, .12, .02); i.dot(0, -.25, .045, "warn"); },
  shop(i) { i.b(-.38, -.1, .76, .5, .03); i.b(-.08, .1, .2, .3, .02, "bg0"); i.b(-.3, .06, .16, .16, .01, "soft"); [0, 1, 2, 3].forEach(function (k) { const x = -.44 + k * .22; i.shape([[x, -.38], [x + .22, -.38], [x + .22, -.1], [x + .11, -.04], [x, -.1]], k % 2 ? "panel" : "soft"); }); },
  camera(i) { i.c.save(); i.c.rotate(.18); i.b(-.38, -.28, .6, .28, .05); i.b(.22, -.22, .14, .16, .02, "soft"); i.dot(-.28, -.14, .04, "bad"); i.c.restore(); i.l([[-.1, .04], [-.1, .28]]); i.b(-.26, .28, .32, .1, .03); },
  modem(i) { i.b(-.42, -.12, .84, .34, .06); [-.28, -.16, -.04].forEach(function (x, k) { i.dot(x, .05, .035, k < 2 ? "good" : "warn"); }); i.l([[.1, .05], [.3, .05]]); i.l([[-.42, .3], [.42, .3]], i.edge, i.w * .8); i.l([[0, -.12], [0, -.34]]); i.dot(0, -.36, .05, i.edge); },
  lock(i) { i.arc(0, -.1, .2, Math.PI, 0, i.edge, i.w * 2); i.l([[-.2, -.1], [-.2, .02]], i.edge, i.w * 2); i.l([[.2, -.1], [.2, .02]], i.edge, i.w * 2); i.b(-.32, 0, .64, .42, .07); i.dot(0, .17, .06, i.edge); i.l([[0, .18], [0, .3]], i.edge, i.w * 1.4); },
  key(i) { i.arc(-.22, 0, .17, 0, 7, i.edge, i.w * 2); i.l([[-.05, 0], [.44, 0]], i.edge, i.w * 2); i.l([[.4, 0], [.4, .16]], i.edge, i.w * 2); i.l([[.26, 0], [.26, .12]], i.edge, i.w * 2); },
  gear(i) { i.c.beginPath(); for (let k = 0; k < 32; k++) { const a = k * Math.PI / 16 + Math.PI / 32, r = (k % 4 < 2 ? .42 : .31) * i.s; if (k) i.c.lineTo(Math.cos(a) * r, Math.sin(a) * r); else i.c.moveTo(Math.cos(a) * r, Math.sin(a) * r); } i.c.closePath(); i.c.fillStyle = i.p.color(i.body); i.c.fill(); i.c.strokeStyle = i.p.color(i.edge); i.c.lineWidth = i.w; i.c.lineJoin = "round"; i.c.stroke(); i.arc(0, 0, .13, 0, 7); },
  telephone(i) { i.shape([[-.3, -.04], [.3, -.04], [.42, .36], [-.42, .36]]); i.arc(0, -.02, .36, Math.PI * 1.12, Math.PI * 1.88, i.edge, i.w * 3.4); i.b(-.46, -.2, .2, .15, .04); i.b(.26, -.2, .2, .15, .04); i.arc(0, .16, .12, 0, 7); i.dot(0, .16, .035, i.edge); },
  mail(i) { i.b(-.42, -.28, .84, .56, .05); i.l([[-.4, -.25], [0, .06], [.4, -.25]]); },
  amplifier(i) { i.shape([[-.3, -.36], [.38, 0], [-.3, .36]]); i.l([[-.46, 0], [-.3, 0]]); i.l([[.38, 0], [.48, 0]]); i.l([[-.18, 0], [.06, 0]], "good"); i.l([[-.06, -.12], [-.06, .12]], "good"); },
  splitter(i) { i.b(-.16, -.36, .32, .72, .05); i.l([[-.46, 0], [-.16, 0]]); i.l([[-.16, 0], [.16, -.24]], "good"); i.l([[-.16, 0], [.16, 0]], "good"); i.l([[-.16, 0], [.16, .24]], "good"); [-.24, 0, .24].forEach(function (y) { i.l([[.16, y], [.46, y]]); }); },
  balancer(i) { i.l([[0, -.36], [0, .34]]); i.l([[-.38, -.24], [.38, -.24]]); i.dot(0, -.36, .05, i.edge); i.b(-.2, .32, .4, .09, .03); [-.34, .34].forEach(function (x) { i.l([[x, -.24], [x - .12, .02]], i.edge, i.w * .7); i.l([[x, -.24], [x + .12, .02]], i.edge, i.w * .7); i.c.beginPath(); i.c.arc(x * i.s, .02 * i.s, .14 * i.s, 0, Math.PI); i.c.closePath(); i.c.fillStyle = i.p.color("soft"); i.c.fill(); i.c.strokeStyle = i.p.color(i.edge); i.c.lineWidth = i.w; i.c.stroke(); }); },
  bot(i) { i.l([[0, -.3], [0, -.42]]); i.dot(0, -.42, .045, "bad"); i.b(-.34, -.3, .68, .5, .1); i.dot(-.14, -.08, .06, "bad"); i.dot(.14, -.08, .06, "bad"); i.l([[-.12, .08], [.12, .08]]); i.b(-.22, .24, .44, .17, .05); },
  file(i) { i.shape([[-.28, -.42], [.12, -.42], [.3, -.24], [.3, .42], [-.28, .42]]); i.l([[.12, -.42], [.12, -.24], [.3, -.24]]); [-.08, .08, .24].forEach(function (y) { i.l([[-.17, y], [.18, y]]); }); },
  port(i) { i.b(-.36, -.34, .72, .68, .06); i.shape([[-.22, .2], [-.22, -.08], [-.1, -.08], [-.1, -.18], [.1, -.18], [.1, -.08], [.22, -.08], [.22, .2]], "bg0"); [-.12, -.04, .04, .12].forEach(function (x) { i.l([[x, .1], [x, .2]], "warn", i.w * .8); }); }
};

// ---------- the background of a look ----------
function drawBackground(ctx, look, t) {
  const g = ctx.createLinearGradient(0, 0, 0, H); g.addColorStop(0, look.bg[0]); g.addColorStop(1, look.bg[1]); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  if (look.finish === "neon") {
    ctx.save(); ctx.strokeStyle = fade(look.accent, look.dark ? .07 : .08); ctx.lineWidth = 2; ctx.beginPath();
    for (let x = 0; x <= W; x += 80) { ctx.moveTo(x, 0); ctx.lineTo(x, H); } for (let y = (t * 6) % 80; y <= H; y += 80) { ctx.moveTo(0, y); ctx.lineTo(W, y); } ctx.stroke(); ctx.restore();
  } else if (look.finish === "glass") {
    ctx.save(); for (let k = 0; k < 9; k++) { const r = 14 + (k * 37 % 46), x = (k * 227 + 90) % W, y = H + 60 - ((t * (9 + k % 4 * 3) + k * 173) % (H + 140)); ctx.fillStyle = "rgba(255,255,255," + (look.dark ? .05 : .2) + ")"; ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill(); ctx.strokeStyle = "rgba(255,255,255," + (look.dark ? .13 : .5) + ")"; ctx.lineWidth = 2; ctx.stroke(); } ctx.restore();
  } else if (look.finish === "chrome") {
    ctx.save(); for (let k = 0; k < 12; k++) { ctx.globalAlpha = .12 + .22 * Math.abs(Math.sin(t * .8 + k * 1.7)); star(ctx, (k * 311 + 70) % W, (k * 197 + 60) % H, 9 + k % 4 * 5, k % 2 ? look.accent : look.second); } ctx.restore();
  }
}

// Lays the empty background over what is drawn, more or less see-through: the picture fades as one piece. (When every part
// fades on its own, the lines behind a box shine through it.) top: only from this height down
let veil = null;
function drawVeil(ctx, look, t, alpha, top) {
  const on = ctx.canvas; if (alpha <= 0 || !on.width || !on.height) return; veil = veil || document.createElement("canvas");
  if (veil.width !== on.width || veil.height !== on.height) { veil.width = on.width; veil.height = on.height; }
  const g = veil.getContext("2d"); g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, veil.width, veil.height); g.setTransform(ctx.getTransform()); drawBackground(g, look, t);
  ctx.save(); if (top) { ctx.beginPath(); ctx.rect(0, top, W, H - top); ctx.clip(); }
  ctx.globalAlpha *= clamp(alpha); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.drawImage(veil, 0, 0); ctx.restore();
}

// ---------- when things happen ----------
const bareWord = function (w) { return String(w).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ""); };

// The moment of an action in its beat. "@ACK": when "ACK" is said. "@ACK#2": the second time.
// "@ACK+0.4": 0.4 s later. "@end": when the sentence ends. "+1.2": 1.2 s after the beat starts.
// What the last sentence shows must be there long enough to read it, and a command must be typed to its end
function onTime(acts, beat, start, length) {
  let latest = length - SEEN;
  for (let i = acts.length - 1; i >= 0; i--) {
    const a = acts[i]; if (a.beat !== beat) continue;
    latest -= a.name === "type" ? typingTime(a.args[0]) : a.name === "row" ? .6 : 0;
    if (a.t > latest) a.t = Math.max(Math.min(a.t, start), latest); else latest = a.t;
  }
}
function typingTime(text) { return Math.min(1.7, .2 + String(text).length / 32); }
function actionTime(at, beat) {
  if (!at) return beat.start;
  const m = /^(@[^#+]*)?(?:#(\d+))?(?:\+(\d+(?:\.\d+)?))?$/.exec(at);
  if (!m) return null;
  const extra = +(m[3] || 0);
  if (!m[1]) return beat.start + extra;
  if (m[1] === "@end") return beat.end + extra;
  const want = bareWord(m[1]), hits = beat.words.filter(function (w) { return w[0].split(" ").some(function (x) { return bareWord(x) === want; }); });
  const hit = hits[+(m[2] || 1) - 1];
  return hit ? hit[1] + extra : null;
}

// Word times for a sentence nobody has recorded: about as long as the voice would need
function guessWords(text, start) {
  let t = start;
  const out = text.split(/\s+/).filter(Boolean).map(function (w) {
    const n = w.replace(/[^\p{L}\p{N}]/gu, ""), long = .13 + n.length * .052 + (/^[A-Z]{2,}s?$/.test(n) ? n.length * .12 : 0) + (/^\d/.test(n) ? n.length * .1 : 0), a = t;
    t += Math.max(.14, long); const word = [w, a, t]; t += .02 + (/[.!?…]$/.test(w) ? .38 : /[,;:]$/.test(w) ? .18 : 0); return word;
  });
  return out;
}

const NOTE = { good: "good", bad: "bad", warn: "warn" };      // the colours of a small note
const LEAD = .5, TAIL = .7;                    // quiet moments before and after a scene's voice
const SEEN = 1.5;                              // the last thing of a scene can be seen this long
const FIT_AT = [880, 150];                     // "fit": .88 draws the stage of a scene that much smaller, around this point

// ---------- a lesson, ready to draw ----------
class Film {
  constructor(lesson, look, canvasCtx) {
    this.lesson = lesson; this.look = look; this.problems = []; this.forgot = [];
    this.scenes = []; let at = 0, before = null;       // before: what the last picture showed, for a scene that goes on with it
    const film = this;
    lesson.scenes.forEach(function (sc, k) {
      const voice = lesson.voice && lesson.voice.scenes ? lesson.voice.scenes[k] : null;
      let t = LEAD; const beats = sc.beats.map(function (b, i) {
        const v = voice && voice.beats[i];
        const words = v ? v.words.map(function (w) { return [w[0], w[1] + LEAD, w[2] + LEAD]; }) : guessWords(b.say || "", t);
        const start = v ? v.start + LEAD : t, end = v ? v.end + LEAD : (words.length ? words[words.length - 1][2] : t + (b.wait || 1));
        t = end + (b.pause === undefined ? .45 : b.pause);
        return { say: b.say || "", words: words, start: start, end: end, question: b.question || null, data: b };
      });
      const last = beats[beats.length - 1], next = voice && (lesson.voice.scenes[k + 1] || { at: lesson.voice.seconds }), length = voice ? next.at - voice.at : last.end + (sc.tail === undefined ? TAIL : sc.tail);
      const Stage = STAGES[sc.stage], goesOn = sc.continues && before && before.stage === sc.stage;
      if (!Stage) { film.problems.push(`scene ${k + 1}: there is no stage "${sc.stage}"`); return; }
      const setup = goesOn ? before.setup : sc.setup || {}, stage = new Stage(setup, look), acts = [], crew = new Crew(look);
      const past = goesOn ? before.acts : [];
      past.forEach(function (a) { stage["on_" + a.name].apply(stage, [a.t].concat(a.args)); });       // the same picture as before
      beats.forEach(function (b, i) {
        (b.data.do || []).forEach(function (a, j) {
          const args = a.slice(1), at0 = typeof args[args.length - 1] === "string" && /^(@.+|\+\d.*)$/.test(args[args.length - 1]) ? args.pop() : "";
          const time = actionTime(at0, b);
          if (time === null) { film.problems.push(`scene ${k + 1}, sentence ${i + 1}: "${at0}" is not said in "${b.say}"`); return; }
          acts.push({ t: time, name: a[0], args: args, order: i * 100 + j, beat: i });
        });
      });
      acts.sort(function (x, y) { return x.t - y.t || x.order - y.order; });
      onTime(acts, beats.length - 1, last.start, length);
      acts.forEach(function (a) {
        if (crew.does(a.name)) crew.event(a.t, a.name, a.args);
        else if (typeof stage["on_" + a.name] === "function") {
          try { stage["on_" + a.name].apply(stage, [a.t].concat(a.args)); past.push(a); } catch (e) { film.problems.push(`scene ${k + 1}, sentence ${a.beat + 1}: ${a.name}: ${e.message}`); }
        } else film.problems.push(`scene ${k + 1}, sentence ${a.beat + 1}: the stage "${sc.stage}" cannot do "${a.name}"`);
      });
      if (stage.finish) stage.finish(length);
      if (stage.forgotten && !(lesson.scenes[k + 1] && lesson.scenes[k + 1].continues && lesson.scenes[k + 1].stage === sc.stage && !/^Remember/.test(lesson.scenes[k + 1].title || "")))
        stage.forgotten(goesOn ? 0 : Math.max(last.start, length - 2.4)).forEach(function (x) { if (!goesOn) film.forgot.push(`scene ${k + 1}: never shown: "${x}"`); });
      before = { stage: sc.stage, setup: setup, acts: past.map(function (a) { return { t: a.t - length, name: a.name, args: a.args }; }) };
      const made = { title: sc.title, fit: sc.fit || 1, start: at, length: length, beats: beats, stage: stage, crew: crew, acts: acts, mouth: voice && voice.mouth, voice: voice }; made.acting = new Acting(made, crew, !film.scenes.length); made.topic = sc.topic; made.name = sc.lesson; film.scenes.push(made);
      at += length;
    });
    this.scenes.forEach(function (s, k, all) { s.acting.before = k ? !!all[k - 1].stage.mascot : undefined; s.acting.after = k + 1 < all.length && !!all[k + 1].stage.mascot; });
    this.length = at;
  }
  sceneAt(t) { let k = this.scenes.length - 1; while (k > 0 && this.scenes[k].start > t) k--; return k; }
  beatAt(t) { const k = this.sceneAt(t), s = this.scenes[k], u = t - s.start; let b = 0; while (b + 1 < s.beats.length && s.beats[b + 1].start <= u) b++; return [k, b]; }
  // all sentences of the lesson: [time, scene, beat]
  sentences() { const out = []; this.scenes.forEach(function (s, k) { s.beats.forEach(function (b, i) { out.push([s.start + b.start, k, i]); }); }); return out; }

  draw(ctx, t, opts) {
    const o = opts || {}, k = this.sceneAt(Math.min(t, this.length - .001)), s = this.scenes[k], u = t - s.start, pen = new Pen(ctx, this.look, o.big);
    pen.log = o.log || null;
    drawBackground(ctx, this.look, t);
    const walks = s.stage.mascot, comes = walks && s.acting.before === false ? .62 : 0, into = !k && s.stage.greeted ? 1 : easeOut(since(u, comes, .45)), out = walks && !s.acting.after ? ease(since(u, s.length - 1.12, .3)) : since(u, s.length - .3, .3);      // the text makes room before the mascot walks through it
    ctx.save();
    // the heading: the lesson and the scene
    if (o.title !== false && !s.stage.mascot) { pen.text(s.name || this.lesson.title, 84, 58, { size: 27, weight: 600, color: "muted", align: "left", max: 1300 }); pen.text(s.title, 84, 106, { size: 48, weight: 750, align: "left", max: 1300 }); }
    if (s.fit < 1) { ctx.save(); ctx.translate(FIT_AT[0] * (1 - s.fit), FIT_AT[1] * (1 - s.fit)); ctx.scale(s.fit, s.fit); }
    s.stage.draw(pen, u);
    if (s.fit < 1) ctx.restore();
    s.crew.drawSigns(pen, u, s);
    ctx.restore(); drawVeil(ctx, this.look, t, 1 - into * (1 - out));
    // the scene dots
    const n = this.scenes.length, x0 = W - 84 - (n - 1) * 30, many = this.lesson.topics;
    if (many && many.length > 1) { const i = many.reduce(function (a, x, j) { return x.scene <= k ? j : a; }, 0), w = 230, x = W - 84 - w; pen.text((i + 1) + " / " + many.length, x - 20, 61, { size: 25, weight: 700, color: "muted", align: "right", quiet: true }); pen.box(x, 56, w, 9, { radius: 5, fill: "line", line: null, plain: true }); pen.box(x, 56, Math.max(9, w * t / this.length), 9, { radius: 5, fill: "accent", line: null, plain: true }); }
    else if (o.title !== false && n < 26) for (let i = 0; i < n; i++) { ctx.fillStyle = pen.color(i <= k ? "accent" : "line"); ctx.beginPath(); ctx.arc(x0 + i * 30, 60, i === k ? 9 : 6, 0, 7); ctx.fill(); }
    if (o.captions !== false) this.drawCaption(pen, s, u, o.mascot === false);
    if (o.mascot !== false) s.acting.draw(pen, u, t, o.life);
  }
  drawCaption(pen, s, u, alone) {                           // alone: no mascot in the corner, so there is more room
    let b = null; for (const x of s.beats) if (u >= x.start - .15 && u <= x.end + .5) b = x;
    if (!b || !b.words.length) return;
    const size = 36 * pen.big, mid = alone ? W / 2 : W / 2 - 60, max = alone ? 1560 : 1180, c = pen.c; c.save(); c.font = pen.font(size, 600);
    const pages = captionPages(c, b, max); let show = pages[0]; pages.forEach(function (p) { if (p[0][0][0][1] <= u + .05) show = p; });
    const lh = 48 * pen.big, y0 = H - 44 - (show.length - 1) * lh;
    const wide = Math.max.apply(null, show.map(function (l) { const e = l[l.length - 1]; return e[1] + e[2]; }));
    pen.box(mid - wide / 2 - 30, y0 - 36 * pen.big, wide + 60, show.length * lh + 24, { fill: this.look.dark ? "rgba(0,0,0,.62)" : "rgba(255,255,255,.86)", line: null, radius: 14, plain: true });
    show.forEach(function (l, i) {
      const e = l[l.length - 1], left = mid - (e[1] + e[2]) / 2;
      l.forEach(function (x) {
        const word = x[0], now = u >= word[1] - .03 && u < word[2] + .06, said = u >= word[1] - .03;
        c.fillStyle = now ? pen.color("accent") : fade(pen.color("text"), said ? 1 : .5); c.textAlign = "left"; c.textBaseline = "middle"; c.fillText(raised(word[0]), left + x[1], y0 + i * lh);
      });
    });
    c.restore();
  }
}

// The words of a beat in pages of one or two lines, for the captions: [page, ...], page = [line, ...],
// line = [[word, x, width], ...]. Whole sentences stay together, and the two lines are about as long.
function captionPages(c, beat, max) {
  const key = c.font + max; if (beat.pages && beat.pages.key === key) return beat.pages;
  const words = beat.words, n = words.length, wide = words.map(function (w) { return c.measureText(raised(w[0])).width; }), gap = c.measureText(" ").width;
  const sum = function (i, j) { let s = -gap; for (let k = i; k < j; k++) s += wide[k] + gap; return s; };
  const half = function (i, j) {                            // where i..j breaks into two lines: 0 when it does not fit
    let best = 0, cost = 1e9; for (let k = i + 1; k < j; k++) { const a = sum(i, k), b = sum(k, j); if (a > max || b > max) continue; const d = Math.abs(a - b) - (/[,;:.?!]$/.test(words[k - 1][0]) ? max * .2 : 0); if (d < cost) { cost = d; best = k; } }
    return best;
  };
  const fits = function (i, j) { return sum(i, j) <= max || half(i, j) > 0; }, ends = []; words.forEach(function (w, k) { if (k === n - 1 || /[.?!]["')\]]*$/.test(w[0])) ends.push(k + 1); });
  const line = function (i, j) { const out = []; let x = 0; for (let k = i; k < j; k++) { out.push([words[k], x, wide[k]]); x += wide[k] + gap; } return out; }, pages = [];
  for (let from = 0; from < n;) {
    let to = 0; ends.forEach(function (e) { if (e > from && fits(from, e)) to = e; });
    if (!to) {                                              // one very long sentence: break it at a comma, or in the middle
      const end = ends.find(function (e) { return e > from; }), all = sum(from, end); let cost = 1e9;
      for (let k = from + 1; k < end; k++) { if (!fits(from, k)) break; const d = Math.abs(sum(from, k) - all / 2) - (/[,;:]$/.test(words[k - 1][0]) ? max * .4 : 0); if (d < cost) { cost = d; to = k; } }
    }
    const br = sum(from, to) <= max ? 0 : half(from, to); pages.push(br ? [line(from, br), line(br, to)] : [line(from, to)]); from = to;
  }
  pages.key = key; beat.pages = pages; return pages;
}

// ---------- the mascot and the signs any stage can use ----------
// mood, wave, cheer, think, shrug, point <thing>, ask <question>, compare <big> <small>, keep <text>, look <thing>
class Crew {
  constructor(look) {
    this.look = look; this.moods = new Track("calm", .35); this.gestures = []; this.points = []; this.asks = []; this.bigs = []; this.keeps = []; this.jumps = [];
  }
  does(name) { return typeof this["on_" + name] === "function"; }
  event(t, name, args) { this["on_" + name].apply(this, [t].concat(args)); }
  on_mood(t, m) { this.moods.set(t, m); if (m === "surprised") this.jumps.push(t); }
  on_wave(t) { this.gestures.push([t, t + 1.6, "wave"]); }
  on_cheer(t) { this.gestures.push([t, t + 1.8, "cheer"]); this.jumps.push(t, t + .55); this.moods.set(t, "happy"); }
  on_think(t) { this.gestures.push([t, t + 2.6, "think"]); this.moods.set(t, "thinking"); }
  on_shrug(t) { this.gestures.push([t, t + 1.6, "shrug"]); }
  on_point(t, thing, length) { this.points.push([t, t + (length || 2.6), thing]); }
  on_ask(t, text) { this.asks.push([t, text]); }
  on_answered(t) { if (this.asks.length) this.asks[this.asks.length - 1][2] = t; }
  on_compare(t, big, small) { this.bigs.push([t, String(big), small || ""]); }
  on_keep(t, text) { this.keeps.push([t, text]); }
  mouth(s, u) {
    if (s.mouth) {                                       // the real shape of every sound: [t, open, round]
      const m = s.mouth; let a = 0, b = m.length - 1; u -= LEAD;
      if (b < 0 || u < m[0][0]) return [0, 0];
      while (a < b) { const c = (a + b + 1) >> 1; if (m[c][0] <= u) a = c; else b = c - 1; }
      const x = m[a], y = m[Math.min(a + 1, m.length - 1)], q = clamp((u - x[0]) / Math.max(.03, Math.min(.09, y[0] - x[0])));
      const p = m[Math.max(0, a - 1)]; return [between(p[1], x[1], q), between(p[2], x[2], q)];
    }
    for (const b of s.beats) for (const w of b.words) if (u >= w[1] && u < w[2]) return [Math.abs(Math.sin((u - w[1]) * 13)) * .75 + .1, Math.abs(Math.sin(w[1] * 7)) * .7];
    return [0, 0];
  }
  find(s, thing, u) {
    if (Array.isArray(thing)) return [thing[0], thing[1], 1, 1]; const b = s.stage.where ? s.stage.where(thing, u) : null, z = s.fit || 1; if (!b || z === 1) return b;
    return [FIT_AT[0] * (1 - z) + b[0] * z, FIT_AT[1] * (1 - z) + b[1] * z, b[2] * z, b[3] * z];
  }
  drawSigns(pen, u, s) {
    const self = this;
    this.points.forEach(function (p) { if (u < p[0] || u > p[1]) return; const b = self.find(s, p[2], u); if (b && b[2] > 4) pen.ring(b, Math.min(ease(since(u, p[0] + .15, .3)), 1 - ease(since(u, p[1] - .3, .3)))); });
    this.asks.forEach(function (a) {
      const q = easeOut(since(u, a[0], .5)) * (1 - since(u, a[2] === undefined ? 1e9 : a[2], .3)); if (q <= 0) return;
      const from = 84 + Math.min(1300, pen.width(s.title, 48, 750)) + 40, long = pen.width(a[1], 40, 700) + 90, x = Math.max(from, 1130 - Math.min(860, long) / 2), w = Math.min(860, long, 1650 - x), y = 44 - (1 - q) * 20;      // beside the heading, where nothing else is
      pen.box(x, y, w, 84, { fill: "soft", line: "accent", alpha: q, width: 3.5 }); pen.text(a[1], x + w / 2, y + 43, { size: 40, weight: 700, alpha: q, max: w - 50, lines: 1 });
    });
    this.bigs.forEach(function (b, i) {
      const until = self.bigs[i + 1] ? self.bigs[i + 1][0] : 1e9, q = since(u, b[0], .6) * (1 - since(u, until, .3)); if (q <= 0) return;
      const at = s.stage.free ? s.stage.free() : [1500, 560], z = .6 + .4 * spring(q);
      pen.c.save(); pen.c.translate(at[0], at[1]); pen.c.scale(z, z); pen.text(b[1], 0, 0, { size: 118, weight: 850, color: "warn", alpha: clamp(q * 2) }); if (b[2]) pen.text(b[2], 0, 92, { size: 36, weight: 650, alpha: clamp(q * 2), max: 420 }); pen.c.restore();
    });
    const n = this.keeps.length;
    if (n) { drawVeil(pen.c, pen.look, s.start + u, easeOut(since(u, this.keeps[0][0], .5)), 150); if (pen.log && u > this.keeps[0][0]) { const above = pen.log.filter(function (x) { return x.box[1] < 150; }); pen.log.length = 0; above.forEach(function (x) { pen.log.push(x); }); } }
    this.keeps.forEach(function (k, i) {                    // the things to remember, in the place of the last picture
      const q = easeOut(since(u, k[0], .5)); if (q <= 0) return;
      const w = 1120, h = 92, x = W / 2 - 60 - w / 2, y = 560 - n * 58 + i * 116;
      pen.box(x - (1 - q) * 60, y, w, h, { alpha: q, lift: true, line: "accent", fill: pen.look.dark || pen.look.finish === "glass" || pen.look.finish === "chrome" ? pen.look.bg[0] : "panel" }); pen.chip(String(i + 1), x + 58 - (1 - q) * 60, y + h / 2, { h: 50, w: 50, alpha: q });
      pen.text(k[1], x + 108 - (1 - q) * 60, y + h / 2 + 2, { size: 38, weight: 650, align: "left", alpha: q, max: w - 140, two: 30 });
      const read = since(u, k[0], 11); if (i === self.keeps.filter(function (x) { return u >= x[0]; }).length - 1 && read > 0) pen.box(x + 108, y + h - 14, Math.max(6, (w - 160) * clamp(read)), 6, { fill: "accent", line: "accent", alpha: q });      // a line grows while it is read
    });
  }
}
