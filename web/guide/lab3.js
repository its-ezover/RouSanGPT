// "Try it yourself" for the information security lab: rights of a file, a text that is too long, a name in a
// sentence, two machines at the same time, and a picture in three modes. The rules are in infosim.js.
"use strict";

// ---------- who may open the file? ----------
function rightsLab(lab) {
  const V = lab.narrow ? [900, 640] : [1600, 560], people = [["Sara", { owner: true, group: true }, "the owner"], ["Omar", { group: true }, "in the group team"], ["Huda", {}, "somebody else"]]; let mode = 0o644;
  const box = el("div", "rights"), cmd = el("p", "rights-cmd"); lab.facts.appendChild(box); lab.facts.appendChild(cmd);
  const show = function () {
    box.innerHTML = ""; [["owner", 6], ["group", 3], ["others", 0]].forEach(function (g) { const row = el("div", "rights-row"); row.appendChild(el("b", null, g[0])); [["r", 4, "read"], ["w", 2, "write"], ["x", 1, "run"]].forEach(function (x) { const b = el("button", "gd-btn", x[2]); b.type = "button"; b.setAttribute("aria-pressed", String(!!(mode >> g[1] & x[1]))); b.onclick = function () { mode ^= x[1] << g[1]; show(); look(); }; row.appendChild(b); }); row.appendChild(el("span", null, "= " + (mode >> g[1] & 7))); box.appendChild(row); });
    cmd.innerHTML = ""; cmd.appendChild(el("code", null, "chmod " + mode.toString(8).padStart(3, "0") + " plan.txt")); cmd.appendChild(el("code", null, "-" + letters(mode) + "  sara  team  plan.txt")); lab.touch();
  };
  const look = function () {
    const may = function (k, w) { return mayI(mode, people[k][1], w); };
    if (mode === 0o640) { lab.done(0); lab.say("Exactly: 640. Sara reads and writes, the team reads, and the others see nothing.", "happy", "cheer"); }
    else if (!may(0, "r") && may(1, "r")) { lab.done(1); lab.say("Sara owns the file, but she can't read it! Linux asks: are you the owner? Yes. And then it doesn't ask any further.", "surprised"); }
    else if (mode === 0o711) { lab.done(2); lab.say("That is what a web server often needs: others may go through the folder, but not see the list.", "happy"); }
    else if (may(2, "w")) lab.say("Careful: now everybody may change the plan, also people you don't know.", "worried"); else if (may(2, "r")) lab.say("Everybody on this computer can read the plan. Is that what you want?"); else lab.say("Huda can't do anything with it. And the others?");
  };
  show(); lab.say("This file belongs to Sara and to the group team. Press the rights, and look who may do what.");
  return {
    view: V,
    missions: [["Sara may read and write, the team may only read, and nobody else gets anything.", "That is 640: 4 and 2 for the owner, 4 for the group, and nothing for the others."],
      ["Take \"read\" away from the owner, but leave it for the group. Can Sara still read? She is in the group, too.", "No. The first yes decides, and she is the owner. The rights don't add up."],
      ["Now think of a folder. Sara may do everything, all others may only go in, without seeing the list. Set the number.", "711: for a folder, x means going in, and r means seeing the list."]],
    draw: function (p) {
      const w = V[0] / 3; people.forEach(function (q, k) {
        const x = w * (k + .5), as = whoAreYou(q[1]), y0 = lab.narrow ? 190 : 150; p.box(x - w * .45, 26, w * .9, V[1] - 52, { fill: "panel", line: "panelLine", radius: 20, plain: true }); p.text(q[0], x, 74, { size: 40, weight: 750 }); p.text(q[2], x, 116, { size: lab.narrow ? 22 : 26, color: "muted", max: w * .84 });
        [["r", "read"], ["w", "write"], ["x", "run"]].forEach(function (r, i) { const ok = mayI(mode, q[1], r[0]), y = y0 + 58 + i * (lab.narrow ? 92 : 78); p.text(r[1], x - w * .28, y, { size: 32, align: "left", color: ok ? "text" : "muted" }); if (ok) p.tick(x + w * .24, y, 19, 1, "good"); else p.cross(x + w * .24, y, 16, 1, "bad"); });
        p.text("Linux asks: " + as, x, V[1] - 60, { size: lab.narrow ? 23 : 26, weight: 700, color: "accent", max: w * .86 });
      });
    }
  };
}

// ---------- too long for the box ----------
function stackLab(lab) {
  const V = lab.narrow ? [900, 900] : [1600, 620], o = { canary: false, counts: false }; let text = "hello", r = copyText(text, o);
  const NAME = { box: "the box: 12 bytes", canary: "canary", pointer: "frame pointer", back: "return address" };
  const look = function () {
    r = copyText(text, o); const n = text.length;
    if (r.end === "fine" && !r.cut && n === 11) lab.done(0); if (r.end === "crash" && !o.canary && !o.counts) lab.done(1); if (r.end === "canary" && n > 11) lab.done(2);
    if (r.cut) lab.say("The copy counts. It takes 11 letters, puts a zero behind them, and leaves the rest away. Nothing breaks.", "happy"); else if (r.end === "fine") lab.say(n === 11 ? "Eleven letters and the zero at the end: exactly full. One more letter, and it runs over." : "It fits. A text always ends with a zero byte, so it needs one place more than it has letters.");
    else if (r.end === "canary") lab.say("*** stack smashing detected ***  The secret number has changed, so the program stops before it goes back.", "surprised"); else if (r.end === "luck") lab.say("Too long! The old frame pointer is damaged. The program may still go on for a while, and then it behaves strangely.", "worried"); else lab.say("Segmentation fault. The return address is overwritten, so the program jumps to a place that makes no sense.", "surprised", "ohno");
    lab.touch();
  };
  lab.field("The text", text, function (v) { text = v.slice(0, 40).replace(/[^\x20-\x7e]/g, "?"); look(); }, "wide");
  lab.choice("How is it copied?", [["0", "strcpy: just copy"], ["1", "a copy that counts"]], "0", function (v) { o.counts = v === "1"; look(); }); lab.choice("Canary", [["0", "no canary"], ["1", "with canary"]], "0", function (v) { o.canary = v === "1"; look(); }); look();
  return {
    view: V,
    missions: [["Without counting: what is the longest text that just fits into the box?", "Eleven letters. The twelfth place is for the zero at the end."],
      ["Make the text longer, letter by letter, until the return address changes.", "20 letters are enough: 12 bytes for the box, 8 for the frame pointer, and the zero already lands in the return address."],
      ["Turn on the canary, and try the same text again.", "The text must run over the secret number first. The program sees it, and stops itself."]],
    draw: function (p) {
      const per = lab.narrow ? 10 : 18, cw = (V[0] - 60) / per, ch = lab.narrow ? 92 : 104, top = 96, gap = lab.narrow ? 150 : 210; let last = null; const start = {};
      r.bytes.forEach(function (b, n) {
        const x = 30 + n % per * cw, y = top + Math.floor(n / per) * gap, hit = b.now !== null, bad = hit && b.part !== "box"; if (b.part !== last) { start[b.part] = 1; last = b.part; p.text(NAME[b.part], x + 4, y - 26, { size: lab.narrow ? 25 : 27, weight: 700, align: "left", color: b.part === "back" ? "good" : b.part === "canary" ? "warn" : "muted" }); }
        p.box(x + 3, y, cw - 6, ch, { fill: bad ? "bad" : hit ? "soft" : "panel", line: bad ? "bad" : b.part === "back" ? "good" : b.part === "canary" ? "warn" : b.part === "box" ? "accent" : "line", width: 3, radius: 8, plain: true }); p.text(hit ? b.now : b.part === "box" ? "·" : b.part === "canary" ? "?" : "", x + cw / 2, y + ch / 2, { size: hit && b.now.length > 1 ? 30 : 40, weight: 750, color: bad ? "#ffffff" : hit ? "accent" : "muted" });
      });
      const y = V[1] - 62; p.chip({ fine: r.cut ? "the text was cut" : "copied: " + text, luck: "the frame pointer is damaged", crash: "Segmentation fault", canary: "stack smashing detected: stopped" }[r.end], V[0] / 2, y, { kind: r.end === "fine" ? "ack" : "bad", h: 62 }); p.text(text.length + (text.length === 1 ? " letter" : " letters") + " + 1 zero byte", V[0] / 2, y + 50, { size: 24, color: "muted" });
    }
  };
}

// ---------- a name, or a command? ----------
function queryLab(lab) {
  const V = lab.narrow ? [900, 560] : [1600, 470]; let way = "glue", name = "Sara", r = askStaff(name, way); const line = el("p", "sql"), out = el("div", "lab-out"); lab.facts.appendChild(line); lab.facts.appendChild(out);
  const look = function () {
    r = askStaff(name, way); line.innerHTML = ""; r.sql.forEach(function (s) { line.appendChild(el("code", "sql-" + s[1], s[0])); }); out.innerHTML = ""; if (way === "gap") { const p = el("p"); p.appendChild(el("span", null, "and on its own:")); p.appendChild(el("code", "sql-data", name)); out.appendChild(p); }
    const odd = name.indexOf("'") >= 0; if (way === "glue" && !odd && r.rows.length) lab.done(0); if (way === "glue" && odd && r.error) lab.done(1); if (way === "gap" && /^\s*o'brien\s*$/i.test(name)) lab.done(2);
    if (r.error) lab.say("The text ended at the quotation mark. For the database, everything after it is a command now, and it doesn't understand it.", "surprised"); else if (way === "gap") lab.say(r.rows.length ? "Found! The quotation mark is only a letter here, because the sentence was finished before the name came." : "Nobody has this name. And whatever you write, the sentence never changes.", r.rows.length ? "happy" : "calm"); else lab.say(r.rows.length ? "The name stands between two quotation marks, so the database knows: this is only a text." : "Nobody has this name.");
    lab.touch();
  };
  lab.field("Who are you looking for?", name, function (v) { name = v.slice(0, 40); look(); }, "wide"); lab.choice("How is the sentence built?", [["glue", "glue the name in"], ["gap", "leave a gap: ?"]], way, function (v) { way = v; look(); }); look();
  return {
    view: V,
    missions: [["Look for Omar. Where does his name stand in the sentence?", "Between two quotation marks. So the database knows where the text begins and where it ends."],
      ["Now look for O'Brien. He really works here, in room 204.", "His name ends the text too early, and the page breaks. The rest is read as a command: that is the whole hole."],
      ["Change the page: leave a gap in the sentence. Then look for O'Brien again.", "The sentence is finished first, and the name comes on its own. So a name can never become a command."]],
    draw: function (p) {
      const n = lab.narrow, y = V[1] * .34, bx = n ? 220 : 280, X = [V[0] * (n ? .15 : .12), V[0] * .5, V[0] * (n ? .85 : .88)]; [["you", "type a name"], ["the web page", way === "glue" ? "glues it in" : "leaves a gap"], ["the database", "table: staff"]].forEach(function (b, k) { p.box(X[k] - bx / 2, y - 62, bx, 124, { fill: k === 1 ? "soft" : "panel", line: k === 1 ? "accent" : "panelLine", width: 3, radius: 18, plain: true }); p.text(b[0], X[k], y - 16, { size: n ? 30 : 34, weight: 750 }); p.text(b[1], X[k], y + 26, { size: n ? 22 : 25, color: "muted" }); });
      p.line([[X[0] + bx / 2 + 6, y], [X[1] - bx / 2 - 6, y]], { color: "accent", width: 5, arrow: true }); p.line([[X[1] + bx / 2 + 6, y], [X[2] - bx / 2 - 6, y]], { color: r.error ? "bad" : "accent", width: 5, arrow: true });
      p.chip(r.error ? "ERROR: syntax error" : r.rows.length ? r.rows[0][0] + ": room " + r.rows[0][1] : "nobody found", V[0] / 2, V[1] * .8, { kind: r.error ? "bad" : r.rows.length ? "ack" : "", h: 66 });
    }
  };
}

// ---------- two machines at the same time ----------
function raceLab(lab) {
  const V = lab.narrow ? [900, 700] : [1600, 620]; let sim = new BankSim(false), lock = false, ba, bb; const seen = new Set();
  const label = function () { [ba, bb].forEach(function (b, k) { b.textContent = "Machine " + (k + 1) + ": " + ["look", "pay and write", "finished"][Math.min(2, sim.at[k])]; b.disabled = !sim.can(k); }); };
  const fresh = function () { sim = new BankSim(lock); label(); lab.say(lock ? "Now only one machine may work at a time. Try to make a mistake." : "The account has 100. Both machines want to pay out 100. You decide who does the next step."); };
  const go = function (k) {
    const e = sim.step(k); if (!e) return; label(); if (e.what === "look") lab.say("Machine " + (k + 1) + " looks: there are " + e.n + ". But it hasn't paid yet.", "thinking"); else if (e.what === "pay") lab.say("Machine " + (k + 1) + " pays 100, and writes: " + e.n + ".", "calm"); else lab.say("Machine " + (k + 1) + " has seen 0, so it pays nothing.", "calm");
    if (!sim.over) return; if (!lock) seen.add(sim.log.map(function (x) { return x.who; }).join("")); if (sim.lost) { lab.done(0); lab.say("Both are finished: 200 were paid, and only 100 were there. The bank has lost 100.", "surprised", "ohno"); } else if (lock) { lab.done(2); lab.say("The second machine had to wait, and then it saw 0. No order can go wrong now.", "happy", "cheer"); } else lab.say("This time it went well: one machine was finished before the other one looked.", "happy"); if (seen.size >= 6) lab.done(1);
  };
  ba = lab.button("", function () { go(0); }, "main"); bb = lab.button("", function () { go(1); }, "main"); lab.button("Start again", fresh); lab.choice("Protection", [["0", "no lock"], ["1", "with a lock"]], "0", function (v) { lock = v === "1"; fresh(); }); fresh();
  return {
    view: V,
    missions: [["Make the bank lose 100. In which order must the steps come?", "Both machines must look before one of them writes. Then both see the 100."],
      ["Find all six orders of the four steps. How many of them go wrong?", "Four of six! Only when one machine is completely finished before the other looks, it goes well."],
      ["Turn on the lock, and play until both machines are finished.", "Look and pay have become one step. That is called atomic, and there is no gap any more."]],
    draw: function (p) {
      const n = lab.narrow, X = [V[0] * .18, V[0] * .82], y = 120; p.box(V[0] / 2 - 130, 40, 260, 150, { fill: "soft", line: sim.lost ? "bad" : "accent", width: 4, radius: 18, plain: true }); p.text("account", V[0] / 2, 78, { size: 28, color: "muted" }); p.text(String(sim.account), V[0] / 2, 138, { size: 62, weight: 800 });
      [0, 1].forEach(function (k) { p.box(X[k] - 130, 40, 260, 150, { fill: "panel", line: "panelLine", width: 3, radius: 18, plain: true }); p.text("machine " + (k + 1), X[k], 82, { size: 32, weight: 750 }); p.text(sim.saw[k] === null ? "has not looked" : "has seen " + sim.saw[k], X[k], 130, { size: 26, color: sim.saw[k] === null ? "muted" : "accent" }); if (lock && sim.at[k] === 0 && sim.at[1 - k] === 1) p.text("must wait", X[k], 166, { size: 24, weight: 700, color: "warn" }); });
      const top = 240, h = (V[1] - top - 110) / 4; for (let i = 0; i < 4; i++) { const e = sim.log[i], yy = top + h * (i + .5); p.text(String(i + 1), V[0] / 2, yy, { size: 26, color: "muted" }); p.line([[V[0] / 2 - 40, yy], [40, yy]], { color: "line", width: 2, plain: true }); p.line([[V[0] / 2 + 40, yy], [V[0] - 40, yy]], { color: "line", width: 2, plain: true }); if (e) p.chip({ look: "looks: " + e.n, pay: "pays 100, writes " + e.n, refuse: "pays nothing" }[e.what], X[e.who] + (e.who ? -1 : 1) * (n ? 40 : 60), yy, { kind: e.what === "pay" ? "ack" : "", h: Math.min(58, h - 10) }); }
      p.text("paid: " + sim.paid + (lock ? "" : "     orders found: " + seen.size + " of 6"), V[0] / 2, V[1] - 44, { size: 28, weight: 700, color: sim.lost ? "bad" : "text" });
    }
  };
}

// ---------- one picture, three modes ----------
function modeLab(lab) {
  const V = lab.narrow ? [900, 1220] : [1600, 560], plain = allPoints(), names = { ecb: "ECB", cbc: "CBC", ctr: "CTR" }; let mode = "ecb", broken = -1, secret, back; const tried = new Set(), W2 = 48, H2 = 32;
  const make = function () { secret = toyMode(plain, mode, false); if (broken >= 0) secret[broken] ^= 1; back = toyMode(secret, mode, true); };
  const look = function () {
    make(); if (broken < 0) { if (mode === "ecb") { lab.done(0); lab.say("The picture is encrypted, but you still see where it is. Equal blocks give equal results.", "surprised"); } else { lab.done(1); lab.say("With " + names[mode] + ", every block looks different, even in the empty corners. Nothing can be seen.", "happy"); } return; }
    const wrong = back.reduce(function (a, v, i) { return a + (v !== plain[i] ? 1 : 0); }, 0); tried.add(mode); if (tried.size === 3) lab.done(2); lab.say(mode === "ecb" ? "One broken point destroys its whole block: " + wrong + " points of the picture are wrong." : mode === "cbc" ? "One broken point destroys its block, and exactly one point in the next one: " + wrong + " are wrong." : "One broken point, and only this one point is wrong. CTR is a stream.", "thinking"); lab.touch();
  };
  lab.choice("Mode", [["ecb", "ECB"], ["cbc", "CBC"], ["ctr", "CTR"]], mode, function (v) { mode = v; look(); }); lab.button("Break one point", function () { broken = 11 * W2 + 21; look(); }); lab.button("Repair it", function () { broken = -1; look(); }); make(); lab.say("Left the picture, in the middle encrypted, on the right decrypted again. Can you still see something in the middle?");
  const place = function (k) { const s = lab.narrow ? 340 : 480; return lab.narrow ? [(V[0] - s * 1.5) / 2, 56 + k * 396, s * 1.5] : [30 + k * 520, 110, s]; };
  return {
    view: V,
    missions: [["Look at ECB. What can somebody see who has no key?", "The outline of the picture. ECB must not be used for anything that is longer than one block."],
      ["Take CBC or CTR. Is there still something to see?", "No. The same block looks different at every place."],
      ["Press \"Break one point\", and compare all three modes on the right side.", "ECB: one block. CBC: one block and one point. CTR: only this point. That is error propagation."]],
    tap: function (x, y) { const b = place(1), d = b[2] / W2, i = Math.floor((x - b[0]) / d), j = Math.floor((y - b[1]) / d); if (i >= 0 && j >= 0 && i < W2 && j < H2) { broken = j * W2 + i; look(); } },
    draw: function (p) {
      const paint = ["panel", "soft", "accent", "text"]; [["the picture", plain], ["encrypted: " + names[mode], secret], ["decrypted again", back]].forEach(function (q, k) {
        const b = place(k), d = b[2] / W2; p.text(q[0], b[0] + b[2] / 2, b[1] - 30, { size: 30, weight: 700, color: k === 1 ? "accent" : "text" }); p.c.save(); q[1].forEach(function (v, i) { p.c.fillStyle = p.color(k === 2 && v !== plain[i] ? "bad" : paint[v]); p.c.fillRect(b[0] + i % W2 * d, b[1] + Math.floor(i / W2) * d, d + .5, d + .5); }); p.c.restore();
        p.box(b[0], b[1], b[2], d * H2, { fill: null, line: "line", width: 3, radius: 2, plain: true }); if (broken >= 0 && k === 1) p.box(b[0] + broken % W2 * d - 5, b[1] + Math.floor(broken / W2) * d - 5, d + 10, d + 10, { fill: null, line: "bad", width: 5, radius: 4, plain: true });
      });
      if (!lab.narrow) p.text("A small toy cipher with blocks of 4 points: it shows the modes, and protects nothing.", V[0] / 2, V[1] - 52, { size: 24, color: "muted" });
    }
  };
}

LABS.rights = { title: "Who may open the file?", about: "One file, three people, nine switches. Set the rights, and see who may do what.", topics: ["linux_permissions", "linux_basics", "access_control"], make: rightsLab };
LABS.modes = { title: "One picture, three modes", about: "Encrypt a picture with ECB, CBC and CTR, break one point, and see what happens.", topics: ["openssl_modes", "ecb_cbc", "ctr_mode"], make: modeLab };
LABS.stack = { title: "Too long for the box", about: "Type a text into a box of 12 bytes, and watch where the letters go when it doesn't fit.", topics: ["buffer_overflow", "stack_frame", "stack_protections"], make: stackLab };
LABS.race = { title: "Rob the bank by accident", about: "Two machines, one account, four steps. You choose the order. When does the money disappear?", topics: ["race_conditions"], make: raceLab };
LABS.query = { title: "A name, or a command?", about: "Look for people in a small database, and see the sentence that the web page builds.", topics: ["sql_injection", "xss_lab", "shellshock"], make: queryLab };
