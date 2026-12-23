// "Try it yourself" for the networks lab: be the switch, be the NAT router, and plan the addresses of a network.
// The rules are in netsim.js.
"use strict";

// ---------- be the switch ----------
function switchLab(lab) {
  const V = lab.narrow ? [900, 700] : [1600, 620], where = lab.narrow ? [[150, 130], [750, 130], [150, 560], [750, 560]] : [[180, 120], [180, 470], [1010, 120], [1010, 470]], mid = lab.narrow ? [450, 345] : [595, 295]; let sim = new SwitchSim(), fly = null, wait = false, tries = 0; const buttons = [];
  const say = function () { const f = sim.frame; lab.say((sim.forgot ? "The line for " + sim.forgot + " was too old, so the switch has deleted it. " : "") + "A frame from " + f[0] + " to " + (f[1] === "ALL" ? "everybody (FF:FF:FF:FF:FF:FF)" : f[1]) + ". Where do you send it?"); buttons.forEach(function (b, k) { b.disabled = k + 1 === SW_PCS.indexOf(f[0]) + 1; }); };
  const go = function (c) {
    if (wait) return; const f = sim.frame, r = sim.decide(c), from = SW_PCS.indexOf(f[0]) + 1; tries++; if (r.ok && r.kind === "unknown") lab.done(0); if (r.ok && r.kind === "known") lab.done(1); if (sim.row >= 6) lab.done(2);
    lab.say((r.ok ? "Right. " : "Not quite. ") + r.text, r.ok ? "happy" : "worried", r.ok ? "thumb" : "shrug"); wait = true; fly = { t: 0, to: r.want === "all" ? [1, 2, 3, 4].filter(function (p) { return p !== from; }) : [r.want], from: from, label: f[1] === "ALL" ? "to all" : "to " + f[1] };
  };
  [1, 2, 3, 4].forEach(function (p) { buttons.push(lab.button("Port " + p, function () { go(p); })); }); lab.button("All other ports", function () { go("all"); }, "main"); lab.button("Start again", function () { sim = new SwitchSim(); fly = null; wait = false; say(); }); say();
  return {
    view: V,
    missions: [["The table is empty. AA sends a frame to BB. Where does it go?", "Out of all other ports. The switch doesn't know BB yet, but now it knows where AA is."],
      ["BB answers. Where does this frame go?", "Only to port 1, because the switch has just learned that AA is there."],
      ["Get six frames right in a row.", "Known: one port. Unknown or to everybody: all other ports. That's everything a switch does."]],
    tick: function (dt) { if (!fly) return false; fly.t += dt; if (fly.t > 2.7) { fly = null; wait = false; sim.next(); say(); } return true; },
    draw: function (p) {
      where.forEach(function (w, k) { const on = sim.frame[0] === SW_PCS[k] && !fly; p.line([[w[0] + (w[0] < mid[0] ? 60 : -60), w[1]], [mid[0] + (w[0] < mid[0] ? -78 : 78), mid[1] + (w[1] < mid[1] ? -14 : 14)]], { color: "line", width: 6, plain: true }); p.icon("laptop", w[0], w[1], 96, {}); p.text(SW_PCS[k], w[0], w[1] + 72, { size: 32, weight: 750, color: on ? "accent" : "text" }); p.text("port " + (k + 1), (w[0] + mid[0] * 1.6) / 2.6, (w[1] + mid[1] * 1.6) / 2.6 - 24, { size: 23, color: "muted" }); });
      p.icon("switch", mid[0], mid[1], 130, {}); const f = sim.frame, lerp = function (a, b, q) { return [a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q]; };
      if (!fly) p.chip(f[0] + " → " + (f[1] === "ALL" ? "all" : f[1]), lerp(where[SW_PCS.indexOf(f[0])], mid, .56)[0], lerp(where[SW_PCS.indexOf(f[0])], mid, .56)[1], { h: 56 }); else { const q = Math.min(1, fly.t / .7), out = Math.max(0, Math.min(1, (fly.t - .8) / 1)); if (out <= 0) { const a = lerp(where[fly.from - 1], mid, .56 + .44 * ease(q)); p.chip(fly.label, a[0], a[1], { h: 54 }); } else fly.to.forEach(function (t) { const a = lerp(mid, where[t - 1], ease(out) * .8); p.chip(fly.label, a[0], a[1], { kind: "ack", h: 54 }); }); }
      const tx = lab.narrow ? 450 : 1390, ty = lab.narrow ? 470 : 90, tw = lab.narrow ? 300 : 340; p.text("MAC table", tx, ty, { size: 30, weight: 750 }); const rows = Object.keys(sim.table).sort(); if (!rows.length) p.text("empty", tx, ty + 52, { size: 27, color: "muted" }); rows.forEach(function (m, k) { const y = ty + 52 + k * (lab.narrow ? 44 : 62); p.box(tx - tw / 2, y - (lab.narrow ? 20 : 26), tw, lab.narrow ? 40 : 52, { fill: "panel", line: "panelLine", width: 2, radius: 10, plain: true }); p.text(m, tx - tw * .24, y, { size: 28, weight: 700 }); p.text("port " + sim.table[m], tx + tw * .2, y, { size: 26, color: "accent" }); });
      p.text(sim.row + " right in a row", lab.narrow ? 450 : 595, V[1] - 30, { size: 26, color: "muted" });
    }
  };
}

// ---------- be the NAT router ----------
function natLab(lab) {
  const V = lab.narrow ? [900, 760] : [1600, 600]; let nat = new NatBox(), hold = false, row = el("div", "nat-choice"); lab.controls.appendChild(row);
  const show = function () {
    row.innerHTML = ""; lab.table(["inside", "outside"], nat.table.length ? nat.table.map(function (r) { return [r.inside, NAT_OUT + ":" + r.port]; }) : [["–", "–"]]); lab.touch(); if (!nat.todo) { const b = el("button", "gd-btn", "Start again"); b.type = "button"; b.onclick = function () { nat = new NatBox(); start(); }; row.appendChild(b); return; }
    nat.choices().sort(function (a, b) { return a === "drop" ? 1 : b === "drop" ? -1 : (nat.turn % 2 ? 1 : -1) * (a < b ? 1 : -1); }).forEach(function (c) { const b = el("button", "gd-btn", c === "drop" ? "Throw it away" : c); b.type = "button"; b.onclick = function () { if (hold) return; const r = nat.decide(c); lab.say(r.text, r.ok ? "happy" : "worried", r.ok ? "thumb" : "shrug"); if (r.ok) { if (nat.turn === 2) lab.done(0); if (nat.turn === 4) lab.done(1); if (r.drop) lab.done(2); hold = true; setTimeout(function () { hold = false; if (nat.todo) ask(); show(); }, 2300); } }; row.appendChild(b); });
  };
  const ask = function () { const p = nat.todo; lab.say(p.way === "out" ? "This packet wants to go out to the Internet. Which sender do you write on it?" : "A packet comes from outside. Look at its port. Who gets it?"); }, start = function () { ask(); show(); }; start();
  return {
    view: V,
    missions: [["Two laptops go out, and both use port 3345. Write the right sender on both packets.", "Your public address, and a new port for each one. The port is what tells them apart."],
      ["The answers come back. Give each one to the right laptop.", "You only look at the port, and find it in the table."],
      ["Somebody from outside knocks at a port that nobody has opened.", "It is not in the table, so it is thrown away. That is why NAT also protects a little."]],
    draw: function (p) {
      const t = nat.todo, n = lab.narrow, y = n ? 250 : 210, X = n ? [110, 450, 790] : [180, 800, 1420]; p.line([[X[0] + 60, y - 90], [X[1] - 70, y - 10]], { color: "line", width: 6, plain: true }); p.line([[X[0] + 60, y + 90], [X[1] - 70, y + 10]], { color: "line", width: 6, plain: true }); p.line([[X[1] + 70, y], [X[2] - 60, y]], { color: "line", width: 6, plain: true });
      p.icon("laptop", X[0], y - 100, 92, {}); p.text("10.0.0.1", X[0], y - 34, { size: 25 }); p.icon("laptop", X[0], y + 90, 92, {}); p.text("10.0.0.2", X[0], y + 156, { size: 25 }); p.icon("router", X[1], y, 128, {}); p.text("you", X[1], y + 84, { size: 30, weight: 750, color: "accent" }); p.text(NAT_OUT, X[1], y + 120, { size: 25 }); p.icon("cloud", X[2], y, 128, {}); p.text("Internet", X[2], y + 84, { size: 28 });
      if (!t) { p.chip("all six packets are done", V[0] / 2, V[1] - 74, { kind: "ack", h: 60 }); return; } const w = n ? 820 : 1080, by = V[1] - (n ? 170 : 104); p.box(V[0] / 2 - w / 2, by - 56, w, 112, { fill: "soft", line: "accent", width: 4, radius: 16, plain: true }); p.text(t.way === "out" ? "goes out" : "comes in", V[0] / 2, by - 78, { size: 26, weight: 700, color: "accent" });
      p.text("from", V[0] / 2 - w * .26, by - 24, { size: 23, color: "muted" }); p.text(t.from, V[0] / 2 - w * .26, by + 16, { size: n ? 29 : 34, weight: 700 }); p.text("to", V[0] / 2 + w * .24, by - 24, { size: 23, color: "muted" }); p.text(t.to, V[0] / 2 + w * .24, by + 16, { size: n ? 29 : 34, weight: 700 });
    }
  };
}

// ---------- plan the addresses ----------
function planLab(lab) {
  const V = lab.narrow ? [900, 760] : [1600, 560], names = ["the left side", "the right side", "the cable"], colors = ["accent", "second", "warn"]; let needs = [50, 20, 1], pre = [27, 27, 27], first = true, plan; const set = [];
  const look = function () {
    plan = makePlan(needs, pre); const small = plan.nets.findIndex(function (n) { return !n.fits; }); if (plan.good) lab.done(0); if (plan.best) { lab.done(first ? 1 : 2); if (!first) lab.done(1); }
    if (!plan.inside) lab.say("That is more than the 256 addresses that you have. Take a smaller network somewhere.", "worried"); else if (small >= 0) lab.say("Too small: " + names[small] + " needs " + plan.nets[small].need + " addresses, and a /" + pre[small] + " has only " + plan.nets[small].room + ". The router needs one, too.", "worried"); else if (plan.best) lab.say("Perfect: everybody has a place, and nothing is wasted. " + (256 - plan.used) + " addresses are still free.", "happy", "cheer"); else lab.say("Everybody has a place. But can one of them be smaller?", "thinking"); lab.touch();
  };
  names.forEach(function (n, k) { const r = el("div", "lab-row plan-row"); r.appendChild(el("span", null, n)); lab.controls.appendChild(r); const was = lab.controls; lab.controls = r; set.push(lab.choice(n, [25, 26, 27, 28, 29, 30].map(function (p) { return [p, "/" + p]; }), pre[k], function (v) { pre[k] = +v; look(); })); lab.controls = was; });
  lab.button("Another exercise", function () { const pick = function (a, b) { return a + Math.floor(Math.random() * (b - a + 1)); }; first = false; needs = [pick(32, 110), pick(6, 29), 1]; pre = [27, 27, 27]; set.forEach(function (s) { s(27); }); look(); lab.say("Now " + needs[0] + " PCs on the left side, and " + needs[1] + " on the right side."); }); look(); lab.say("You have 192.168.5.0/24. The left side has 50 PCs, the right side has 20, and a cable connects the two routers. Choose three networks.");
  return {
    view: V,
    missions: [["Choose three prefixes, so that everybody has a place.", "Count the router, too, and take away the first and the last address."],
      ["Now without wasting anything: the smallest network that fits, every time.", "For 50 PCs a /26, for 20 a /27, and for the cable a /30."],
      ["Press \"Another exercise\", and solve that one in the same way.", "The largest first, and always the next power of two: 4, 8, 16, 32, 64, 128."]],
    draw: function (p) {
      const n = lab.narrow, x0 = 40, w = V[0] - 80, y = 96, h = 110; p.text("192.168.5.0/24: 256 addresses", V[0] / 2, 44, { size: 30, weight: 750 }); p.box(x0, y, w, h, { fill: "panel", line: "line", width: 3, radius: 10, plain: true });
      plan.nets.forEach(function (q, k) { const a = x0 + w * Math.min(256, q.from) / 256, b = w * Math.min(q.size, Math.max(0, 256 - q.from)) / 256; if (b > 0) { p.box(a, y, b, h, { fill: colors[k], line: "bg0", width: 3, radius: 8, plain: true }); const full = b * Math.min(1, q.need / q.size); p.box(a, y + h - 16, full, 16, { fill: "text", line: null, width: 0, radius: 4, plain: true }); if (b > 70) p.text("." + q.from, a + b / 2, y + h / 2 - 6, { size: 28, weight: 750, color: "on" }); } });
      plan.nets.forEach(function (q, k) {
        const by = n ? 290 + k * 152 : 280, bw = n ? 820 : 490, bx = n ? 40 : 40 + k * 515, bh = n ? 134 : 230; p.box(bx, by - 26, bw, bh, { fill: "panel", line: q.fits ? colors[k] : "bad", width: 4, radius: 16, plain: true }); p.text(names[k] + ": " + (k === 2 ? "2 routers" : needs[k] + " PCs and a router"), bx + 24, by + 8, { size: 27, weight: 750, align: "left", max: bw - 48 });
        p.text("192.168.5." + (q.from > 255 ? "?" : q.from) + "/" + q.prefix, bx + 24, by + (n ? 48 : 66), { size: 31, weight: 700, align: "left", color: colors[k] }); p.text(q.from > 255 ? "no place left" : "." + (q.from + 1) + " to ." + Math.min(254, q.from + q.size - 2), n ? bx + bw - 24 : bx + 24, by + (n ? 48 : 112), { size: 26, align: n ? "right" : "left" }); p.text("needs " + q.need + ", has " + q.room, bx + 24, by + (n ? 86 : 158), { size: 26, weight: 700, align: "left", color: q.fits ? "good" : "bad" });
      });
    }
  };
}

LABS.plan = { title: "Plan the addresses", about: "256 addresses, three networks. Who gets how much, so that everybody has a place and nothing is wasted?", topics: ["lab_addressing", "packet_tracer_simulation", "lab_exam_plan"], make: planLab };
LABS["switch"] = { title: "Be the switch", about: "Frames arrive, and you decide: one port, or all of them? The table learns with you.", topics: ["switches", "packet_tracer_vlans", "packet_tracer_stp", "mac_and_arp"], make: switchLab };
LABS.nat = { title: "Be the NAT router", about: "Two laptops, one public address. Write the right sender on every packet, and give the answers back.", topics: ["nat", "packet_tracer_nat"], make: natLab };
