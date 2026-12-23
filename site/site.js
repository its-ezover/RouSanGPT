// The course guide on the web, without the app: what the app's server answers is made here, in the
// page, from the files in data/ (written by build.py). What the student knows stays in this browser.
"use strict";
window.ROUSANGPT_SITE = true;                               // guide.js: no tutor here, so no buttons that need it

const api = (function () {
  // ---------- the files ----------
  const loading = {}; window.PART = {};
  function part(name) {                                     // data/networks-1.js... as a script: it also works from a folder, without a server
    const file = name.replace(/^(?:guide|practice|lessons|more)-(?=.+-\d+$)/, "");                  // one file has everything of a chapter
    loading[file] = loading[file] || new Promise(function (ok, no) {
      const s = document.createElement("script"); s.src = "data/" + file + ".js"; s.onload = ok;
      s.onerror = function () { delete loading[file]; s.remove(); no(new Error("This part could not be loaded. Are you online?")); }; document.head.appendChild(s);
    });
    return loading[file].then(function () { return window.PART[name]; });
  }
  // ---------- what the student knows: the rules of progress.py ----------
  const BOX_DAYS = [0, 1, 3, 7, 16, 35], A_DAY = 86400000; let rows = null;
  function all() { if (!rows) { try { rows = JSON.parse(localStorage.getItem("rousangpt-progress") || "{}"); } catch (e) { rows = {}; } } return rows; }
  function keep() { try { localStorage.setItem("rousangpt-progress", JSON.stringify(rows)); } catch (e) { /* private window: it is forgotten at the end */ } }
  function note(topic, event) {
    const r = all()[topic] = all()[topic] || { right: 0, box: 0, due: 0, missed: 0 }, now = Date.now();
    if (event === "right") { r.right++; r.missed = 0; if (!r.box || r.due <= now) { r.box = Math.min(BOX_DAYS.length - 1, r.box + 1); r.due = now + BOX_DAYS[r.box] * A_DAY; } }
    if (event === "wrong") { r.box = 0; r.due = now; r.missed = 1; }
    keep();
  }
  function status(topic) { const r = all()[topic]; return !r ? "new" : r.missed ? "again" : r.box >= 2 || r.right >= 2 ? "know" : "seen"; }
  function review(most) {
    const now = Date.now(), a = all(); return Object.keys(a).filter(function (t) { return a[t].missed || (a[t].right && a[t].due <= now); })
      .sort(function (x, y) { return (a[y].missed - a[x].missed) || a[x].due - a[y].due; }).slice(0, most || 6);
  }
  // ---------- pages ----------
  const pick = function (list) { return list[Math.floor(Math.random() * list.length)]; };
  function mix(list) { const a = list.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)), x = a[i]; a[i] = a[j]; a[j] = x; } return a; }
  async function index() { const d = await part("index"); d.where = d.where || {}; d.courses.forEach(function (c) { c.chapters.forEach(function (h) { h.topics.forEach(function (t) { d.where[t.id] = { file: c.course + "-" + h.chapter, title: t.title, course: c.course, chapter: h.chapter }; }); }); }); return d; }
  async function overview() {
    const d = await index(); d.courses.forEach(function (c) { c.chapters.forEach(function (h) { h.topics.forEach(function (t) { t.status = status(t.id); }); h.known = h.topics.filter(function (t) { return t.status === "know"; }).length; }); });
    return { courses: d.courses, review: review().filter(function (t) { return d.where[t]; }).map(function (t) { return { id: t, title: d.where[t].title, status: status(t) }; }) };
  }
  async function page(topic) { const d = await index(), w = d.where[topic]; if (!w) throw new Error("This topic is not in the guide."); const p = (await part("guide-" + w.file))[topic]; p.status = status(topic); return p; }
  // ---------- practice: a round from the questions that build.py made ----------
  async function questions(topic) { const d = await index(); return (await part("practice-" + d.where[topic].file))[topic] || []; }
  const used = {};                                          // the same question comes back only when the others had their turn
  function take(list, topic, n) { const seen = used[topic] = used[topic] || {}; let left = list.filter(function (q) { return !seen[q.key]; }); if (left.length < n) { list.forEach(function (q) { delete seen[q.key]; }); left = list; } const out = mix(left).slice(0, n); out.forEach(function (q) { seen[q.key] = 1; }); return out; }
  function shuffled(q) { const right = q.choices[q.answer], c = mix(q.choices); return Object.assign({}, q, { choices: c, answer: c.indexOf(right) }); }
  async function roundOf(topic, count, level) {
    const list = await questions(topic), out = [], used = {}, by = function (kind) { const g = {}; list.forEach(function (q) { if (q.kind === kind && (kind === "idea" || q.level === level)) (g[q.name] = g[q.name] || []).push(q); }); return mix(Object.keys(g)).map(function (k) { return g[k]; }); };
    const ideas = by("idea"), numbers = by("number"), again = numbers.slice();
    while (out.length < count && (ideas.length || numbers.length)) { if (ideas.length) out.push(take(ideas.pop(), topic + "i", 1)[0]); if (numbers.length && out.length < count) out.push(take(numbers.pop(), topic + "n", 1)[0]); }
    for (let k = 0; out.length < count && again.length && k < 40; k++) { const q = take(again[k % again.length], topic + "n", 1)[0]; if (out.indexOf(q) < 0) out.push(q); }
    return out.filter(Boolean).map(shuffled);
  }
  async function round(what, count, level, name) {
    const d = await index(), w = d.where[what];
    if (w) {
      level = level || (status(what) === "know" ? 2 : 1);
      const some = name ? take((await questions(what)).filter(function (q) { return q.name === name && q.level === level; }), what + "again", 1).map(shuffled) : await roundOf(what, count, level);
      return { topic: what, title: w.title, level: level, mixed: false, questions: some };
    }
    let ids = [], title = "Mixed practice"; const every = Object.keys(d.where), ch = /^([a-z][a-z0-9_]*)-(\d+)$/.exec(what), of = function (c, n) { return every.filter(function (t) { return d.where[t].course === c && (!n || d.where[t].chapter === n); }); };
    if (ch) { ids = mix(of(ch[1], +ch[2])); title = nameOf(d, ch); }
    else if (/^exam-/.test(what)) {
      const x = /^exam-([a-z][a-z0-9_]*)(?:-([\d.]+))?$/.exec(what), chosen = x[2] ? x[2].split(".").map(Number) : null, c0 = d.courses.find(function (c) { return c.course === x[1]; }); title = level === 1 ? c0.title : "Exam practice"; level = level || 2;
      const chapters = c0.chapters.filter(function (c) { return chosen ? chosen.indexOf(c.chapter) >= 0 : !c.practical; }).map(function (c) { return mix(c.topics.map(function (t) { return t.id; })); }); for (let k = 0; ids.length < count && k < 20; k++) chapters.forEach(function (c) { if (c[k] && ids.length < count) ids.push(c[k]); });
    }
    else { const again = review(20).filter(function (t) { return d.where[t]; }); ids = again.concat(mix(every.filter(function (t) { return all()[t] && again.indexOf(t) < 0; }))).slice(0, count); if (!ids.length) ids = mix(of("networks", 1)); }
    level = level || 1; const out = []; for (let k = 0; out.length < count && k < count * 3; k++) { const t = ids[k % ids.length], q = (await roundOf(t, 1 + Math.floor(k / ids.length), level)).pop(); if (q && !out.some(function (x) { return x.key === q.key; })) out.push(Object.assign(q, { title: d.where[t].title })); }
    return { topic: what, title: title, level: level, mixed: true, questions: out };
  }
  // ---------- lessons: one topic, one topic with everything, or a whole chapter (as in chapter_lessons.py) ----------
  async function lesson(topic) { const d = await index(); return d.lessons.some(function (l) { return l.topic === topic; }) ? part("lesson-" + topic) : (await part("lessons-" + d.where[topic].file))[topic]; }
  const courseOf = function (d, ch) { return d.courses.find(function (c) { return c.course === ch[1]; }); };       // ch: ["", "netlab", "2"]; chapter 0 of a lab is the whole lab
  const chaptersOf = function (d, ch) { return courseOf(d, ch).chapters.filter(function (c) { return !+ch[2] || c.chapter === +ch[2]; }); };
  const nameOf = function (d, ch) { return +ch[2] ? chaptersOf(d, ch)[0].name : courseOf(d, ch).title; };
  async function together_(name) {
    const d = await index(), ch = /^chapter-(\w+)-(\d+)$/.exec(name), one = name.slice(5), files = ch ? chaptersOf(d, ch).map(function (c) { return ch[1] + "-" + c.chapter; }) : [d.where[one].file];
    const parts = await Promise.all(files.map(function (f) { return part("more-" + f); })), more = { first: ch && !+ch[2] ? (await part("more-" + ch[1] + "-0")).first : parts[0].first, more: Object.assign.apply(null, [{}].concat(parts.map(function (x) { return x.more; }))) };
    const ids = ch ? [].concat.apply([], chaptersOf(d, ch).map(function (c) { return c.topics.map(function (t) { return t.id; }); })) : [one];
    const items = await Promise.all(ids.map(async function (t) { return { topic: t, title: d.where[t].title, lesson: await lesson(t), more: more.more[t] || null }; }));
    return { id: name, title: ch ? nameOf(d, ch) : d.where[one].title, items: items, first: ch ? more.first : null, last: ch ? await part("more-end") : null };
  }
  // ---------- the same words as the app's server ----------
  return async function (method, url, body) {
    const u = new URL(url, "http://page"), p = u.pathname.split("/").slice(2), q = u.searchParams;
    if (p[0] === "guide") return p[1] ? page(p[1]) : overview();
    if (p[0] === "practice") return round(p[1], +q.get("count") || 5, +q.get("level") || 0, q.get("name"));
    if (p[0] === "lessons") return (await index()).lessons;
    if (p[0] === "lesson") return /^(full|chapter)-/.test(p[1]) ? together_(p[1]) : lesson(p[1]);
    if (p[0] === "progress") { if (method === "DELETE") { rows = {}; keep(); return {}; } note(body.topic, body.event); return { status: status(body.topic) }; }
    throw new Error("Only the app can do this.");
  };
})();

// ---------- what the app's page has around the guide ----------
function store(key, value) { try { localStorage.setItem(key, value); } catch (e) { /* a private window */ } }
function setStatus(text, ms) { const s = document.getElementById("status"); s.textContent = text; s.hidden = !text; clearTimeout(setStatus.timer); if (text && ms) setStatus.timer = setTimeout(function () { s.hidden = true; }, ms); }
function keepAtBottom() {}
function openLightbox(url) { const b = el("div", "site-big"), i = el("img"); i.src = url; i.alt = ""; b.appendChild(i); b.onclick = function () { b.remove(); }; document.body.appendChild(b); }
function playLesson(topic) {
  if (playLesson.asked === topic) return; playLesson.asked = topic; setStatus("Loading the lesson…");       // a second tap doesn't open it twice
  api("GET", "/api/lesson/" + topic).then(function (lesson) {
    if (playLesson.asked !== topic) return null; playLesson.asked = null; setStatus("");
    return openLesson(topic, { lesson: lesson.items ? together(lesson) : lesson, voiceUrl: "voice/", whole: true, canExport: false,
      onAnswer: function (id, right) { api("POST", "/api/progress", { topic: id, event: right ? "right" : "wrong" }); }, onFinish: function (id) { api("POST", "/api/progress", { topic: id, event: "lesson" }); },
      onLab: labOf(topic.replace("full-", "")) ? function (id) { openLab(id); } : null, onPractice: function (id) { openPractice(id.replace("chapter-", "")); } });
  }).catch(function (e) { if (playLesson.asked === topic) playLesson.asked = null; setStatus(e.message, 6000); });
}

window.addEventListener("DOMContentLoaded", function () {
  const root = document.documentElement, home = document.getElementById("chat"), looks = document.getElementById("looks"), dark = function () { return root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches; };
  // the address follows what you see (#nat, #guide, #labs), so a topic can be sent to a friend, and a phone can go back
  let here = null; const mark = function (name) { here = name; if (location.hash.slice(1) !== name) location.hash = name; };
  const front = function () { mark(""); Guide.hide(); home.innerHTML = ""; homeScreen(home); home.firstChild.appendChild(looks); home.scrollTop = 0; };
  const showGuide = Guide.show.bind(Guide); Guide.show = function (id, where) { mark(id ? id.replace(/_/g, "-") : where === "labs" ? "labs" : "guide"); return showGuide(id, where); };
  const open = function () { const name = location.hash.slice(1); if (name === here) return; if (name === "guide" || name === "labs") Guide.show(null, name === "labs" ? "labs" : undefined); else if (/^[a-z0-9-]+$/.test(name)) Guide.show(name.replace(/-/g, "_")).catch(front); else front(); };
  document.getElementById("theme").onclick = function () { const t = dark() ? "light" : "dark"; root.dataset.theme = t; store("theme", t); };
  document.getElementById("front").onclick = front;
  document.getElementById("openGuide").onclick = function () { Guide.show(); };
  document.getElementById("openPractice").onclick = function () { choosePractice(); };
  document.getElementById("openLabs").onclick = function () { Guide.show(null, "labs"); };
  [["minimal", "Minimal"], ["classic", "Classic"], ["aero", "Frutiger Aero"], ["cybercore", "Cybercore"], ["y2k", "Y2K"]].forEach(function (l) {
    const b = el("button"), c = el("canvas"); b.type = "button"; c.width = 150; c.height = 170; c.setAttribute("aria-hidden", "true"); b.appendChild(c); b.appendChild(el("span", null, l[1])); looks.querySelector(".row").appendChild(b);
    let life = null; const draw = function () { const g = c.getContext("2d"), p = { x: 72, y: 162, size: 134, t: 1, mood: "happy", from: "happy", mix: 1, gaze: [0, 0], jump: 0 }; g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, 150, 170); drawMascot(g, lookOf(l[0], dark()), life ? life.over(p) : p); b.setAttribute("aria-pressed", String((root.dataset.look || "minimal") === l[0])); };
    b.onclick = function () {
      root.dataset.look = l[0]; store("look", l[0]); if (life || calmMotion()) return; const from = performance.now() / 1000; life = new Life("cover"); life.t = life.seen = from; life.base = "happy"; life.dress();
      const run = function () { const now = performance.now() / 1000; if (now > from + 2.4) life = null; else { life.step(now); requestAnimationFrame(run); } draw(); }; run();
    };
    onLook(c, draw); draw();
  });
  window.addEventListener("hashchange", open); if (location.hash.length > 1) { const first = location.hash.slice(1).replace(/_/g, "-"); front(); location.hash = first; } else front();
});
