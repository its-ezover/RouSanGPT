// The lesson player: plays a Film (engine.js) with its voice. The sound is the clock: the picture
// always shows the moment the sound is at, so the two cannot drift apart.
//
//   openLesson("go_back_n")          opens it over the page. Also "full-nat" (one topic with everything) and
//                                    "chapter-networks-3" (a whole chapter), which are made of several recordings
//
// Keys: space = play or pause, left/right = one sentence, up/down = one scene, F = full screen (cinema.js), Esc = close
"use strict";

const LP_ICON = { play: '<svg viewBox="0 0 24 24"><path d="M7 4v16l13-8z"/></svg>', pause: '<svg viewBox="0 0 24 24"><path d="M6 4h4v16H6zM14 4h4v16h-4z"/></svg>',
  back: '<svg viewBox="0 0 24 24"><path d="M19 5v14l-9-7zM5 5h3v14H5z"/></svg>', next: '<svg viewBox="0 0 24 24"><path d="M5 5v14l9-7zM16 5h3v14h-3z"/></svg>',
  full: '<svg viewBox="0 0 24 24"><path d="M4 4h6v2H6v4H4zM14 4h6v6h-2V6h-4zM4 14h2v4h4v2H4zM18 14h2v6h-6v-2h4z"/></svg>',
  small: '<svg viewBox="0 0 24 24"><path d="M8 4h2v6H4V8h4zM14 4h2v4h4v2h-6zM4 14h6v6H8v-4H4zM14 14h6v2h-4v4h-2z"/></svg>' };

// On a web space, a browser often can't jump into the middle of a sound file. So the file is loaded completely first (2 MB at most).
const wholeSounds = {};
function wholeSound(url) {
  wholeSounds[url] = wholeSounds[url] || fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.blob(); }).then(function (b) { return URL.createObjectURL(b); }).catch(function () { delete wholeSounds[url]; return url; });
  return wholeSounds[url];
}

class LessonPlayer {
  constructor(lesson, opts) {
    this.lesson = lesson; this.o = opts || {}; this.sounds = []; this.t = 0; this.playing = false; this.speed = 1; this.answered = {}; this.scene = -1; this.closed = false; this.thin = 1; this.slow = 0; this.captions = this.o.captions !== false; this.right = 0; this.asked = 0;
    const l = this.life = new Life("cover"), now = performance.now() / 1000; l.base = "happy"; l.t = l.seen = now; l.next = now + 4.5; l.enter = now + .15; l.list.push([now + .8, now + 2.7, "wave"]); l.set("happy", 2.8); this.still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.film = new Film(lesson, this.look()); this.build(); this.draw(); this.resize(); this.breathe();
    const self = this;
    this.onKey = function (e) { self.key(e); }; this.onSize = function () { if (self.cinema.on) self.cinema.fit(); else self.resize(); };
    document.addEventListener("keydown", this.onKey, true); window.addEventListener("resize", this.onSize);
    this.themes = new MutationObserver(function () { self.film.look = self.look(); self.film = new Film(lesson, self.look()); self.draw(); });
    this.themes.observe(document.documentElement, { attributes: true, attributeFilter: ["data-look", "data-theme"] });
  }
  look() {
    const d = document.documentElement, theme = d.dataset.theme, dark = theme ? theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    return lookOf(d.dataset.look || "minimal", dark);
  }
  here() { const s = this.film.scenes[this.film.sceneAt(this.t)]; return s.topic || this.lesson.of || (this.lesson.topics ? this.lesson.topics[0].topic : this.lesson.topic); }      // a chapter has many topics: the one that is on now
  make(tag, cls, text, parent) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined && text !== null) e.textContent = text; if (parent) parent.appendChild(e); return e; }
  button(html, label, act, parent, cls) { const b = this.make("button", cls === undefined ? "icon" : cls, null, parent); b.type = "button"; b.innerHTML = html; b.setAttribute("aria-label", label); b.title = label; b.onclick = act; return b; }
  build() {
    const self = this, L = this.lesson, root = this.root = this.make("div", "lp"); root.setAttribute("role", "dialog"); root.setAttribute("aria-label", "Lesson: " + L.title); root.tabIndex = -1;
    const top = this.make("div", "lp-top", null, root); this.make("b", null, L.title, top); if (L.source) this.make("span", "muted small hide-s", L.source, top); this.make("span", "sp", null, top);
    if (this.o.onLab) this.button("Try it yourself", "Try it yourself", function () { const topic = self.here(); self.close(); self.o.onLab(topic); }, top, "");
    this.save = this.button("Save as MP4", "Save this lesson as a video file", function () { self.export(); }, top, "hide-s"); if (!this.o.canExport) this.save.hidden = true;
    this.button("Close", "Close the lesson", function () { self.close(); }, top, "");
    this.stage = this.make("div", "lp-stage", null, root); this.canvas = this.make("canvas", null, null, this.stage); this.canvas.width = W; this.canvas.height = H; this.canvas.setAttribute("role", "img"); this.canvas.setAttribute("aria-label", "The drawing of the lesson. The captions say what happens.");
    this.canvas.onclick = function (e) { const m = self.near(e); if (self.cinema.tapped()) return; if (m && Math.abs(m[0]) < .55 && m[1] > -.75 && m[1] < .5) { self.life.poke(); self.draw(); } else self.toggle(); };      // a click on Packo is for Packo
    root.addEventListener("pointermove", function (e) { const m = self.near(e); if (!m) return; const d = Math.hypot(m[0], m[1]) || 1, q = Math.min(1, d / 1.6); self.life.pointer(m[0] / d * q, m[1] / d * q); }, { passive: true });
    this.live = this.make("div", "sr-only", null, root); this.live.setAttribute("aria-live", "polite"); this.live.style.cssText = "position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)";
    const start = this.startBox = this.make("div", "lp-start", null, this.stage), many = L.topics && L.topics.length > 1, went = this.kept(), name = many ? "chapter" : "lesson"; if (went) this.button("▶&nbsp; Go on at " + this.clock(went), "Go on where you stopped", function () { self.t = went; self.play(); }, start, "big");
    this.button((went ? "" : "▶&nbsp; ") + "Start<span class=\"lp-long\"> the " + name + "</span>" + (went ? " again" : ""), went ? "Start again from the beginning" : "Start the " + name, function () { self.play(); }, start, went ? "" : "big"); this.make("span", "lp-turn", "Turn your phone sideways: the picture gets bigger.", start);
    this.cap = this.make("div", "lp-cap", null, this.stage); this.cap.setAttribute("aria-hidden", "true");        // a phone held upright: the captions stand below the picture, in readable letters
    const bar = this.bar = this.make("div", "lp-bar", null, root); this.make("i", null, null, bar); this.done = this.make("i", "done", null, bar); bar.setAttribute("role", "slider"); bar.setAttribute("aria-label", "Place in the lesson"); bar.tabIndex = 0;
    const marks = many ? L.topics.map(function (x) { return x.scene; }) : null, chips = many ? L.topics.map(function (x, i) { return [(i + 1) + ". " + x.title, x.scene]; }) : this.film.scenes.map(function (s, k) { return [(k + 1) + ". " + (s.title || "Start"), k]; }); this.starts = chips.map(function (c) { return c[1]; });
    this.film.scenes.forEach(function (s, k) { if (k && (!marks || marks.indexOf(k) >= 0)) { const u = self.make("u", null, null, bar); u.style.left = 100 * s.start / self.film.length + "%"; } s.beats.forEach(function (b) { if (b.question) { const q = self.make("span", "q", "?", bar); q.style.left = 100 * (s.start + b.end) / self.film.length + "%"; q.title = "A question"; } }); });
    const place = function (e) { const at = self.spot(e, bar); self.seek(clamp(at[0] / at[2]) * self.film.length); };
    bar.onpointerdown = function (e) { bar.setPointerCapture(e.pointerId); place(e); bar.onpointermove = place; }; bar.onpointerup = bar.onpointercancel = function () { bar.onpointermove = null; };
    this.chips = this.make("div", "lp-scenes", null, root); chips.forEach(function (c) { const b = self.make("button", null, c[0], self.chips); b.type = "button"; b.onclick = function () { self.seek(self.film.scenes[c[1]].start + .01); if (!self.playing) self.play(); }; });
    const c = this.make("div", "lp-ctl", null, root);
    this.button(LP_ICON.back, "One sentence back", function () { self.sentence(-1); }, c); this.playBtn = this.button(LP_ICON.play, "Play", function () { self.toggle(); }, c, "icon big"); this.button(LP_ICON.next, "Next sentence", function () { self.sentence(1); }, c);
    this.time = this.make("span", "time", "", c); this.make("span", "sp", null, c);
    this.capBtn = this.button("Captions", "Captions on or off", function () { self.captions = !self.captions; self.capBtn.setAttribute("aria-pressed", self.captions); self.draw(); }, c, ""); this.capBtn.setAttribute("aria-pressed", this.captions);
    this.speedBtn = this.button("1×", "Speed", function () { const all = [1, 1.25, 1.5, .75]; self.setSpeed(all[(all.indexOf(self.speed) + 1) % all.length]); }, c, "");
    this.fullBtn = this.button(LP_ICON.full, "Full screen", function () { self.full(); }, c, "icon full"); this.cinema = new Cinema(this); this.canvas.ondblclick = function () { if (!self.cinema.touch) self.full(); };
    if (!this.film.scenes[0].title) root.classList.add("cover");
    (this.o.into || document.body).appendChild(root); root.focus({ preventScroll: true });
  }
  resize() {                                                 // draw no more pixels than the screen shows
    this.upright = getComputedStyle(this.cap).display !== "none"; const w = Math.min(this.stage.offsetWidth, this.stage.offsetHeight * 16 / 9) * (window.devicePixelRatio || 1), z = Math.max(.34, Math.min(1.34, w / W)) * this.thin;
    if (Math.abs((this.canvas.width || W) - Math.round(W * z)) > 2) { this.canvas.width = Math.round(W * z); this.canvas.height = Math.round(H * z); } this.draw();
  }
  // A slow phone: when many pictures in a row come late, each gets fewer pixels, until it runs smoothly
  pace(ms) {
    if (ms > 400) return; this.slow = this.slow * .95 + (ms > 34 ? .05 : 0); if (this.slow < .6 || this.thin < .5) return;
    this.thin *= .8; this.slow = 0; this.resize();
  }
  draw() {
    const c = this.canvas.getContext("2d"); c.setTransform(this.canvas.width / W, 0, 0, this.canvas.height / H, 0, 0); c.globalAlpha = 1;
    const cover = this.startBox.style.display !== "none" && !this.film.scenes[0].title;                      // before the start: the mascot waves, and the name of the lesson is there
    this.film.scenes[0].stage.cover = cover; this.film.draw(c, cover ? 1.3 : this.t, { captions: this.captions && !this.card && !this.upright && !cover, life: this.alive() });
    if (this.upright) this.caption(); this.words();
    this.done.style.width = 100 * this.t / this.film.length + "%"; this.time.textContent = this.clock(this.t) + " / " + this.clock(this.film.length); this.bar.setAttribute("aria-valuenow", Math.round(100 * this.t / this.film.length));
    const at = this.film.sceneAt(this.t), k = this.starts.reduce(function (a, s, i) { return s <= at ? i : a; }, 0);
    if (k !== this.shown) { this.shown = k; [].forEach.call(this.chips.children, function (b, i) { b.classList.toggle("on", i === k); }); const on = this.chips.children[k]; if (on) this.chips.scrollTo({ left: on.offsetLeft - 60, behavior: "smooth" }); }
    const b = this.film.beatAt(this.t), id = b.join("-"); if (id !== this.told) { this.told = id; if (this.playing) this.live.textContent = this.film.scenes[b[0]].beats[b[1]].say; }
  }
  caption() {
    this.cap.style.visibility = this.captions && !this.card ? "" : "hidden"; const b = this.film.beatAt(this.t), id = b.join("-"), s = this.film.scenes[b[0]], words = s.beats[b[1]].words, u = this.t - s.start;
    if (this.capId !== id) { this.capId = id; this.cap.textContent = ""; words.forEach(function (w) { this.make("span", null, raised(w[0]), this.cap); this.cap.appendChild(document.createTextNode(" ")); }, this); }
    words.forEach(function (w, i) { const c = u < w[1] - .03 ? "" : u < w[2] + .06 ? "now" : "said", e = this.cap.children[i]; if (e.className !== c) e.className = c; }, this);
  }
  clock(s) { s = Math.floor(s); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); }
  // ---- a long lesson remembers where you stopped (in this browser) ----
  kept() { if (!this.lesson.long) return 0; try { const t = +JSON.parse(localStorage.getItem("lessons-at") || "{}")[this.lesson.topic] || 0; return t > 20 && t < this.film.length - 20 ? t : 0; } catch (e) { return 0; } }
  keep() { if (!this.lesson.long || this.startBox.style.display !== "none") return; this.keptAt = this.t; try { const all = JSON.parse(localStorage.getItem("lessons-at") || "{}"); all[this.lesson.topic] = Math.max(0, Math.round(this.t - 2)); localStorage.setItem("lessons-at", JSON.stringify(all)); } catch (e) { /* private window */ } }
  // ---- sound: one file, as long as the lesson, or (a whole chapter) one file after the other. While it plays, its
  // clock is the lesson's clock. Two sound players take turns, so the next file is loaded before it is needed ----
  part() {
    const v = this.lesson.voice; if (!v || !v.parts && !v.file) return null; const all = this.parts = this.parts || v.parts || [{ from: 0, to: v.seconds, file: v.file, shift: v.shift || 0 }];
    let k = this.partAt || 0; if (this.t < all[k].from) k = 0; while (k + 1 < all.length && this.t >= all[k].to - .001) k++; return all[this.partAt = k];
  }
  holder(file) {
    let a = this.sounds.find(function (x) { return x.file === file; }); if (a) return a; const now = this.audio; a = this.sounds.find(function (x) { return x !== now; });
    if (!a || this.sounds.length < 2 && now) { a = new Audio(); a.preload = "auto"; a.preservesPitch = true; this.sounds.push(a); const self = this; a.ontimeupdate = a.onended = function () { if (document.hidden && self.playing && a === self.audio) self.unseen(a); }; }
    const url = (this.o.voiceUrl || "/api/lesson-voice/") + file; a.file = file; a.set = null;
    if (!this.o.whole) a.src = url;
    else wholeSound(url).then(function (whole) { if (a.file === file) a.src = whole; });
    return a;
  }
  sound() {
    const p = this.part(); if (!p) return null; const a = this.holder(p.file);
    if (a !== this.audio) { if (this.audio) this.audio.pause(); this.audio = a; a.playbackRate = this.speed; } return a;
  }
  ahead() {                                                  // the next file: loaded, and at its place
    const n = this.parts && this.parts[this.partAt + 1]; if (!n || n.file === this.audio.file || this.parts[this.partAt].to - this.t > 15) return; const a = this.holder(n.file); if (a.set !== n && a.readyState > 0) { a.set = n; a.currentTime = n.from + n.shift; }
  }
  unseen(a) { const p = this.part(); if (a.ended) this.t = Math.max(this.t, p.to + .002); this.last = performance.now(); this.tick(this.last); }      // the page is not on the screen: no pictures, but the voice goes on
  play() {
    if (this.closed || this.playing) return;
    if (this.t >= this.film.length - .8) { this.t = 0; this.answered = {}; }
    if (this.startBox.style.display !== "none") this.film.scenes[0].stage.greeted = true;      // it stands there already
    this.startBox.hidden = true; this.startBox.style.display = "none"; this.closeCard(); this.playing = true; if (!this.lesson.voice && !this.quiet) { this.quiet = true; this.message("Without the voice: read the captions.", 6000); if (!this.captions) this.capBtn.click(); } this.playBtn.innerHTML = LP_ICON.pause; this.playBtn.setAttribute("aria-label", "Pause"); this.last = performance.now(); this.sync();
    if (this.parts && this.parts.length > 1 && !this.allowed) { this.allowed = true; const n = this.parts.find(function (p) { return p.file !== this.audio.file; }, this), b = n && this.holder(n.file); if (b) { const q = b.play(); if (q) q.catch(function () {}); b.pause(); } }      // phones allow a sound only after a tap: this tap counts for both players
    this.cinema.awake(); awakeScreen.set(true); const self = this, mine = this.loop = {}, run = function (now) { if (!self.playing || self.loop !== mine) return; self.tick(now); requestAnimationFrame(run); }; requestAnimationFrame(run);
  }
  // Where a point on the screen is, seen from Packo's eyes, in heights of Packo
  near(e) { const p = this.film.scenes[this.film.sceneAt(this.t)].acting.at, at = this.spot(e, this.canvas); if (!p || !at[2]) return null; const z = at[2] / W; return [(at[0] - p.x * z) / (p.size * z), (at[1] - (p.y - p.size * .42) * z) / (p.size * z)]; }
  // where on an element: [x, y, its width], also when the whole player lies on its side (cinema.js)
  spot(e, el) { const r = el.getBoundingClientRect(); return this.cinema.turned ? [e.clientY - r.top, r.right - e.clientX, r.height] : [e.clientX - r.left, e.clientY - r.top, r.width]; }
  words() { const p = this.film.scenes[this.film.sceneAt(this.t)].acting.at; if (p) packoSays(this.life, this.stage, this.canvas, p.x / W, (p.y - p.size * .93) / H); }
  // What Packo does by itself while the lesson waits. While it plays, only the answer to a poke
  alive() { if (this.still || this.saving) return null; const t = performance.now() / 1000, l = this.life; l.busy = this.playing; if (this.playing && t - (l.pokes[l.pokes.length - 1] || -9) > 1.5) { l.t = t; return null; } return l.step(t); }
  breathe() {
    if (this.living || this.still) return; this.living = true; const self = this; let last = 0;
    const run = function (now) { if (self.closed || self.playing || self.saving) { self.living = false; return; } if (!document.hidden && now - last > (self.life.asleep ? 110 : 30)) { last = now; self.draw(); } requestAnimationFrame(run); }; requestAnimationFrame(run);
  }
  pause() { this.keep(); this.life.kind = "pause"; this.life.base = "calm"; this.life.seen = performance.now() / 1000; this.life.next = this.life.seen + 2; this.playing = false; this.playBtn.innerHTML = LP_ICON.play; this.playBtn.setAttribute("aria-label", "Play"); if (this.audio) this.audio.pause(); this.cinema.awake(); awakeScreen.set(false); this.draw(); this.breathe(); }
  toggle() { if (this.playing) this.pause(); else this.play(); }
  sync() {                                                   // the sound goes to this moment, and plays
    const a = this.sound(), self = this; if (!a || a.error) return; a.playbackRate = this.speed; const at = this.t + this.part().shift;
    if (Math.abs(a.currentTime - at) > .08) a.currentTime = at; const p = a.play(); if (p) p.catch(function (e) { if (e.name === "NotAllowedError") self.pause(); });
  }
  tick(now) {
    if (!document.hidden) this.pace(now - this.last); const dt = Math.min(.1, (now - this.last) / 1000) * this.speed, a = this.sound(), was = this.t, part = this.part(); this.last = now; let t = was;
    if (a && !a.error && !a.ended && t < part.to - .1) {
      if (a.paused) this.sync();
      if (a.readyState < 3 || a.seeking || a.paused) { this.draw(); return; }      // the sound is still being loaded: wait for it
      t += dt; const off = a.currentTime - part.shift - t; t = Math.abs(off) > .12 ? a.currentTime - part.shift : t + off * .12;        // (a sound's clock moves in small jumps: follow it smoothly)
    } else t += dt;
    if (a) this.ahead(); if (this.lesson.long && Math.abs(t - (this.keptAt || 0)) > 5) this.keep();
    const k = this.film.sceneAt(was), s = this.film.scenes[k], q = s.beats.findIndex(function (b) { const at = s.start + b.end + .12; return b.question && was <= at && t > at; });
    if (q >= 0 && !this.answered[k + "-" + q]) { this.t = s.start + s.beats[q].end + .12; this.pause(); this.ask(k, q); return; }
    if (this.o.onFinish && s.topic && t > s.start + s.length && (!this.film.scenes[k + 1] || this.film.scenes[k + 1].topic !== s.topic)) this.o.onFinish(s.topic);      // (in a chapter: one topic is done)
    if (t >= this.film.length - .1) { this.t = this.film.length - .75; this.pause(); this.finish(); return; }
    this.t = Math.max(0, t); this.draw();
  }
  seek(t) { this.closeCard(); this.t = Math.max(0, Math.min(this.film.length - .75, t)); if (this.playing) this.sync(); else { if (this.audio) this.audio.pause(); this.startBox.style.display = "none"; } this.draw(); }
  sentence(d) { const all = this.film.sentences().map(function (x) { return x[0]; }), t = this.t; let k = 0; while (k + 1 < all.length && all[k + 1] <= t + .02) k++; if (d < 0 && t - all[k] < 1.2) k--; else if (d > 0) k++; if (k >= all.length) { this.seek(this.film.length); return; } this.seek(Math.max(0, all[Math.max(0, k)])); }
  setSpeed(v) { this.speed = v; this.speedBtn.textContent = v + "×"; this.sounds.forEach(function (a) { a.playbackRate = v; }); }
  full() { this.cinema.toggle(); }
  key(e) {
    if (this.closed || e.ctrlKey || e.metaKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return;
    this.cinema.awake(); const k = e.key, on = e.target.tagName === "BUTTON" && this.root.contains(e.target);
    if (k === " " && !on || k === "k") this.toggle(); else if (k === "ArrowLeft") this.sentence(-1); else if (k === "ArrowRight") this.sentence(1);
    else if (k === "ArrowUp" || k === "ArrowDown") { const s = this.film.sceneAt(this.t) + (k === "ArrowDown" ? 1 : -1); if (this.film.scenes[s]) this.seek(this.film.scenes[s].start + .01); }
    else if (k === "f" || k === "F") this.full(); else if (k === "Escape") { if (this.cinema.on) this.cinema.leave(); else this.close(); }
    else if (/^[1-4]$/.test(k) && this.card) { const b = this.card.querySelectorAll(".choice")[+k - 1]; if (b && !b.disabled) b.click(); } else return;
    e.preventDefault(); e.stopPropagation();
  }
  // ---- a question in the lesson: it waits for the student ----
  ask(k, b) {
    const self = this, beat = this.film.scenes[k].beats[b], q = beat.question, card = this.openCard(), said = beat.say.split(/(?<=[.!?])\s+/), go = function () { self.answered[k + "-" + b] = true; self.t += .02; self.play(); };
    this.life.kind = "ask"; this.life.base = "thinking"; this.life.act("ear", 1.6);
    this.asked++; this.make("h3", null, q.text || said[said.length - 1], card); const why = this.make("p", "why", "", null); let tries = 0;
    q.choices.forEach(function (c, i) {
      const btn = self.make("button", "choice", null, card); btn.type = "button"; self.make("b", null, String(i + 1), btn); self.make("span", null, c.text, btn);
      btn.onclick = function () {
        tries++; const right = i === q.answer; btn.classList.add(right ? "right" : "wrong"); btn.disabled = true; why.textContent = c.why; why.hidden = false; if (right) { self.life.base = "happy"; self.life.right(); } else self.life.wrong();
        if (right) { if (tries === 1) self.right++; [].forEach.call(card.querySelectorAll(".choice"), function (x) { x.disabled = true; }); cont.textContent = "Continue"; cont.className = "big"; cont.focus(); if (self.o.onAnswer) self.o.onAnswer(self.here(), tries === 1); }
      };
    });
    why.hidden = true; why.setAttribute("aria-live", "polite"); card.appendChild(why); const row = this.make("div", "row", null, card), cont = this.make("button", null, "Skip", row); cont.type = "button"; cont.onclick = go; card.querySelector(".choice").focus();
  }
  openCard() { this.closeCard(); this.card = this.make("div", "lp-card", null, this.stage); this.cinema.awake(); this.draw(); return this.card; }
  closeCard() { if (this.card) { this.card.remove(); this.card = null; this.cinema.awake(); } }
  finish() {                                                 // the end: what to remember, the check question, what next
    const self = this, L = this.lesson, card = this.openCard(); this.life.base = "happy"; this.life.right(); try { const all = JSON.parse(localStorage.getItem("lessons-at") || "{}"); delete all[L.topic]; localStorage.setItem("lessons-at", JSON.stringify(all)); } catch (e) { /* private window */ } if (!L.check || !L.check.question) { this.chapterDone(card); return; } this.make("h3", null, "Check yourself", card); this.make("p", "why", L.check.question, card); const a = this.make("p", "why", L.check.answer, card); a.hidden = true; const row = this.make("div", "row", null, card);
    const add = function (text, act, cls) { const b = self.make("button", cls || "", text, row); b.type = "button"; b.onclick = act; return b; };
    add("Watch again", function () { self.film.scenes[0].stage.greeted = false; self.seek(0); self.answered = {}; self.play(); }); if (this.o.onLab) add("Try it yourself", function () { const topic = self.here(); self.close(); self.o.onLab(topic); }); if (this.o.onChat) add("Ask about it in the chat", function () { self.close(); self.o.onChat(L); });
    const show = add("Show the answer", function () { a.hidden = false; show.remove(); const ok = add("I knew it", function () { self.told2(true); }, "big"); add("Not yet", function () { self.told2(false); }); ok.focus(); }, "big"); show.focus(); if (this.o.onFinish) this.o.onFinish(this.here());
  }
  chapterDone(card) {                                        // the end of a whole chapter
    const self = this, L = this.lesson, row = document.createElement("div"); row.className = "row"; this.make("h3", null, "You have seen the whole chapter!", card); this.make("p", "why", this.asked ? this.right + " of " + this.asked + (this.asked === 1 ? " question" : " questions") + " right at the first try." : "Now see what you remember.", card); card.appendChild(row);
    const add = function (text, act, cls) { const b = self.make("button", cls || "", text, row); b.type = "button"; b.onclick = act; return b; };
    if (this.o.onPractice) add("Practise this chapter", function () { self.close(); self.o.onPractice(L.topic); }, "big").focus(); add("Watch again", function () { self.film.scenes[0].stage.greeted = false; self.answered = {}; self.right = self.asked = 0; self.seek(0); self.play(); }); add("Close", function () { self.close(); });
  }
  told2(knew) { if (this.o.onAnswer) this.o.onAnswer(this.here(), knew, "check"); this.close(); if (!knew && this.o.onChat) this.o.onChat(this.lesson, "again"); }
  message(text, ms) { if (this.msg) this.msg.remove(); if (!text) return; this.msg = this.make("div", "lp-msg", text, this.stage); const m = this.msg; if (ms) setTimeout(function () { m.remove(); }, ms); }
  // ---- Save as MP4: every picture goes to the app, which joins them with the voice (FFmpeg) ----
  async export() {
    if (this.saving) { this.saving = false; return; }
    this.pause(); this.closeCard(); this.saving = true; this.save.textContent = "Stop saving"; const big = this.film.length < 600, fps = big ? 30 : 24, z = big ? 1 : 2 / 3, cv = document.createElement("canvas"); cv.width = W * z; cv.height = H * z; const c = cv.getContext("2d", { alpha: false }), n = Math.round(this.film.length * fps), self = this, hello = this.film.scenes[0].stage, was = hello.greeted; hello.greeted = hello.cover = false;      // in the file, Packo comes in from above again
    try {
      const j = await (await fetch("/api/lesson-video/start", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ topic: this.lesson.topic, fps: fps, seconds: this.film.length, parts: this.lesson.voice && this.lesson.voice.parts || [] }) })).json(); if (!j.id) throw new Error(j.detail || "it could not start");
      let batch = []; const t0 = performance.now();
      for (let i = 0; i < n && this.saving && !this.closed; i++) {
        c.setTransform(z, 0, 0, z, 0, 0); c.globalAlpha = 1; this.film.draw(c, i / fps, { captions: this.captions }); batch.push(await new Promise(function (ok) { cv.toBlob(ok, "image/jpeg", .92); }));
        if (batch.length === 15 || i === n - 1) { const f = new FormData(); batch.forEach(function (b, k) { f.append("frames", b, k + ".jpg"); }); const r = await fetch("/api/lesson-video/" + j.id, { method: "POST", body: f }); if (!r.ok) throw new Error((await r.json()).detail || "the app stopped"); batch = []; const left = (performance.now() - t0) / (i + 1) * (n - i - 1) / 60000; this.message("Saving the video: " + Math.round(100 * (i + 1) / n) + "%" + (i > 90 && left > 1 ? ", about " + Math.ceil(left) + " minutes left" : "")); }
      }
      if (!this.saving || this.closed) { fetch("/api/lesson-video/" + j.id, { method: "DELETE" }); this.message("Stopped.", 2500); }
      else { const r = await (await fetch("/api/lesson-video/" + j.id + "/finish", { method: "POST" })).json(); if (!r.url) throw new Error(r.detail || "it could not be joined"); this.message("Saved: " + r.name, 7000); const a = document.createElement("a"); a.href = r.url; a.download = r.name; a.click(); }
    } catch (e) { this.message("The video could not be saved: " + e.message, 7000); }
    hello.greeted = was; this.saving = false; this.save.textContent = "Save as MP4"; this.draw();
  }
  // ---- a lesson without a recording: the app lets the online voice read it while the first picture waits (lesson_sound.py) ----
  async getVoice(name) {
    const self = this, big = [].filter.call(this.startBox.querySelectorAll("button"), function (b) { return b.classList.contains("big"); }), line = this.make("span", "lp-voice", "", null), url = "/api/lesson-sound/" + encodeURIComponent(name), waits = function () { return !self.closed && self.startBox.style.display !== "none"; };
    this.startBox.insertBefore(line, this.startBox.querySelector(".lp-turn")); line.setAttribute("role", "status"); this.startBox.classList.add("waits");
    const say = function (percent) { line.textContent = "Getting the voice" + (percent ? ": " + percent + "%" : "...") + ((self.lesson.topics || []).length > 1 ? " (some minutes, only once)" : " (only once)"); }; say(0); this.startBox.querySelectorAll("button").forEach(function (b) { b.dataset.was = b.innerHTML; }); if (big[0]) big[0].innerHTML = "▶&nbsp; Start<span class=\"lp-long\"> without the voice</span>";
    let now = { state: "working" };
    try {
      const r = await fetch(url, { method: "POST" }); if (!r.ok) throw new Error(); now = await r.json();
      while (now.state === "working" && !this.closed) { if (waits()) say(now.percent); await new Promise(function (go) { setTimeout(go, 700); }); now = await (await fetch(url)).json(); }
    } catch (e) { now = { state: "failed" }; }
    if (this.closed) return; if (now.state === "ready") { if (waits()) { this.close(); openLesson(name, this.o); } else this.message("The voice is ready. Open the lesson again to hear it.", 6000); return; }
    this.startBox.classList.remove("waits"); this.startBox.querySelectorAll("button").forEach(function (b) { b.innerHTML = b.dataset.was; }); line.textContent = "No voice right now: it needs the internet, once. The lesson plays with text.";
  }
  close() { if (this.closed) return; this.pause(); this.closed = true; this.sounds.forEach(function (a) { a.pause(); a.removeAttribute("src"); a.load(); }); document.removeEventListener("keydown", this.onKey, true); window.removeEventListener("resize", this.onSize); this.themes.disconnect(); this.cinema.leave(); this.root.remove(); if (this.o.onClose) this.o.onClose(); }
}

// Only one lesson is open at a time. A second tap, while the first is still being loaded, must not put another one on top of it.
let lessonNow = null, lessonAsked = null;
async function openLesson(topic, opts) {
  if (lessonNow && !lessonNow.closed && lessonNow.name4 === topic) return lessonNow; const mine = lessonAsked = { topic: topic };
  let lesson = opts && opts.lesson;                       // (the web version has it already)
  if (!lesson) {                                          // "nat", or a long one: "full-nat", "chapter-networks-3"
    const long = /^(full|chapter)-(.+)$/.exec(topic), r = await fetch(long ? "/api/" + long[1] + "-lesson/" + encodeURIComponent(long[2]) : "/api/lesson/" + encodeURIComponent(topic)); lesson = await r.json(); if (!r.ok) throw new Error(lesson.detail || "The lesson could not be opened"); if (long) lesson = together(lesson);
  }
  if (lessonAsked !== mine) return lessonNow;             // something else was asked for in the meantime
  if (lessonNow && !lessonNow.closed) lessonNow.close();
  lessonNow = new LessonPlayer(lesson, Object.assign({ canExport: true }, opts)); lessonNow.name4 = topic; if (!lesson.voice && !(opts && opts.lesson)) lessonNow.getVoice(topic); return lessonNow;
}
