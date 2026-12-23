// "Try it yourself": small machines to play with. The student loses a packet, turns a cipher
// wheel, picks the next router, and sees at once what happens. The rules are in sims.js. (The hands-on labs,
// Wireshark, two routers and a firewall, are in lab2.js, and their rules in netsim.js.)
//
//   openLab("windows")   openLab("go_back_n")      the name of a lab, or a topic that has one (labOf)
//
// Every lab has three missions. A mission is done when it really happened; then its lesson appears.
"use strict";

class Lab {
  constructor(id, opts) {
    const self = this, def = LABS[id], r = this.root = el("div", "lab"); this.id = id; this.def = def; this.o = opts || {}; this.narrow = window.innerWidth < 640; this.closed = false; this.dirty = true; this.missions = [];
    r.setAttribute("role", "dialog"); r.setAttribute("aria-modal", "true"); r.setAttribute("aria-label", "Try it yourself: " + def.title);
    const top = el("div", "pr-top"); top.appendChild(el("b", null, def.title)); top.appendChild(el("span", "lab-space")); const x = el("button", "gd-btn", "Close"); x.type = "button"; x.onclick = function () { self.close(); }; top.appendChild(x); r.appendChild(top);
    const main = el("div", "lab-main"), left = this.left = el("div", "lab-left"), right = el("div", "lab-right"); left.appendChild(el("p", "lab-about", def.about)); this.now = el("p", "lab-now"); left.appendChild(this.now);
    this.canvas = el("canvas", "lab-pic"); this.canvas.setAttribute("role", "img"); this.canvas.setAttribute("aria-label", def.title); left.appendChild(this.canvas);
    this.line = el("p", "lab-say"); this.line.setAttribute("aria-live", "polite"); left.appendChild(this.line); this.controls = el("div", "lab-controls"); left.appendChild(this.controls); this.facts = el("div", "lab-facts"); left.appendChild(this.facts);
    const cv = el("canvas", "lab-pet"), box = el("div", "lab-missions"); box.appendChild(el("h2", null, "Try this")); this.list = el("ol"); box.appendChild(this.list); right.appendChild(box); right.appendChild(cv); main.appendChild(left); main.appendChild(right); r.appendChild(main); document.body.appendChild(r); this.leave = overPage(r);
    this.pet = new LivePicture(cv, "calm", "wave"); this.make = def.make(this);
    this.make.missions.forEach(function (m) { const li = el("li"); li.appendChild(el("span", null, m[0])); const learn = el("em", null, m[1]); learn.hidden = true; li.appendChild(learn); self.list.appendChild(li); self.missions.push({ li: li, learn: learn, text: m[0], lesson: m[1], done: false }); }); this.next();
    this.size(); this.canvas.addEventListener("pointerdown", function (e) { if (!self.make.tap) return; const b = self.canvas.getBoundingClientRect(), v = self.view; self.make.tap((e.clientX - b.left) / b.width * v[0], (e.clientY - b.top) / b.height * v[1]); self.touch(); });
    if (this.make.tap) this.canvas.classList.add("play"); this.onKey = function (e) { if (e.key === "Escape") { e.stopPropagation(); self.close(); } }; document.addEventListener("keydown", this.onKey, true); onLook(this.canvas, function () { self.touch(); }); x.focus();
    let last = performance.now(); const run = function (now) { if (self.closed) return; const dt = Math.min(.1, (now - last) / 1000); last = now; const moving = !document.hidden && self.make.tick && self.make.tick(dt); if (moving || self.dirty) { self.dirty = false; self.draw(); } requestAnimationFrame(run); }; requestAnimationFrame(run);
  }
  size() { const v = this.view = this.make.view; this.canvas.width = 1500; this.canvas.height = Math.round(1500 * v[1] / v[0]); this.canvas.style.aspectRatio = v[0] + " / " + v[1]; }
  draw() { const c = this.canvas.getContext("2d"), z = this.canvas.width / this.view[0]; c.setTransform(z, 0, 0, z, 0, 0); c.globalAlpha = 1; c.clearRect(0, 0, this.view[0], this.view[1]); this.make.draw(new Pen(c, pageLook(), 1)); }
  touch() { this.dirty = true; }
  next(after) {                                              // on a small screen, the list is far below: the next mission stands above the picture
    const k = this.missions.findIndex(function (m) { return !m.done; }); this.now.innerHTML = ""; if (after) { this.now.appendChild(el("b", null, "✓ ")); this.now.appendChild(document.createTextNode(after + " ")); }
    if (k >= 0) { this.now.appendChild(el("b", null, "Try this (" + (k + 1) + " of " + this.missions.length + "): ")); this.now.appendChild(document.createTextNode(this.missions[k].text)); } else this.now.appendChild(el("b", null, "You have done all three!"));
  }
  say(text, mood, gesture) { this.line.textContent = text; this.pet.say(mood || "calm", gesture, text); }
  done(k) {
    const m = this.missions[k]; if (!m || m.done) return; m.done = true; m.li.className = "ok"; m.learn.hidden = false; this.pet.say("happy", "cheer"); this.next(m.lesson); const topic = this.o.topic || this.def.topics[0];
    if (this.missions.every(function (x) { return x.done; })) { this.list.appendChild(el("li", "all", "You have done all three. You understand this now, and you did not have to learn it by heart.")); api("POST", "/api/progress", { topic: topic, event: "right" }).catch(function () {}); }
    else api("POST", "/api/progress", { topic: topic, event: "read" }).catch(function () {});
  }
  close() { this.closed = true; document.removeEventListener("keydown", this.onKey, true); this.root.remove(); this.leave(); if (this.o.onClose) this.o.onClose(); }
  // ---------- the controls ----------
  button(text, act, cls) { const self = this, b = el("button", "gd-btn " + (cls || ""), text); b.type = "button"; b.onclick = function () { act(b); self.touch(); }; this.controls.appendChild(b); return b; }
  choice(label, options, value, act) {
    const self = this, g = el("div", "lab-choice"); g.setAttribute("role", "group"); g.setAttribute("aria-label", label); const set = function (v) { [].forEach.call(g.children, function (b) { b.setAttribute("aria-pressed", b.dataset.v === String(v)); }); };
    options.forEach(function (o) { const b = el("button", null, o[1]); b.type = "button"; b.dataset.v = o[0]; b.onclick = function () { set(o[0]); act(o[0]); self.touch(); }; g.appendChild(b); }); set(value); this.controls.appendChild(g); return set;
  }
  slider(label, min, max, value, show, act) {
    const self = this, w = el("label", "lab-slider"), t = el("span"), i = el("input"); i.type = "range"; i.min = min; i.max = max; i.step = 1; i.value = value; const name = function () { t.innerHTML = ""; t.appendChild(document.createTextNode(label + " ")); t.appendChild(el("b", null, String(show ? show(+i.value) : i.value))); i.setAttribute("aria-valuetext", String(show ? show(+i.value) : i.value)); };
    i.oninput = function () { name(); act(+i.value); self.touch(); }; w.appendChild(t); w.appendChild(i); this.controls.appendChild(w); name(); return { input: i, set: function (v) { i.value = v; name(); }, max: function (v) { i.max = v; name(); } };
  }
  field(label, value, act, cls) { const self = this, w = el("label", "lab-field " + (cls || "")), i = el("input"); w.appendChild(el("span", null, label)); i.type = "text"; i.value = value; i.autocomplete = "off"; i.spellcheck = false; i.oninput = function () { act(i.value); self.touch(); }; w.appendChild(i); this.controls.appendChild(w); return i; }
  table(head, rows, marks) { const w = el("div", "table-wrap"), t = el("table", "pr-table"), h = el("tr"); head.forEach(function (x) { h.appendChild(el("th", null, x)); }); const th = el("thead"), tb = el("tbody"); th.appendChild(h); t.appendChild(th); rows.forEach(function (r, k) { const tr = el("tr"); r.forEach(function (x, i) { tr.appendChild(el("td", marks && marks(k, i) || null, String(x))); }); tb.appendChild(tr); }); t.appendChild(tb); w.appendChild(t); this.facts.innerHTML = ""; this.facts.appendChild(w); }
}

// ---------- 1: windows ----------
function windowLab(lab) {
  const count = lab.narrow ? 8 : 12, V = lab.narrow ? [900, 760] : [1600, 720], step = (V[0] - 40) / count, bw = step * .78, top = 178, low = V[1] - 122, X = function (i) { return 20 + step * (i + .5); };
  let sim, kind = "gbn", N = 4, on = false, shown = 0, read = 0, speed = 1, go = null, size = null;
  const HELLO = { saw: "One packet, then wait for its ACK. Press Start, and click a packet on its way to lose it.", gbn: "Up to N packets may be on their way. Press Start, and click a packet on its way to lose it.", sr: "Here, the receiver has a window, too. Press Start, and click a packet on its way to lose it." };
  const label = function () { go.textContent = on ? "Pause" : sim.over ? "Once more" : sim.t ? "Go on" : "Start"; };
  const fresh = function () { sim = new WindowSim(kind, N, kind === "saw" ? 6 : count); shown = 0; read = 0; on = false; label(); size.input.disabled = kind === "saw"; lab.say(HELLO[kind]); };
  lab.choice("Protocol", [["saw", "Stop-and-wait"], ["gbn", "Go-Back-N"], ["sr", "Selective repeat"]], kind, function (v) { kind = v; fresh(); });
  size = lab.slider("Window N =", 2, 6, N, null, function (v) { N = v; fresh(); });
  go = lab.button("Start", function () { if (sim.over) fresh(); on = !on; label(); }, "main");
  lab.button("Lose a packet", function () { sim.doom.data++; lab.say("The next packet will not arrive."); }); lab.button("Lose an ACK", function () { sim.doom.ack++; lab.say("The next ACK will not arrive."); }); lab.button("Start again", fresh);
  lab.choice("Speed", [["0.5", "Slow"], ["1", "Normal"], ["2.2", "Fast"]], "1", function (v) { speed = +v; }); fresh();
  return {
    view: V,
    missions: [["Go-Back-N: lose one packet. What goes out again?", "The lost packet, and everything after it that was already sent. The receiver had thrown it away."],
      ["Do the same with selective repeat. What is different?", "Only the lost packet goes out again. The receiver has kept the others."],
      ["Go-Back-N: lose an ACK. Does it do any harm?", "No. An ACK counts for everything before it, so the next ACK says it, too."]],
    tick: function (dt) {
      const want = sim.base; if (Math.abs(want - shown) > .01) shown += (want - shown) * Math.min(1, dt * 9); if (!on) return Math.abs(want - shown) > .01; sim.step(dt * speed);
      while (read < sim.events.length) { const e = sim.events[read++], bad = /lost|timeout/.test(e.name); lab.say(e.text, bad ? "surprised" : e.name === "end" ? "happy" : "thinking", e.name === "end" ? "cheer" : null); if (e.name === "timeout" && kind === "gbn") lab.done(0); if (e.name === "timeout" && kind === "sr") lab.done(1); if (e.name === "cumulative" && kind === "gbn") lab.done(2); }
      if (sim.over) { on = false; label(); } return true;
    },
    tap: function (x, y) {
      let best = null, d0 = 90; sim.flights.forEach(function (f) { const d = Math.hypot(X(f.at) - x, at(f) - y); if (d < d0 && f.lost === null) { d0 = d; best = f; } }); if (best) sim.lose(best); else if (!on && !sim.over && !sim.t) { on = true; label(); }
    },
    draw: function (p) {
      p.text("sender", 24, 34, { size: 32, weight: 750, align: "left" }); p.text("receiver", 24, V[1] - 30, { size: 32, weight: 750, align: "left" });
      p.text("sent " + sim.sent + (sim.again ? "   again " + sim.again : ""), V[0] - 24, 34, { size: 32, weight: 700, align: "right", color: sim.again ? "warn" : "muted" }); p.text("delivered " + sim.want, V[0] - 24, V[1] - 30, { size: 32, weight: 700, align: "right", color: "good" });
      const n = sim.count, frame = function (a, y) { const from = Math.max(0, a), to = Math.min(n, a + sim.N); if (to - from > .05) p.box(X(from) - step / 2 + 3, y - 54, (to - from) * step - 6, 108, { fill: null, line: "warn", width: 6, radius: 20 }); };
      for (let i = 0; i < n; i++) {
        const s = sim.state[i], open = i >= sim.base && i < sim.base + sim.N; p.box(X(i) - bw / 2, top - 38, bw, 76, { fill: { sent: "accent", again: "warn", done: "good" }[s] || "panel", line: s === "free" ? open ? "accent" : "panelLine" : null, width: 3, radius: 12, alpha: s === "free" && !open ? .6 : 1 }); p.text(i, X(i), top + 1, { size: 36, weight: 750, color: s === "free" ? "muted" : p.look.finish === "neon" ? "bg0" : "on" });
        const has = sim.has[i], given = i < sim.want; p.box(X(i) - bw / 2, low - 38, bw, 76, { fill: has ? given ? "good" : "second" : "panel", line: has ? null : "panelLine", width: 3, radius: 12, alpha: has ? 1 : .6 }); p.text(i, X(i), low + 1, { size: 36, weight: 750, color: has ? p.look.finish === "neon" ? "bg0" : "on" : "muted" });
        if (sim.kind === "sr" && (s === "sent" || s === "again")) p.clock(X(i), top - 76, 19, clamp((sim.t - sim.timer[i]) / sim.limit));
      }
      frame(shown, top); if (sim.kind === "sr" && sim.want < n) frame(sim.want, low); if (sim.kind !== "sr" && sim.base < sim.next) p.clock(X(sim.base), top - 84, 24, clamp((sim.t - sim.timer.all) / sim.limit));
      sim.flights.forEach(function (f) {
        const y = at(f), x = X(f.at); if (f.lost === null) { p.chip(f.kind === "ack" ? "ACK " + f.n : String(f.n), x, y, { kind: f.kind === "ack" ? "ack" : "", h: 50, max: step * 1.3 }); return; }
        const g = sim.t - f.gone, a = 1 - clamp((g - .5) / .6); p.chip(f.kind === "ack" ? "ACK " + f.n : String(f.n), x, y + 30 * g, { kind: "bad", h: 50, max: step * 1.3, alpha: a, turn: g * .5 }); p.c.save(); p.c.globalAlpha *= a; p.cross(x, y, 26, clamp(g / .3), "bad"); p.c.restore();
      });
    }
  };
  function at(f) { const q = sim.place(f), a = top + 70, b = low - 70; return f.kind === "ack" ? between(b, a, q) : between(a, b, q); }
}

// ---------- 2: the congestion window ----------
function cwndLab(lab) {
  const V = lab.narrow ? [900, 640] : [1600, 620], most = lab.narrow ? 10 : 18; let kind = "reno", first = 8, now, past, row = 0, guess, tried = {};
  const fresh = function () { now = { cwnd: 1, th: first, phase: "slow start" }; past = [Object.assign({ event: "" }, now)]; row = 0; lab.say("One segment is on its way. What happens to it?"); };
  lab.choice("Version of TCP", [["reno", "TCP Reno"], ["tahoe", "TCP Tahoe"]], kind, function (v) { kind = v; fresh(); }); lab.slider("ssthresh at the start =", 4, 16, first, null, function (v) { first = v; fresh(); });
  guess = lab.field("Your guess: the next cwnd", "", function () {}, "small"); guess.inputMode = "numeric";
  const act = function (event) {
    const old = now, next = nextCwnd(kind, old.cwnd, old.th, event), said = guess.value.trim(); guess.value = "";
    const why = event === "ok" ? next.phase === "slow start" ? next.cwnd < 2 * old.cwnd ? "Doubled, it would be " + 2 * old.cwnd + ". But it stops at ssthresh, " + old.th + "." : "Slow start: every ACK adds 1, so " + old.cwnd + " becomes " + next.cwnd + "." : "Congestion avoidance: only 1 more in each round trip, so " + next.cwnd + "."
      : (event === "timeout" ? "Nothing came back: the strongest sign of congestion. " : "Three times the same ACK: one segment is lost, but the others arrive. ") + "ssthresh becomes half of " + old.cwnd + (old.cwnd % 2 ? ", rounded down" : "") + ": " + next.th + ". " + (next.cwnd === 1 ? (event === "3dup" ? "Tahoe" : "TCP") + " starts again with 1." : "Reno goes on with " + next.th + " + 3 = " + next.cwnd + ".");
    now = next; past.push(Object.assign({ event: event }, next)); const right = said && parseFloat(said) === next.cwnd; row = said ? right ? row + 1 : 0 : row;
    lab.say((said ? right ? "Right! " : "Not " + said + ". " : "") + why, said ? right ? "happy" : "worried" : event === "ok" ? "calm" : "surprised", right ? "cheer" : null);
    if (next.phase === "congestion avoidance") lab.done(0); if (event === "3dup") { tried[kind] = true; if (tried.reno && tried.tahoe) lab.done(1); } if (row >= 3) lab.done(2);
  };
  lab.button("All ACKs come", function () { act("ok"); }, "main"); lab.button("3 duplicate ACKs", function () { act("3dup"); }); lab.button("Timeout", function () { act("timeout"); }); lab.button("Start again", fresh); fresh();
  return {
    view: V,
    missions: [["Press \"All ACKs come\" again and again. Where does it stop doubling?", "At ssthresh. From there on, it is only 1 more in each round trip."], ["Press \"3 duplicate ACKs\" once with Reno, and once with Tahoe.", "Reno goes on with half of the window, plus 3. Tahoe starts again with 1."], ["Guess the next cwnd three times in a row.", "Now you think like TCP."]],
    draw: function (p) {
      const show = past.slice(-most), from = past.length - show.length, x0 = 96, x1 = V[0] - 40, y0 = V[1] - 84, y1 = 86, high = Math.max(12, Math.max.apply(null, show.map(function (r) { return Math.max(r.cwnd, r.th); })) * 1.15), X = function (k) { return x0 + (k + .5) / most * (x1 - x0); }, Y = function (v) { return y0 - v / high * (y0 - y1); }, by = [1, 2, 5, 10, 20, 50].find(function (k) { return high / k <= 6; });
      for (let v = 0; v <= high; v += by) { p.line([[x0, Y(v)], [x1, Y(v)]], { width: 2, alpha: .6, plain: true }); p.text(v, x0 - 18, Y(v), { size: 28, color: "muted", align: "right" }); }
      show.forEach(function (r, k) { p.line([[X(k - .5), Y(r.th)], [X(k + .5), Y(r.th)]], { color: "warn", width: 5, dash: [14, 10], plain: true }); p.text(from + k + 1, X(k), y0 + 32, { size: 28, color: "muted" }); });
      for (let k = 1; k < show.length; k++) p.line([[X(k - 1), Y(show[k - 1].cwnd)], [X(k), Y(show[k].cwnd)]], { color: show[k].event === "ok" ? "accent" : "bad", width: 7, dash: show[k].event === "ok" ? null : [6, 12] });
      show.forEach(function (r, k) { p.box(X(k) - 12, Y(r.cwnd) - 12, 24, 24, { radius: 12, fill: r.event === "ok" || !r.event ? "accent" : "bad", line: "bg0", width: 3, plain: true }); p.text(r.cwnd, X(k), Y(r.cwnd) - 36, { size: k === show.length - 1 ? 44 : 30, weight: 800 }); });
      p.text("cwnd (MSS)", 24, 34, { size: 30, weight: 700, color: "muted", align: "left" }); p.text("ssthresh = " + now.th, V[0] - 30, 34, { size: 32, weight: 750, color: "warn", align: "right" }); p.text(now.phase, V[0] / 2, 34, { size: 32, weight: 750, color: "accent" }); p.text("round trips", V[0] - 40, V[1] - 16, { size: 26, color: "muted", align: "right" });
    }
  };
}

// ---------- 3: where the time goes ----------
function delayLab(lab) {
  const V = lab.narrow ? [900, 640] : [1600, 600], SIZE = [100, 500, 1000, 1500, 9000], RATE = [[56e3, "56 kbps"], [1e6, "1 Mbps"], [1e7, "10 Mbps"], [1e8, "100 Mbps"], [1e9, "1 Gbps"]], FAR = [[.1, "100 m"], [10, "10 km"], [200, "200 km"], [1000, "1,000 km"], [5000, "5,000 km"], [20000, "20,000 km"]];
  let L = 3, R = 1, D = 2, links = 1, t = 99; const ms = function (v) { return (v >= 100 ? Math.round(v).toLocaleString("en-US") : v >= 1 ? v.toFixed(1) : v >= .01 ? v.toFixed(2) : v.toFixed(4)) + " ms"; }, calc = function () { const a = SIZE[L] * 8 / RATE[R][0] * 1000, b = FAR[D][0] / 200; return { trans: a, prop: b, total: links * (a + b) }; };
  const say = function () { const c = calc(); lab.say(c.prop > 5 * c.trans ? "The distance decides here: the packet is short, but its way is long." : c.trans > 5 * c.prop ? "The link decides here: pushing the bits out takes much longer than their way." : "Both count here: pushing the bits out, and their way."); if (c.prop >= 10 * c.trans) lab.done(0); };
  lab.slider("Packet:", 0, 4, L, function (v) { return SIZE[v].toLocaleString("en-US") + " bytes"; }, function (v) { L = v; t = 99; say(); }); lab.slider("Link:", 0, 4, R, function (v) { return RATE[v][1]; }, function (v) { R = v; t = 99; say(); }); lab.slider("Distance:", 0, 5, D, function (v) { return FAR[v][1]; }, function (v) { D = v; t = 99; say(); });
  lab.slider("Links:", 1, 3, links, null, function (v) { links = v; t = 99; say(); }); lab.button("Send the packet", function () { t = 0; const c = calc(); if (links === 3) lab.done(2); if (c.trans > c.prop) lab.done(1); }, "main"); lab.say("Choose, and then send the packet.");
  return {
    view: V,
    missions: [["Make the propagation delay at least 10 times as long as the transmission delay.", "On a long and fast link, the distance decides. An even faster link would hardly help."], ["Send a packet whose front arrives before its end has left the sender.", "Then the transmission delay is longer than the propagation delay: the packet is longer than the link."], ["Send it over three links. What does each router do first?", "It waits for the whole packet, and only then sends it on: store and forward. So the delays add up."]],
    tick: function (dt) { if (t > 6) return false; t += dt; return true; },
    draw: function (p) {
      const c = calc(), k = c.total / 4.6, now = t * k, x0 = 110, x1 = V[0] - 110, y = 220, X = function (i) { return x0 + i * (x1 - x0) / links; }, half = 50, one = c.trans + c.prop;
      p.text(ms(Math.min(now, c.total)), V[0] - 30, 50, { size: 48, weight: 800, align: "right", color: now >= c.total ? "good" : "text" });
      for (let l = 0; l < links; l++) {
        const a = X(l) + half, b = X(l + 1) - half; p.line([[a, y], [b, y]], { width: 34, cap: "butt", plain: true, alpha: .55 }); const v = now - l * one; if (v <= 0 || v >= one) continue; const front = between(a, b, clamp(v / c.prop)), back = between(a, b, clamp((v - c.trans) / c.prop)); p.box(back, y - 23, Math.max(9, front - back), 46, { fill: "accent", line: null, radius: 7, plain: true });
      }
      for (let i = 0; i <= links; i++) {
        p.icon(i === 0 ? "laptop" : i === links ? "server" : "router", X(i), y, 104); p.text(i === 0 ? "sender" : i === links ? "receiver" : "router", X(i), y + 84, { size: 30, weight: 700 });
        if (i > 0 && i < links) { const got = clamp((now - (i - 1) * one - c.prop) / c.trans), gone = clamp((now - i * one) / c.trans); if (got > 0 && gone < 1) { p.box(X(i) - 60, y - 128, 120, 36, { radius: 8, plain: true }); p.box(X(i) - 60 + 120 * gone, y - 128, 120 * (got - gone), 36, { fill: "accent", line: null, radius: 6, plain: true }); p.text(got < 1 ? "wait" : "send on", X(i), y - 150, { size: 28, color: "muted" }); } }
      }
      const w = V[0] - 60, by = y + 190; let x = 30; for (let l = 0; l < links; l++) [["trans", "accent"], ["prop", "second"]].forEach(function (d) { const z = w * c[d[0]] / c.total; p.box(x, by, Math.max(3, z - 4), 60, { fill: d[1], line: null, radius: 6, plain: true }); x += z; });
      p.text("transmission " + ms(c.trans), 30, by + 104, { size: 34, weight: 750, color: "accent", align: "left", max: V[0] * .47 }); p.text("propagation " + ms(c.prop), V[0] - 30, by + 104, { size: 34, weight: 750, color: "second", align: "right", max: V[0] * .47 });
      p.text((links > 1 ? links + " × (" + ms(c.trans).replace(" ms", "") + " + " + ms(c.prop).replace(" ms", "") + ") = " : ms(c.trans).replace(" ms", "") + " + " + ms(c.prop).replace(" ms", "") + " = ") + ms(c.total), V[0] / 2, by + 160, { size: 38, weight: 800, max: V[0] - 60 });
    }
  };
}

// ---------- 4: an address, bit by bit ----------
function subnetLab(lab) {
  const V = lab.narrow ? [900, 560] : [1600, 330], per = lab.narrow ? 16 : 32, group = 30, w = (V[0] - 40 - group * (per / 8 - 1)) / per, XY = function (i) { const r = Math.floor(i / per), k = i % per; return [20 + k * w + Math.floor(k / 8) * group, 96 + r * 260]; };
  let ip = toNumber("200.23.16.42"), other = toNumber("200.23.17.9"), prefix = 23, f1, f2, sl;
  const tell = function (text) {
    const s = subnetOf(ip, prefix), h = s.hosts.toLocaleString("en-US"), same = other !== null && inSubnet(ip, other, prefix);
    lab.table(["What", "Value", "How"], [["Mask", toAddress(s.mask), prefix + " ones, then zeros"], ["Network address", toAddress(s.network) + "/" + prefix, "all host bits 0"], ["First host", toAddress(s.first), "network address + 1"], ["Last host", toAddress(s.last), "broadcast address - 1"], ["Broadcast", toAddress(s.broadcast), "all host bits 1"], ["Hosts", h, "2^" + (32 - prefix) + " - 2"]]);
    lab.say(text || (other === null ? "The second address is not complete." : toAddress(other) + (same ? " is in the same subnet." : " is in another subnet: a packet to it must go through a router.")), same ? "calm" : "thinking");
    if (prefix === 25) lab.done(0); if (prefix === 25 && f1.value.trim() === "192.168.1.10" && f2.value.trim() === "192.168.1.200") lab.done(2);
  };
  f1 = lab.field("Address", toAddress(ip), function (v) { const n = toNumber(v); if (n !== null) { ip = n; tell(); } }); sl = lab.slider("Prefix: /", 8, 30, prefix, null, function (v) { prefix = v; tell(); }); f2 = lab.field("In the same subnet?", toAddress(other), function (v) { other = toNumber(v); tell(); }); tell("Move the prefix, or click on a bit to flip it.");
  return {
    view: V,
    missions: [["Find the smallest subnet that has room for 100 hosts.", "/25: 7 bits for the hosts, so 126 of them. A /26 has only 62."], ["Click on a host bit. What stays the same?", "The network address. Only the host is another one now."], ["Enter 192.168.1.10 and 192.168.1.200. Which prefix puts them into two subnets?", "/25. The first bit of the last number is 0 in one of them, and 1 in the other one."]],
    tap: function (x, y) { for (let i = 0; i < 32; i++) { const q = XY(i); if (x >= q[0] && x <= q[0] + w && y >= q[1] - 30 && y <= q[1] + 90) { const bit = Math.pow(2, 31 - i), on = Math.floor(ip / bit) % 2; ip += on ? -bit : bit; f1.value = toAddress(ip); if (i >= prefix) lab.done(1); tell(i >= prefix ? "A host bit. The network address stays " + toAddress(subnetOf(ip, prefix).network) + "." : "A network bit: now it is another network, " + toAddress(subnetOf(ip, prefix).network) + "."); return; } } },
    draw: function (p) {
      for (let i = 0; i < 32; i++) {
        const q = XY(i), one = Math.floor(ip / Math.pow(2, 31 - i)) % 2, net = i < prefix; p.box(q[0] + 2, q[1], w - 4, 74, { fill: one ? net ? "accent" : "good" : "panel", line: net ? "accent" : "good", width: 3, radius: 9 }); p.text(one, q[0] + w / 2, q[1] + 38, { size: 38, weight: 800, color: one ? p.look.finish === "neon" ? "bg0" : "on" : "text" });
        if (i % 8 === 0) p.text(toAddress(ip).split(".")[i / 8], q[0] + w * 4, q[1] - 32, { size: 42, weight: 800 });
      }
      const y = V[1] - 60, a = "network part: " + prefix + " bits", b = "host part: " + (32 - prefix) + " bits"; p.text(a, 24, y, { size: 34, weight: 750, color: "accent", align: "left" }); p.text(b, V[0] - 24, y, { size: 34, weight: 750, color: "good", align: "right" });
      const c = XY(prefix); if (prefix % per) p.line([[c[0] - (prefix % 8 ? 0 : group / 2), c[1] - 14], [c[0] - (prefix % 8 ? 0 : group / 2), c[1] + 92]], { color: "warn", width: 7 });
    }
  };
}

// ---------- 5: the cheapest way ----------
function routeLab(lab) {
  const V = lab.narrow ? [900, 740] : [1600, 660], P = { u: [.07, .5], v: [.35, .23], x: [.35, .77], w: [.65, .23], y: [.65, .77], z: [.93, .5] }, at = function (n) { return [P[n][0] * V[0], P[n][1] * V[1]]; };
  let sim, links = { uv: 2, ux: 1, uw: 5, vx: 2, vw: 3, xw: 3, xy: 1, wy: 1, wz: 5, yz: 2 }, asked = false, wrong = null, round = 1; const row = el("div", "lab-choice"); row.setAttribute("role", "group"); row.setAttribute("aria-label", "Choose the next router");
  const inf = function (v) { return v === Infinity ? "∞" : v; }, show = function () {
    const n = sim.names.filter(function (x) { return x !== "u"; }); lab.table(["done"].concat(n.map(function (x) { return x + ": cost, over"; })), sim.rows.map(function (r) { return [r.set].concat(n.map(function (x) { return r.set.indexOf(x) >= 0 && r.added !== x ? "" : inf(r.D[x]) + (r.p[x] ? ", " + r.p[x] : ""); })); }), function (k, i) { return i && sim.rows[k].added === n[i - 1] ? "ok" : i && sim.rows[k].changed.indexOf(n[i - 1]) >= 0 ? "new" : null; });
    row.innerHTML = ""; (asked ? sim.names.filter(function (x) { return x !== "u" && sim.cost("u", x) !== undefined; }) : sim.open()).forEach(function (x) { const b = el("button", null, x); b.type = "button"; b.onclick = function () { pick(x); lab.touch(); }; row.appendChild(b); });
  };
  const fresh = function (fix) { if (!fix) { links = routeCosts(Math.random); round++; } sim = new RouteSim(links, "u"); asked = false; wrong = null; show(); lab.say("You are the router u. You know the costs of your own links. Which router is the cheapest one? Click it."); };
  const pick = function (x) {
    if (asked) { if (sim.over) return; const h = sim.hop("z"); if (sim.cost("u", x) === undefined) { lab.say("u has no link to " + x + ". Choose one of its neighbours.", "thinking", "think"); return; } if (x === h) { sim.over = true; lab.done(2); lab.say("Right: the link to " + h + ". This is all that u writes into its forwarding table.", "happy", "cheer"); } else lab.say("Not " + x + ". Follow the thick lines from z back to u: the last step before u is the answer.", "worried"); return; }
    const r = sim.choose(x); wrong = r.right ? null : x; lab.say(r.text, r.right ? "happy" : "worried", r.right && r.over ? "cheer" : null); if (r.over) { lab.done(0); if (round > 1 && !sim.mistakes) lab.done(1); asked = true; lab.say(r.text + " One last question: a packet for z arrives at u. Which link does it take? Click that neighbour.", "happy", "cheer"); } show();
  };
  lab.controls.appendChild(row); lab.button("New costs", function () { fresh(false); }); lab.button("Start again", function () { fresh(true); }); fresh(true);
  return {
    view: V,
    missions: [["Finish the graph: always take the router that is cheapest right now.", "Its cost is final, because every other way to it would first go through somebody who is more expensive."], ["Get new costs, and finish without a mistake.", "You have just run Dijkstra's algorithm in your head."], ["Answer the question at the end.", "u knows the whole way, but it only needs the first step. That is its forwarding table."]],
    tap: function (x, y) { Object.keys(P).forEach(function (n) { const a = at(n); if (Math.hypot(a[0] - x, a[1] - y) < 78 && n !== "u") pick(n); }); },
    draw: function (p) {
      const used = function (a, b) { return sim.p[a] === b || sim.p[b] === a; }, sure = function (a, b) { return used(a, b) && sim.done.indexOf(sim.p[a] === b ? a : b) >= 0; };
      Object.keys(links).forEach(function (l) { const a = at(l[0]), b = at(l[1]), on = sure(l[0], l[1]); p.line([a, b], { color: on ? "good" : used(l[0], l[1]) ? "accent" : "line", width: on ? 11 : 7, dash: !on && used(l[0], l[1]) ? [16, 12] : null }); });
      Object.keys(links).forEach(function (l) { const a = at(l[0]), b = at(l[1]), far = l === "uw" || l === "xw", q = far ? .3 : .5, x = between(a[0], b[0], q), y = between(a[1], b[1], q); p.box(x - 27, y - 25, 54, 50, { fill: "bg0", line: "line", radius: 12, plain: true }); p.text(links[l], x, y + 1, { size: 36, weight: 800 }); });
      sim.names.forEach(function (n) {
        const a = at(n), d = sim.done.indexOf(n) >= 0, up = a[1] > V[1] / 2 + 20 ? 84 : -84; p.box(a[0] - 46, a[1] - 46, 92, 92, { radius: 46, fill: d ? "good" : n === wrong ? "bad" : "panel", line: d || n === wrong ? null : "accent", width: 5, lift: true }); p.text(n, a[0], a[1] + 1, { size: 48, weight: 800, color: d || n === wrong ? p.look.finish === "neon" ? "bg0" : "on" : "text" });
        if (n !== "u") { const isNew = sim.changed.indexOf(n) >= 0, text = String(inf(sim.D[n])); p.box(a[0] - 38, a[1] + up - 27, 76, 54, { fill: isNew ? "warn" : "soft", line: null, radius: 14, plain: true }); p.text(text, a[0], a[1] + up + 1, { size: 38, weight: 800, color: isNew ? p.look.finish === "neon" ? "bg0" : "on" : "text" }); }
      });
    }
  };
}

// ---------- 6: letters ----------
const SECRETS = ["meet me at the library after the lecture", "the router has forgotten the way home", "never use the same key twice", "the exam is easier than you think", "every packet wants to arrive in the end", "coffee first then cryptography"];
function cipherLab(lab) {
  const V = lab.narrow ? [900, 860] : [1600, 720]; let mode = "break", text = "see the green tree", word = "key", k = 3, secret, real, out = el("div", "lab-out"), f, w, s;
  const cipher = function () { return mode === "vigenere" ? vigenere(text, word) : mode === "break" ? secret : caesar(text, k); };
  const show = function () {
    out.innerHTML = ""; const line = function (name, value, cls) { const d = el("p", cls || null); d.appendChild(el("span", null, name)); d.appendChild(el("b", null, value || " ")); out.appendChild(d); }; if (mode === "break") { line("Somebody has sent you", secret); line("Turned back by " + k, caesar(secret, -k), k === real ? "ok" : null); } else { line("Your text", text); line("Encrypted", cipher(), "ok"); }
    [f, w].forEach(function (x) { x.parentNode.hidden = true; }); if (mode !== "break") f.parentNode.hidden = false; if (mode === "vigenere") w.parentNode.hidden = false; s.input.parentNode.hidden = mode === "vigenere";
    if (mode === "break" && k === real) { lab.say("Now you can read it. The key was " + real + ".", "happy", "cheer"); lab.done(0); }
    if (mode === "caesar" && (text.match(/e/gi) || []).length >= 4) { lab.done(1); lab.say("Every e has become " + caesar("e", k).toUpperCase() + ". Count the letters, and you know which one is the e."); }
    if (mode === "vigenere" && /^e{5,}$/i.test(text.replace(/\s/g, "")) && new Set(word.toLowerCase().replace(/[^a-z]/g, "")).size > 2) { lab.done(2); lab.say("The same letter, but different results. Counting letters does not help any more.", "happy"); }
  };
  const fresh = function () { secret = caesar(SECRETS[Math.floor(Math.random() * SECRETS.length)], real = 3 + Math.floor(Math.random() * 21)); k = 0; };
  fresh(); lab.choice("What to do", [["break", "Break a message"], ["caesar", "Caesar"], ["vigenere", "Vigenère"]], mode, function (v) { mode = v; if (v === "break") { fresh(); lab.say("Turn the wheel until the second line makes sense."); } else if (v === "caesar") { k = 3; lab.say("Write a text, and turn the wheel."); } else lab.say("Now a whole word is the key. Every letter of it is a Caesar key of its own."); s.set(k); show(); });
  s = lab.slider("Turn the wheel:", 0, 25, k, null, function (v) { k = v; if (mode === "break") lab.say(k === real ? "" : "Can you read it? If not, go on."); show(); }); f = lab.field("Text", text, function (v) { text = v; show(); }, "wide"); w = lab.field("Key word", word, function (v) { word = v; show(); }); lab.left.insertBefore(out, lab.controls); lab.say("Turn the wheel until the second line makes sense."); show();
  return {
    view: V,
    missions: [["Break the message: turn the wheel until you can read it.", "25 tries at most. That is brute force, and it works because there are so few keys."], ["Caesar: write a text with at least four e's. What happens to all of them?", "They all become the same letter. That is how frequency analysis finds them."], ["Vigenère: write \"eeeeee\", and use a key word with three different letters.", "One letter becomes three different ones. That hides how often it appears."]],
    draw: function (p) {
      if (mode === "vigenere") {
        const t = text.toLowerCase().replace(/[^a-z]/g, ""), ks = word.toLowerCase().replace(/[^a-z]/g, "") || "a", c = vigenere(t, ks), n = Math.min(lab.narrow ? 7 : 13, t.length), st = (V[0] - 200) / (lab.narrow ? 7 : 13), y = [V[1] * .22, V[1] * .5, V[1] * .78]; ["text", "key", "result"].forEach(function (x, i) { p.text(x, 24, y[i], { size: 32, weight: 700, color: "muted", align: "left" }); });
        for (let i = 0; i < n; i++) { const x = 190 + st * (i + .5), key = ks[i % ks.length]; [[t[i], "panel", "text"], [key, "warn", "on"], [c[i].toUpperCase(), "accent", "on"]].forEach(function (b, r) { p.box(x - st * .41, y[r] - 52, st * .82, 104, { fill: b[1], line: r ? null : "panelLine", radius: 14, lift: true }); p.text(b[0], x, y[r] - 12, { size: 46, weight: 800, color: b[2] === "on" && p.look.finish === "neon" ? "bg0" : b[2] }); p.text(r === 1 ? "+" + (key.charCodeAt(0) - 97) : (r ? c[i] : t[i]).charCodeAt(0) - 97, x, y[r] + 30, { size: 26, weight: 600, color: b[2] === "on" ? p.look.finish === "neon" ? "bg0" : "on" : "muted" }); }); p.line([[x, y[0] + 58], [x, y[1] - 58]], { width: 4, color: "accent", arrow: 16, plain: true }); p.line([[x, y[1] + 58], [x, y[2] - 58]], { width: 4, color: "accent", arrow: 16, plain: true }); }
        return;
      }
      const R = lab.narrow ? 300 : 300, cx = lab.narrow ? 450 : 360, cy = lab.narrow ? 330 : 360, c = p.c, out0 = R, in0 = R - 78; c.save(); [[out0, "panel"], [in0, "soft"], [in0 - 78, "bg0"]].forEach(function (r) { c.beginPath(); c.arc(cx, cy, r[0], 0, 7); c.fillStyle = p.color(r[1]); c.fill(); c.lineWidth = 3; c.strokeStyle = p.color("panelLine"); c.stroke(); }); c.restore();
      const back = mode === "break"; for (let i = 0; i < 26; i++) { const a = i / 26 * Math.PI * 2 - Math.PI / 2, x = Math.cos(a), y = Math.sin(a), on = i === 4; p.text(String.fromCharCode(97 + i), cx + x * (R - 39), cy + y * (R - 39), { size: 36, weight: 750, color: on ? "accent" : "text" }); p.text(caesar(String.fromCharCode(65 + i), k), cx + x * (in0 - 39), cy + y * (in0 - 39), { size: 36, weight: 750, color: on ? "accent" : "muted" }); }
      p.text(back ? "outside:" : "outside: text", cx, cy - 40, { size: 28, color: "muted" }); if (back) p.text("the text", cx, cy - 8, { size: 28, color: "muted" }); p.text(back ? "inside: what came" : "inside: result", cx, cy + 30, { size: 26, color: "muted" }); p.text("key " + k, cx, cy + 84, { size: 42, weight: 800, color: "accent" });
      const counts = letterCounts(cipher()), high = Math.max(4, Math.max.apply(null, counts)), x0 = lab.narrow ? 40 : 780, x1 = V[0] - 30, y0 = lab.narrow ? V[1] - 50 : V[1] - 90, h = lab.narrow ? 120 : 400, st = (x1 - x0) / 26; p.text("how often each letter is in the ciphertext", x0, y0 - h - 46, { size: 30, weight: 650, color: "muted", align: "left", max: x1 - x0 });
      for (let i = 0; i < 26; i++) { const z = h * counts[i] / high, e = i === (4 + (back ? real : k)) % 26; if (z) p.box(x0 + st * i + 3, y0 - z, st - 6, z, { fill: e && (!back || k === real) ? "warn" : "accent", line: null, radius: 6, plain: true }); p.text(String.fromCharCode(65 + i), x0 + st * (i + .5), y0 + 26, { size: 27, weight: 700, color: e && (!back || k === real) ? "warn" : "muted" }); }
    }
  };
}

// ---------- 7: a key pair of your own ----------
function rsaLab(lab) {
  const wide = !lab.narrow, V = wide ? [1600, 580] : [1100, 760], P = [3, 5, 7, 11, 13, 17, 19, 23], E = [3, 5, 7, 9, 11, 13, 17]; let p0 = 5, q0 = 11, e0 = 3, m = 9, key, sm, moved = false;
  const pickRow = function (label, all, value, act) { const w = el("div", "lab-row"); w.appendChild(el("span", null, label)); lab.controls.appendChild(w); const at = lab.controls; lab.controls = w; lab.choice(label, all.map(function (x) { return [x, x]; }), value, function (v) { act(+v); moved = true; again(); }); lab.controls = at; };
  const again = function (quiet) { key = rsaKeys(p0, q0, e0); m = Math.min(m, key.n - 1); sm.max(key.n - 1); sm.set(m); if (quiet) return; if (key.bad) { lab.say(key.bad, "worried"); if (/divisible/.test(key.bad)) lab.done(1); } else { if (moved) lab.done(0); lab.say("It works: " + e0 + " × " + key.d + " = " + e0 * key.d + ", and that leaves 1 when you divide it by " + key.phi + "."); } };
  pickRow("p", P, p0, function (v) { p0 = v; }); pickRow("q", P, q0, function (v) { q0 = v; }); pickRow("e", E, e0, function (v) { e0 = v; });
  sm = lab.slider("Your message m =", 0, 54, m, null, function (v) { m = v; }); lab.button("Attack it", function () { let tries = 1, d = 2; while (key.n % d) { d++; tries++; } lab.done(2); lab.say("The attacker knows only n = " + key.n + ". He tries 2, 3, 4, ... After " + tries + (tries === 1 ? " try" : " tries") + ", he has " + d + ", so the other prime is " + key.n / d + ". Now he can calculate d, too.", "surprised"); }); again(true); lab.say("Choose p, q and e. The boxes show what comes out.");
  return {
    view: V,
    missions: [["Make another key pair that works.", "n = p × q is for everybody. d belongs only to you, and you can only find it with p and q."], ["Find an e that does not work. Why?", "e and phi(n) share a divisor. Then e has no inverse, and there is no d."], ["Attack your own key.", "Small numbers fall at once. Only the size of n keeps RSA safe: more than 600 digits."]],
    draw: function (p) {
      const box = function (x, y, w, a, b, kind) { p.box(x - w / 2, y - 52, w, 104, { fill: kind || "panel", line: kind ? null : "panelLine", radius: 16, lift: true }); const ink = kind ? p.look.finish === "neon" ? "bg0" : "on" : "text"; p.text(a, x, y - 16, { size: 38, weight: 800, color: ink, max: w - 20 }); p.text(b, x, y + 27, { size: 25, weight: 550, color: kind ? ink : "muted", max: w - 16 }); }, go = function (a, b, c, d) { p.line([[a, b], [c, d]], { color: "accent", width: 5, arrow: 18, plain: true }); };
      const c = key.bad ? 0 : power(m, e0, key.n), back = key.bad ? 0 : power(c, key.d, key.n);
      if (wide) {
        box(170, 76, 280, "p = " + p0, "secret", "bad"); box(500, 76, 280, "q = " + q0, "secret", "bad"); p.text("×", 335, 76, { size: 44, weight: 800, color: "muted" }); go(652, 76, 738, 76); box(930, 76, 370, "n = " + key.n, "p × q: for everybody", "good"); go(1126, 76, 1172, 76); box(1385, 76, 400, "phi(n) = " + key.phi, (p0 - 1) + " × " + (q0 - 1) + ", secret", "bad");
        box(430, 290, 520, "e = " + e0, "public key: (" + e0 + ", " + key.n + ")", "good"); go(1385, 134, 1300, 230); go(700, 290, 892, 290);
        if (key.bad) { box(1190, 290, 580, "there is no d", "this e does not work", "bad"); p.text("Choose another e.", 800, 480, { size: 42, weight: 750, color: "warn" }); return; }
        box(1190, 290, 580, "d = " + key.d, e0 + " × " + key.d + " = 1 (mod " + key.phi + "), secret", "bad"); box(230, 500, 380, "m = " + m, "your message"); go(430, 500, 570, 500); box(800, 500, 440, "c = " + c, m + "^" + e0 + " mod " + key.n + ": what is sent", "accent"); go(1030, 500, 1170, 500); box(1370, 500, 380, "m = " + back, c + "^" + key.d + " mod " + key.n); return;
      }
      box(300, 70, 300, "p = " + p0, "secret", "bad"); box(800, 70, 300, "q = " + q0, "secret", "bad"); go(330, 126, 300, 196); go(700, 126, 430, 200); go(420, 126, 690, 200); go(800, 126, 800, 196);
      box(300, 254, 420, "n = " + key.n, p0 + " × " + q0, "good"); box(800, 254, 420, "phi(n) = " + key.phi, (p0 - 1) + " × " + (q0 - 1) + ", secret", "bad"); go(800, 310, 800, 380);
      box(300, 438, 420, "e = " + e0, "public: (" + e0 + ", " + key.n + ")", "good"); if (key.bad) box(800, 438, 420, "no d", "this e does not work"); else box(800, 438, 420, "d = " + key.d, e0 + " × " + key.d + " = 1 (mod " + key.phi + "), secret", "bad");
      if (key.bad) { p.text("Choose another e.", 550, 650, { size: 38, weight: 750, color: "warn" }); return; }
      box(170, 650, 280, "m = " + m, "your message"); go(316, 650, 392, 650); box(550, 650, 300, "c = " + c, m + "^" + e0 + " mod " + key.n, "accent"); go(706, 650, 782, 650); box(930, 650, 280, "m = " + back, c + "^" + key.d + " mod " + key.n);
    }
  };
}

const LABS = {
  windows: { title: "Lose a packet", about: "A sender, a receiver, and a line that is not reliable. What do the three protocols do when something gets lost?", topics: ["go_back_n", "selective_repeat", "rdt3_stop_and_wait", "tcp_reliable_transfer"], make: windowLab },
  cwnd: { title: "Be the TCP sender", about: "After every round trip, you hear what has happened. How many segments may you send next?", topics: ["tcp_congestion_control", "congestion_principles"], make: cwndLab },
  delay: { title: "Where does the time go?", about: "Change the packet, the link and the distance. What makes the packet slow?", topics: ["packet_delay", "packet_switching", "physical_media"], make: delayLab },
  subnet: { title: "An address, bit by bit", about: "Move the border between the network and the host, or flip single bits.", topics: ["ip_subnetting", "subnet_examples", "longest_prefix_matching"], make: subnetLab },
  routes: { title: "Find the cheapest way", about: "You are a router. Take one neighbour after the other, always the cheapest one.", topics: ["dijkstra", "routing_algorithms"], make: routeLab },
  cipher: { title: "Break a cipher", about: "Turn the wheel, write your own secret, and see why old ciphers are not safe.", topics: ["caesar_cipher", "vigenere_cipher", "monoalphabetic_cipher"], make: cipherLab },
  rsa: { title: "Your own RSA keys", about: "Choose two primes, make a public and a private key, and then attack them.", topics: ["rsa", "rsa_computation", "rsa_security"], make: rsaLab }
};
function labOf(topic) { return Object.keys(LABS).find(function (k) { return k === topic || LABS[k].topics.indexOf(topic) >= 0; }) || null; }
function openLab(topic, opts) { const id = labOf(topic); if (!id) return null; return new Lab(id, Object.assign({ topic: id === topic ? null : topic, onClose: function () { if (Guide.open) Guide.refresh(); } }, opts)); }
