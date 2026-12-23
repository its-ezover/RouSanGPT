// The hands-on labs: a small Wireshark, two Cisco routers with a real command line, and a firewall. The rules are in
// netsim.js, the packets in capture.js (made by art/make_capture.py), and the frame of a lab in lab.js.
"use strict";

// ---------- look into a capture ----------
function captureLab(lab) {
  lab.canvas.style.display = "none"; const box = el("div", "cap"), bar = el("form", "cap-bar"), input = el("input"), go = el("button", "gd-btn main", "Apply"), none = el("button", "gd-btn", "Clear"), why = el("p", "cap-why"), list = el("div", "cap-list"), table = el("table"), body = el("tbody"), more = el("div", "cap-more"), tree = el("div", "cap-tree"), bytes = el("pre", "cap-bytes"); let shown = CAPTURE, now = null, test = null;
  input.type = "text"; input.placeholder = "Apply a display filter … for example: dns"; input.autocomplete = "off"; input.spellcheck = false; input.setAttribute("autocapitalize", "none"); input.setAttribute("aria-label", "Display filter"); go.type = "submit"; none.type = "button"; bar.appendChild(input); bar.appendChild(go); bar.appendChild(none); box.appendChild(bar); box.appendChild(why);
  const chips = el("div", "cap-chips"); ["dns", "http", "arp", "tcp.flags.syn == 1", "ip.addr == 198.51.100.7", "tls.handshake.type == 1", "tcp.analysis.retransmission"].forEach(function (f) { const b = el("button", null, f); b.type = "button"; b.onclick = function () { input.value = f; check(); apply(); }; chips.appendChild(b); }); box.appendChild(chips);
  const head = el("tr"); ["No.", "Time", "Source", "Destination", "Protocol", "Length", "Info"].forEach(function (h) { head.appendChild(el("th", null, h)); }); const th = el("thead"); th.appendChild(head); table.appendChild(th); table.appendChild(body); list.appendChild(table); box.appendChild(list); more.appendChild(tree); more.appendChild(bytes); box.appendChild(more);
  const file = el("a", "gd-btn cap-file", "⬇ This file for the real Wireshark"); file.href = SITE ? "first-capture.pcap" : "/static/guide/first-capture.pcap"; file.download = "first-capture.pcap"; box.appendChild(file); lab.facts.appendChild(box);
  const check = function () { test = packetFilter(input.value.trim(), CAPTURE); input.className = !input.value.trim() ? "" : test.ok ? "ok" : "bad"; why.textContent = test.ok || !input.value.trim() ? "" : test.why; return test; };
  const apply = function () { if (!check().ok) { lab.say("Red means: Wireshark doesn't understand it yet. " + test.why + ".", "worried"); return; } shown = CAPTURE.filter(test.test); draw(); lab.say(input.value.trim() ? shown.length + (shown.length === 1 ? " packet fits" : " packets fit") + ". The others are only hidden." : "All " + shown.length + " packets of a short visit to two web pages.", "calm"); };
  const kind = function (p) { return /Retransmission/.test(p[6]) ? "again" : /^TLS/.test(p[4]) ? "tls" : p[4].toLowerCase(); };
  const draw = function () { body.innerHTML = ""; shown.forEach(function (p) { const tr = el("tr", kind(p) + (p === now ? " on" : "")); tr.tabIndex = 0; [p[0], p[1].toFixed(3), p[2], p[3], p[4], p[5], p[6]].forEach(function (x) { tr.appendChild(el("td", null, String(x))); }); tr.onclick = function () { open(p); }; tr.onkeydown = function (e) { if (e.key === "Enter") open(p); }; body.appendChild(tr); }); };
  const hex = function (from, size) {                        // the bytes: 16 in a line (8 on a phone), and what they are as text
    const row = lab.narrow ? 8 : 16, all = now[7].replace(/\s/g, "").match(/../g) || []; bytes.innerHTML = "";
    for (let r = 0; r < all.length; r += row) { const line = el("div"); line.appendChild(el("i", null, r.toString(16).padStart(4, "0") + "  ")); const part = all.slice(r, r + row); part.forEach(function (h, i) { const k = r + i, on = size && k >= from && k < from + size; line.appendChild(el("span", on ? "on" : null, h)); line.appendChild(document.createTextNode(i === 7 && row > 8 ? "  " : " ")); }); line.appendChild(document.createTextNode("   ".repeat(row - part.length) + (part.length < 8 && row > 8 ? " " : "") + " ")); part.forEach(function (h, i) { const c = parseInt(h, 16), k = r + i, on = size && k >= from && k < from + size; line.appendChild(el("span", on ? "on" : null, c > 31 && c < 127 ? String.fromCharCode(c) : ".")); }); bytes.appendChild(line); }
    const first = bytes.querySelector(".on"); if (first) bytes.scrollTop = first.parentNode.offsetTop - 40;
  };
  const open = function (p) {
    now = p; draw(); tree.innerHTML = ""; const last = p[8].length - 1;
    p[8].forEach(function (l, i) { const d = el("details"), s = el("summary", null, l[1]); d.appendChild(s); d.open = i === last && l[0] !== "frame" || /form|http|dns/.test(l[0]); s.onclick = function () { hex(l[2], l[3]); }; l[4].forEach(function (f) { if (f[5]) return; const b = el("button", null, f[1]); b.type = "button"; b.title = "Its name for a filter: " + f[0]; b.onclick = function () { hex(f[3], f[4]); why.textContent = "This field is called " + f[0]; }; d.appendChild(b); }); tree.appendChild(d); }); hex(0, 0); more.classList.add("on");
    lab.say({ 1: "DHCP Discover. The computer has no address yet, so it writes 0.0.0.0.", 5: "ARP: who has 192.168.1.1? The question goes to everybody.", 8: "The DNS answer. Look at the bottom of its lines: shop.example is 198.51.100.7.", 9: "The first SYN. Here the connection begins.", 12: "The browser asks for the page. You can read every word.", 16: "A login over HTTP. Look at the form: user=sara, and her password, for everybody to read.", 17: "The same bytes as in packet 16, sent again after 250 milliseconds. No ACK had come back.", 28: "The Client Hello of TLS. The name of the server is still readable: bank.example.", 35: "Encrypted. You see that something is sent, but not what." }[p[0]] || "Packet " + p[0] + ": " + p[6], p[0] === 16 ? "surprised" : "thinking");
    if (p[0] === 8) lab.done(0); if (p[0] === 16) lab.done(1); if (p[0] === 17) lab.done(2);
  };
  bar.onsubmit = function (e) { e.preventDefault(); apply(); }; input.oninput = check; none.onclick = function () { input.value = ""; check(); apply(); }; draw(); lab.say("Here is a short visit to two web pages: 39 packets. Click on one, or write a filter.");
  return { view: [1600, 100], draw: function () {},
    missions: [["Filter for dns, and click on the answer. Which address does shop.example have?", "198.51.100.7. Question and answer have the same transaction ID, so they belong together."],
      ["Sara logs in at shop.example. Find her password.", "blue-camel-42. It was sent over HTTP, so everybody on the way could read it. With HTTPS, you only see Application Data."],
      ["One packet was sent two times. Find it.", "Packet 17 has the same sequence number as packet 16. No ACK came back, so TCP sent it again."]] };
}

// ---------- two routers, and a real command line ----------
const NET_HELP = {
  PC1: ["ipconfig 192.168.1.10 255.255.255.0 192.168.1.1", "ping 192.168.1.1", "ping 192.168.2.10", "tracert 192.168.2.10"], PC2: ["ipconfig 192.168.2.10 255.255.255.0 192.168.2.1", "ping 192.168.2.1", "ping 192.168.1.10"],
  R1: ["enable", "configure terminal", "hostname R1", "interface g0/0", "ip address 192.168.1.1 255.255.255.0", "no shutdown", "interface s0/0/0", "ip address 10.0.0.1 255.255.255.252", "clock rate 64000", "no shutdown", "exit", "ip route 192.168.2.0 255.255.255.0 10.0.0.2", "end", "show ip interface brief", "show ip route"],
  R2: ["enable", "configure terminal", "hostname R2", "interface g0/0", "ip address 192.168.2.1 255.255.255.0", "no shutdown", "interface s0/0/0", "ip address 10.0.0.2 255.255.255.252", "no shutdown", "exit", "ip route 192.168.1.0 255.255.255.0 10.0.0.1", "end", "show ip interface brief", "show ip route"]
};
function netLab(lab) {
  const V = lab.narrow ? [900, 420] : [1600, 372], sim = new NetSim(), place = { PC1: .09, R1: .36, R2: .64, PC2: .91 }, X = function (d) { return place[d] * V[0]; }, Y = lab.narrow ? 193 : 150; let at = "R1", logs = {}, trip = null, broken = false, used = {}, past = [], back = 0;
  const pick = lab.choice("Device", [["PC1", "PC1"], ["R1", "Router R1"], ["R2", "Router R2"], ["PC2", "PC2"]], at, function (d) { show(d); });
  lab.button("Ping PC1 → PC2", function () { const ip = sim.pcs.PC2.ip || "192.168.2.10"; show("PC1"); pick("PC1"); run("ping " + ip); }, "main"); lab.button("Empty network", function () { start(false); }); lab.button("Broken network", function () { start(true); });
  const t = el("div", "cli"), out = el("pre"), f = el("form"), p = el("span", "p"), i = el("input"), send = el("button", "gd-btn", "↵"), help = el("div", "cli-help"); i.type = "text"; i.autocomplete = "off"; i.spellcheck = false; i.setAttribute("autocapitalize", "none"); i.setAttribute("aria-label", "Command"); send.type = "submit"; send.setAttribute("aria-label", "Enter"); f.appendChild(p); f.appendChild(i); f.appendChild(send); t.appendChild(out); t.appendChild(f); lab.facts.appendChild(help); lab.facts.appendChild(t); t.onclick = function () { if (!String(getSelection())) i.focus({ preventScroll: true }); };
  const print = function (d, text, cls) { logs[d] = (logs[d] || []).concat([[text, cls]]).slice(-160); };
  const show = function (d) { at = d; out.innerHTML = ""; (logs[d] || []).forEach(function (l) { out.appendChild(el("div", l[1] || null, l[0] || " ")); }); p.textContent = sim.prompt(d) + " "; out.scrollTop = 1e6; hints(); lab.touch(); };
  const hints = function () {                                 // what one could write here: one press, and it is typed
    help.innerHTML = ""; if (broken) { ["show ip interface brief", "show ip route", "show running-config"].forEach(function (c) { if (sim.pcs[at]) return; chip(c); }); if (sim.pcs[at]) ["ipconfig", "ping 192.168.1.1", "ping 192.168.2.1", "ping 192.168.2.10"].forEach(chip); return; } const done = used[at] || 0; NET_HELP[at].forEach(function (c, k) { chip(c, k < done ? "old" : k === done ? "next" : "", k); }); const next = help.querySelector(".next"); help.scrollLeft = next ? Math.max(0, next.offsetLeft - help.offsetLeft - 20) : 0;
  };
  const chip = function (c, cls, k) { const b = el("button", typeof cls === "string" ? cls : "", c); b.type = "button"; b.onclick = function () { run(c); }; help.appendChild(b); };
  const run = function (line) {
    const d = at, was = sim.prompt(d), said = sim.exec(d, line), k = NET_HELP[d].indexOf(line.trim()), n = used[d] || 0, next = NET_HELP[d].indexOf(line.trim(), n); print(d, was + " " + line, "cmd"); said.forEach(function (l) { print(d, l, /^%(?!LINK|LINEPROTO)|timed out|unreachable|^\.\.\.\.\./.test(l) ? "bad" : /^Reply from .*TTL|^!!!!!/.test(l) ? "good" : null); }); if (k >= 0) used[d] = Math.max(n, next >= 0 && next - n < 3 ? next + 1 : n); if (line.trim()) past.push(line); back = past.length; show(d);
    if (/^(ping|tracert)\s/i.test(line.trim()) && sim.last) { trip = { r: sim.last, t: 0, from: d, to: line.trim().split(/\s+/)[1] }; const r = sim.last; lab.say(r.ok ? "It works: there, and back again." : r.why, r.ok ? "happy" : "worried", r.ok ? "cheer" : null); if (r.ok) { if (d === "PC1" && trip.to === sim.routers.R1.ports["g0/0"].ip && !broken) lab.done(0); if (r.there[0].slice(0, 2) === "PC" && r.there[r.there.length - 1].slice(0, 2) === "PC") { if (broken) { lab.done(2); lab.say("You found it! " + sim.learned, "happy", "cheer"); broken = false; hints(); } else lab.done(1); } } }
    else if (said.length && /^% ?(Invalid|Incomplete|Ambiguous)/.test(said[0])) lab.say(/Invalid/.test(said[0]) ? "The router doesn't know this here. Look at the end of the line: are you in the right mode? A question mark shows what is possible." : "Something is missing at the end of this line. A question mark shows what can follow.", "worried");
    else if (/no shut/.test(line) && !sim.pcs[d]) lab.say(sim.up(d, sim.routers[d].at) ? "The port is up." : sim.routers[d].at === "s0/0/0" ? "The serial line needs both ends, and a clock rate on R1." : "Nothing is plugged in here.", "calm"); else if (/^ip route/.test(line) && !said.length) lab.say("Now this router knows a way. And the other one, for the way back?", "thinking");
  };
  f.onsubmit = function (e) { e.preventDefault(); const v = i.value; i.value = ""; if (v.trim()) run(v); else { print(at, sim.prompt(at), "cmd"); show(at); } };
  i.onkeydown = function (e) { if (e.key === "ArrowUp" || e.key === "ArrowDown") { back = Math.max(0, Math.min(past.length, back + (e.key === "ArrowUp" ? -1 : 1))); i.value = past[back] || ""; e.preventDefault(); } else if (e.key === "Tab" && !sim.pcs[at]) { const w = i.value.split(/\s+/), all = sim.help(sim.routers[at], w.slice(0, -1).join(" ")).map(function (x) { return x.trim(); }).filter(function (x) { return /^[a-z]/.test(x) && x.startsWith((w[w.length - 1] || "").toLowerCase()); }); if (all.length === 1) { w[w.length - 1] = all[0]; i.value = w.join(" ") + " "; } e.preventDefault(); } };
  const start = function (bad) { broken = bad; logs = {}; used = {}; trip = null; if (bad) { sim.broken(); ["R1", "R2"].forEach(function (r) { sim.routers[r].mode = "enable"; }); lab.say("Somebody made one mistake in this network. Press Ping, read the answer, and find it.", "surprised"); at = "PC1"; } else { sim.empty(); lab.say("Two PCs, two routers, and nothing is configured. Begin with R1 and PC1. You can type, or press the commands below.", "calm"); at = "R1"; } pick(at); show(at); }; start(false);
  return {
    view: V,
    missions: [["Give PC1 and the port g0/0 of R1 their addresses, and turn the port on. Then ping 192.168.1.1 from PC1.", "That is the gateway of PC1. Every port of a router is off, until you write no shutdown."],
      ["Now R2 and PC2, the serial line, and the routes. Then ping PC2 from PC1.", "Both routers need a route: one for the way there, and one for the way back."],
      ["Press Broken network. Find the mistake, and repair it.", "You followed one ping, step by step. That is how every fault is found."]],
    tick: function (dt) { if (!trip) return false; trip.t += dt * 1.5; if (trip.t > trip.r.there.length + trip.r.home.length + 1.2) { trip = null; return true; } return true; },
    draw: function (q) {
      const link = function (a, b, up, label) { const x = X(a) + 74, y = X(b) - 74; q.line([[x, Y], [y, Y]], { color: up ? "good" : "line", width: up ? 7 : 5, dash: up ? null : [14, 12], plain: true }); if (label) q.text(label, (x + y) / 2, Y - 26, { size: 24, color: "muted" }); };
      link("PC1", "R1", sim.up("R1", "g0/0")); link("R1", "R2", sim.up("R1", "s0/0/0"), lab.narrow ? "" : "serial"); link("R2", "PC2", sim.up("R2", "g0/0"));
      ["PC1", "R1", "R2", "PC2"].forEach(function (d) {
        const x = X(d), on = d === at; if (on) q.box(x - 88, Y - 82, 176, 164, { fill: "soft", line: "accent", width: 4, radius: 18, plain: true }); q.icon(sim.pcs[d] ? "laptop" : "router", x, Y, 104, {}); q.text(d, x, Y + 108, { size: 32, weight: 750 }); const small = lab.narrow ? 21 : 26;
        if (sim.pcs[d]) q.text(sim.pcs[d].ip || "no address", x, Y + 148, { size: small, color: sim.pcs[d].ip ? "text" : "muted" }); else { const P = sim.routers[d].ports; q.text("g0/0  " + (P["g0/0"].ip || "–"), x, Y + 148, { size: small, color: sim.up(d, "g0/0") ? "text" : "muted" }); q.text("s0/0/0  " + (P["s0/0/0"].ip || "–"), x, Y + 182, { size: small, color: sim.up(d, "s0/0/0") ? "text" : "muted" }); }
      });
      if (trip) { const go = trip.r.there, all = go.concat(trip.r.home.slice(1)), k = Math.min(Math.floor(trip.t), all.length - 1), n = Math.min(k + 1, all.length - 1), a = ease(Math.min(1, trip.t - k)), x = X(all[k]) + (X(all[n]) - X(all[k])) * (k === n ? 0 : a), end = trip.t >= all.length - 1; if (end && !trip.r.ok) { q.chip("✕ " + (trip.r.home.length ? "the way back" : "here"), x, Y - (lab.narrow ? 122 : 114), { kind: "bad", h: 58 }); } else q.chip(trip.t < go.length - 1 ? "ping" : "reply", x, Y - (lab.narrow ? 122 : 114), { kind: trip.t < go.length - 1 ? "" : "ack", h: 54 }); }
    }
  };
}

// ---------- a firewall: which rule decides? ----------
function wallLab(lab) {
  const V = lab.narrow ? [900, 620] : [1600, 560], rules = [{ id: "lo", on: true }, { id: "ssh", on: true }, { id: "port", on: false }, { id: "state", on: false }, { id: "all", on: true }], box = el("ol", "fw"); lab.facts.appendChild(box);
  const list = function () {
    box.innerHTML = ""; rules.forEach(function (r, k) { const R = FW_RULES[r.id], li = el("li", r.on ? "" : "off"), b = el("input"), l = el("label"); b.type = "checkbox"; b.checked = r.on; b.onchange = function () { r.on = b.checked; list(); look(); }; const c = el("code", null, "iptables -A INPUT " + (r.id === "all" ? "" : R[0] + " ") + "-j "); c.appendChild(el("b", R[1] === "DROP" ? "bad" : "good", R[1])); l.appendChild(b); l.appendChild(c); li.appendChild(l); [["↑", -1], ["↓", 1]].forEach(function (m) { const u = el("button", "gd-btn", m[0]); u.type = "button"; u.disabled = !rules[k + m[1]]; u.setAttribute("aria-label", m[1] < 0 ? "Move this rule up" : "Move this rule down"); u.onclick = function () { const x = rules[k]; rules[k] = rules[k + m[1]]; rules[k + m[1]] = x; list(); look(); }; li.appendChild(u); }); box.appendChild(li); }); lab.touch();
  };
  const look = function () {
    const v = FW_PACKETS.map(function (p) { return wallDecides(rules, p[4]).act === "ACCEPT"; }), on = function (id) { return rules.some(function (r) { return r.id === id && r.on; }); };
    if (on("port") && v[0] && v[1]) { lab.done(0); lab.say("The answer comes in. But the stranger sends from port 443, too, and he comes in as well.", "surprised"); } else if (on("state") && !on("port") && v[0] && !v[1] && v[2] && !v[3] && v[4]) { lab.done(1); lab.say("Exactly right: every packet gets what it should.", "happy", "cheer"); } else if (on("all") && !v[2] && on("ssh")) { lab.done(2); lab.say("Now nothing comes in, not even you. The first rule that fits decides, and this one fits always.", "worried"); }
    else if (!on("all")) lab.say("Without a rule that drops the rest, everybody may come in.", "worried"); else lab.say(v[0] ? "Look at the list: who comes in, and who should?" : "You can't surf: the answers of the web server are thrown away.", v[0] ? "calm" : "worried");
  };
  list(); lab.say("This firewall protects your computer. At the moment, you can't even surf: the answers don't come in. Which rule is missing?");
  return {
    view: V,
    missions: [["Turn on the rule with --sport 443, so you can surf. Who comes in, too?", "Everybody who sends from port 443. A firewall without a memory can't tell an answer from an attack."],
      ["Take the rule with ESTABLISHED instead. Now only the right packets come in.", "The firewall remembers your own connections. An answer fits, a stranger doesn't."],
      ["Move the DROP rule to the top. What happens to SSH?", "It never gets its turn. The rules are read from the top, and the first one that fits decides."]],
    draw: function (p) {
      const n = lab.narrow, x = 16, h = V[1] / FW_PACKETS.length; FW_PACKETS.forEach(function (k, i) {
        const r = wallDecides(rules, k[4]), ok = r.act === "ACCEPT", right = ok === k[3], y = h * (i + .5); p.box(x, y - h / 2 + 7, V[0] - 32, h - 14, { fill: right ? "panel" : "soft", line: right ? "panelLine" : "bad", width: right ? 3 : 5, radius: 14, plain: true }); p.text(k[0], x + 34, y - (n ? 22 : 18), { size: n ? 30 : 32, weight: 700, align: "left", max: V[0] * (n ? .6 : .52) }); p.text(k[1] + "  ·  " + k[2], x + 34, y + 22, { size: 26, color: "muted", align: "left" });
        if (!n) p.text(r.rule < 0 ? "no rule fits" : "rule " + (r.rule + 1) + " decides", V[0] * .7, y, { size: 26, color: "muted" }); p.chip(ok ? "comes in" : "dropped", V[0] - (n ? 130 : 180), y - (right ? 0 : 14), { kind: ok ? "ack" : "bad", h: 54 }); if (!right) p.text(ok ? "should stay outside!" : "should come in!", V[0] - (n ? 130 : 180), y + 32, { size: 23, weight: 700, color: "bad" });
      });
    }
  };
}

LABS.capture = { title: "Look into a capture", about: "A small Wireshark with 39 real packets: an address, a name, a login, and an encrypted page. Filter them, open them, and find the password.", topics: ["wireshark_start", "wireshark_filters", "wireshark_web", "wireshark_tcp", "wireshark_lan"], make: captureLab };
LABS.net = { title: "Configure two routers", about: "Two PCs, two Cisco routers, and a real command line, as in Packet Tracer. Make them talk, and then repair a broken network.", topics: ["packet_tracer_static", "packet_tracer_router", "packet_tracer_dynamic", "packet_tracer_faults", "packet_tracer_start"], make: netLab };
LABS.wall = { title: "Build a firewall", about: "Five packets knock at the door. Turn the rules on and off, move them, and see who comes in.", topics: ["firewall_iptables", "tcp_attacks"], make: wallLab };
