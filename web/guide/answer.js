// What an answer of the tutor can hold besides its words: moving pictures at their place in the text,
// a practice card, and the buttons that go on from here. And the mascot's face beside every answer.
"use strict";

const MARKS = /[ \t]*\[\[[^\]\n]*\]\][ \t]*/g;                // [[picture 1]]: only a place in the text
function withoutMarks(text) { return String(text || "").replace(MARKS, " ").replace(/\n{3,}/g, "\n\n").trim(); }

// ---------- drawings follow the look and the theme of the page ----------
const _drawn = [];
function onLook(node, draw) { _drawn.push([node, draw]); }
function drawAgain() { for (let i = _drawn.length - 1; i >= 0; i--) if (_drawn[i][0].isConnected) _drawn[i][1](); else _drawn.splice(i, 1); }
new MutationObserver(drawAgain).observe(document.documentElement, { attributes: true, attributeFilter: ["data-look", "data-theme"] });
if (document.fonts) document.fonts.load("700 20px Inter").then(drawAgain).catch(function () {});      // drawings wait for the letters

// The small picture beside an answer. face.live("think") while the tutor thinks, "talk" while it writes or reads
// aloud, "done" for a short smile; face.live() makes it a still picture again.
function mascotFace(mood) {
  const c = document.createElement("canvas"), n = Math.round(42 * Math.min(3, Math.max(2, window.devicePixelRatio || 1))); c.className = "avatar face"; c.width = c.height = n; c.setAttribute("aria-hidden", "true"); let life = null, last = 0, end = 0;
  const draw = function () { const g = c.getContext("2d"), p = { x: 41, y: 92, size: 78, t: 1, mood: mood || "calm" }; g.setTransform(n / 84, 0, 0, n / 84, 0, 0); g.clearRect(0, 0, 84, 84); drawMascot(g, pageLook(), life ? life.over(p) : p); };
  const run = function (now) { if (!life || !c.isConnected && last) return; if (now / 1000 > end) { life = null; draw(); return; } if (now - last > 40 && !document.hidden) { last = now; life.step(now / 1000); draw(); } requestAnimationFrame(run); };
  c.live = function (kind, seconds) {
    if (!kind || calmMotion()) { life = null; draw(); return; } const now = performance.now() / 1000, on = !!life; if (!life) { life = new Life(kind); life.seen = now; last = 0; }
    life.kind = kind === "talk" ? "talk" : "ask"; life.base = kind === "think" ? "thinking" : kind === "done" ? mood || "happy" : "calm"; life.t = now; life.next = now + (kind === "think" ? 1.5 : 1e9); if (kind !== "think") life.list.forEach(function (x) { x[1] = Math.min(x[1], now + .3); }); if (kind === "done") { life.heads.push([now + .1, "yes"]); life.act("thumb", 1.5); life.set(mood || "happy", 1.6); } end = now + (seconds || 1e9); if (!on) requestAnimationFrame(run);      // (when it speaks, it puts its book away)
  };
  c.onclick = function () { if (!calmMotion()) { if (!life) c.live("done", 2.4); life.poke(); } };
  draw(); onLook(c, draw); return c;
}

// ---------- the words, with their pictures ----------
function answerBody(parent, reply) {
  const parts = String(reply.text || "").split(/[ \t]*\[\[picture (\d+)\]\][ \t]*/), shown = reply.pictures || [];
  parts.forEach(function (part, i) {
    if (i % 2) { const p = shown[+part - 1]; if (p) answerPicture(parent, p); return; }
    if (part.trim()) { const d = el("div", "words"); d.innerHTML = md(part); parent.appendChild(d); }
  });
}

function answerPicture(parent, p) {
  const box = el("figure", "answer-pic"); parent.appendChild(box);
  if (p.film) { const f = new MiniFilm(p.film, box, { at: .35 }); onLook(box, function () { f.relook(); }); box.appendChild(el("figcaption", null, p.title)); return; }      // made by the tutor in this answer
  api("GET", "/api/guide/" + p.topic + "/show/" + p.index).then(function (r) {
    if (r.film) { const f = new MiniFilm(r.film, box, { at: .35 }); onLook(box, function () { f.relook(); }); }
    else if (r.image) { const im = el("img"); im.src = r.image; im.alt = "Figure: " + p.title; im.loading = "lazy"; im.onclick = function () { openLightbox(im.src); }; im.addEventListener("load", keepAtBottom); box.appendChild(im); }
    box.appendChild(el("figcaption", null, p.title)); keepAtBottom();
  }).catch(function () { box.remove(); });
}

function practiceCard(p) {
  const c = el("div", "practice-card"), t = el("div"); c.appendChild(mascotFace("happy")); t.appendChild(el("b", null, p.title)); t.appendChild(el("span", "muted", p.count + " questions")); c.appendChild(t);
  const b = el("button", "gd-btn main", "Start"); b.type = "button"; b.onclick = function () { openPractice(p.topic, p.title, { count: p.count }); }; c.appendChild(b); return c;
}

// ---------- where to go from here: only under the newest answer ----------
const GO_ON = { en: ["Example", "Simpler", "Go deeper", "Practise", "Course guide", "Try it yourself"], ar: ["مثال", "أبسط", "أعمق", "تدرّب", "دليل المادة", "جرّب بنفسك"] };
// The slide that an answer explains: its picture (with what past exams asked, highlighted), and how far the chapter is
function tourSlide(parent, t) {
  const f = el("figure", "tour-slide"), im = el("img"), cap = el("figcaption"), bar = el("i"), fill = el("b"); im.src = "/api/material-page?file=" + encodeURIComponent(t.file) + "&number=" + t.n; im.alt = t.word + " " + t.n + ": " + t.name; im.loading = "lazy";
  im.onclick = function () { openLightbox(im.src); }; im.onerror = function () { im.remove(); }; im.addEventListener("load", keepAtBottom);
  cap.appendChild(el("span", null, t.word + " " + t.n + " · " + t.title)); cap.appendChild(el("span", null, t.k + " of " + t.of)); fill.style.width = 100 * t.k / t.of + "%"; bar.appendChild(fill); f.appendChild(im); f.appendChild(cap); f.appendChild(bar); parent.appendChild(f);
}
function tourButtons(parent, reply) {
  const t = reply.tour, ar = /[\u0600-\u06ff]{3}/.test((reply.text || "").slice(-120)), row = el("div", "go-on"), word = t.word.toLowerCase();
  const add = function (text, say, cls) { const b = el("button", cls || null, text); b.type = "button"; b.onclick = typeof say === "function" ? say : function () { send(say); }; if (ar) b.dir = "rtl"; row.appendChild(b); };
  if (!t.on) { add(ar ? "كمل من هون" : "Go on from here", ar ? "كمل الشابتر" : "continue the chapter", "accent"); if (t.practice && !t.next) add(ar ? "تمرّن على الشابتر" : "Practise this chapter", function () { openPractice(t.practice); }); parent.appendChild(row); return; }
  if (t.next) add(ar ? "التالي ◀" : "Next " + word + " ▶", ar ? "التالي" : "next", "accent"); else if (t.practice) add(ar ? "تمرّن على الشابتر" : "Practise this chapter", function () { openPractice(t.practice); }, "accent");
  add(ar ? "أبسط" : "Simpler", ar ? "اشرحها بشكل أبسط" : "Explain this " + word + " more simply."); add(ar ? "مثال ثاني" : "Another example", ar ? "اعطيني مثال تاني على هاد" : "Give me another example for this " + word + "."); if (t.back) add(ar ? "▶ السابق" : "◀ Back", ar ? "السابق" : "back"); add(ar ? "وقف هون" : "Stop here", "stop here");
  parent.appendChild(row);
}

function goOn(parent, reply) {
  document.querySelectorAll(".go-on").forEach(function (x) { x.remove(); });
  if (reply.tour) { tourButtons(parent, reply); return; }
  if (!reply.topic && reply.make) { const r = el("div", "go-on"), b = el("button", "accent", "🎬 Make a lesson about " + reply.make); b.type = "button"; b.title = "The AI writes it now, with animations and a voice. It takes about a minute."; b.onclick = function () { send("Make a lesson about " + reply.make); }; r.appendChild(b); parent.appendChild(r); return; }
  if (!reply.topic) return;
  const letters = (reply.text.match(/[A-Za-z\u0600-\u06ff]/g) || []).length || 1, ar = (reply.text.match(/[\u0600-\u06ff]/g) || []).length / letters > .25, t = reply.topic.title, name = GO_ON[ar ? "ar" : "en"], row = el("div", "go-on");
  const ask = ar ? ["اعطيني مثال تاني على " + t, "اشرحلي " + t + " بشكل أبسط", "اشرحلي " + t + " أكثر، وبتفاصيل"] : ["Give me another example of " + t + ".", "Explain " + t + " more simply.", "Go deeper: explain " + t + " in more detail."];
  const add = function (text, act, cls) { const b = el("button", cls || null, text); b.type = "button"; b.onclick = act; if (ar) b.dir = "rtl"; row.appendChild(b); };
  ask.forEach(function (q, i) { add(name[i], function () { send(q); }); }); if (reply.topic.practice) add(name[3], function () { openPractice(reply.topic.id, t); }, "accent"); if (labOf(reply.topic.id)) add(name[5], function () { openLab(reply.topic.id); }); add(name[4], function () { Guide.show(reply.topic.id); });
  parent.appendChild(row);
}
