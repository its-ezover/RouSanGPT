// The rules behind the hands-on labs (lab2.js): a small network with two Cisco routers, and the display filter of
// Wireshark. No drawing here, so tests/test_labs.js can try everything.
"use strict";

// ---------- addresses ----------
const IP4 = {
  num(a) { const m = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/.exec(a || ""); if (!m) return null; const p = m.slice(1).map(Number); return p.some(function (x) { return x > 255; }) ? null : ((p[0] << 24 | p[1] << 16 | p[2] << 8 | p[3]) >>> 0); },
  text(n) { return [n >>> 24, n >>> 16 & 255, n >>> 8 & 255, n & 255].join("."); },
  length(mask) { const n = IP4.num(mask); if (n === null) return null; const inv = ~n >>> 0; return (inv & inv + 1) === 0 ? 32 - Math.round(Math.log2(inv + 1)) : null; },      // null: ones and zeros are mixed
  net(a, mask) { return (IP4.num(a) & IP4.num(mask)) >>> 0; },
  same(a, b, mask) { return IP4.num(a) !== null && IP4.num(b) !== null && IP4.net(a, mask) === IP4.net(b, mask); },
  classMask(a) { const f = IP4.num(a) >>> 24; return f < 128 ? "255.0.0.0" : f < 192 ? "255.255.0.0" : "255.255.255.0"; }
};

// ---------- PC1 - R1 - R2 - PC2 ----------
const LONG = { g: "GigabitEthernet", s: "Serial" }, TRUST = { C: 0, S: 1, O: 110, R: 120 };
const longPort = function (p) { return LONG[p[0]] + p.slice(1); };
class NetSim {
  constructor() { this.empty(); }
  empty() {
    const router = function (name) { const port = function () { return { ip: "", mask: "", on: false, clock: 0 }; }; return { name: name, host: "Router", mode: "user", at: "", ports: { "g0/0": port(), "g0/1": port(), "s0/0/0": port() }, statics: [], rip: null, ospf: null, saved: false, secret: "" }; };
    this.routers = { R1: router("R1"), R2: router("R2") }; this.pcs = { PC1: { ip: "", mask: "", gw: "" }, PC2: { ip: "", mask: "", gw: "" } }; this.fault = null; return this;
  }
  // a network that works, with static routes
  ready() {
    this.empty(); const self = this, set = function (r, p, ip, mask, clock) { Object.assign(self.routers[r].ports[p], { ip: ip, mask: mask, on: true, clock: clock || 0 }); };
    set("R1", "g0/0", "192.168.1.1", "255.255.255.0"); set("R1", "s0/0/0", "10.0.0.1", "255.255.255.252", 64000); set("R2", "g0/0", "192.168.2.1", "255.255.255.0"); set("R2", "s0/0/0", "10.0.0.2", "255.255.255.252");
    this.routers.R1.host = "R1"; this.routers.R2.host = "R2"; this.routers.R1.statics.push({ net: "192.168.2.0", mask: "255.255.255.0", via: "10.0.0.2" }); this.routers.R2.statics.push({ net: "192.168.1.0", mask: "255.255.255.0", via: "10.0.0.1" });
    this.pcs.PC1 = { ip: "192.168.1.10", mask: "255.255.255.0", gw: "192.168.1.1" }; this.pcs.PC2 = { ip: "192.168.2.10", mask: "255.255.255.0", gw: "192.168.2.1" }; return this;
  }
  // the same with one mistake in it, as in the troubleshooting lab
  broken(k) {
    this.ready(); const R1 = this.routers.R1, R2 = this.routers.R2, P = this.pcs, all = NetSim.FAULTS; k = k === undefined ? Math.floor(Math.random() * all.length) : k % all.length; this.fault = all[k][0]; this.learned = all[k][1];
    ({ port: function () { R1.ports["g0/0"].on = false; }, back: function () { R2.statics = []; }, gateway: function () { P.PC2.gw = "192.168.2.254"; }, link: function () { R2.ports["s0/0/0"].ip = "10.0.0.6"; }, clock: function () { R1.ports["s0/0/0"].clock = 0; },
      next: function () { R1.statics[0].via = "10.0.0.3"; }, host: function () { P.PC2.ip = "192.168.3.10"; P.PC2.gw = "192.168.2.1"; }, router: function () { R2.ports["g0/0"].ip = "192.168.2.2"; } })[this.fault](); return this;
  }
  up(r, p) {                                                 // does the port work? A serial cable needs both ends, and the clock on the side of R1
    const port = this.routers[r].ports[p]; if (!port.on || p === "g0/1") return false; if (p === "g0/0") return true;
    return this.routers.R1.ports[p].on && this.routers.R2.ports[p].on && this.routers.R1.ports[p].clock > 0;
  }
  // ---- the routing table: [{ kind, net, mask, via, port, cost }] ----
  own(r) { const out = [], R = this.routers[r]; for (const p in R.ports) if (R.ports[p].ip && this.up(r, p)) out.push({ kind: "C", net: IP4.text(IP4.net(R.ports[p].ip, R.ports[p].mask)), mask: R.ports[p].mask, port: p, cost: 0 }); return out; }
  speaks(r, p, what) {                                       // does RIP or OSPF run on this port?
    const R = this.routers[r], q = R[what], port = R.ports[p]; if (!q || !port.ip || !this.up(r, p)) return false;
    return what === "rip" ? q.nets.some(function (n) { const m = IP4.classMask(n); return IP4.same(n, port.ip, m); }) : q.nets.some(function (n) { const w = IP4.num(n.wild); return ((IP4.num(n.net) | w) >>> 0) === ((IP4.num(port.ip) | w) >>> 0); });
  }
  neighbours(what) {                                         // do R1 and R2 tell each other their routes?
    const a = this.routers.R1, b = this.routers.R2, p = "s0/0/0", x = a.ports[p], y = b.ports[p]; if (!this.speaks("R1", p, what) || !this.speaks("R2", p, what) || x.mask !== y.mask || !IP4.same(x.ip, y.ip, x.mask) || a[what].quiet[p] || b[what].quiet[p]) return false;
    return what === "rip" ? a.rip.version === b.rip.version : this.area("R1") === this.area("R2");
  }
  area(r) { const R = this.routers[r], ip = R.ports["s0/0/0"].ip, n = R.ospf.nets.find(function (n) { const w = IP4.num(n.wild); return ((IP4.num(n.net) | w) >>> 0) === ((IP4.num(ip) | w) >>> 0); }); return n ? n.area : null; }
  table(r) {
    const self = this, R = this.routers[r], other = r === "R1" ? "R2" : "R1", O = this.routers[other], own = this.own(r), out = own.slice(), hop = O.ports["s0/0/0"].ip;
    const add = function (x) { const k = out.findIndex(function (y) { return y.net === x.net && y.mask === x.mask; }); if (k < 0) out.push(x); else if (TRUST[x.kind] < TRUST[out[k].kind]) out[k] = x; };
    R.statics.forEach(function (s) { const p = own.find(function (c) { return IP4.same(s.via, c.net, c.mask); }); if (p || R.ports[s.via] && self.up(r, s.via)) add({ kind: "S", net: s.net, mask: s.mask, via: s.via, port: p ? p.port : s.via, cost: 0 }); });
    [["ospf", "O", 65], ["rip", "R", 1]].forEach(function (w) { if (self.neighbours(w[0])) self.own(other).forEach(function (c) { if (self.speaks(other, c.port, w[0])) add({ kind: w[1], net: c.net, mask: c.mask, via: hop, port: "s0/0/0", cost: w[2] }); }); }); return out;
  }
  best(r, ip) { return this.table(r).filter(function (x) { return IP4.same(ip, x.net, x.mask); }).sort(function (a, b) { return IP4.length(b.mask) - IP4.length(a.mask); })[0] || null; }
  // ---- one packet, from hand to hand: { ok, way, why, says } ----
  walk(from, ip) {
    const self = this, way = [from], stop = function (why, says) { return { ok: false, way: way, why: why, says: says || "Request timed out." }; }, near = { PC1: "R1", PC2: "R2" }; let at = from, back = "";
    if (this.pcs[from]) {
      const pc = this.pcs[from], r = near[from], port = this.routers[r].ports["g0/0"]; if (!pc.ip) return stop(from + " has no address yet."); if (pc.ip === ip) return { ok: true, way: way, end: from };
      if (IP4.same(ip, pc.ip, pc.mask)) { if (port.ip === ip && this.up(r, "g0/0")) { way.push(r); return { ok: true, way: way, end: r }; } return stop(port.ip === ip ? "The port g0/0 of " + r + " is off." : "In this network, nobody has the address " + ip + "."); }
      if (!pc.gw) return stop(from + " has no gateway, so it doesn't know the way out."); if (!IP4.same(pc.gw, pc.ip, pc.mask)) return stop("The gateway of " + from + " (" + pc.gw + ") is not in its own network."); if (port.ip !== pc.gw || !this.up(r, "g0/0")) return stop("Nobody answers at the gateway of " + from + ": " + pc.gw + ".");
      at = r; way.push(r); back = port.ip;
    }
    for (let n = 0; n < 9; n++) {
      const R = this.routers[at], mine = Object.keys(R.ports).find(function (p) { return R.ports[p].ip === ip; }); if (mine) return this.up(at, mine) ? { ok: true, way: way, end: at } : stop("The port " + mine + " of " + at + " is off.");
      const x = this.best(at, ip); if (!x) return stop(at + " has no route to " + ip + ".", back ? "Reply from " + back + ": Destination host unreachable." : "U.U.U"); const pc = at === "R1" ? "PC1" : "PC2", other = at === "R1" ? "R2" : "R1";
      if (x.port === "g0/0") { if (this.pcs[pc].ip === ip) { way.push(pc); return { ok: true, way: way, end: pc }; } return stop("In the network behind " + at + ", nobody has the address " + ip + "."); }
      const o = this.routers[other].ports["s0/0/0"], next = x.kind === "C" ? ip : x.via === "s0/0/0" ? o.ip : x.via; if (o.ip !== next) return stop(at + " sends it to " + next + ", but nobody there has this address."); if (!IP4.same(o.ip, R.ports["s0/0/0"].ip, R.ports["s0/0/0"].mask)) return stop("The two ends of the serial cable are not in the same network.");
      at = other; way.push(other); back = o.ip;
    }
    return stop("The packet runs in a circle.");
  }
  // there, and back again: the answer needs a way, too
  ping(from, ip) {
    if (IP4.num(ip) === null) return { ok: false, there: [from], home: [], why: "That is not an address.", lines: ["Ping request could not find host " + ip + "."] };
    const go = this.walk(from, ip), R = this.routers[from], first = R ? null : this.pcs[from].ip; if (!go.ok) return { ok: false, there: go.way, home: [], why: go.why, lines: this.pinged(ip, go.says) };
    let mine = first; if (R) { const x = this.best(from, ip); mine = x ? R.ports[x.port].ip : ""; } if (go.end === from) return { ok: true, there: [from], home: [], why: "", lines: this.pinged(ip, "") };
    const back = this.walk(go.end, mine); return back.ok ? { ok: true, there: go.way, home: back.way, why: "", lines: this.pinged(ip, "") } : { ok: false, there: go.way, home: back.way, why: "The ping arrives, but the answer doesn't come back. " + back.why, lines: this.pinged(ip, "Request timed out.") };
  }
  pinged(ip, bad) { const l = bad || "Reply from " + ip + ": bytes=32 time=1ms TTL=126"; return ["Pinging " + ip + " with 32 bytes of data:", l, l, l, l, "Sent = 4, Received = " + (bad ? 0 : 4) + ", Lost = " + (bad ? 4 : 0)]; }
  // ---- the command line of a router ----
  prompt(d) { if (this.pcs[d]) return "C:\\>"; const R = this.routers[d]; return R.host + { user: ">", enable: "#", config: "(config)#", "if": "(config-if)#", router: "(config-router)#", line: "(config-line)#" }[R.mode]; }
  exec(d, line) {
    line = line.trim(); if (!line) return []; if (this.pcs[d]) return this.pc(d, line);
    const R = this.routers[d]; if (/\?$/.test(line)) return this.help(R, line.slice(0, -1).trim()); if (/^do\s/i.test(line) && R.mode !== "user" && R.mode !== "enable") { const m = R.mode; R.mode = "enable"; const out = this.exec(d, line.slice(3)); R.mode = m; return out; }
    const words = line.replace(/\b(g(?:i(?:g(?:abit(?:ethernet)?)?)?)?|se?(?:r(?:ial)?)?)\s*(\d+(?:\/\d+)+)/ig, function (_, k, n) { return k[0].toLowerCase() + n; }).split(/\s+/), found = this.match(R, words);
    if (found.error) return [found.error === "%" ? "% Invalid input detected at '^' marker." : found.error]; R.saved = R.saved && /^(show|ping|enable|disable|exit|end)/.test(found.key); return this["do_" + found.act](R, found.args, d) || [];
  }
  grammar(R) {
    const g = { user: NetSim.USER, enable: NetSim.ENABLE, config: NetSim.CONFIG, "if": NetSim.PORT.concat(NetSim.CONFIG), line: NetSim.LINE.concat(NetSim.CONFIG), router: (R.at === "rip" ? NetSim.RIP : NetSim.OSPF).concat(NetSim.CONFIG) }; return g[R.mode];
  }
  fits(p, w) {                                               // does the word fit this place of a command?
    if (p === "A") return IP4.num(w) !== null; if (p === "M") return IP4.length(w) !== null; if (p === "V") return IP4.num(w) !== null || /^s0\/0\/0$/i.test(w); if (p === "N") return /^\d+$/.test(w); if (p === "I") return /^(g0\/[01]|s0\/0\/0)$/i.test(w); if (p === "X" || p === "...") return true; return p.startsWith(w.toLowerCase());
  }
  match(R, words) {
    const self = this, full = [], part = []; let deep = 0;
    this.grammar(R).forEach(function (g) {
      const p = g[0].split(" "), rest = p[p.length - 1] === "..."; let i = 0; while (i < words.length && i < p.length && self.fits(p[i], words[i])) i++; deep = Math.max(deep, i); if (i < words.length && !(rest && i >= p.length - 1)) return;
      const item = { key: g[0], act: g[1], exact: p.reduce(function (n, x, k) { return n + (words[k] && x === words[k].toLowerCase()); }, 0), args: words.filter(function (w, k) { return p[k] && /^([AMVNIX]|\.\.\.)$/.test(p[k]); }) }; (words.length >= p.length || rest && words.length >= p.length - 1 ? full : part).push(item);
    });
    if (full.length) { full.sort(function (a, b) { return b.exact - a.exact; }); if (full.length > 1 && full[0].act !== full[1].act && full[0].exact === full[1].exact) return { error: '% Ambiguous command: "' + words.join(" ") + '"' }; return full[0]; }
    if (part.length) return { error: "% Incomplete command." };
    const last = words[deep], before = words[deep - 1]; if (IP4.num(last) !== null && IP4.length(last) === null && deep > 1 && IP4.num(before) !== null) return { error: "% Bad mask " + last }; return { error: "%" };
  }
  help(R, start) { const words = start ? start.split(/\s+/) : [], n = words.length, self = this, next = {}; this.grammar(R).forEach(function (g) { const p = g[0].split(" "); if (p.length > n && words.every(function (w, i) { return self.fits(p[i], w); })) next[p[n]] = true; else if (p.length === n && words.every(function (w, i) { return self.fits(p[i], w); })) next["<Enter>"] = true; }); return Object.keys(next).sort().map(function (w) { return "  " + ({ A: "A.B.C.D", M: "A.B.C.D  (the mask)", V: "A.B.C.D  (the next router)", N: "<number>", I: "g0/0, g0/1, s0/0/0", X: "WORD", "...": "LINE" }[w] || w); }); }
  do_enable(R) { R.mode = "enable"; } do_disable(R) { R.mode = "user"; } do_config(R) { R.mode = "config"; return ["Enter configuration commands, one per line."]; }
  do_exit(R) { R.mode = { user: "user", enable: "user", config: "enable", "if": "config", router: "config", line: "config" }[R.mode]; } do_end(R) { R.mode = "enable"; } do_nothing() {}
  do_host(R, a) { R.host = a[0]; } do_port(R, a) { R.mode = "if"; R.at = a[0].toLowerCase(); } do_line(R) { R.mode = "line"; } do_secret(R, a) { R.secret = a[0]; } do_save(R) { R.saved = true; return ["Building configuration...", "[OK]"]; }
  do_address(R, a) {
    const n = IP4.num(a[0]), l = IP4.length(a[1]); if (l > 30 || (n | IP4.num(a[1])) >>> 0 === 0xffffffff || (n & ~IP4.num(a[1])) >>> 0 === 0) return ["% Bad address: that is the number of the network, or its broadcast address."];
    for (const p in R.ports) if (p !== R.at && R.ports[p].ip && (IP4.same(a[0], R.ports[p].ip, a[1]) || IP4.same(a[0], R.ports[p].ip, R.ports[p].mask))) return ["% " + IP4.text(IP4.net(a[0], a[1])) + " overlaps with " + longPort(p)]; R.ports[R.at].ip = a[0]; R.ports[R.at].mask = a[1];
  }
  do_noaddress(R) { R.ports[R.at].ip = R.ports[R.at].mask = ""; }
  do_on(R, a, d) { const was = this.up(d, R.at); R.ports[R.at].on = true; const name = longPort(R.at); return was ? [] : this.up(d, R.at) ? ["%LINK-5-CHANGED: Interface " + name + ", changed state to up", "%LINEPROTO-5-UPDOWN: Line protocol on Interface " + name + ", changed state to up"] : ["%LINK-5-CHANGED: Interface " + name + ", changed state to down"]; }
  do_off(R) { R.ports[R.at].on = false; return ["%LINK-5-CHANGED: Interface " + longPort(R.at) + ", changed state to administratively down"]; }
  do_clock(R, a, d) { if (R.at !== "s0/0/0") return ["% Invalid input detected at '^' marker."]; if (d !== "R1") return ["This command applies only to DCE interfaces"]; R.ports[R.at].clock = +a[0]; }
  do_route(R, a) { if (IP4.net(a[0], a[1]) !== IP4.num(a[0])) return ["%Inconsistent address and mask"]; const x = { net: a[0], mask: a[1], via: /^s/i.test(a[2]) ? a[2].toLowerCase() : a[2] }; R.statics = R.statics.filter(function (s) { return !(s.net === x.net && s.mask === x.mask && s.via === x.via); }); R.statics.push(x); }
  do_noroute(R, a) { const n = R.statics.length; R.statics = R.statics.filter(function (s) { return !(s.net === a[0] && s.mask === a[1] && (!a[2] || s.via === a[2])); }); return n === R.statics.length ? ["%No matching route to delete"] : []; }
  do_rip(R) { R.mode = "router"; R.at = "rip"; R.rip = R.rip || { version: 1, nets: [], quiet: {} }; } do_norip(R) { R.rip = null; } do_noospf(R) { R.ospf = null; }
  do_ospf(R) { R.mode = "router"; R.at = "ospf"; R.ospf = R.ospf || { nets: [], quiet: {} }; } do_version(R, a) { if (a[0] !== "1" && a[0] !== "2") return ["% Invalid input detected at '^' marker."]; R.rip.version = +a[0]; }
  do_ripnet(R, a) { const n = IP4.text(IP4.net(a[0], IP4.classMask(a[0]))); if (R.rip.nets.indexOf(n) < 0) R.rip.nets.push(n); } do_noripnet(R, a) { const n = IP4.text(IP4.net(a[0], IP4.classMask(a[0]))); R.rip.nets = R.rip.nets.filter(function (x) { return x !== n; }); }
  do_ospfnet(R, a) { R.ospf.nets.push({ net: a[0], wild: a[1], area: a[2] }); } do_quiet(R, a) { R[R.at].quiet[a[0].toLowerCase()] = true; }
  do_brief(R, a, d) { const self = this, pad = function (s, n) { return (s + " ".repeat(n)).slice(0, n); }; return [pad("Interface", 23) + pad("IP-Address", 16) + pad("Status", 23) + "Protocol"].concat(Object.keys(R.ports).map(function (p) { const x = R.ports[p], up = self.up(d, p); return pad(longPort(p), 23) + pad(x.ip || "unassigned", 16) + pad(!x.on ? "administratively down" : up || p === "s0/0/0" && self.routers.R1.ports[p].on && self.routers.R2.ports[p].on ? "up" : "down", 23) + (up ? "up" : "down"); })); }
  do_table(R, a, d) { return ["C - connected, S - static, R - RIP, O - OSPF"].concat(this.table(d).sort(function (x, y) { return IP4.num(x.net) - IP4.num(y.net); }).map(function (x) { const n = x.net + "/" + IP4.length(x.mask); return x.kind === "C" ? "C    " + n + " is directly connected, " + longPort(x.port) : (x.kind === "S" && x.mask === "0.0.0.0" ? "S*   " : x.kind + "    ") + n + " [" + TRUST[x.kind] + "/" + x.cost + "] via " + x.via + (x.kind === "S" ? "" : ", " + longPort(x.port)); })); }
  do_run(R) {
    const out = ["hostname " + R.host]; if (R.secret) out.push("enable secret 5 $1$mERr$…"); for (const p in R.ports) { const x = R.ports[p]; out.push("!", "interface " + longPort(p), x.ip ? " ip address " + x.ip + " " + x.mask : " no ip address"); if (x.clock) out.push(" clock rate " + x.clock); if (!x.on) out.push(" shutdown"); }
    if (R.ospf) { out.push("!", "router ospf 1"); R.ospf.nets.forEach(function (n) { out.push(" network " + n.net + " " + n.wild + " area " + n.area); }); } if (R.rip) { out.push("!", "router rip", " version " + R.rip.version); R.rip.nets.forEach(function (n) { out.push(" network " + n); }); } if (R.statics.length) out.push("!"); R.statics.forEach(function (s) { out.push("ip route " + s.net + " " + s.mask + " " + s.via); }); return out;
  }
  do_ping(R, a, d) { const r = this.ping(d, a[0]); this.last = r; return ["Sending 5, 100-byte ICMP Echos to " + a[0] + ", timeout is 2 seconds:", r.ok ? "!!!!!" : ".....", "Success rate is " + (r.ok ? 100 : 0) + " percent (" + (r.ok ? 5 : 0) + "/5)"]; }
  do_neighbours() { return this.neighbours("ospf") ? ["Neighbor ID     State      Interface", "10.0.0.x        FULL/  -   Serial0/0/0"] : []; }
  // ---- the command line of a PC ----
  pc(d, line) {
    const w = line.split(/\s+/), c = w[0].toLowerCase(), P = this.pcs[d]; if (c === "ping" && w[1]) { const r = this.ping(d, w[1]); this.last = r; return r.lines; }
    if (c === "ipconfig") {
      if (w.length === 1 || w[1] === "/all") return ["IPv4 Address . . . . : " + (P.ip || "0.0.0.0"), "Subnet Mask  . . . . : " + (P.mask || "0.0.0.0"), "Default Gateway  . . : " + (P.gw || "0.0.0.0")];
      if (IP4.num(w[1]) === null || IP4.length(w[2]) === null || w[3] && IP4.num(w[3]) === null) return ["Write it like this: ipconfig 192.168.1.10 255.255.255.0 192.168.1.1"]; P.ip = w[1]; P.mask = w[2]; P.gw = w[3] || ""; return ["Address set."];
    }
    if (c === "tracert" && w[1]) { const r = this.ping(d, w[1]); this.last = r; const self = this, hops = r.there.slice(1).map(function (n) { const R = self.routers[n]; return R ? n === (d === "PC1" ? "R1" : "R2") ? R.ports["g0/0"].ip : R.ports["s0/0/0"].ip : self.pcs[n].ip; }); return ["Tracing route to " + w[1] + ":"].concat(hops.map(function (h, i) { return "  " + (i + 1) + "   1 ms   1 ms   1 ms   " + h; })).concat(r.ok ? ["Trace complete."] : ["  " + (hops.length + 1) + "   *      *      *      Request timed out."]); }
    return ["A PC knows here: ipconfig, ping, tracert. For example: ipconfig 192.168.1.10 255.255.255.0 192.168.1.1"];
  }
}
NetSim.USER = [["enable", "enable"], ["ping A", "ping"], ["show ip interface brief", "brief"], ["show ip route", "table"], ["exit", "exit"]];
NetSim.ENABLE = [["enable", "nothing"], ["disable", "disable"], ["configure terminal", "config"], ["ping A", "ping"], ["show ip interface brief", "brief"], ["show ip route", "table"], ["show running-config", "run"], ["show ip ospf neighbor", "neighbours"], ["copy running-config startup-config", "save"], ["write", "save"], ["write memory", "save"], ["debug ip routing", "nothing"], ["undebug all", "nothing"], ["exit", "exit"]];
NetSim.CONFIG = [["hostname X", "host"], ["interface I", "port"], ["ip route A M V", "route"], ["no ip route A M", "noroute"], ["no ip route A M V", "noroute"], ["router rip", "rip"], ["router ospf N", "ospf"], ["no router rip", "norip"], ["no router ospf N", "noospf"], ["enable secret X", "secret"], ["line console N", "line"], ["line vty N N", "line"], ["service password-encryption", "nothing"], ["no ip domain-lookup", "nothing"], ["ip routing", "nothing"], ["banner motd ...", "nothing"], ["exit", "exit"], ["end", "end"]];
NetSim.PORT = [["ip address A M", "address"], ["no ip address", "noaddress"], ["no shutdown", "on"], ["shutdown", "off"], ["clock rate N", "clock"], ["description ...", "nothing"]];
NetSim.LINE = [["password X", "nothing"], ["login", "nothing"], ["login local", "nothing"], ["exec-timeout N N", "nothing"]];
NetSim.RIP = [["version N", "version"], ["no auto-summary", "nothing"], ["network A", "ripnet"], ["no network A", "noripnet"], ["passive-interface I", "quiet"]];
NetSim.OSPF = [["network A A area N", "ospfnet"], ["passive-interface I", "quiet"], ["router-id A", "nothing"]];
NetSim.FAULTS = [["port", "The port g0/0 of R1 was off. show ip interface brief shows it: administratively down."], ["back", "R2 had no route back to 192.168.1.0. The ping arrived, but the answer was lost."], ["gateway", "PC2 had a wrong gateway, so its answer never left its own network."], ["link", "The two ends of the serial cable were in different networks: 10.0.0.1/30 and 10.0.0.6/30."],
  ["clock", "The clock rate was missing on R1. Without it, the serial line stays down."], ["next", "The route on R1 pointed to 10.0.0.3, and nobody has this address."], ["host", "PC2 had an address from another network: 192.168.3.10."], ["router", "The port g0/0 of R2 had the address .2, but the gateway of PC2 is .1."]];

// ---------- the display filter of Wireshark ----------
// packets: [[number, time, source, destination, protocol, length, info, bytes in hex, [[layer, title, from, size, [[field, text, value, from, size, hidden]]]]]]
const FILTER_ALIAS = { "ip.addr": ["ip.src", "ip.dst"], "ip.host": ["ip.src", "ip.dst"], "tcp.port": ["tcp.srcport", "tcp.dstport"], "udp.port": ["udp.srcport", "udp.dstport"], "eth.addr": ["eth.src", "eth.dst"], bootp: ["dhcp"], ssl: ["tls"] };
function packetFilter(text, packets) {
  const words = String(text).match(/"[^"]*"|\(|\)|&&|\|\||==|!=|>=|<=|[!<>]|[^\s()!=<>&|]+/g) || [], known = {}; let k = 0; if (!words.length) return { ok: true, empty: true, test: function () { return true; } };
  packets.forEach(function (p) { p[8].forEach(function (l) { known[l[0]] = true; l[4].forEach(function (f) { known[f[0]] = true; }); }); }); Object.keys(FILTER_ALIAS).forEach(function (a) { known[a] = true; });
  const values = function (p, name) { let out = []; (FILTER_ALIAS[name] || [name]).forEach(function (n) { p[8].forEach(function (l) { if (l[0] === n) out.push(null); l[4].forEach(function (f) { if (f[0] === n) out.push(f[2]); }); }); }); return out; };
  const plain = function (v) { v = String(v).replace(/^"|"$/g, ""); if (/^true$/i.test(v)) return "1"; if (/^false$/i.test(v)) return "0"; if (/^0x[0-9a-f]+$/i.test(v)) return String(parseInt(v, 16)); return v.toLowerCase(); }, bytes = function (p) { return p[7].replace(/\s/g, "").replace(/../g, function (h) { return String.fromCharCode(parseInt(h, 16)); }); };
  const equal = function (a, b) { const net = /^(\d+\.\d+\.\d+\.\d+)\/(\d+)$/.exec(b); if (net) return IP4.num(a) !== null && (+net[2] === 0 || IP4.num(a) >>> 32 - net[2] === IP4.num(net[1]) >>> 32 - net[2]); a = plain(a); b = plain(b); return a === b || a !== "" && b !== "" && !isNaN(a) && !isNaN(b) && +a === +b; };
  const OPS = { eq: "==", ne: "!=", gt: ">", lt: "<", ge: ">=", le: "<=" }, fail = function (why) { throw new Error(why); };
  const either = function () { let a = both(); while (words[k] === "||" || /^or$/i.test(words[k] || "")) { k++; const x = a, y = both(); a = function (p) { return x(p) || y(p); }; } return a; };
  const both = function () { let a = not(); while (words[k] === "&&" || /^and$/i.test(words[k] || "")) { k++; const x = a, y = not(); a = function (p) { return x(p) && y(p); }; } return a; };
  const not = function () { if (words[k] === "!" || /^not$/i.test(words[k] || "")) { k++; const a = not(); return function (p) { return !a(p); }; } return one(); };
  const one = function () {
    if (words[k] === "(") { k++; const a = either(); if (words[k] !== ")") fail("a bracket is not closed"); k++; return a; }
    const name = words[k]; if (!name || /^([)=<>&|"!]|and$|or$)/i.test(name)) fail("something is missing"); k++; const field = name.toLowerCase(), real = Object.keys(known).find(function (x) { return x.toLowerCase() === field; }); if (!real) fail('"' + name + '" is not the name of a protocol or a field'); let op = OPS[(words[k] || "").toLowerCase()] || words[k];
    if (/^contains$/i.test(op || "")) { k++; const v = words[k++]; if (!v) fail("a text is missing after contains"); const t = v.replace(/^"|"$/g, ""); return function (p) { const all = values(p, real); if (!all.length) return false; return real === "frame" || all[0] === null ? bytes(p).indexOf(t) >= 0 : all.some(function (x) { return String(x).indexOf(t) >= 0; }); }; }
    if (!/^(==|!=|>=|<=|>|<)$/.test(op || "")) return function (p) { return values(p, real).length > 0; };
    k++; const v = words[k++]; if (v === undefined || /^([()=<>&|!])/.test(v)) fail("a value is missing after " + op);
    return function (p) { const all = values(p, real).filter(function (x) { return x !== null; }); if (!all.length) return false; if (op === "==") return all.some(function (x) { return equal(x, v); }); if (op === "!=") return !all.some(function (x) { return equal(x, v); }); return all.some(function (x) { const a = +plain(x), b = +plain(v); return op === ">" ? a > b : op === "<" ? a < b : op === ">=" ? a >= b : a <= b; }); };
  };
  try { const test = either(); if (k < words.length) fail('"' + words[k] + '" does not fit here'); return { ok: true, test: test }; } catch (e) { return { ok: false, why: e.message, test: function () { return false; } }; }
}

// ---------- the rules of a firewall: the first one that fits decides ----------
const FW_PACKETS = [["The answer of a web server", "from port 443", "ESTABLISHED", true, { src: "web", sport: 443, dport: 51234, state: "ESTABLISHED" }], ["A stranger, sending from port 443", "to port 51234", "NEW", false, { src: "out", sport: 443, dport: 51234, state: "NEW" }], ["SSH from the lab network", "to port 22", "NEW", true, { src: "lab", sport: 40022, dport: 22, state: "NEW" }], ["SSH from the Internet", "to port 22", "NEW", false, { src: "out", sport: 40100, dport: 22, state: "NEW" }], ["A program, talking to its own computer", "over lo", "NEW", true, { src: "lo", sport: 5000, dport: 631, state: "NEW" }]];
const FW_RULES = { state: ["-m conntrack --ctstate ESTABLISHED,RELATED", "ACCEPT", function (p) { return p.state === "ESTABLISHED"; }], port: ["-p tcp --sport 443", "ACCEPT", function (p) { return p.sport === 443; }], lo: ["-i lo", "ACCEPT", function (p) { return p.src === "lo"; }], ssh: ["-p tcp -s 192.168.1.0/24 --dport 22", "ACCEPT", function (p) { return p.src === "lab" && p.dport === 22; }], all: ["(every packet)", "DROP", function () { return true; }] };
function wallDecides(rules, packet) { for (let k = 0; k < rules.length; k++) if (rules[k].on && FW_RULES[rules[k].id][2](packet)) return { rule: k, act: FW_RULES[rules[k].id][1] }; return { rule: -1, act: "ACCEPT" }; }

// ---------- you are the switch ----------
// Four PCs at four ports. The switch learns who sends, and then it must decide: one port, or all others
const SW_PCS = ["AA", "BB", "CC", "DD"];
class SwitchSim {
  constructor(chance) { this.chance = chance || Math.random; this.table = {}; this.turn = 0; this.right = 0; this.row = 0; this.frame = null; this.next(); }
  next() {
    const plan = [["AA", "BB"], ["BB", "AA"], ["AA", "BB"], ["CC", "ALL"], ["DD", "CC"]], pick = this.chance, self = this;
    if (this.turn < plan.length) this.frame = plan[this.turn]; else { const k = Math.floor(pick() * 4), a = SW_PCS[k], b = SW_PCS[(k + 1 + Math.floor(pick() * 3)) % 4]; this.frame = [a, pick() < .25 ? "ALL" : b]; if (pick() < .2) { delete self.table[b]; self.forgot = b; } else self.forgot = null; }
    this.turn++;
  }
  // choice: 1 to 4, or "all". Returns { ok, text }; the switch has learned the sender in any case
  decide(choice) {
    const from = this.frame[0], to = this.frame[1], known = to !== "ALL" && this.table[to], want = known || "all", ok = String(choice) === String(want), port = SW_PCS.indexOf(from) + 1; this.table[from] = port;
    const text = to === "ALL" ? "A broadcast goes to everybody, so out of all other ports." : known ? to + " is in the table, at port " + known + ". Only this port gets the frame." : to + " is not in the table. So the switch sends the frame out of all other ports, and waits for an answer.";
    if (ok) { this.right++; this.row++; } else this.row = 0; return { ok: ok, want: want, text: text, kind: to === "ALL" ? "broadcast" : known ? "known" : "unknown" };
  }
}

// ---------- you are the NAT router ----------
const NAT_OUT = "138.76.29.7";
class NatBox {
  constructor() { this.table = []; this.free = 5001; this.turn = 0; this.todo = NatBox.PLAN[0]; }
  // what must be written on this packet? out: the address and port on the way out. in: where it goes, or "drop"
  answer() { const p = this.todo; if (p.way === "out") { const t = this.table.find(function (r) { return r.inside === p.from; }); return NAT_OUT + ":" + (t ? t.port : this.free); } const t = this.table.find(function (r) { return NAT_OUT + ":" + r.port === p.to; }); return t ? t.inside : "drop"; }
  choices() { const p = this.todo, a = this.answer(); if (p.way === "out") { const port = p.from.split(":")[1]; return [p.from, NAT_OUT + ":" + port, a].filter(function (x, i, l) { return l.indexOf(x) === i; }); } return this.table.map(function (r) { return r.inside; }).concat(["drop"]); }
  decide(choice) {
    const p = this.todo, a = this.answer(), ok = choice === a; let text;
    if (p.way === "out") { if (ok) { if (!this.table.some(function (r) { return r.inside === p.from; })) { this.table.push({ inside: p.from, port: this.free, far: p.to }); this.free++; } text = "Right: your public address, and a port that nobody uses yet. The table remembers it."; } else text = choice === p.from ? "Nobody on the Internet can answer to 10.0.0." + p.from.split(":")[0].split(".").pop() + ". It is a private address." : "The address is right. But if two laptops use the same port, you can't tell their answers apart. Take a new port."; }
    else text = ok ? a === "drop" ? "Right: this port is not in the table. Nobody inside has asked for it, so it is thrown away." : "Right: the table says who has asked." : a === "drop" ? "Look at the port: it is not in the table. Who should get it?" : "Look at the port behind the public address, and find it in the table.";
    if (ok) { this.turn++; this.todo = NatBox.PLAN[this.turn] || null; } return { ok: ok, text: text, way: p.way, drop: a === "drop" };
  }
}
NatBox.PLAN = [{ way: "out", from: "10.0.0.1:3345", to: "128.119.40.186:80" }, { way: "out", from: "10.0.0.2:3345", to: "128.119.40.186:80" }, { way: "in", from: "128.119.40.186:80", to: NAT_OUT + ":5002" }, { way: "in", from: "128.119.40.186:80", to: NAT_OUT + ":5001" }, { way: "out", from: "10.0.0.1:3345", to: "128.119.40.186:80" }, { way: "in", from: "203.0.113.9:4444", to: NAT_OUT + ":5009" }];

// ---------- a plan of addresses ----------
// needs: PCs in each network, the largest first. prefix: your choice. The router needs one address, too
const roomIn = function (prefix) { return Math.pow(2, 32 - prefix) - 2; };
function bestPrefix(pcs) { let p = 30; while (roomIn(p) < pcs + 1) p--; return p; }
function makePlan(needs, prefix) {
  let at = 0; const nets = needs.map(function (n, k) { const size = Math.pow(2, 32 - prefix[k]); at = Math.ceil(at / size) * size; const r = { from: at, size: size, prefix: prefix[k], need: n + 1, room: size - 2, fits: size - 2 >= n + 1, best: bestPrefix(n) === prefix[k] }; at += size; return r; });
  return { nets: nets, used: at, inside: at <= 256, good: at <= 256 && nets.every(function (n) { return n.fits; }), best: at <= 256 && nets.every(function (n) { return n.best; }) };
}

if (typeof module !== "undefined") module.exports = { IP4: IP4, NetSim: NetSim, packetFilter: packetFilter, FW_PACKETS: FW_PACKETS, FW_RULES: FW_RULES, wallDecides: wallDecides, SwitchSim: SwitchSim, NatBox: NatBox, makePlan: makePlan, bestPrefix: bestPrefix };
