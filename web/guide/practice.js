// Practice: questions that know the typical mistakes (practice.py). A wrong answer tells which mistake
// it was, and the same idea comes back at once with new numbers. After three right answers in a row
// the numbers get harder, and the answer is typed instead of chosen.
//
//   openPractice("nat", "NAT")          one topic
//   choosePractice({ exam: true })      first asks for the course and the chapters
//   openPractice("networks-3")          a chapter          openPractice("mixed")   what needs another look
//
// Keys: 1 to 4 = choose, Enter = check or next, H = hint, Esc = close
"use strict";

// What the student typed: { right: true }, { mistake: {why} } or { none: true }
function judgeAnswer(typed, q) {
  const wanted = q.choices[q.answer];
  const plain = function (s) {
    return String(s).toLowerCase().replace(/(\d+)\s*(?:to|-|–|…|\.\.\.?)\s*(\d+)(?![\d./])/g, function (all, a, b) { a = +a; b = +b; if (b <= a || b - a > 60) return all; const out = []; for (let i = a; i <= b; i++) out.push(i); return out.join(","); })
      .replace(/[{}`"']/g, "").replace(/[\s;]+/g, ",").replace(/,+/g, ",").replace(/^,|,$/g, "");
  };
  const amount = function (s) { const m = String(s).replace(/(\d),(?=\d{3}\b)/g, "$1").replace(/\s/g, "").match(/-?\d+(?:\.\d+)?/); return m ? parseFloat(m[0]) : null; };
  const same = function (value) {
    if (typeof value === "number") { const v = amount(typed); return v !== null && Math.abs(v - value) <= (q.exact ? .001 : Math.max(.015 * Math.abs(value), .001)); }
    const a = plain(typed), b = plain(value); return a === b || a.replace(/,/g, "") === b.replace(/,/g, "");
  };
  if (!String(typed).trim()) return { none: true };
  if (same(wanted.value)) return { right: true };
  const m = q.known_mistakes.find(function (k) { return same(k.value); });
  return m ? { mistake: m } : { none: true };
}

function drawScene(canvas, spec, look) {                     // one still picture from a stage, without title and captions
  const film = new Film({ title: "", scenes: [{ title: "", stage: spec.stage, setup: spec.setup, beats: [{ say: "", wait: 1, do: spec.do || [] }] }] }, look), v = spec.view || [200, 236, 1520, 700], c = canvas.getContext("2d");
  c.setTransform(canvas.width / v[2], 0, 0, canvas.height / v[3], -v[0] * canvas.width / v[2], -v[1] * canvas.height / v[3]); film.draw(c, 1, { captions: false, mascot: false });
}

class Practice {
  constructor(data, opts) {
    this.o = opts || {}; this.data = data; this.queue = data.questions.slice(); this.k = -1; this.score = []; this.row = 0; this.level = data.level; this.closed = false; this.build(); this.next(); const self = this;
    this.onKey = function (e) { self.key(e); }; document.addEventListener("keydown", this.onKey, true);
  }
  button(text, act, cls, parent) { const b = el("button", "gd-btn " + (cls || ""), text); b.type = "button"; b.onclick = act; if (parent) parent.appendChild(b); return b; }
  build() {
    const self = this, r = this.root = el("div", "pr"); r.setAttribute("role", "dialog"); r.setAttribute("aria-modal", "true"); r.setAttribute("aria-label", "Practice: " + this.data.title);
    const top = el("div", "pr-top"); top.appendChild(el("b", null, this.data.title)); this.dots = el("div", "pr-dots"); top.appendChild(this.dots); this.button("Close", function () { self.close(); }, "", top); r.appendChild(top);
    const main = el("div", "pr-main"), side = el("div", "pr-side"), cv = el("canvas"); this.say = el("div", "pr-say"); this.say.setAttribute("aria-live", "polite"); side.appendChild(this.say); side.appendChild(cv); this.card = el("div", "pr-card"); main.appendChild(this.card); main.appendChild(side); r.appendChild(main); document.body.appendChild(r); this.leave = overPage(r); this.card.tabIndex = -1; this.pet = new LivePicture(cv, "calm", "wave");
  }
  tell(text, mood, gesture) { this.say.textContent = text || ""; this.say.hidden = !text; this.pet.say(mood || "calm", gesture, text); }
  showDots() { const self = this; this.dots.innerHTML = ""; this.queue.forEach(function (_, i) { const d = el("i", i < self.score.length ? self.score[i].right ? "ok" : "no" : i === self.k ? "now" : ""); self.dots.appendChild(d); }); this.dots.setAttribute("aria-label", "Question " + (this.k + 1) + " of " + this.queue.length); }
  next() {
    this.k++; if (this.k >= this.queue.length) { this.finish(); return; } this.showDots(); const self = this, q = this.q = this.queue[this.k], c = this.card; this.tries = 0; this.hinted = false; this.done = false; c.innerHTML = ""; c.scrollTop = 0;
    if (q.again) c.appendChild(el("span", "pr-tag", "Same idea, new numbers")); else if (this.data.mixed) c.appendChild(el("span", "pr-tag", q.title || ""));
    const t = el("div", "pr-q"); t.innerHTML = md(q.question); c.appendChild(t); if (q.table) c.appendChild(this.table(q.table));
    if (q.picture) { const p = el("canvas", "pr-pic"); p.width = 1140; p.height = 525; p.setAttribute("role", "img"); p.setAttribute("aria-label", "The network of the question: " + q.picture.setup.links.map(function (l) { return l[0] + " to " + l[1] + " costs " + l[2]; }).join(", ")); c.appendChild(p); drawScene(p, q.picture, pageLook()); }
    this.why = el("div", "pr-why"); this.why.hidden = true; this.why.setAttribute("aria-live", "polite"); const row = this.actions = el("div", "gd-acts");
    if (q.typed) {
      const f = el("form", "pr-type"), i = this.field = el("input"); i.type = "text"; i.autocomplete = "off"; i.spellcheck = false; i.setAttribute("aria-label", "Your answer"); i.placeholder = "Your answer"; f.appendChild(i); if (q.unit) f.appendChild(el("span", null, q.unit)); const b = el("button", "gd-btn main", "Check"); b.type = "submit"; f.appendChild(b); f.onsubmit = function (e) { e.preventDefault(); self.typed(i.value); }; c.appendChild(f); setTimeout(function () { i.focus(); }, 60);
    } else { this.field = null; q.choices.forEach(function (ch, i) { const b = el("button", "pr-choice"); b.type = "button"; b.appendChild(el("b", null, String(i + 1))); const s = el("span"); s.innerHTML = md(ch.text).replace(/^<p>|<\/p>$/g, ""); b.appendChild(s); b.onclick = function () { self.choose(i, b); }; c.appendChild(b); }); }
    c.appendChild(this.why); c.appendChild(row); if (q.hint) this.hintBtn = this.button("Give me a hint", function () { self.hint(); }, "", row); else this.hintBtn = null; this.button("I don't know", function () { self.giveUp(); }, "", row);
    if (!this.field) this.card.focus({ preventScroll: true }); this.tell(this.k ? "" : q.kind === "idea" ? "Take your time." : "Pen and paper help!", "calm");
  }
  table(t) { const w = el("div", "table-wrap"), x = el("table", "pr-table"); const h = el("tr"); t[0].forEach(function (v) { h.appendChild(el("th", null, v)); }); const th = el("thead"); th.appendChild(h); x.appendChild(th); const b = el("tbody"); t[1].forEach(function (r) { const tr = el("tr"); r.forEach(function (v) { tr.appendChild(el("td", null, v)); }); b.appendChild(tr); }); x.appendChild(b); w.appendChild(x); return w; }
  explain(text, cls) { this.why.hidden = false; this.why.className = "pr-why " + (cls || ""); this.why.innerHTML = md(text); }
  hint() { this.hinted = true; if (this.hintBtn) { this.hintBtn.remove(); this.hintBtn = null; } this.explain("**Hint:** " + this.q.hint, "hint"); this.tell("Think about this:", "thinking", "think"); if (this.field) this.field.focus(); }
  choose(i, b) { if (this.done) return; const q = this.q, right = i === q.answer; b.disabled = true; b.classList.add(right ? "right" : "wrong"); if (right) this.solved(q.choices[i].why); else this.missed(q.choices[i].why); }
  typed(value) {
    if (this.done) return; const r = judgeAnswer(value, this.q); if (!String(value).trim()) return; this.field.classList.remove("wrong");
    if (r.right) { this.field.classList.add("right"); this.solved(this.q.choices[this.q.answer].why); } else { this.field.classList.add("wrong"); this.field.select(); this.missed(r.mistake ? r.mistake.why : "Not quite. " + (this.hinted || !this.q.hint ? "Check each step again." : "Look at the hint and try again.")); }
  }
  missed(why) { this.tries++; this.explain(why, "no"); this.tell(this.tries === 1 ? "Not quite. I know this mistake!" : "Try once more.", "worried", "shrug"); }
  solved(why) {
    const first = this.tries === 0; this.end(first); this.explain((first ? "**Right!** " : "**Yes.** ") + why, "ok"); this.row = first ? this.row + 1 : 0; this.tell(first ? this.row >= 3 ? this.row + " in a row!" : ["Exactly!", "Well done!", "That's it!"][this.k % 3] : "Now you have it.", "happy", first ? "cheer" : null);
  }
  giveUp() { if (this.done) return; const w = this.q.choices[this.q.answer]; this.tries++; [].forEach.call(this.card.querySelectorAll(".pr-choice"), function (b, i) { b.disabled = true; if (i === this.q.answer) b.classList.add("right"); }, this); this.end(false); this.explain("**" + w.text + ".** " + w.why, "hint"); this.tell("That's fine. Let's look at it together.", "calm"); this.row = 0; if (this.q.steps.length) this.steps(); }
  end(first) {                                              // the question is over: steps, and what comes next
    this.done = true; const self = this, q = this.q; this.score.push({ right: first, q: q }); [].forEach.call(this.card.querySelectorAll(".pr-choice"), function (b) { b.disabled = true; }); if (this.field) { this.field.readOnly = true; const b = this.card.querySelector(".pr-type button"); if (b) b.remove(); } this.actions.innerHTML = ""; const last = this.k + 1 >= this.queue.length && first;
    if (q.steps.length) this.stepBtn = this.button("Show the steps", function () { self.steps(); }, "", this.actions); const n = this.button(last ? "See the result" : "Next question", function () { self.next(); }, "main", this.actions); n.focus({ preventScroll: true }); this.showDots();
    if (!first && !q.again && q.kind === "number") api("GET", "/api/practice/" + q.topic + "?count=1&level=" + this.level + "&name=" + encodeURIComponent(q.name)).then(function (r) { if (r.questions.length && !self.closed) { const x = r.questions[0]; x.again = true; self.queue.splice(self.k + 1, 0, x); self.showDots(); } }).catch(function () {});
    if (first && this.row === 2 && this.level < 2 && !this.data.mixed) { this.level = 2; api("GET", "/api/practice/" + this.data.topic + "?count=" + Math.max(1, this.queue.length - this.k - 1) + "&level=2").then(function (r) { const done = self.k + 1, left = self.queue.length - done; const fresh = r.questions.filter(function (x) { return x.kind === "number"; }).slice(0, left); for (let i = 0; i < fresh.length; i++) if (self.queue[done + 1 + i] && self.k < done) self.queue[done + 1 + i] = fresh[i]; }).catch(function () {}); }
  }
  steps() { if (this.stepBtn) { this.stepBtn.remove(); this.stepBtn = null; } const s = el("ol", "pr-steps"); this.q.steps.forEach(function (x) { const li = el("li"); li.innerHTML = md(x).replace(/^<p>|<\/p>$/g, ""); s.appendChild(li); }); this.why.appendChild(s); }
  finish() {
    const self = this, c = this.card, n = this.score.length, good = this.score.filter(function (s) { return s.right; }).length; this.over = true; c.innerHTML = ""; this.dots.innerHTML = ""; const all = good === n;
    c.appendChild(el("h2", null, all ? "All " + n + " right at the first try!" : good + " of " + n + " right at the first try")); const list = el("ul", "pr-list"); this.score.forEach(function (s) { const li = el("li", s.right ? "ok" : "no"); li.innerHTML = md(s.q.question.split(/(?<=[.?!])\s/).slice(-1)[0]).replace(/^<p>|<\/p>$/g, ""); list.appendChild(li); }); c.appendChild(list);
    const by = {}; this.score.forEach(function (s) { (by[s.q.topic] = by[s.q.topic] || []).push(s.right); }); Object.keys(by).forEach(function (t) { const ok = by[t].filter(Boolean).length / by[t].length >= .6; api("POST", "/api/progress", { topic: t, event: ok ? "right" : "wrong" }).catch(function () {}); });
    const row = el("div", "gd-acts"); c.appendChild(row); const weak = this.score.filter(function (s) { return !s.right; }).map(function (s) { return s.q; })[0];
    if (weak && this.o.onRead) this.button("Read about it", function () { self.close(); self.o.onRead(weak.topic); }, "main", row); this.button(all && this.level < 2 ? "Now the harder ones" : "Another round", function () { self.close(); openPractice(self.data.topic, self.data.title, { count: self.data.questions.length > 5 ? self.data.questions.length : 5, level: all ? 2 : self.level }); }, weak ? "" : "main", row);
    if (weak && this.o.onAsk) this.button("Ask the tutor", function () { self.close(); self.o.onAsk(weak); }, "", row); this.button("Close", function () { self.close(); }, "", row); this.tell(all ? "I'm proud of you!" : good * 2 >= n ? "Good work. The rest comes with practice." : "This one needs another look. No problem!", all ? "proud" : good * 2 >= n ? "happy" : "calm", all ? "cheer" : null);
  }
  key(e) {
    if (e.ctrlKey || e.metaKey || e.altKey) return; const inField = /^(INPUT|TEXTAREA)$/.test(e.target.tagName);
    if (e.key === "Escape") this.close(); else if (inField) return; else if (/^[1-4]$/.test(e.key) && !this.done && !this.over) { const b = this.card.querySelectorAll(".pr-choice")[+e.key - 1]; if (b && !b.disabled) b.click(); } else if ((e.key === "h" || e.key === "H") && this.hintBtn && !this.done) this.hint(); else return;
    e.preventDefault(); e.stopPropagation();
  }
  close() { if (this.closed) return; this.closed = true; document.removeEventListener("keydown", this.onKey, true); this.root.remove(); this.leave(); if (this.o.onClose) this.o.onClose(); }
}

// Before a round: which course, which chapters, how many questions, and how hard. What was chosen last time is chosen again.
async function choosePractice(opts) {
  let courses; try { courses = (await api("GET", "/api/guide")).courses; } catch (e) { setStatus(e.message, 6000); return; }
  let kept = {}; try { kept = JSON.parse(localStorage.getItem("practice-choice") || "{}"); } catch (e) { /* a private window */ }
  const o = opts || {}, now = { course: o.course || kept.course, chapters: kept.course && (o.course || kept.course) === kept.course ? kept.chapters || [] : [], count: kept.count || (o.exam ? 12 : 5), hard: o.exam ? true : !!kept.hard }; if (!courses.some(function (c) { return c.course === now.course; })) now.course = courses[0].course;
  const box = el("div", "pr pick"), top = el("div", "pr-top"), main = el("div", "pick-main"); box.setAttribute("role", "dialog"); box.setAttribute("aria-modal", "true"); box.setAttribute("aria-label", "What do you want to practise?"); top.appendChild(el("b", null, o.exam ? "Exam practice" : "Practice")); top.appendChild(el("span", "sp"));
  const close = el("button", "gd-btn", "Close"); close.type = "button"; top.appendChild(close); box.appendChild(top); box.appendChild(main); document.body.appendChild(box); const back = overPage(box);
  const key = function (e) { if (e.key === "Escape") { e.stopPropagation(); leave(); } }, leave = function () { document.removeEventListener("keydown", key, true); box.remove(); back(); }; document.addEventListener("keydown", key, true); close.onclick = leave;
  const chip = function (parent, text, on, act) { const b = el("button", "gd-chip" + (on ? " on" : ""), text); b.type = "button"; b.setAttribute("aria-pressed", String(!!on)); b.onclick = act; parent.appendChild(b); return b; };
  const part = function (name) { main.appendChild(el("h3", null, name)); const d = el("div", "pick-row"); main.appendChild(d); return d; };
  const draw = function () {
    const at = main.scrollTop, course = courses.find(function (c) { return c.course === now.course; }), all = course.chapters; now.chapters = now.chapters.filter(function (n) { return all.some(function (c) { return c.chapter === n; }); }); main.innerHTML = "";
    let row = part("Course"); courses.forEach(function (c) { chip(row, c.title, c === course, function () { now.course = c.course; now.chapters = []; draw(); }); });
    row = part("Chapters"); chip(row, "All chapters", !now.chapters.length, function () { now.chapters = []; draw(); });
    all.forEach(function (c) { chip(row, (c.number ? c.number + ". " : "") + c.title, now.chapters.indexOf(c.chapter) >= 0, function () { const k = now.chapters.indexOf(c.chapter); if (k < 0) now.chapters.push(c.chapter); else now.chapters.splice(k, 1); if (now.chapters.length === all.length) now.chapters = []; draw(); }); });
    row = part("How many questions?"); [5, 12, 20].forEach(function (n) { chip(row, String(n), now.count === n, function () { now.count = n; draw(); }); });
    row = part("How hard?"); chip(row, "Normal", !now.hard, function () { now.hard = false; draw(); }); chip(row, "Like in the exam", now.hard, function () { now.hard = true; draw(); });
    row = el("div", "pick-go"); main.appendChild(row); const go = el("button", "gd-btn main", "Start"); go.type = "button"; row.appendChild(go);
    go.onclick = function () { try { localStorage.setItem("practice-choice", JSON.stringify({ course: now.course, chapters: now.chapters, count: now.count, hard: now.hard })); } catch (e) { /* a private window */ } leave(); openPractice("exam-" + now.course + (now.chapters.length ? "-" + now.chapters.slice().sort(function (a, b) { return a - b; }).join(".") : ""), null, { count: now.count, level: now.hard ? 2 : 1 }); };
    const mix = el("button", "gd-btn", "Or: what I got wrong before"); mix.type = "button"; mix.onclick = function () { leave(); openPractice("mixed", null, { count: now.count }); }; row.appendChild(mix); main.scrollTop = at;
  };
  draw(); main.querySelector(".gd-chip.on").focus({ preventScroll: true });
}

async function openPractice(topic, title, opts) {
  const o = opts || {};
  try {
    const data = await api("GET", "/api/practice/" + topic + "?count=" + (o.count || 5) + (o.level ? "&level=" + o.level : "")); if (!data.questions.length) throw new Error("There are no questions about this yet.");
    return new Practice(data, { onRead: function (t) { Guide.show(t); }, onAsk: SITE ? null : function (q) { Guide.hide(); if (typeof newChat === "function") newChat(); input.value = "I got this wrong: " + q.question.replace(/\*\*|`/g, "") + " Explain it to me step by step."; autosize(); input.focus(); },
      onClose: function () { if (Guide.open && Guide.now) Guide.refresh(); } });
  } catch (e) { setStatus(e.message, 6000); return null; }
}
