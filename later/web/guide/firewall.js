// The lab "Build a firewall" of the Network Security Lab. When the course comes back, load this file after lab2.js, and call the test in
// later/tests/test_firewall.js.
// ---------- the rules of a firewall: the first one that fits decides ----------
const FW_PACKETS = [["The answer of a web server", "from port 443", "ESTABLISHED", true, { src: "web", sport: 443, dport: 51234, state: "ESTABLISHED" }], ["A stranger, sending from port 443", "to port 51234", "NEW", false, { src: "out", sport: 443, dport: 51234, state: "NEW" }], ["SSH from the lab network", "to port 22", "NEW", true, { src: "lab", sport: 40022, dport: 22, state: "NEW" }], ["SSH from the Internet", "to port 22", "NEW", false, { src: "out", sport: 40100, dport: 22, state: "NEW" }], ["A program, talking to its own computer", "over lo", "NEW", true, { src: "lo", sport: 5000, dport: 631, state: "NEW" }]];
const FW_RULES = { state: ["-m conntrack --ctstate ESTABLISHED,RELATED", "ACCEPT", function (p) { return p.state === "ESTABLISHED"; }], port: ["-p tcp --sport 443", "ACCEPT", function (p) { return p.sport === 443; }], lo: ["-i lo", "ACCEPT", function (p) { return p.src === "lo"; }], ssh: ["-p tcp -s 192.168.1.0/24 --dport 22", "ACCEPT", function (p) { return p.src === "lab" && p.dport === 22; }], all: ["(every packet)", "DROP", function () { return true; }] };
function wallDecides(rules, packet) { for (let k = 0; k < rules.length; k++) if (rules[k].on && FW_RULES[rules[k].id][2](packet)) return { rule: k, act: FW_RULES[rules[k].id][1] }; return { rule: -1, act: "ACCEPT" }; }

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
LABS.wall = { title: "Build a firewall", about: "Five packets knock at the door. Turn the rules on and off, move them, and see who comes in.", topics: ["firewall_iptables", "tcp_attacks"], make: wallLab };
if (typeof module !== "undefined") module.exports = { FW_PACKETS: FW_PACKETS, FW_RULES: FW_RULES, wallDecides: wallDecides };
