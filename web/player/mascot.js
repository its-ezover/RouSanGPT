// Packo, the app's mascot: a data packet that became a teacher. Its body is a real packet: a header
// strip on top, the payload is its face. Drawn as shapes, so it is sharp at any size and takes the
// material of every look: flat, glass, neon or chrome.
//
//   drawMascot(ctx, look, { x, y, size, t, mood, mouth: [open, round], gaze: [x, y], acts: [["wave", since, how much]], ... })
//
// x, y: where its feet stand. size: its height in pixels. This file is the puppet: it draws a pose. What it
// does and when (gestures on the right word, looking at what moves, little habits) is in acting.js.
"use strict";

const MOODS = {          // eyes: how open; arc: closed happy eyes; brow: up, one: only one of them up, slant; smile; cheeks; tilt; lid: heavy eyelids
  calm:      { eyes: 1,    arc: 0,   brow: 0, one: 0, slant: 0,   smile: .55, cheek: .25, tilt: 0,    lid: 0 },
  happy:     { eyes: 1,    arc: 1,   brow: 3, one: 0, slant: 0,   smile: 1,   cheek: 1,   tilt: .03,  lid: 0 },
  glad:      { eyes: 1.06, arc: 0,   brow: 3, one: 0, slant: 0,   smile: 1,   cheek: .9,  tilt: .02,  lid: 0 },      // happy, with open eyes
  thinking:  { eyes: .9,   arc: 0,   brow: 0, one: 7, slant: .05, smile: .02, cheek: .1,  tilt: -.07, lid: .08 },
  surprised: { eyes: 1.28, arc: 0,   brow: 9, one: 0, slant: 0,   smile: .1,  cheek: .2,  tilt: 0,    lid: 0 },
  worried:   { eyes: .95,  arc: 0,   brow: 2, one: 0, slant: .42, smile: -.7, cheek: .1,  tilt: .05,  lid: 0 },
  proud:     { eyes: .85,  arc: .35, brow: 5, one: 0, slant: 0,   smile: 1,   cheek: .8,  tilt: -.03, lid: 0 },
  asleep:    { eyes: .1,   arc: 0,   brow: -2, one: 0, slant: .1, smile: .25, cheek: .5,  tilt: .1,   lid: 1 }
};

function moodBetween(a, b, q) {
  const x = MOODS[a] || MOODS.calm, y = MOODS[b] || MOODS.calm, out = {};
  for (const k in x) out[k] = x[k] + (y[k] - x[k]) * q;
  return out;
}

function mascotColors(look) {
  const L = look, dark = look.dark;
  const sets = {
    minimal: { body: dark ? "#f1eee6" : "#ffffff", shade: dark ? "#d9d4c6" : "#e9e5da", edge: dark ? "#100f0e" : "#2b2a27", ink: "#2b2a27", cap: L.accent,
      capSide: mix(L.accent, "#000000", .25), limb: dark ? "#cfc9ba" : "#2b2a27", hand: dark ? "#f1eee6" : "#ffffff", header: [L.accent, L.second, L.warn], cheek: "#f2a7a0", tie: L.warn },
    classic: { body: dark ? "#dbeafe" : "#e9f5ff", shade: dark ? "#a9c6ea" : "#bfdff5", edge: dark ? "#071726" : "#0f2f4d", ink: "#0f2f4d", cap: dark ? "#2f8fd0" : "#12395c", capSide: dark ? "#1b659a" : "#0b2742",
      limb: dark ? "#8fb6dc" : "#0f2f4d",
      hand: dark ? "#dbeafe" : "#e9f5ff", header: ["#0ea5e9", "#7c3aed", "#f59e0b"], cheek: "#fda4af", tie: "#ef4444" },
    aero: { body: "#8fe0ff", shade: "#1c98dc", edge: "#0c6ea8", ink: "#06324d", cap: "#5fbf2e", capSide: "#2f8a12", limb: "#1787c6", hand: "#c9f2ff",
      header: ["#7ddc3a", "#ffffff", "#ffd24a"], cheek: "#ff9db0", tie: "#ff8a1f", book: "#2f8a12" },
    cybercore: { body: "#2a1f5c", shade: "#0c0820", edge: dark ? "#0a0619" : "#1b1140", rim: [dark ? "#00f0ff" : "#00b4e6", dark ? "#8a5bff" : "#7a2bff", "#ff3df0"], ink: "#8ffbff", cap: "#4a37a0", capSide: "#17103a", limb: "#9a8df0",
      hand: "#f0ecff", header: ["#ff4df2", "#5dff3a", "#ffc02e"], cheek: "#ff4df2", tie: "#ff3df0", book: "#6a2bd0" },
    y2k: { body: "#ffd3f3", shade: "#b79bff", edge: "#7a2f9e", ink: "#4a1466", cap: "#c44be0", capSide: "#7a2f9e", limb: "#a457cf", hand: "#ffe9fb",
      header: ["#ff6fd0", "#8ad8ff", "#fff08a"], cheek: "#ff6fb5", tie: "#7de0ff", book: "#a457cf" }
  };
  return sets[look.name] || sets.minimal;
}

function ramp(c, x0, y0, x1, y1, colors) {              // a paint that changes from one point to another
  const g = c.createLinearGradient(x0, y0, x1, y1); colors.forEach(function (q, i) { g.addColorStop(Array.isArray(q) ? q[0] : i / (colors.length - 1), Array.isArray(q) ? q[1] : q); }); return g;
}
const lights = { on: true };
function light(c, x, y, r, color, alpha) {                // a soft light: a circle that fades out (much cheaper than a blur)
  if (!lights.on) return;
  const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, fade(color, alpha)); g.addColorStop(.45, fade(color, alpha * .38)); g.addColorStop(1, fade(color, 0)); c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill();
}

function roundBox(c, x, y, w, h, r) {
  r = Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2);
  c.beginPath();
  if (Array.isArray(r)) r = r[0];
  c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
}

// Blinks at uneven moments, now and then twice; the same ones every time for the same t
function blinkAt(t, seed) {
  const every = 3.4, k = Math.floor(t / every), r = Math.abs(Math.sin((k + 1) * 12.9898 + (seed || 0) * 78.233) * 43758.5453) % 1;
  const at = (k + .25 + r * .6) * every, d = t - at, one = function (x) { return x > 0 && x < .16 ? 1 - Math.abs(x - .08) / .08 : 0; };
  return Math.max(one(d), r > .55 ? one(d - .27) : 0);
}

// ---------- the poses of the hands ----------
// Each one: since it began -> { L: [x, y, hand], R: [x, y, hand], ... }. hand: fist, open, palm, point, thumb, or
// a number of fingers. front: this arm goes over the body. The other values are added to what the body does anyway.
const POSES = {
  wave: function (t) { return { R: [82 + Math.sin(t * 10) * 10, -114 + Math.cos(t * 10) * 4, "open"], tilt: -.05 + Math.sin(t * 5) * .02, lean: -.03, brow: 3 }; },
  cheer: function (t) { return { L: [-74, -124 - Math.sin(t * 13) * 7, "fist"], R: [74, -124 + Math.sin(t * 13) * 7, "fist"], rise: .035, brow: 5 }; },
  clap: function (t) { const c = Math.abs(Math.sin(t * 9)); return { L: [-9 - c * 23, -37, "open"], R: [9 + c * 23, -37, "open"], front: 3, rise: c * .012, tilt: Math.sin(t * 4.5) * .03 }; },
  think: function (t) { return { R: [32, -46 + Math.sin(t * 2.4) * 1.2, "fist"], front: 2, tilt: -.05, brow: 1, tap: 1 }; },
  sixseven: function (t) { const s = Math.sin(t * 9.5); return { L: [-84, -96 - s * 30, "open"], R: [84, -96 + s * 30, "open"], tilt: s * .05, brow: 4 }; },
  shrug: function () { return { L: [-90, -80, "open"], R: [90, -80, "open"], tilt: .09, brow: 6, rise: -.02 }; },
  right: function (t) { return { R: [87, -72 - Math.max(0, Math.sin(t * 6)) * 9, "open"], lean: .025, tilt: .02 }; },
  left: function (t) { return { L: [-87, -72 - Math.max(0, Math.sin(t * 6)) * 9, "open"], lean: -.025, tilt: -.02 }; },
  both: function (t) { const b = Math.max(0, Math.sin(t * 6)) * 8; return { L: [-83, -66 - b, "open"], R: [83, -66 - b, "open"], brow: 2 }; },
  wide: function (t) { const o = Math.min(1, t * 3.4); return { L: [-70 - 30 * o, -78 - 16 * o, "open"], R: [70 + 30 * o, -78 - 16 * o, "open"], rise: .03, brow: 5 }; },
  small: function (t) { const o = Math.min(1, t * 3); return { L: [-40 + 12 * o, -36, "point"], R: [40 - 12 * o, -36, "point"], aim: [0, Math.PI], front: 3, lid: .25, lean: .02, rise: -.015 }; },
  up: function (t) { const o = Math.min(1, t * 2.4); return { R: [84, -52 - 66 * o, "open"], rise: .03 * o, brow: 5 * o, look: [.2, -.7 * o] }; },
  down: function (t) { const o = Math.min(1, t * 2.4); return { R: [86, -98 + 66 * o, "open"], rise: -.025 * o, look: [.2, .7 * o] }; },
  you: function (t) { return { R: [61, -64 - Math.sin(Math.min(1, t * 2.4) * Math.PI) * 9, "open"], front: 2, lean: .01, brow: 3 }; },
  me: function () { return { R: [22, -37, "open"], front: 2, tilt: .04, rise: .02 }; },
  stop: function (t) { return { R: [60, -88 - Math.sin(Math.min(1, t * 4) * Math.PI) * 4, "palm"], front: 2, lean: -.05, brow: 4 }; },
  hush: function () { return { R: [16, -50, 1], front: 2, lid: .3, lean: .03, tilt: .05, brow: 3 }; },
  one: function (t) { return { R: [80, -100 - Math.sin(Math.min(1, t * 4) * Math.PI) * 6, 1], brow: 3 }; },
  two: function (t) { return { R: [80, -100 - Math.sin(Math.min(1, t * 4) * Math.PI) * 6, 2], brow: 3 }; },
  three: function (t) { return { R: [80, -100 - Math.sin(Math.min(1, t * 4) * Math.PI) * 6, 3], brow: 3 }; },
  four: function (t) { return { R: [80, -100 - Math.sin(Math.min(1, t * 4) * Math.PI) * 6, 4], brow: 3 }; },
  roll: function (t) { return { R: [80 + Math.cos(t * 9) * 12, -78 + Math.sin(t * 9) * 12, "fist"], tilt: Math.sin(t * 4.5) * .03 }; },
  there: function (t) { return { L: [-96, -86 - Math.sin(Math.min(1, t * 3) * Math.PI) * 5, "open"], lean: -.05, look: [-.8, -.4] }; },
  ohno: function (t) { const z = Math.sin(t * 38) * 1.1; return { L: [-49 + z, -94, "open"], R: [49 + z, -94, "open"], front: 3, rise: -.03, brow: 6, eyes: .14 }; },
  ear: function (t) { return { R: [68, -92 + Math.sin(t * 3) * 1.5, "open"], front: 2, lean: .07, tilt: .1, brow: 5 }; },
  cap: function (t) { const o = Math.sin(Math.min(1, t / 1.3) * Math.PI); return { R: [66, -136 - o * 6, "fist"], cap: o * .9 + Math.sin(t * 14) * .12 * o, look: [.1, -.8] }; },
  yawn: function (t) { const o = Math.sin(Math.min(1, t / 2.2) * Math.PI); return { L: [-60 - 16 * o, -70 - 50 * o, "fist"], R: [20 + 6 * (1 - o), -62, "open"], front: 2, rise: .05 * o, shut: o, mouth: [o * .95, .5], tilt: -.08 * o }; },
  read: function (t) { const line = (t * .85) % 1; return { L: [-41, -25, "fist"], R: [41, -25, "fist"], front: 3, prop: "book", lid: .22, tilt: Math.sin(t * .9) * .02, look: [.55 - line * 1.1, .85] }; },
  juggle: function (t) { const h = juggled(t, 0), n = Math.sin(t * 6.4) * 9; return { L: [-78, -64 + n, "open"], R: [78, -64 - n, "open"], prop: "packets", brow: 4, look: [h[0] / 90, -.75], tilt: Math.sin(t * 3.2) * .035 }; },
  hold: function (t) { return { R: [56, -58 + Math.sin(t * 2) * 1.5, "fist"], L: [-63, -32, "fist"], front: 2, tilt: .03 }; },
  heart: function () { return { L: [-33, -37, "fist"], R: [33, -37, "fist"], front: 3, tilt: .04 }; },
  lift: function (t) { const h = -186 - Math.max(0, Math.sin((t - .65) * 3.2)) * 4; return { L: [-86, h, "fist"], R: [86, h, "fist"], brow: 2 }; },
  lens: function () { return { R: [74, -50, "fist"], L: [-63, -30, "fist"], front: 2, lean: .03, tilt: .06 }; },
  edge: function () { return { L: [-47, -88, "fist"], R: [47, -88, "fist"], front: 3 }; },
  hips: function (t) { return { L: [-63, -30, "fist"], R: [63, -30, "fist"], tilt: Math.sin(t * 1.6) * .03, tap: 1 }; },
  thumb: function (t) { return { R: [78, -82 - Math.sin(Math.min(1, t * 4) * Math.PI) * 8, "thumb"], tilt: .05, brow: 4 }; },
  dance: function (t) { const a = Math.sin(t * 7); return { L: [-80, -74 - a * 14, "fist"], R: [80, -74 + a * 14, "fist"], tilt: a * .07, lean: a * .05, hop: Math.abs(a) * 5, tap: 1 }; }
};

// Three little packets in the air, from hand to hand: where number i is
function juggled(t, i) { const u = t * 1.02 + i * 2 / 3, back = Math.floor(u) % 2, q = u % 1; return [(back ? 1 : -1) * (78 - 156 * q), -72 - Math.sin(q * Math.PI) * (back ? 104 : 142), u]; }

function drawMascot(ctx, look, s) {
  const C = mascotColors(look), t = s.t || 0, neon = look.finish === "neon", glass = look.finish === "glass", chrome = look.finish === "chrome";
  const m = s.from && s.mix !== undefined && s.mix < 1 ? moodBetween(s.from, s.mood || "calm", s.mix) : Object.assign({}, MOODS[s.mood] || MOODS.calm);
  const k = s.size / 200, talk = s.talking ? 1 : 0, line = neon ? 2.8 : 3.2, drag = s.drag || [0, 0], sleep = s.mood === "asleep" ? (s.mix === undefined ? 1 : s.mix) : 0;
  let open = s.mouth ? s.mouth[0] : 0, round = s.mouth ? s.mouth[1] : 0;

  // ---- the pose: at rest, then every act on top of it, as much as it has come in ----
  const P = { L: [-74, -44 + Math.sin(t * 2.1) * 1.5, "fist"], R: [74, -44 - Math.sin(t * 2.1 + .4) * 1.5, "fist"], front: 0, aim: [null, null], tilt: 0, lean: s.lean || 0, rise: 0, brow: 0, lid: 0, eyes: 0, cap: 0, shut: 0, hop: 0, tap: 0, look: [0, 0], prop: null };
  const acts = (s.acts || (s.gesture && s.gesture !== "none" ? [[s.gesture, s.since === undefined ? t : s.since, 1]] : [])).filter(function (a) { return POSES[a[0]] && a[2] > 0; });
  if (talk && !acts.length && !s.point) { P.L[1] -= 7 * Math.max(0, Math.sin(t * 2.7)); P.R[1] -= 8 * Math.max(0, Math.sin(t * 2.2 + 1.9)); P.R[0] += 2 * Math.sin(t * 2.2); }
  acts.forEach(function (a) {
    const g = POSES[a[0]](a[1]), q = a[2], near = Math.min(1, q);
    ["L", "R"].forEach(function (side, i) { const h = g[side]; if (!h) return; P[side][0] += (h[0] - P[side][0]) * q; P[side][1] += (h[1] - P[side][1]) * q; if (near > .45) { P[side][2] = h[2]; P.aim[i] = g.aim ? g.aim[i] : null; if ((g.front || 0) & (i + 1)) P.front |= i + 1; } });
    ["tilt", "lean", "rise", "brow", "lid", "eyes", "cap", "shut", "hop", "tap"].forEach(function (n) { if (g[n]) P[n] += g[n] * near; });
    if (g.look) { P.look[0] += g.look[0] * near; P.look[1] += g.look[1] * near; } if (g.prop) P.prop = [g.prop, a[1], near];
    if (g.mouth) { open += (g.mouth[0] - open) * near; round += (g.mouth[1] - round) * near; }
  });
  const jump = (s.jump || 0) * 30 + P.hop + (s.hop || 0), breath = Math.sin(t * (sleep ? 1.1 : 2.1)) * (sleep ? .03 : .014);
  const squash = 1 + breath + P.rise + (s.squash || 0) + talk * open * .022 - (s.jump || 0) * .04;
  const turn = Math.max(-1, Math.min(1, s.turn || 0)), tilt = m.tilt + Math.sin(t * 1.3) * .012 + P.tilt + (s.tilt || 0);

  ctx.save();
  ctx.translate(s.x, s.y); ctx.scale(k * (s.flip ? -1 : 1) * (s.spin ? Math.cos(s.spin * Math.PI * 2) : 1), k); ctx.lineJoin = "round"; ctx.lineCap = "round";

  // its shadow on the floor (not on a sticker), and the dust of a landing
  ctx.save(); ctx.globalAlpha *= s.floor === false ? 0 : (look.dark ? .5 : .16) * (1 - Math.min(.7, jump / 70)); ctx.fillStyle = look.dark ? "#000000" : "#20304a";
  ctx.beginPath(); ctx.ellipse(0, 2, 46 * (1 - Math.min(.5, jump / 130)) * (2 - Math.min(1.12, squash)), 6.5, 0, 0, 7); ctx.fill(); ctx.restore();
  if (s.dust > 0 && s.dust < 1) {
    ctx.save(); ctx.globalAlpha *= (1 - s.dust) * .5; ctx.strokeStyle = C.limb; ctx.lineWidth = 3;
    [-1, 1].forEach(function (d) { ctx.save(); ctx.scale(d, 1); for (let i = 0; i < 2; i++) { ctx.beginPath(); ctx.arc(44 + s.dust * (22 + i * 14), -4 - i * 7 - s.dust * 8, 5 + s.dust * 5, -2.4, .9); ctx.stroke(); } ctx.restore(); }); ctx.restore();
  }
  ctx.translate(0, -jump);

  // feet: they hang in the air, step when it walks, and one of them taps when it waits
  ctx.strokeStyle = C.edge; ctx.lineWidth = line;
  [-1, 1].forEach(function (d) {
    const step = s.walk ? Math.max(0, Math.sin(s.walk * Math.PI * 2 + (d > 0 ? Math.PI : 0))) : 0, tap = P.tap && d > 0 ? Math.max(0, Math.sin(t * 7)) * Math.min(1, P.tap) : 0, hang = Math.min(1, jump / 26);
    ctx.save(); ctx.strokeStyle = neon ? C.capSide : C.limb; ctx.lineWidth = 8; ctx.beginPath(); ctx.moveTo(d * 21, -18); ctx.lineTo(d * 23 + (s.walk ? step * 5 : 0), -step * 9 + hang * 6 - 5); ctx.stroke(); ctx.restore();
    ctx.save(); ctx.translate(d * 23 + (s.walk ? step * 5 : 0), -step * 9 + hang * 6); ctx.translate(-12, 0); ctx.rotate(-tap * .42 - step * .3 + hang * (d > 0 ? .28 : .16)); ctx.translate(12, 0);
    if (neon) {                                             // boots of light metal, with a glowing sole
      light(ctx, 0, 2, 24, C.rim[d < 0 ? 0 : 2], look.dark ? .5 : .28); ctx.fillStyle = ramp(ctx, 0, -14, 0, 2, ["#ffffff", "#cfc4ff", "#8475d8"]); ctx.strokeStyle = C.edge; ctx.lineWidth = line; roundBox(ctx, -15, -14, 30, 15, 7); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = C.rim[d < 0 ? 0 : 2]; ctx.lineWidth = 2.6; ctx.beginPath(); ctx.moveTo(-10, -1.6); ctx.lineTo(10, -1.6); ctx.stroke();
    } else { ctx.fillStyle = C.capSide; ctx.strokeStyle = C.edge; ctx.lineWidth = line; roundBox(ctx, -14, -11, 28, 12, 6); ctx.fill(); }
    ctx.restore();
  });

  ctx.save();
  ctx.rotate(tilt); ctx.transform(1, 0, -P.lean, 1, 0, 0); ctx.scale(1 / Math.sqrt(squash), squash);

  // ---- hands and arms. What it points at decides where the arm goes ----
  if (s.point) {
    const q = s.reach === undefined ? 1 : s.reach, px = (s.point[0] - s.x) / k * (s.flip ? -1 : 1), py = (s.point[1] - s.y) / k + jump, side = px < 0 ? "L" : "R", i = px < 0 ? 0 : 1, sh = [i ? 56 : -56, -66], a = Math.atan2(py - sh[1], px - sh[0]), far = 45 + Math.sin(t * 6) * 1.5;
    P[side][0] += (sh[0] + Math.cos(a) * far - P[side][0]) * q; P[side][1] += (sh[1] + Math.sin(a) * far - P[side][1]) * q; if (q > .5) { P[side][2] = "point"; P.aim[i] = a; }
  }
  const shoulder = function (i) { return [(i ? 57 : -57) + turn * 2, P.front & (i + 1) ? -48 : -62]; };
  [P.L, P.R].forEach(function (h) { h[0] -= drag[0] * 1.6; h[1] -= drag[1] * 1.3; });                 // the hands come a little later than the body
  const limb = function (i) {                                // an arm that keeps its length: the nearer the hand, the more the elbow bends
    const h = i ? P.R : P.L, a = shoulder(i), dx = h[0] - a[0], dy = h[1] - a[1], d = Math.max(1, Math.hypot(dx, dy)), bend = Math.sqrt(Math.max(0, 27 * 27 - d * d / 4)) * .75 + 3, out = i ? 1 : -1; let nx = -dy / d, ny = dx / d; if (nx * out + ny * .7 < 0) { nx = -nx; ny = -ny; }
    const bow = function (color, wide) { ctx.strokeStyle = color; ctx.lineWidth = wide; ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.quadraticCurveTo((a[0] + h[0]) / 2 + nx * bend, (a[1] + h[1]) / 2 + ny * bend, h[0], h[1]); ctx.stroke(); };
    if (neon) { bow(C.edge, 11.5); bow(ramp(ctx, a[0], a[1], h[0], h[1], ["#5a48b8", "#b9aeff"]), 6.4); ctx.setLineDash([1.5, 5]); ctx.lineCap = "butt"; bow(fade(C.edge, .75), 6.4); ctx.setLineDash([]); ctx.lineCap = "round"; } else bow(C.limb, 8.5);      // (neon: a flexible tube with rings)
  };
  const hand = function (i) {
    const h = i ? P.R : P.L, a = shoulder(i), kind = h[2], way = P.aim[i] !== null ? P.aim[i] : Math.atan2(h[1] - a[1] - 14, h[0] - a[0]), out = i ? 1 : -1, bones = [];      // bones: [angle, from, length, thick]
    const fan = function (n, mid, wide) { for (let f = 0; f < n; f++) bones.push([mid + (n === 1 ? 0 : (f / (n - 1) - .5) * wide), 6, 13.5, 6.6]); };
    if (kind === "point") bones.push([way, 5, 21, 8.4]); else if (kind === "thumb") bones.push([-Math.PI / 2 - out * .15, 4, 16, 8.4]);
    else if (kind === "open") { const up = -Math.PI / 2 + out * .55, mid = Math.cos(way - up) > -.2 ? up + (way - up) * .4 : way; fan(3, mid, 1.05); bones.push([mid - out * 1.35, 5, 10, 6.6]); }
    else if (kind === "palm") { fan(4, -Math.PI / 2, .95); bones.push([-Math.PI / 2 - out * 1.35, 5, 10.5, 6.8]); }
    else if (kind > 0) fan(kind, -Math.PI / 2 + out * .1, kind > 1 ? .34 * (kind - 1) + .1 : 0);
    ctx.save(); ctx.translate(h[0], h[1]);
    const r = kind === "fist" || kind === "point" || kind === "thumb" ? 11.5 : 10.8, each = function (more, paint) { ctx.lineWidth = more; bones.forEach(function (b) { ctx.save(); ctx.rotate(b[0]); roundBox(ctx, b[1] - 2, -b[3] / 2, b[2] + 2, b[3], b[3] / 2); paint(); ctx.restore(); }); ctx.beginPath(); ctx.arc(0, 0, r, 0, 7); paint(); };
    ctx.strokeStyle = C.edge; ctx.fillStyle = C.hand; each(line * 2, function () { ctx.stroke(); }); each(0, function () { ctx.fill(); });
    if (neon) { ctx.fillStyle = ramp(ctx, 0, -r, 0, r, [fade("#ffffff", 0), fade("#7a68d8", .5)]); ctx.beginPath(); ctx.arc(0, 0, r - .5, 0, 7); ctx.fill(); if (kind !== "palm") { light(ctx, 0, 1, 8, C.rim[i ? 2 : 0], .9); ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(0, 1, 2, 0, 7); ctx.fill(); } }
    ctx.restore();
  };
  if (!(P.front & 1)) limb(0); if (!(P.front & 2)) limb(1);

  // ---- the body: header strip and payload ----
  const X = -60, Y = -134, W = 120, H = 122, R = 27;
  let fill = C.body;
  if (neon) {                                              // light from both sides, on a body of dark metal
    ctx.save(); [[X, 0], [X + W, 2]].forEach(function (q) { light(ctx, q[0], Y + H * .5, 82, C.rim[q[1]], look.dark ? .34 : .2); }); ctx.restore();
    fill = ramp(ctx, X, Y, X + W * .35, Y + H, [[0, "#6a56d6"], [.16, "#3d2f8c"], [.55, "#1f1650"], [1, "#0d0826"]]);
  }
  if (glass) { fill = ctx.createLinearGradient(0, Y, 0, Y + H); fill.addColorStop(0, "#d8f6ff"); fill.addColorStop(.45, C.body); fill.addColorStop(.52, "#45b8ef"); fill.addColorStop(1, "#8fe9ff"); }
  if (chrome) { fill = ctx.createLinearGradient(X, Y, X + W, Y + H); [[0, "#ffffff"], [.25, "#ffc9ef"], [.5, "#fff3fd"], [.72, "#c9b2ff"], [1, "#9fd8ff"]].forEach(function (g) { fill.addColorStop(g[0], g[1]); }); }
  ctx.fillStyle = fill; roundBox(ctx, X, Y, W, H, R); ctx.fill();
  ctx.save(); roundBox(ctx, X, Y, W, H, R); ctx.clip();
  if (!glass && !chrome && !neon) {                        // a soft side shade gives it volume; it moves when the body turns
    const sx = turn * 7; ctx.fillStyle = C.shade; ctx.beginPath(); ctx.moveTo(X + W, Y); ctx.lineTo(X + W, Y + H); ctx.lineTo(X, Y + H); ctx.lineTo(X, Y + H - 10);
    ctx.bezierCurveTo(X + 60, Y + H - 4, X + W - 14 + sx, Y + H - 20, X + W - 11 + sx, Y); ctx.closePath(); ctx.fill();
  }
  if (neon) {                                              // the edge of a lit screen, two seams, two screws, and a line of light that runs around
    ctx.lineWidth = 7; ctx.strokeStyle = ramp(ctx, X, 0, X + W, 0, [fade(C.rim[0], .55), fade(C.rim[1], .12), fade(C.rim[2], .55)]); roundBox(ctx, X, Y, W, H, R); ctx.stroke();
    ctx.strokeStyle = fade("#b9aeff", .3); ctx.lineWidth = 1.5; [-1, 1].forEach(function (d) { ctx.beginPath(); ctx.moveTo(d * 60, -33); ctx.lineTo(d * 44, -33); ctx.lineTo(d * 35, -24); ctx.lineTo(d * 35, -10); ctx.stroke(); ctx.fillStyle = fade("#d8d0ff", .55); ctx.beginPath(); ctx.arc(d * 47, -23, 2.3, 0, 7); ctx.fill(); });
  }
  // the header: three fields; they light up one after the other while it talks
  const hx = [X, X + 46 + turn * 6, X + 84 + turn * 6, X + W];
  for (let f = 0; f < 3; f++) {
    const lit = talk ? .5 + .5 * Math.sin(t * 7 - f * 1.4) : 0;
    if (neon) {                                            // three lamps in a dark slot
      const x0 = hx[f] + (f ? 3.5 : 11), x1 = hx[f + 1] - (f < 2 ? 3.5 : 11), on = .72 + .28 * lit;
      if (!f) { ctx.fillStyle = "rgba(4,2,16,.62)"; roundBox(ctx, X + 6, Y + 6, W - 12, 15, 7.5); ctx.fill(); }
      ctx.globalAlpha = .3 + .5 * lit; ctx.fillStyle = C.header[f]; roundBox(ctx, x0 - 3, Y + 7, x1 - x0 + 6, 13, 6.5); ctx.fill(); ctx.globalAlpha = on; ctx.fillStyle = ramp(ctx, 0, Y + 9, 0, Y + 18, [mix(C.header[f], "#ffffff", .7), C.header[f]]); roundBox(ctx, x0, Y + 9.4, x1 - x0, 8.2, 4); ctx.fill(); ctx.globalAlpha = 1; continue;
    }
    ctx.fillStyle = C.header[f]; ctx.fillRect(hx[f], Y, hx[f + 1] - hx[f], 25);
    ctx.fillStyle = "#ffffff"; ctx.globalAlpha = .1 + .3 * lit; ctx.fillRect(hx[f], Y, hx[f + 1] - hx[f], 25);
    ctx.globalAlpha = 1;
  }
  ctx.strokeStyle = C.edge; ctx.lineWidth = line * .72;
  if (!neon) {
    [hx[1], hx[2]].forEach(function (x) { ctx.beginPath(); ctx.moveTo(x, Y); ctx.lineTo(x, Y + 25); ctx.stroke(); });
    ctx.beginPath(); ctx.moveTo(X, Y + 25); ctx.lineTo(X + W, Y + 25); ctx.stroke();
  }
  if (glass || chrome) {                                   // gloss
    ctx.fillStyle = "rgba(255,255,255," + (glass ? .5 : .55) + ")"; ctx.beginPath(); ctx.ellipse(-8 - turn * 6, Y + 12, 48, 15, -.05, 0, 7); ctx.fill();
    ctx.fillStyle = "rgba(255,255,255,.35)"; ctx.beginPath(); ctx.ellipse(X + 11, Y + 62, 4.5, 24, .06, 0, 7); ctx.fill();
  }
  if (glass) { ctx.fillStyle = "rgba(255,255,255,.55)"; [[38, -28, 5], [47, -40, 3], [30, -20, 2.4]].forEach(function (b, i) { ctx.beginPath(); ctx.arc(b[0] + drag[0], b[1] - ((t * 4 + i * 3) % 16), b[2], 0, 7); ctx.fill(); }); }
  ctx.restore();
  ctx.strokeStyle = C.edge; ctx.lineWidth = neon ? 5 : line; roundBox(ctx, X, Y, W, H, R); ctx.stroke();
  if (neon) { ctx.strokeStyle = ramp(ctx, X, Y, X + W, Y + H, C.rim); ctx.lineWidth = 2.4; roundBox(ctx, X, Y, W, H, R); ctx.stroke(); }
  if (neon) {                                              // the face is a small screen of black glass
    const vx = X + 7 + turn * 3, vy = Y + 26, vw = W - 14, vh = 65;
    ctx.fillStyle = ramp(ctx, 0, vy, 0, vy + vh, ["#120a33", "#05030f"]); roundBox(ctx, vx, vy, vw, vh, 19); ctx.fill();
    ctx.save(); ctx.clip(); light(ctx, turn * 8, vy + 36, 62, C.rim[0], .2);
    ctx.fillStyle = "rgba(255,255,255,.075)"; ctx.beginPath(); ctx.moveTo(vx + 12, vy); ctx.lineTo(vx + 46, vy); ctx.lineTo(vx + 14, vy + vh); ctx.lineTo(vx - 20, vy + vh); ctx.fill(); ctx.beginPath(); ctx.moveTo(vx + 53, vy); ctx.lineTo(vx + 61, vy); ctx.lineTo(vx + 29, vy + vh); ctx.lineTo(vx + 21, vy + vh); ctx.fill(); ctx.restore();
    ctx.strokeStyle = ramp(ctx, vx, vy, vx + vw, vy + vh, [fade(C.rim[0], .95), fade(C.rim[1], .5), fade(C.rim[2], .9)]); ctx.lineWidth = 1.7; roundBox(ctx, vx, vy, vw, vh, 19); ctx.stroke();
  }

  // ---- the face. It turns: the parts in front move more, the eye on the far side gets narrower ----
  const g = s.gaze || [0, 0], gx = Math.max(-1, Math.min(1, g[0] + P.look[0])), gy = Math.max(-1, Math.min(1, g[1] + P.look[1])), yaw = Math.max(-1, Math.min(1, turn + gx * .45));
  const blink = Math.max(s.blink || 0, blinkAt(t, s.seed), P.shut, sleep), lid = Math.min(1, m.lid + P.lid), eyeY = -83 + gy * 3.2 + (s.nod || 0) * 5;
  ctx.save(); ctx.translate(yaw * 9, (s.nod || 0) * 2);
  ctx.fillStyle = C.cheek; ctx.globalAlpha = (neon ? .32 : .55) * Math.max(0, m.cheek);
  if (neon) { ctx.globalAlpha = Math.min(1, .25 + Math.max(0, m.cheek)); ctx.strokeStyle = C.cheek; ctx.lineWidth = 2.6; [-1, 1].forEach(function (d) { for (let i = -1; i < 2; i++) { ctx.beginPath(); ctx.moveTo(d * 39 + i * 4.6 + 1.5, -69); ctx.lineTo(d * 39 + i * 4.6 - 1.5, -63.5); ctx.stroke(); } }); }      // (neon: three small strokes)
  else [-1, 1].forEach(function (d) { ctx.beginPath(); ctx.ellipse(d * 40, -66 - Math.max(0, m.smile) * 1.4, 8.5 * (1 - Math.max(0, d * yaw) * .3), 5.2, 0, 0, 7); ctx.fill(); });
  ctx.globalAlpha = 1;
  const glow = function (draw) { if (neon) { ctx.save(); ctx.globalAlpha = .35; ctx.lineWidth += 5; draw(); ctx.restore(); } draw(); };
  [-1, 1].forEach(function (d) {
    const x = d * 23 + gx * 2.6, thin = 1 - Math.max(0, d * yaw) * .24, big = (m.eyes + P.eyes), h = 12.5 * big * (1 - Math.min(1, blink) * .92), wide = 8.8 * thin * (1 + (1 - big) * -.25);
    ctx.fillStyle = C.ink; ctx.strokeStyle = C.ink;
    if (s.dizzy > 0) {                                     // too many pokes
      ctx.lineWidth = 3; glow(function () { ctx.beginPath(); for (let a = 0; a < 15; a += .5) { const r = a * .75; ctx.lineTo(x + Math.cos(a + t * 7 * d) * r, eyeY + Math.sin(a + t * 7 * d) * r); } ctx.stroke(); });
    } else if (m.arc > .5 && blink < .3) {                 // happy: closed, curved up
      ctx.lineWidth = 5; glow(function () { ctx.beginPath(); ctx.arc(x, eyeY + 5, 10 * thin, Math.PI * 1.12, Math.PI * 1.88); ctx.stroke(); });
    } else if (blink > .8) {                               // closed: a soft line that hangs a little
      ctx.lineWidth = 3.6; glow(function () { ctx.beginPath(); ctx.moveTo(x - 9 * thin, eyeY + 1); ctx.quadraticCurveTo(x, eyeY + 6, x + 9 * thin, eyeY + 1); ctx.stroke(); });
    } else {
      const high = Math.max(1.6, h * (1 - m.arc * .4)), top = eyeY - high + high * 2 * lid * .8;
      if (neon) light(ctx, x, eyeY, 21, C.rim[0], .75 * (1 - blink * .6));
      ctx.save(); if (lid > .02) { ctx.beginPath(); ctx.rect(x - 16, top, 32, 40); ctx.clip(); }
      if (neon) { ctx.fillStyle = ramp(ctx, 0, eyeY - high, 0, eyeY + high, ["#e9feff", "#7df6ff", "#21cdf5"]); roundBox(ctx, x - wide, eyeY - high, wide * 2, high * 2, Math.min(wide, high)); ctx.fill(); }
      else { ctx.beginPath(); ctx.ellipse(x, eyeY, wide, high, 0, 0, 7); ctx.fill(); }
      if (blink < .5) {
        ctx.fillStyle = "#ffffff"; if (neon) { ctx.fillStyle = "#0a1440"; ctx.beginPath(); ctx.ellipse(x + gx * 2.2, eyeY + 1 + gy * 2, 4.7 * thin, 6.6 * big, 0, 0, 7); ctx.fill(); ctx.fillStyle = "#ffffff"; }
        ctx.beginPath(); ctx.arc(x + 2.8 * thin + gx * 1.9, eyeY - 4.6 * big + gy * 1.6 + lid * 5, 3 * (.9 + big * .1), 0, 7); ctx.fill();
        ctx.beginPath(); ctx.arc(x - 2.8 * thin + gx * 1.4, eyeY + 4 * big, 1.5, 0, 7); ctx.fill();
      }
      ctx.restore(); if (lid > .12) { ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(x - wide - 1, top + .5); ctx.lineTo(x + wide + 1, top + .5); ctx.stroke(); }
    }
    ctx.strokeStyle = C.ink; ctx.lineWidth = 3.4;           // brows
    const by = eyeY - 19 - m.brow - P.brow * .8 - (s.brow || 0) - (d > 0 ? m.one : 0) + Math.min(1, blink) * 1.5, slant = m.slant + (s.slant || 0);
    ctx.beginPath(); ctx.moveTo(x - 8 * thin, by + d * slant * -8); ctx.quadraticCurveTo(x, by - 3.2, x + 8 * thin, by + d * slant * 8); ctx.stroke();
  });
  // the mouth: a line that smiles when it is closed, a shape when it talks
  const my = -59 + gy * 1.6 + (s.nod || 0) * 3, far = 1 - Math.abs(yaw) * .12, w = (13 + 4 * Math.max(0, m.smile) - round * 7) * far, up = m.smile * 5.5, side = (s.smirk || 0) * 3, mx = gx * 1.2;
  ctx.strokeStyle = C.ink; ctx.lineWidth = 3.6; ctx.translate(mx, 0);
  if (open < .12) {
    glow(function () { ctx.beginPath(); ctx.moveTo(-w, my - up * .45 + side); ctx.quadraticCurveTo(0, my + up * 1.35, w, my - up * .45 - side); ctx.stroke(); });
  } else {
    const oh = 3 + open * 13;
    const lips = function () {
      ctx.beginPath(); ctx.moveTo(-w, my - up * .3); ctx.quadraticCurveTo(0, my - up * .3 - 2 - round * oh * .5, w, my - up * .3);
      ctx.bezierCurveTo(w * .95, my + oh * 1.15, -w * .95, my + oh * 1.15, -w, my - up * .3); ctx.closePath();
    };
    lips();
    ctx.fillStyle = neon ? "#123a78" : "#5b1f2e"; ctx.fill(); ctx.save(); ctx.clip();
    if (open > .34 && round < .45) { ctx.fillStyle = "#ffffff"; ctx.fillRect(-w * .72, my - up * .3 - 3, w * 1.44, 5.2); }        // teeth
    ctx.fillStyle = neon ? "#ff3df0" : "#ff8a8a"; ctx.beginPath(); ctx.ellipse(0, my + oh * .95, w * .62, oh * .42, 0, 0, 7); ctx.fill();
    ctx.restore(); if (neon) { ctx.save(); ctx.globalAlpha = .3; ctx.lineWidth = 8; lips(); ctx.stroke(); ctx.restore(); } lips(); ctx.stroke();
  }
  ctx.restore();

  // a bow tie: it is a teacher after all
  ctx.save(); ctx.translate(yaw * 3.5 - drag[0] * .5, -30 - drag[1] * .4); ctx.rotate(drag[0] * .03 + (s.nod || 0) * .03); if (neon) light(ctx, 0, 0, 30, C.tie, .55); ctx.fillStyle = neon ? ramp(ctx, -17, -9, 17, 9, ["#ff9bf8", "#ff3df0", "#a522ff"]) : C.tie; ctx.strokeStyle = C.edge; ctx.lineWidth = line * .8;
  [-1, 1].forEach(function (d) { ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(d * 15, -8.5); ctx.quadraticCurveTo(d * 18, 0, d * 15, 8.5); ctx.closePath(); ctx.fill(); ctx.stroke(); });
  roundBox(ctx, -4.5, -4.5, 9, 9, 3); ctx.fill(); ctx.stroke(); ctx.restore();

  // ---- the cap: it sits loosely, so it lifts and tips a little later than the body ----
  const lift = Math.max(0, ((s.capLift || 0) + P.cap) * 10 + Math.max(0, m.brow + P.brow - 6) * .8 + Math.max(0, drag[1]) * 1.2);
  ctx.save(); ctx.translate(yaw * 3 - drag[0] * .55, -lift + (s.nod || 0) * 2.5); ctx.rotate(-.05 - drag[0] * .009 + P.cap * .1 + yaw * .025); if (s.capTurn) { ctx.translate(0, -155); ctx.rotate(s.capTurn); ctx.translate(0, 155); }
  if (neon) light(ctx, 0, -157, 84, C.rim[1], look.dark ? .42 : .22);
  ctx.fillStyle = neon ? ramp(ctx, -38, 0, 38, 0, ["#5846b8", "#1c1348", "#0d0828"]) : C.capSide; ctx.strokeStyle = C.edge; ctx.lineWidth = line;
  ctx.beginPath(); ctx.moveTo(-38, -149); ctx.lineTo(-36, -131); ctx.quadraticCurveTo(0, -121, 36, -131); ctx.lineTo(38, -149); ctx.closePath(); ctx.fill(); ctx.stroke();
  let top = C.cap;
  if (glass) { top = ctx.createLinearGradient(0, -176, 0, -138); top.addColorStop(0, "#d6ff9a"); top.addColorStop(.5, "#7ed63b"); top.addColorStop(1, "#4da81b"); }
  if (chrome) { top = ctx.createLinearGradient(-70, -170, 70, -140); top.addColorStop(0, "#ffb3ec"); top.addColorStop(.45, "#c44be0"); top.addColorStop(1, "#8f7bff"); }
  if (neon) top = ramp(ctx, -60, -170, 50, -140, ["#7a66ea", "#4a35a8", "#2a1a72"]);
  ctx.fillStyle = top; ctx.beginPath(); ctx.moveTo(0, -178); ctx.lineTo(72, -157); ctx.lineTo(0, -136); ctx.lineTo(-72, -157); ctx.closePath(); ctx.fill(); ctx.stroke();
  if (neon) {                                              // a glass plate with a net of light, and an edge that shines
    const plate = function () { ctx.beginPath(); ctx.moveTo(0, -178); ctx.lineTo(72, -157); ctx.lineTo(0, -136); ctx.lineTo(-72, -157); ctx.closePath(); };
    ctx.save(); plate(); ctx.clip(); ctx.strokeStyle = fade("#8ffbff", .3); ctx.lineWidth = 1.2; for (let q = -3; q <= 3; q++) { const x = q * 18, y = q * 5.25; ctx.beginPath(); ctx.moveTo(x - 72, -157 + y + 0); ctx.lineTo(x, -178 + y + 0); ctx.moveTo(x, -178 - y); ctx.lineTo(x + 72, -157 - y); ctx.stroke(); }
    ctx.fillStyle = "rgba(255,255,255,.2)"; ctx.beginPath(); ctx.moveTo(-72, -157); ctx.lineTo(0, -178); ctx.lineTo(16, -173); ctx.lineTo(-54, -152); ctx.fill(); ctx.restore();
    ctx.strokeStyle = ramp(ctx, -72, 0, 72, 0, C.rim); ctx.lineWidth = 2.6; plate(); ctx.stroke();
  }
  // the tassel swings behind every movement
  const swing = Math.max(-1.5, Math.min(1.5, Math.sin(t * 2.1 - .6) * .09 + tilt * -1.6 + P.lean * -1.2 + talk * Math.sin(t * 5.2 - .8) * .07 + drag[0] * .16 + (s.tassel || 0))), hangs = Math.max(.55, 1 - Math.max(0, drag[1]) * .06);
  ctx.strokeStyle = C.tie; ctx.lineWidth = 3.4; ctx.beginPath(); ctx.moveTo(0, -157); ctx.lineTo(54, -152.5); ctx.stroke();
  ctx.save(); ctx.translate(54, -152.5); ctx.rotate(swing); ctx.scale(1, hangs);
  ctx.beginPath(); ctx.moveTo(0, 0); ctx.quadraticCurveTo(-swing * 6, 12, 0, 22); ctx.stroke(); ctx.fillStyle = C.tie; ctx.strokeStyle = C.edge; ctx.lineWidth = line * .6;
  ctx.beginPath(); ctx.moveTo(-3.5, 20); ctx.lineTo(3.5, 20); ctx.lineTo(6 - swing * 4, 36); ctx.lineTo(-6 - swing * 4, 36); ctx.closePath(); if (neon) { light(ctx, 0, 30, 20, C.tie, .7); ctx.fillStyle = ramp(ctx, 0, 20, 0, 36, ["#ffc4fb", "#ff3df0"]); ctx.beginPath(); ctx.moveTo(-3.5, 20); ctx.lineTo(3.5, 20); ctx.lineTo(6 - swing * 4, 36); ctx.lineTo(-6 - swing * 4, 36); ctx.closePath(); } ctx.fill(); ctx.stroke(); ctx.restore();
  if (neon) light(ctx, 0, -157, 13, C.tie, .8); ctx.fillStyle = neon ? "#ffd9fc" : C.tie; ctx.beginPath(); ctx.arc(0, -157, 4, 0, 7); ctx.fill();
  if (talk) {                                              // it sends: signal waves above the cap
    ctx.strokeStyle = neon ? C.header[1] : look.accent; ctx.lineWidth = 3.2; const was = ctx.globalAlpha;
    for (let w2 = 0; w2 < 2; w2++) { const q = (t * 1.1 + w2 * .5) % 1; ctx.globalAlpha = was * (1 - q) * .75; ctx.beginPath(); ctx.arc(0, -176, 9 + q * 20, Math.PI * 1.25, Math.PI * 1.75); ctx.stroke(); }
    ctx.globalAlpha = was;
  }
  ctx.restore();
  if (P.prop && P.prop[0] === "book") {                    // it reads, of course, an RFC
    const q = P.prop[2], up = 26 * (1 - q), flip = (P.prop[1] % 2.6) / .55, half = function (d, x1, y1, paint) { ctx.beginPath(); ctx.moveTo(0, -60 + up); ctx.lineTo(d * x1, -66 + up + y1); ctx.lineTo(d * x1, -20 + up + y1); ctx.lineTo(0, -13 + up); ctx.closePath(); ctx.fillStyle = paint; ctx.fill(); ctx.stroke(); };
    ctx.save(); ctx.globalAlpha *= Math.min(1, q * 1.4); ctx.strokeStyle = C.edge; ctx.lineWidth = line * .85; [-1, 1].forEach(function (d) { half(d, 37, -4, neon ? "#1c0f45" : "#fffdf6"); });
    if (flip < 1) { const a = flip * Math.PI, x = Math.cos(a) * 36, y = -64 - Math.sin(a) * 22; ctx.fillStyle = neon ? "#1c0f45" : "#fffdf6"; ctx.beginPath(); ctx.moveTo(0, -62 + up); ctx.quadraticCurveTo(x * .4, y - 7 + up, x, y + up); ctx.lineTo(x, y + 14 + up); ctx.lineTo(0, -44 + up); ctx.closePath(); ctx.fill(); ctx.stroke(); }
    [-1, 1].forEach(function (d) { half(d, 40, 1, C.book || C.header[1]); }); ctx.fillStyle = neon ? C.edge : "#ffffff"; ctx.font = "800 14px " + look.font; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.save(); ctx.transform(1, -.14, 0, 1, 20, -44 + up); if (s.flip) ctx.scale(-1, 1); ctx.fillText("RFC", 0, 0); ctx.restore(); ctx.restore();
  }
  [0, 1].forEach(function (i) { if (P.front & (i + 1)) limb(i); hand(i); });
  if (P.prop && P.prop[0] === "packets") for (let i = 0; i < 3; i++) {
    const b = juggled(P.prop[1], i), z = Math.min(1, P.prop[2]) * 10; ctx.save(); ctx.translate(b[0], b[1]); ctx.rotate(b[2] * 4 + i); ctx.fillStyle = neon ? C.body : "#ffffff"; ctx.strokeStyle = C.edge; ctx.lineWidth = line * .75; roundBox(ctx, -z, -z, z * 2, z * 2, 4.5); ctx.fill(); ctx.save(); ctx.clip(); ctx.fillStyle = C.header[i]; ctx.fillRect(-z, -z, z * 2, z * .85); ctx.restore(); roundBox(ctx, -z, -z, z * 2, z * 2, 4.5); ctx.stroke(); ctx.restore();
  }
  ctx.restore();

  // small signs beside its head
  const sign = sleep > .5 ? "z" : s.sign !== undefined ? s.sign : { thinking: "?", surprised: "!", worried: "drop", proud: "star", happy: acts.some(function (a) { return a[0] === "cheer" || a[0] === "clap"; }) ? "star" : "" }[s.mood];
  if (sign && !(s.mix < .6)) {
    const come = s.mix === undefined ? 1 : Math.min(1, (s.mix - .6) / .4), pop = (1 + Math.sin(t * 4) * .06) * (come < 1 ? .4 + .9 * come : 1), sx = 86, sy = -150;
    ctx.save(); ctx.translate(sx, sy + Math.sin(t * 2.4) * 3); ctx.scale(pop, pop); const was = ctx.globalAlpha;
    if (sign === "drop") { const f = (t * .8) % 1; ctx.translate(-2 - f * 2, f * 26); ctx.globalAlpha = was * Math.min(1, (1 - f) * 3, f * 6); ctx.fillStyle = neon ? "#00f0ff" : "#6cc3f2"; ctx.beginPath(); ctx.moveTo(0, -13); ctx.bezierCurveTo(12, 3, 8, 13, 0, 13); ctx.bezierCurveTo(-8, 13, -12, 3, 0, -13); ctx.fill(); }
    else if (sign === "star") { star(ctx, 0, 0, 12 + Math.sin(t * 5) * 2.5, look.warn); star(ctx, -170, 14, 8 + Math.sin(t * 5 + 2) * 2, look.warn); star(ctx, 12, 26, 6 + Math.sin(t * 6 + 4) * 1.6, look.accent); }
    else if (sign === "z") { ctx.fillStyle = look.accent; ctx.textAlign = "center"; ctx.textBaseline = "middle"; for (let i = 0; i < 3; i++) { const q = (t * .32 + i / 3) % 1; ctx.globalAlpha = was * Math.sin(q * Math.PI); ctx.font = "800 " + (15 + q * 17) + "px " + look.font; ctx.fillText("z", -20 + q * 34 + Math.sin(q * 7) * 4, 20 - q * 52); } }
    else { ctx.fillStyle = look.accent; ctx.font = "800 34px " + look.font; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.rotate(Math.sin(t * 2.6) * .12); if (s.flip) ctx.scale(-1, 1); ctx.fillText(sign, 0, 0); }
    ctx.restore();
  }
  if (s.party > 0 && s.party < 2.2) confetti(ctx, look, s.party);
  ctx.restore();
}

// Confetti over its head, p seconds after it was thrown
function confetti(ctx, look, p) {
  const C = mascotColors(look), paint = [look.accent, look.warn, look.good || "#39b36b", C.tie, C.header[1]];
  for (let i = 0; i < 26; i++) {
    const r = function (n) { return Math.abs(Math.sin(i * 12.9898 * n + 4.1 * n) * 43758.5453) % 1; }, a = -Math.PI / 2 + (r(1) - .5) * 2.3, v = 170 + r(2) * 170, x = Math.cos(a) * v * p * (1 - p * .16), y = -120 + Math.sin(a) * v * p + 190 * p * p;
    ctx.save(); ctx.globalAlpha *= Math.min(1, (2.2 - p) * 1.6); ctx.translate(x, y); ctx.rotate(p * (4 + r(3) * 9) + i); ctx.scale(1, Math.cos(p * (7 + r(4) * 6))); ctx.fillStyle = paint[i % paint.length]; ctx.fillRect(-5, -3, 10, 6.5); ctx.restore();
  }
}

function star(c, x, y, r, color) {
  c.fillStyle = color; c.beginPath();
  for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4, q = i % 2 ? r * .34 : r; c.lineTo(x + Math.sin(a) * q, y - Math.cos(a) * q); }
  c.closePath(); c.fill();
}
