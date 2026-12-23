// The course guide: every topic of the course in order, to read, watch, practise and check. And
// the small live pictures (LivePicture, MiniFilm) that the home screen and the chat use too.
"use strict";

const SITE = !!window.ROUSANGPT_SITE;                       // the web version (site/): the guide without the app and its tutor

function pageLook() {
  const d = document.documentElement;
  return lookOf(d.dataset.look || "minimal", d.dataset.theme ? d.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches);
}
// A window over the page: the keyboard stays in it, and goes back to where it was. -> call the result to end it
function overPage(root) {
  const back = document.activeElement, rest = [].filter.call(document.body.children, function (x) { return x !== root && !x.inert && x.tagName !== "SCRIPT"; }); rest.forEach(function (x) { x.inert = true; });
  return function () { rest.forEach(function (x) { x.inert = false; }); if (back && back.isConnected && back.focus) back.focus({ preventScroll: true }); };
}
const calmMotion = function () { return matchMedia("(prefers-reduced-motion: reduce)").matches; };

// The mascot, alive on a small canvas (its habits: Life in player/acting.js). It looks where you point, tap and
// write, its cap lags when you scroll, and it stops by itself when it leaves the page.
class LivePicture {
  constructor(canvas, mood, gesture) {
    const self = this, z = Math.min(2, window.devicePixelRatio || 1), life = this.life = new Life("page"); this.canvas = canvas; life.base = mood || "calm"; this.start = performance.now(); this.z = z; let last = 0;
    canvas.width = 300 * z; canvas.height = 340 * z; canvas.setAttribute("role", "img"); canvas.setAttribute("aria-label", "Packo, the mascot"); canvas.style.cursor = "pointer"; life.enter = .1; life.next = 4; if (gesture) life.list.push([.75, 2.7, gesture]); if (mood === "happy") { life.mood = mood; life.until = 2.6; }
    const lookAt = function (x, y) { const r = canvas.getBoundingClientRect(), dx = x - r.left - r.width / 2, dy = y - r.top - r.height * .55, d = Math.hypot(dx, dy) || 1, q = Math.min(1, d / 190); return [dx / d * q, dy / d * q]; }, look = function (e) { const v = lookAt(e.clientX, e.clientY); life.pointer(v[0], v[1]); };
    const write = function (e) { const f = e.target; if (!f || !f.getBoundingClientRect || f.type === "range") return; const r = f.getBoundingClientRect(), v = lookAt(r.left + Math.min(r.width, 24 + 8 * String(f.value || "").length), r.top + r.height / 2); life.listen(v[0], v[1]); };      // it reads along
    let top = null; const scroll = function () { const y = canvas.getBoundingClientRect().top; if (top !== null) life.shake(y - top); top = y; }, on = { pointermove: look, pointerdown: look, input: write, scroll: scroll };
    Object.keys(on).forEach(function (n) { window.addEventListener(n, on[n], { passive: true, capture: true }); }); canvas.addEventListener("click", function () { life.poke(); if (calmMotion()) self.words(); });
    const run = function (now) {
      if (!canvas.isConnected && self.seen) { Object.keys(on).forEach(function (n) { window.removeEventListener(n, on[n], { capture: true }); }); return; } if (canvas.isConnected) self.seen = true;
      if (!document.hidden && (calmMotion() ? !self.drawn : now - last > (life.asleep ? 90 : 15))) { last = now; self.draw((now - self.start) / 1000); }
      requestAnimationFrame(run);
    };
    requestAnimationFrame(run);
  }
  say(mood, gesture, text) { const l = this.life; if (l.asleep) l.awake(); l.seen = l.t; if (text) l.speak = l.t + .4 + .045 * text.length; l.mood = null; l.base = mood; if (mood === "happy") l.set(mood, 1.9); if (gesture) l.act(gesture, 1.9); if (gesture === "cheer") { l.jumps.push(l.t, l.t + .5); l.party = l.t; } else if (mood === "surprised") l.jumps.push(l.t); this.drawn = false; }
  words() { const c = this.canvas; if (!this.life.words || this.life.words.shown || !c.parentNode || c.closest(".pr-side")) return; const beside = getComputedStyle(c.parentNode).flexDirection === "column"; packoSays(this.life, c.parentNode, c, beside ? .98 : .5, beside ? .42 : .19, beside); }
  draw(t) {
    const c = this.canvas.getContext("2d"), p = { x: 146, y: 328, size: 262, t: 1, mood: this.life.base }, l = pageLook(), key = l.name + l.dark; if (this.wears && this.wears !== key) this.life.dress(); this.wears = key; this.words(); c.setTransform(this.z, 0, 0, this.z, 0, 0); c.clearRect(0, 0, 300, 340); this.drawn = true;
    drawMascot(c, l, calmMotion() ? p : this.life.step(t).over(p));
  }
}

// A silent film on a canvas: a message exchange or a scenario, step by step, with its captions
class MiniFilm {
  constructor(data, parent, opts) {
    const self = this; this.data = data; this.film = new Film(data, pageLook()); this.t = .3; this.box = el("div", "gd-film"); this.box.dir = "ltr"; this.canvas = el("canvas"); const many = data.scenes.length > 1; this.view = many ? [50, 50, 1820, 1030] : [50, 130, 1820, 950]; this.canvas.width = 1300; this.canvas.height = Math.round(1300 * this.view[3] / this.view[2]); this.canvas.style.aspectRatio = this.view[2] + " / " + this.view[3]; this.canvas.setAttribute("role", "img");
    this.canvas.setAttribute("aria-label", data.title + ": " + data.scenes.map(function (s) { return s.beats.map(function (b) { return b.say; }).join(" "); }).join(" ")); this.box.appendChild(this.canvas);
    const bar = el("div", "bar"), b = function (html, label, act) { const x = el("button", "gd-btn"); x.type = "button"; x.innerHTML = html; x.setAttribute("aria-label", label); x.title = label; x.onclick = act; bar.appendChild(x); return x; };
    b("◀", "Step back", function () { self.step(-1); }); this.btn = b("▶ Play", "Play or pause", function () { self.toggle(); }); b("▶", "Next step", function () { self.step(1); });
    this.range = el("input"); this.range.type = "range"; this.range.min = 0; this.range.max = 1000; this.range.setAttribute("aria-label", "Place in the animation"); this.range.oninput = function () { self.playing = false; self.set(self.range.value / 1000 * self.film.length); }; bar.appendChild(this.range); this.box.appendChild(bar); this.canvas.onclick = function () { self.toggle(); };
    parent.appendChild(this.box); this.set(opts && opts.at ? this.film.length * opts.at : this.film.length - .8); if (opts && opts.play) { this.t = 0; this.toggle(); }
  }
  relook() { this.film = new Film(this.data, pageLook()); this.set(this.t); }
  set(t) { this.t = Math.max(0, Math.min(this.film.length - .01, t)); const c = this.canvas.getContext("2d"); const z = this.canvas.width / this.view[2]; c.setTransform(z, 0, 0, z, -this.view[0] * z, -this.view[1] * z); c.globalAlpha = 1; this.film.draw(c, this.t, { mascot: false, big: 1.25, title: this.film.scenes.length > 1 }); this.range.value = 1000 * this.t / this.film.length; if (!this.playing) this.btn.textContent = "▶ Play"; }
  toggle() { this.playing = !this.playing; if (!this.playing) { this.set(this.t); return; } this.btn.textContent = "❚❚ Pause"; if (this.t > this.film.length - 1) this.t = 0; const self = this; let last = performance.now(); const run = function (now) { if (!self.playing || !self.canvas.isConnected) return; self.t += Math.min(.1, (now - last) / 1000); last = now; if (self.t >= self.film.length - .02) { self.playing = false; } self.set(self.t); if (self.playing) requestAnimationFrame(run); }; requestAnimationFrame(run); }
  step(d) { this.playing = false; const all = this.film.sentences().map(function (x) { return x[0]; }); let k = 0; const t = this.t; while (k + 1 < all.length && all[k + 1] <= t + .02) k++; k += d; const next = all[k + 1] === undefined ? this.film.length - .5 : all[k + 1] - .1; this.set(k < 0 ? 0 : k >= all.length ? this.film.length - .5 : next); }
}

// ---------- the guide ----------
// What to type in a practical topic: "$ a command", "> a line of Python", "| what the computer answers". Copy takes only the commands
function codeBox(lines) {
  const d = el("div", "gd-code"), pre = el("pre"); d.appendChild(pre); let typed = 0;
  lines.forEach(function (l) { const row = el("div"), out = l[0] === "|"; if (out) { row.className = "out"; row.textContent = l.slice(2) || " "; } else { const t = l.slice(2), m = /^(\S*(?:\(config[^)]*\))?[>#])\s+(.*)$/.exec(t); typed++; row.appendChild(el("span", "p", (m && /^[RSCf]|^Router|^Switch/.test(m[1]) ? m[1] : l[0]) + " ")); row.appendChild(el("span", "c", m && /^[RSCf]|^Router|^Switch/.test(m[1]) ? m[2] : t)); } pre.appendChild(row); });
  if (typed) { const b = el("button", null, "Copy"); b.type = "button"; b.onclick = function () { navigator.clipboard.writeText([].map.call(pre.querySelectorAll(".c"), function (c) { return c.textContent; }).join("\n")).then(function () { b.textContent = "Copied"; setTimeout(function () { b.textContent = "Copy"; }, 1500); }).catch(function () { b.textContent = "Select it and copy"; }); }; d.appendChild(b); }
  return d;
}

// "three courses and three labs": also right when a student has added one (docs/add-a-course.md)
function howMany(courses) {
  const words = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"], labs = courses.filter(function (c) { return c.whole; }).length;
  const some = function (n, what) { return (words[n] || n) + " " + what + (n === 1 ? "" : "s"); };
  return some(courses.length - labs, "course") + (labs ? " and " + some(labs, "lab") : "");
}

const Guide = {
  box: null, open: false, course: "networks", now: null, data: null,
  refresh() { const y = this.box.scrollTop, self = this; this.show(this.now).then(function () { self.box.scrollTop = y; }); },
  async show(topic, part) {
    this.now = topic || null;
    if (!this.box) { this.box = el("div"); this.box.id = "guide"; document.querySelector("main").insertBefore(this.box, document.getElementById("chat")); }
    this.open = true; this.box.hidden = false; document.body.classList.add("guide-open"); document.getElementById("chat").style.display = "none"; document.querySelector(".composer-wrap").style.display = "none"; document.getElementById("chatTitle").textContent = "Course guide"; const b = document.getElementById("openGuide"); if (b) b.setAttribute("aria-current", "page"); if (typeof closeSide === "function") closeSide();
    this.box.innerHTML = ""; this.box.appendChild(el("p", "muted", "Opening the guide..."));
    try { if (topic) await this.topic(topic); else await this.overview(); if (part === "labs") { const l = this.box.querySelector(".gd-labs"); if (l) l.scrollIntoView({ behavior: calmMotion() ? "auto" : "smooth", block: "start" }); } } catch (e) { this.box.innerHTML = ""; this.box.appendChild(el("p", "err", e.message)); }
  },
  hide() { if (!this.open) return; this.open = false; this.box.hidden = true; this.box.innerHTML = ""; document.body.classList.remove("guide-open"); document.getElementById("chat").style.display = ""; document.querySelector(".composer-wrap").style.display = ""; const b = document.getElementById("openGuide"); if (b) b.removeAttribute("aria-current"); },
  async overview() {
    const self = this, data = this.data = await api("GET", "/api/guide"), w = el("div", "gd-wrap"); const course = data.courses.find(function (c) { return c.course === self.course; }) || data.courses[0]; let known = 0, all = 0; course.chapters.forEach(function (c) { known += c.known; all += c.count; });
    const hero = el("div", "gd-hero"), cv = el("canvas"), txt = el("div"); hero.appendChild(cv); hero.appendChild(txt); txt.appendChild(el("h1", null, known ? "You know " + known + " of " + all + " topics" : "Your guide through the courses")); txt.appendChild(el("p", null, "Every topic of " + howMany(data.courses) + ", explained from the start and in the right order. Read it, watch it move, and check yourself." + (SITE ? "" : " It works without internet."))); w.appendChild(hero);
    const tabs = el("div", "gd-tabs"); tabs.setAttribute("role", "tablist"); data.courses.forEach(function (c) { const b = el("button", null, c.title); b.type = "button"; b.setAttribute("role", "tab"); if (c.code) b.title = c.code; b.setAttribute("aria-selected", c === course); b.onclick = function () { self.course = c.course; self.show(); }; tabs.appendChild(b); }); w.appendChild(tabs);
    if (data.review.length) { const r = el("div", "gd-again"); r.appendChild(el("b", null, "Worth another look:")); data.review.forEach(function (t) { const b = el("button", "gd-chip", t.title); b.type = "button"; b.onclick = function () { self.show(t.id); }; r.appendChild(b); }); w.appendChild(r); }
    const list = el("div", "gd-chapters"); let opened = false;
    course.chapters.forEach(function (c) {
      const d = el("details", "gd-chapter"), s = el("summary"); s.appendChild(el("span", "gd-num", c.practical ? "🛠" : c.number || "📄")); s.appendChild(el("h2", null, c.title)); const p = el("div", "gd-prog", c.known + " of " + c.count + " known"), bar = el("i"), fill = el("b"); fill.style.width = 100 * c.known / c.count + "%"; bar.appendChild(fill); p.appendChild(bar); s.appendChild(p); if (c.about) s.appendChild(el("p", null, c.about)); d.appendChild(s);
      if (!opened && c.known < c.count) { d.open = opened = true; }
      const ul = el("ol", "gd-topics"); c.topics.forEach(function (t) { const li = el("li"), b = el("button", "gd-open"); b.type = "button"; const dot = el("span", "gd-dot " + t.status); dot.title = { "new": "Not read yet", seen: "Read or watched", know: "You know this", again: "Look at it again" }[t.status]; b.appendChild(dot); b.appendChild(el("span", "nm", t.title)); if (t.own) b.appendChild(el("span", "gd-tag", "from your slides")); b.setAttribute("aria-label", t.title + ". " + (t.own ? "From your slides. " : "") + dot.title); b.appendChild(el("span", "gd-min", t.minutes + " min to read")); b.onclick = function () { self.show(t.id); }; li.appendChild(b); if (t.lesson) { const play = el("button", "gd-live", "▶ " + t.lesson + " min"); play.type = "button"; play.title = "Play the lesson"; play.setAttribute("aria-label", "Play the lesson about " + t.title); play.onclick = function () { playLesson(t.id); }; li.appendChild(play); } ul.appendChild(li); }); d.appendChild(ul); const go = el("div", "gd-acts gd-ch"), quiz = el("button", null, "Practise this chapter"); quiz.type = "button"; quiz.onclick = function () { openPractice(course.course + "-" + c.chapter); }; const whole = el("button", "main", "▶ Play the whole chapter (" + c.lesson + " min)"); whole.type = "button"; whole.onclick = function () { playLesson("chapter-" + course.course + "-" + c.chapter); }; go.appendChild(whole); go.appendChild(quiz); d.appendChild(go); list.appendChild(d);
    });
    w.appendChild(list); const exam = el("div", "gd-acts"); if (course.whole) { const lab = el("button", "main", "▶ Play the whole lab (" + course.whole + " min)"); lab.type = "button"; lab.onclick = function () { playLesson("chapter-" + course.course + "-0"); }; exam.appendChild(lab); w.insertBefore(exam, list); } const eb = el("button", null, "Exam practice: choose the chapters"); eb.type = "button"; eb.onclick = function () { choosePractice({ exam: true, course: course.course }); }; exam.appendChild(eb); if (!course.whole) w.appendChild(exam); const labs = Object.keys(LABS).filter(function (k) { return course.chapters.some(function (c) { return c.topics.some(function (t) { return t.id === LABS[k].topics[0]; }); }); });
    if (!SITE) { const mine = el("div"); w.appendChild(mine); api("GET", "/api/own-lessons").then(function (all) {
      mine.appendChild(el("h2", "gd-labs", "Your own lessons")); mine.appendChild(el("p", "muted", all.length ? "The AI made these when you asked for them. Nobody has checked them: compare them with your book." : "Something is missing here? Write in the chat: “Make a lesson about QUIC”. The AI writes it, with animations and a voice, and it stays here."));
      const ul = el("ol", "gd-topics gd-own"); all.forEach(function (t) { const li = el("li"), b = el("button", "gd-open"), play = el("button", "gd-live", "▶ " + t.minutes + " min"); b.type = play.type = "button"; b.appendChild(el("span", "gd-dot seen")); b.appendChild(el("span", "nm", t.title)); b.appendChild(el("span", "gd-min", t.made)); b.onclick = function () { self.show(t.id); }; play.onclick = function () { playLesson(t.id); }; li.appendChild(b); li.appendChild(play); ul.appendChild(li); }); if (all.length) mine.appendChild(ul);
    }).catch(function () {}); }
    if (labs.length) { w.appendChild(el("h2", "gd-labs", "Try it yourself")); const g = el("div", "gd-labrow"); labs.forEach(function (k) { const b = el("button"); b.type = "button"; b.appendChild(el("b", null, LABS[k].title)); b.appendChild(el("span", null, LABS[k].about)); b.onclick = function () { openLab(k); }; g.appendChild(b); }); w.appendChild(g); }
    this.box.innerHTML = ""; this.box.appendChild(w); this.pet = new LivePicture(cv, "happy", "wave"); this.box.scrollTop = 0;
  },
  async topic(id) {
    const self = this, p = await api("GET", "/api/guide/" + id), w = el("div", "gd-wrap"); this.course = p.course;
    const crumb = el("div", "gd-crumb"), home = el("button", null, "Course guide"); home.type = "button"; home.onclick = function () { self.show(); }; crumb.appendChild(home); crumb.appendChild(el("span", null, "› " + p.course_title + " › " + p.chapter_name)); w.appendChild(crumb);
    const g = el("div", "gd-page"), a = el("article", "gd-topic"), out = el("nav", "gd-out"); out.setAttribute("aria-label", "On this page"); a.dataset.title = p.title; a.appendChild(el("h1", null, p.title));
    const meta = el("div", "gd-meta"); meta.appendChild(el("span", "gd-dot " + p.status)); meta.appendChild(el("span", null, p.minutes + " min to read")); if (p.place) meta.appendChild(el("span", null, p.place)); a.appendChild(meta);
    const acts = el("div", "gd-acts"), act = function (text, run, cls) { const b = el("button", cls || null, text); b.type = "button"; b.onclick = function () { run(b); }; acts.appendChild(b); return b; };
    if (p.lesson) act("▶ Play the lesson (" + p.lesson.minutes + " min)", function () { playLesson(p.id); }, "main"); if (p.full && p.lesson && p.full > p.lesson.minutes) act("▶ In full detail (" + p.full + " min)", function () { playLesson("full-" + p.id); });
    if (p.practice) act("Practise", function () { openPractice(p.id, p.title); }, p.lesson ? null : "main");
    if (labOf(p.id)) act("Try it yourself", function () { openLab(p.id); });
    if (!SITE) act("Ask the tutor", function () { self.ask(p, "Explain " + p.title + "."); }); const all = [p.title + "."].concat(p.sections.map(function (s) { return s.title + ".\n" + s.text.join("\n"); })).join("\n\n"); if (!SITE) setListen(act("Listen", function (b) { toggleSpeak(b, all); }), "idle"); a.appendChild(acts);
    const links = function (title, list, where) { if (!list || !list.length) return; const r = el("p", "gd-first"); r.appendChild(el("b", null, title)); list.forEach(function (t) { const b = el("button", "gd-chip", t.title); b.type = "button"; b.onclick = function () { self.show(t.id); }; r.appendChild(b); }); where.appendChild(r); }; links("Read this first:", p.first, a);
    if (p.own) { const n = el("section", "gd-box trap"); n.appendChild(el("p", null, "The AI made this lesson" + (p.from ? " from your slides (" + p.from.file + ", slide" + (p.from.slides.length > 1 ? "s " : " ") + p.from.slides.join(", ") + ")" : "") + (p.made ? " on " + p.made : "") + (p.by ? " (" + p.by + ")" : "") + ". Nobody has checked it, so compare it with your " + (p.from ? "slides." : "book."))); const del = el("button", null, "Delete it"); del.type = "button"; del.onclick = async function () { if (del.dataset.sure) { await api("DELETE", "/api/own-lessons/" + p.id); self.show(); } else { del.dataset.sure = "1"; del.textContent = "Really delete it?"; } }; const row = el("div", "gd-acts"); row.appendChild(del); n.appendChild(row); a.appendChild(n); }
    p.sections.forEach(function (s, k) {
      const sec = el("section", "gd-sec"); sec.id = "gd-" + k; sec.appendChild(el("h2", null, s.title)); const link = el("a", null, s.title); link.href = "#gd-" + k; link.onclick = function (e) { e.preventDefault(); sec.scrollIntoView({ behavior: "smooth" }); }; out.appendChild(link);
      const paras = s.text.map(function (t) { const x = el("div"); x.innerHTML = md(t); return x.firstChild; }); if (s.steps && s.steps.length) { const ol = el("ol", "gd-steps"); s.steps.forEach(function (x) { ol.appendChild(el("li", null, x)); }); sec.appendChild(ol); } paras.slice(0, 1).forEach(function (x) { sec.appendChild(x); });
      if (s.film) { const f = new MiniFilm(s.film, sec); onLook(sec, function () { f.relook(); }); } else if (s.picture !== null) { const im = el("img"); im.loading = "lazy"; im.src = SITE ? s.picture : "/api/guide/" + p.id + "/picture/" + s.picture + "?look=" + (document.documentElement.dataset.look || ""); im.alt = "Figure: " + s.title; im.onclick = function () { openLightbox(im.src); }; sec.appendChild(im); }
      else if (s.slide !== null) { const im = el("img", "gd-lecture"); im.loading = "lazy"; im.src = "/api/guide/" + p.id + "/slide/" + s.slide; im.alt = "Lecture slide: " + s.title; im.onclick = function () { openLightbox(im.src); }; im.onerror = function () { im.remove(); }; sec.appendChild(im); }
      paras.slice(1).forEach(function (x) { sec.appendChild(x); }); if (s.code && s.code.length) sec.appendChild(codeBox(s.code));
      s.slides.forEach(function (x) { if (SITE) { sec.appendChild(el("span", "gd-slide", "Chapter " + x.chapter + ", slide " + x.slide)); return; } const b = el("button", "gd-slide", "Chapter " + x.chapter + ", slide " + x.slide); b.type = "button"; b.title = "Ask the tutor about this slide"; b.onclick = function () { self.ask(p, "Explain chapter " + x.chapter + " slide " + x.slide + "."); }; sec.appendChild(b); }); a.appendChild(sec);
    });
    if (!SITE && !p.own) { const own = el("section", "gd-yours"); a.appendChild(own); this.yours(own, p); }
    const keep = el("section", "gd-box keep"); keep.appendChild(el("h2", null, "Remember")); const ul = el("ul"); p.remember.forEach(function (r) { const li = el("li"); li.innerHTML = md(r).replace(/^<p>|<\/p>$/g, ""); ul.appendChild(li); }); keep.appendChild(ul); a.appendChild(keep);
    if (p.mistake) { const t = el("section", "gd-box trap"); t.appendChild(el("h2", null, "A common mistake")); t.appendChild(el("p", null, p.mistake)); a.appendChild(t); }
    if (p.question) this.check(a, p); links("You need this for:", p.leads, a);
    const nav = el("div", "gd-nav"); [["before", "← "], ["next", ""]].forEach(function (n) { const t = p[n[0]]; if (!t) { nav.appendChild(el("span")); return; } const b = el("button", "gd-btn" + (n[0] === "next" ? " main" : ""), n[1] + t.title + (n[0] === "next" ? " →" : "")); b.type = "button"; b.onclick = function () { self.show(t.id); }; nav.appendChild(b); }); a.appendChild(nav);
    const cv = el("canvas"); out.appendChild(cv); g.appendChild(a); g.appendChild(out); w.appendChild(g); this.box.innerHTML = ""; this.box.appendChild(w); this.box.scrollTop = 0; if (getComputedStyle(out).display !== "none") this.pet = new LivePicture(cv, "calm"); else this.pet = null;
    let read = p.status !== "new"; this.box.onscroll = function () { let on = 0; p.sections.forEach(function (s, k) { const e = document.getElementById("gd-" + k); if (e && e.getBoundingClientRect().top < 220) on = k; }); [].forEach.call(out.querySelectorAll("a"), function (x, k) { x.classList.toggle("on", k === on); }); if (!read && keep.getBoundingClientRect().top < window.innerHeight) { read = true; api("POST", "/api/progress", { topic: p.id, event: "read" }).catch(function () {}); } }; this.box.onscroll();
  },
  // The student's own slides about this topic (your_slides.py). A picture that can't be made leaves the words.
  async yours(box, p) {
    const self = this; let d; try { d = await api("GET", "/api/guide/" + p.id + "/yours"); } catch (e) { return; }
    box.appendChild(el("h2", null, "From your slides"));
    if (d.exam) { const e = el("details", "gd-exam"), h = el("summary"); h.appendChild(el("b", null, "★ Came in " + d.exam.exams + " of " + d.exam.of + " past exam" + (d.exam.of === 1 ? "" : "s"))); if (d.exam.often) h.appendChild(el("span", "often", "very important")); e.appendChild(h); d.exam.items.forEach(function (q) { const x = el("p"); x.appendChild(el("b", null, q.where + ": ")); x.appendChild(document.createTextNode(q.text || "about this topic")); e.appendChild(x); }); box.appendChild(e); }
    if (!d.found.length) { box.appendChild(el("p", "muted", d.have ? "Your files say nothing about this topic, as far as I can see." : "Add your lecture slides or lab sheets, and the right ones appear here, next to every topic. They stay on your computer.")); if (!d.have) { const b = el("button", null, "Add my slides"); b.type = "button"; b.onclick = function () { openMaterials(); }; box.appendChild(b); } return; }
    const row = el("div", "gd-yourrow"); box.appendChild(row);
    d.found.forEach(function (s) {
      const card = el("figure"), im = el("img"), name = s.file.replace(/\.\w+$/, "").replace(/_/g, " ") + ", " + s.place, ask = el("button", "gd-slide", "Explain it"); im.loading = "lazy"; im.alt = name + ": " + s.text; im.src = "/api/material-page?file=" + encodeURIComponent(s.file) + "&number=" + s.number;
      im.onclick = function () { openLightbox(im.src); }; im.onerror = function () { im.replaceWith(el("p", "gd-yourtext", s.text + "…")); }; ask.type = "button"; ask.onclick = function () { self.ask(p, s.ask); };
      card.appendChild(im); const cap = el("figcaption"); cap.appendChild(el("span", null, name)); cap.appendChild(ask); card.appendChild(cap); row.appendChild(card);
    });
  },
  check(a, p) {
    const self = this, q = el("section", "gd-box"); q.appendChild(el("h2", null, "Check yourself")); const t = el("div"); t.innerHTML = md(p.question.question); q.appendChild(t); const row = el("div", "gd-acts"), show = el("button", "main", "Show the answer"); show.type = "button"; row.appendChild(show); q.appendChild(row); a.appendChild(q);
    show.onclick = function () { const ans = el("div"); ans.innerHTML = md("**Answer:** " + p.question.answer); q.insertBefore(ans, row); row.innerHTML = ""; [["I knew it", "right", "main"], ["Not yet", "wrong", ""]].forEach(function (x) { const b = el("button", x[2], x[0]); b.type = "button"; b.onclick = async function () { row.innerHTML = ""; await api("POST", "/api/progress", { topic: p.id, event: x[1] }).catch(function () {}); if (self.pet) self.pet.say(x[1] === "right" ? "happy" : "thinking", x[1] === "right" ? "cheer" : "think"); row.appendChild(el("span", "muted", x[1] === "right" ? "Great! This topic will come back in a few days, so you don't forget it." : "No problem. It is on your list, and it comes back soon.")); if (x[1] === "wrong" && !SITE) { const ask = el("button", null, "Explain it another way"); ask.type = "button"; ask.onclick = function () { self.ask(p, "I read about " + p.title + " but I don't get this: " + p.question.question + " Explain it another way."); }; row.appendChild(ask); } }; row.appendChild(b); }); row.firstChild.focus(); };
  },
  ask(p, text) { this.hide(); if (typeof newChat === "function") newChat(); input.value = text; autosize(); input.focus(); }
};

// ---------- the home screen: what a new chat shows ----------
// the lesson after the last topic that was read, watched or practised; null at the very start
function nextTopic(guide) {
  let found = null; ((guide && guide.courses) || []).forEach(function (c) {
    const all = [].concat.apply([], c.chapters.map(function (h) { return h.topics; })); let last = -1; all.forEach(function (t, k) { if (t.status !== "new") last = k; });
    const t = last < 0 ? null : all.slice(last + 1).concat(all.slice(0, last)).find(function (x) { return x.status === "new" && x.lesson; }); if (!found && t) found = { topic: t.id, title: t.title, minutes: t.lesson };
  });
  return found;
}
// What Packo says first: by the clock, and whether you were here before
function greeting() {
  const h = new Date().getHours(), day = new Date().toDateString(), hello = h < 5 ? "Still awake? Me too." : h < 12 ? "Good morning!" : h < 18 ? "Good afternoon!" : "Good evening!"; let was = null; try { was = localStorage.getItem("packoSaw"); localStorage.setItem("packoSaw", day); } catch (e) { /* no memory */ }
  return !was ? hello + " Nice to meet you." : was === day ? "There you are again!" : hello + " Good to see you again.";
}
function homeScreen(parent) {
  const h = el("div", "hero home"), top = el("div", "top"), cv = el("canvas"), t = el("div"); top.appendChild(cv); top.appendChild(t); t.appendChild(el("h2", null, "What do you want to understand today?")); t.appendChild(el("p", null, SITE ? "I'm Packo. I explain Computer Networks and Cryptography, topic by topic, and I show you how it moves." : "I'm Packo. Ask me anything about Computer Networks or Cryptography. I answer from your course, and I show you how it moves.")); h.appendChild(top);
  const again = el("div"); h.appendChild(again); const dos = el("div", "dos"); h.appendChild(dos); h.appendChild(el("h3", null, "Watch how it works")); const cards = el("div", "cards"); h.appendChild(cards);
  const add = function (title, text, run, cls) { const b = el("button", "do" + (cls || "")); b.type = "button"; b.appendChild(el("b", null, title)); b.appendChild(el("span", null, text)); b.onclick = run; dos.appendChild(b); };
  const ask = function (q) { return function () { input.value = q; autosize(); input.focus(); }; };
  add("Open the course guide", "Every topic in order, explained from the start", function () { Guide.show(); }, " main"); add("Practise", "Choose a course and its chapters", function () { choosePractice(); }); add("Try it yourself", "Lose a packet, break a cipher, be a router", function () { Guide.show(null, "labs"); });
  if (!SITE) { add("Explain a slide", "Tell me the chapter and the slide", ask("Explain chapter 3 slide 51")); add("Get unstuck", "A hint for a problem, not the answer", ask("I'm stuck on this homework problem: ")); } add("Exam practice", "Harder questions: you choose the course and the chapters", function () { choosePractice({ exam: true }); });
  parent.appendChild(h); const pet = new LivePicture(cv, "happy", "wave"); setTimeout(function () { if (cv.isConnected && !calmMotion()) pet.life.tell(greeting()); }, 1300);
  const guide = api("GET", "/api/guide");
  Promise.all([api("GET", "/api/lessons"), guide.catch(function () { return null; })]).then(function (r) { const next = nextTopic(r[1]), list = r[0].filter(function (l) { return !next || l.topic !== next.topic; }); if (next) list.unshift(next); list.slice(0, 3).forEach(function (l) { const b = el("button", "card2"); b.type = "button"; const c = el("canvas"); c.width = 640; c.height = 360; b.appendChild(c); b.appendChild(el("b", null, "▶ " + l.title)); b.appendChild(el("span", null, (l === next ? "Your next lesson · " : "") + l.minutes + " min")); b.onclick = function () { playLesson(l.topic); }; cards.appendChild(b); lessonPicture(c, l.topic); }); }).catch(function () { cards.previousSibling.remove(); cards.remove(); });
  guide.then(function (g) { if (!g.review.length) return; again.appendChild(el("h3", null, "Worth another look")); const r = el("div", "gd-again"); g.review.forEach(function (x) { const b = el("button", "gd-chip", x.title); b.type = "button"; b.onclick = function () { Guide.show(x.id); }; r.appendChild(b); }); again.appendChild(r); }).catch(function () {});
}
