// The machines of "Try it yourself" (web/guide/sims.js and netsim.js), without a browser:  node tests/test_labs.js
"use strict";
const S = require("../web/guide/sims.js");
let failed = 0;
const check = function (name, ok, more) { console.log((ok ? "ok    " : "FAIL  ") + name + (ok || more === undefined ? "" : " -> " + JSON.stringify(more))); if (!ok) failed++; };
const names = function (s) { return s.events.map(function (e) { return e.name; }); };

// lose(sim, when): plays a machine to its end; `when` is asked for every packet and ACK on its way
function play(sim, when) { let guard = 0; const seen = new Set(); while (!sim.over && guard++ < 20000) { sim.step(.05); sim.flights.forEach(function (f) { if (!seen.has(f)) { seen.add(f); if (when && when(f, sim)) sim.lose(f); } }); } return sim; }
const once = function (kind, n) { let left = 1; return function (f) { if (left && f.kind === kind && f.n === n) { left--; return true; } return false; }; };

// ---------- windows ----------
["saw", "gbn", "sr"].forEach(function (k) { const s = play(new S.WindowSim(k, 4, 12)); check(k + ": without a loss, every packet goes out once", s.over && s.sent === 12 && !s.again && s.want === 12, [s.sent, s.again]); });
let s = play(new S.WindowSim("gbn", 4, 12), once("data", 2));
check("Go-Back-N: packet 2 lost, window 4 -> 2, 3, 4 and 5 again (as in the course)", s.over && s.again === 4 && s.thrown === 3, [s.again, s.thrown]);
check("Go-Back-N: says what is sent again", s.events.some(function (e) { return e.name === "timeout" && /2, 3, 4 and 5 go out again/.test(e.text); }), s.events);
s = play(new S.WindowSim("sr", 4, 12), once("data", 2));
check("Selective repeat: packet 2 lost -> only 2 again", s.over && s.again === 1 && !s.thrown, [s.again, s.thrown]);
check("Selective repeat: 2 to 5 are delivered together", s.events.some(function (e) { return e.name === "many" && /2, 3, 4 and 5 are delivered together/.test(e.text); }), names(s));
s = play(new S.WindowSim("gbn", 4, 12), once("ack", 3));
check("Go-Back-N: a lost ACK does no harm", s.over && !s.again && names(s).includes("cumulative"), names(s));
s = play(new S.WindowSim("sr", 4, 12), once("ack", 3));
check("Selective repeat: after a lost ACK, the packet goes out again and the receiver answers again", s.over && s.again === 1 && names(s).includes("double"), names(s));
s = play(new S.WindowSim("saw", 4, 6), once("ack", 1));
check("Stop-and-wait: after a lost ACK, the packet comes twice", s.over && s.again === 1 && names(s).includes("double") && s.want === 6, names(s));
s = play(new S.WindowSim("gbn", 4, 6), once("ack", 5));
check("Go-Back-N: the last ACK lost -> the timer saves it", s.over && s.again >= 1, [s.again, names(s)]);
// the first packet lost: the receiver has nothing to acknowledge yet
s = play(new S.WindowSim("gbn", 3, 6), once("data", 0)); check("Go-Back-N: packet 0 lost, window 3 -> 0, 1 and 2 again", s.over && s.again === 3, s.again);
// a thousand bad lines: everything arrives, in order, whatever gets lost
let bad = 0; let seed = 7; const rnd = function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
for (let i = 0; i < 1000; i++) { const k = ["saw", "gbn", "sr"][i % 3], N = 2 + i % 5; s = play(new S.WindowSim(k, N, 8), function () { return rnd() < .15; }); if (!s.over || s.want !== 8 || s.base !== 8 || s.has.some(function (x) { return !x; })) bad++; }
check("1000 bad lines: every packet arrives in the end", bad === 0, bad);

// ---------- congestion window: the course's own trace (ssthresh 8, three duplicate ACKs at cwnd 12) ----------
const trace = function (kind) { let v = { cwnd: 1, th: 8 }, out = [1]; for (let r = 1; r < 15; r++) { v = S.nextCwnd(kind, v.cwnd, v.th, r === 8 ? "3dup" : "ok"); out.push(v.cwnd); } return out; };
check("cwnd: TCP Reno, as in the course", trace("reno").join() === "1,2,4,8,9,10,11,12,9,10,11,12,13,14,15", trace("reno"));
check("cwnd: TCP Tahoe, as in the course", trace("tahoe").join() === "1,2,4,8,9,10,11,12,1,2,4,6,7,8,9", trace("tahoe"));
check("cwnd: a timeout goes back to 1, also for Reno", S.nextCwnd("reno", 20, 8, "timeout").cwnd === 1 && S.nextCwnd("reno", 20, 8, "timeout").th === 10);

// ---------- subnets ----------
let n = S.toNumber("200.23.16.42"), sub = S.subnetOf(n, 23);
check("subnet: 200.23.16.42/23", S.toAddress(sub.network) === "200.23.16.0" && S.toAddress(sub.broadcast) === "200.23.17.255" && sub.hosts === 510 && S.toAddress(sub.mask) === "255.255.254.0", sub);
check("subnet: inside and outside", S.inSubnet(S.toNumber("192.168.1.10"), S.toNumber("192.168.1.200"), 24) && !S.inSubnet(S.toNumber("192.168.1.10"), S.toNumber("192.168.1.200"), 25));
check("subnet: what is no address", [S.toNumber("1.2.3"), S.toNumber("1.2.3.256"), S.toNumber("a.b.c.d"), S.toNumber("")].every(function (x) { return x === null; }) && S.toNumber("255.255.255.255") === 4294967295);

// ---------- Dijkstra ----------
let r = new S.RouteSim({ uv: 2, ux: 1, uw: 5, vx: 2, vw: 3, xw: 3, xy: 1, wy: 1, wz: 5, yz: 2 }, "u");
check("Dijkstra: a wrong choice is explained", !r.choose("w").right && /x costs only 1/.test(r.choose("z").text), r.choose("z").text);
["x", "y", "v", "w", "z"].forEach(function (x) { r.choose(x); });
check("Dijkstra: the course's graph", r.D.v === 2 && r.D.w === 3 && r.D.x === 1 && r.D.y === 2 && r.D.z === 4 && r.hop("z") === "x" && r.hop("v") === "v" && r.rows.length === 6, r.D);
bad = 0;
for (let i = 0; i < 500; i++) {                              // always the cheapest one = the same costs as Bellman-Ford
  const links = S.routeCosts(rnd); r = new S.RouteSim(links, "u"); let guard = 0; while (r.open().length && guard++ < 9) { const b = r.best(); r.choose(r.open().find(function (x) { return r.D[x] === b; })); }
  const D = { u: 0, v: 1e9, w: 1e9, x: 1e9, y: 1e9, z: 1e9 }; for (let k = 0; k < 6; k++) Object.keys(links).forEach(function (l) { const a = l[0], b = l[1], c = links[l]; D[b] = Math.min(D[b], D[a] + c); D[a] = Math.min(D[a], D[b] + c); });
  if (r.mistakes || Object.keys(D).some(function (x) { return D[x] !== r.D[x]; })) bad++;
}
check("Dijkstra: 500 random graphs give the least costs", bad === 0, bad);

// ---------- ciphers ----------
check("Caesar: the course's example", S.caesar("meet me after the toga party", 3).replace(/ /g, "").toUpperCase() === "PHHWPHDIWHUWKHWRJDSDUWB" && S.caesar(S.caesar("Hello, World!", 7), -7) === "Hello, World!");
check("Vigenere: the course's example", S.vigenere("wearediscoveredsaveyourself", "deceptive").toUpperCase() === "ZICVTWQNGRZGVTWAVZHCQYGLMGJ" && S.vigenere(S.vigenere("attack at dawn", "lemon"), "lemon", -1) === "attack at dawn");

// ---------- RSA ----------
let k = S.rsaKeys(5, 11, 3); check("RSA: the course's keys", k.n === 55 && k.phi === 40 && k.d === 27 && S.power(9, 3, 55) === 14 && S.power(14, 27, 55) === 9, k);
check("RSA: keys that do not work are explained", /divisible by 5/.test(S.rsaKeys(5, 11, 5).bad) && /different primes/.test(S.rsaKeys(7, 7, 5).bad) && /smaller/.test(S.rsaKeys(3, 5, 11).bad));
bad = 0; const P = [3, 5, 7, 11, 13, 17, 19, 23]; P.forEach(function (p) { P.forEach(function (q) { [3, 5, 7, 11, 13, 17].forEach(function (e) { const x = S.rsaKeys(p, q, e); if (!x.bad) for (let m = 0; m < x.n; m += 7) if (S.power(S.power(m, e, x.n), x.d, x.n) !== m) bad++; }); }); });
check("RSA: every key pair of the lab decrypts what it encrypts", bad === 0, bad);

// ---------- the hands-on labs (web/guide/netsim.js): two routers ----------
const N = require("../web/guide/netsim.js");
const run = function (net, device, lines) { let said = []; lines.split(";").forEach(function (l) { said = net.exec(device, l.trim()); }); return said; };
const R1 = "en;conf t;hostname R1;int g0/0;ip add 192.168.1.1 255.255.255.0;no shut;int s0/0/0;ip address 10.0.0.1 255.255.255.252;clock rate 64000;no shutdown;exit", R2 = "enable;configure terminal;interface GigabitEthernet0/0;ip address 192.168.2.1 255.255.255.0;no shutdown;interface serial0/0/0;ip address 10.0.0.2 255.255.255.252;no shutdown;exit";
const pcs = function (net) { run(net, "PC1", "ipconfig 192.168.1.10 255.255.255.0 192.168.1.1"); run(net, "PC2", "ipconfig 192.168.2.10 255.255.255.0 192.168.2.1"); return net; };
const wired = function () { const net = pcs(new N.NetSim()); run(net, "R1", R1); run(net, "R2", R2); return net; };
let net = pcs(new N.NetSim());
check("routers: every port is off at the start", !net.ping("PC1", "192.168.1.1").ok && !net.up("R1", "g0/0"));
run(net, "R1", "en;conf t;int g0/0;ip address 192.168.1.1 255.255.255.0"); check("routers: an address alone is not enough", !net.ping("PC1", "192.168.1.1").ok);
run(net, "R1", "no shutdown"); check("routers: after no shutdown, the gateway answers", net.ping("PC1", "192.168.1.1").ok);
check("routers: a wrong command is explained", /Invalid/.test(run(net, "R1", "end;foo bar").join(" ")), run(net, "R1", "foo bar"));
check("routers: an unfinished command is explained", /Incomplete/.test(run(net, "R1", "conf t;ip route 1.2.3.0").join(" ")));
net = wired(); let there = net.ping("PC1", "192.168.2.10");
check("routers: without a route, R1 throws the ping away", !there.ok && !there.home.length && /R1/.test(there.why), there);
run(net, "R1", "ip route 192.168.2.0 255.255.255.0 10.0.0.2"); there = net.ping("PC1", "192.168.2.10");
check("routers: with one route only, the answer finds no way back", !there.ok && there.home.length > 0 && /R2/.test(there.why), there);
run(net, "R2", "ip route 192.168.1.0 255.255.255.0 10.0.0.1"); check("routers: with both routes, the ping comes back", net.ping("PC1", "192.168.2.10").ok && net.ping("PC2", "192.168.1.10").ok);
net = wired(); run(net, "R1", "router rip;version 2;no auto-summary;network 192.168.1.0;network 10.0.0.0"); check("RIP on one router only: nothing learned", !net.ping("PC1", "192.168.2.10").ok);
run(net, "R2", "router rip;version 2;no auto-summary;network 192.168.2.0;network 10.0.0.0"); check("RIP on both: the routes are learned", net.ping("PC1", "192.168.2.10").ok && /R +192\.168\.2\.0/.test(run(net, "R1", "end;show ip route").join("\n")), run(net, "R1", "show ip route"));
net = wired(); run(net, "R1", "router ospf 1;network 192.168.1.0 0.0.0.255 area 0;network 10.0.0.0 0.0.0.3 area 0"); run(net, "R2", "router ospf 7;network 192.168.2.0 0.0.0.255 area 0;network 10.0.0.0 0.0.0.3 area 0");
check("OSPF: the process numbers may be different", net.ping("PC1", "192.168.2.10").ok && /O +192\.168\.2\.0/.test(run(net, "R1", "end;show ip route").join("\n")));
net = wired(); run(net, "R1", "router ospf 1;network 192.168.1.0 0.0.0.255 area 0;network 10.0.0.0 0.0.0.3 area 1"); run(net, "R2", "router ospf 1;network 192.168.2.0 0.0.0.255 area 0;network 10.0.0.0 0.0.0.3 area 0"); check("OSPF: different areas on one line don't talk", !net.ping("PC1", "192.168.2.10").ok);
const faults = []; for (let k = 0; k < 8; k++) { const b = new N.NetSim(); b.broken(k); const r = b.ping("PC1", "192.168.2.10"); faults.push([k, r.ok, r.why, b.learned]); }
check("broken networks: all eight really don't work, each with a reason and an explanation", faults.every(function (f) { return !f[1] && f[2] && f[3]; }) && new Set(faults.map(function (f) { return f[3]; })).size === 8, faults);
check("a ready network works", new N.NetSim().ready().ping("PC1", "192.168.2.10").ok);

// ---------- the display filter: the same packets as the real Wireshark ----------
const CAPTURE = new Function(require("fs").readFileSync(require("path").join(__dirname, "../web/guide/capture.js"), "utf8") + "; return CAPTURE;")();
const TSHARK = [                                             // what "tshark -r first-capture.pcap -Y ..." answered
  ["dns", "7-8 23-24"],
  ["http", "12 14 16 18"],
  ["tcp", "9-22 25-35"],
  ["udp", "1-4 7-8 23-24"],
  ["arp", "5-6"],
  ["icmp", "36-39"],
  ["dhcp", "1-4"],
  ["bootp", "1-4"],
  ["tls", "28-31 34-35"],
  ["ip.addr == 198.51.100.7", "9-22 36-39"],
  ["ip.src == 192.168.1.10 && tcp", "9 11-12 15-17 19-20 22 25 27-28 30 35"],
  ["tcp.port == 443", "25-35"],
  ["tcp.flags.syn == 1", "9-10 25-26"],
  ["tcp.flags.syn == 1 && tcp.flags.ack == 0", "9 25"],
  ["tcp.flags.syn==1 and tcp.flags.ack==1", "10 26"],
  ["!arp", "1-4 7-39"],
  ["not dns and not tcp", "1-6 36-39"],
  ["dns || arp", "5-8 23-24"],
  ["http.request", "12 16"],
  ["http.request.method == \"POST\"", "16"],
  ["http.response.code == 200", "14 18"],
  ["tls.handshake.type == 1", "28"],
  ["frame contains \"password\"", "14 16-17"],
  ["tcp.analysis.retransmission", "17"],
  ["frame.number > 30", "31-39"],
  ["frame.len >= 200", "1-4 14 16-17 28-29 31-34"],
  ["ip.addr == 192.168.1.0/24", "2 4 7-39"],
  ["ip.dst == 203.0.113.0/24", "7 23"],
  ["(dns or http) and ip.src == 192.168.1.10", "7 12 16 23"],
  ["tcp.flags.fin == 1", "20-21"],
  ["ip.addr != 198.51.100.7", "1-4 7-8 23-35"],
  ["icmp.type == 8", "36 38"],
  ["eth.dst == ff:ff:ff:ff:ff:ff", "1 3 5"],
  ["tcp.srcport == 80 || udp.srcport == 53", "8 10 13-14 18 21 24"],
  ["dns.flags.response == 1", "8 24"],
  ["http contains \"login\"", "12 14 16"],
  ["tcp.stream == 1", "25-35"],
  ["ip.ttl < 60", "8 10 13-14 18 21 24 26 29 31-34 37 39"],
  ["tcp.len > 0", "12 14 16-18 28-35"],
  ["udp.port == 53", "7-8 23-24"],
  ["dns.a == 198.51.100.7", "8"],
  ["tcp.seq == 102", "15-17"],
  ["dns.qry.name == \"shop.example\"", "7-8"],
  ["ip.ttl == 0x40", "1-4 7 9 11-12 15-17 19-20 22-23 25 27-28 30 35-36 38"]
];
const range = function (a) { const r = []; a.forEach(function (n) { const l = r[r.length - 1]; if (l && l[1] === n - 1) l[1] = n; else r.push([n, n]); }); return r.map(function (x) { return x[0] === x[1] ? "" + x[0] : x[0] + "-" + x[1]; }).join(" "); };
const wrong = TSHARK.filter(function (t) { const f = N.packetFilter(t[0], CAPTURE); return !f.ok || range(CAPTURE.filter(f.test).map(function (p) { return p[0]; })) !== t[1]; });
check("display filter: " + TSHARK.length + " filters find what tshark finds", wrong.length === 0, wrong);
check("display filter: a mistake is explained", ["ip.addr ==", "dnss", "(dns", "tcp.port = 80", "== 5", "dns &&"].every(function (f) { const r = N.packetFilter(f, CAPTURE); return !r.ok && r.why.length > 8; }));
check("display filter: nothing written shows everything", CAPTURE.filter(N.packetFilter("", CAPTURE).test).length === CAPTURE.length);

// ---------- the firewall ----------
const wall = function (ids) { const rules = ids.split(" ").map(function (id) { return { id: id, on: true }; }); return N.FW_PACKETS.map(function (p) { return N.wallDecides(rules, p[4]).act === "ACCEPT" ? 1 : 0; }).join(""); }, wanted = N.FW_PACKETS.map(function (p) { return p[3] ? 1 : 0; }).join("");
check("firewall: at the start, the answers don't come in", wall("lo ssh all") === "00101", wall("lo ssh all"));
check("firewall: --sport 443 lets a stranger in", wall("lo ssh port all") === "11101", wall("lo ssh port all"));
check("firewall: with a memory, every packet gets what it should", wall("lo ssh state all") === wanted, wall("lo ssh state all"));
check("firewall: DROP at the top stops everything", wall("all lo ssh state") === "00000", wall("all lo ssh state"));
check("firewall: without DROP, everybody comes in", wall("lo ssh state") === "11111");

// ---------- switch, NAT and address plan ----------
const sw = new N.SwitchSim(function () { return .5; }), said = ["all", 1, 2, "all", 3].map(function (c) { const r = sw.decide(c); sw.next(); return [r.ok, r.kind]; });
check("switch: unknown to all, known to one port, broadcast to all", said.every(function (x) { return x[0]; }) && said.map(function (x) { return x[1]; }).join() === "unknown,known,known,broadcast,known", said);
let calm = true; for (let k = 0; k < 300; k++) { const z = new N.SwitchSim(); for (let i = 0; i < 12; i++) { const f = z.frame, w = f[1] !== "ALL" && z.table[f[1]] || "all"; if (!z.decide(w).ok || f[0] === f[1]) calm = false; z.next(); } } check("switch: there is always exactly one right answer", calm);
const nb = new N.NatBox(), first = nb.answer(); check("NAT: the first laptop gets port 5001", first === "138.76.29.7:5001" && nb.choices().includes(first), nb.choices()); check("NAT: a wrong choice changes nothing", !nb.decide("10.0.0.1:3345").ok && nb.table.length === 0);
const way = []; while (nb.todo) { way.push(nb.answer()); nb.decide(nb.answer()); } check("NAT: the way of all six packets", way.join(" ") === "138.76.29.7:5001 138.76.29.7:5002 10.0.0.2:3345 10.0.0.1:3345 138.76.29.7:5001 drop", way);
const plan = N.makePlan([50, 20, 1], [26, 27, 30]); check("plan: the example of the lesson: 0, 64 and 96", plan.best && plan.nets.map(function (n) { return n.from; }).join() === "0,64,96", plan);
check("plan: 30 PCs and a router don't fit into a /27", N.bestPrefix(30) === 26 && N.bestPrefix(29) === 27 && !N.makePlan([30, 5, 1], [27, 29, 30]).good); check("plan: too large is not inside the block", !N.makePlan([50, 20, 1], [25, 25, 30]).inside);

const map = new Set(require("../course_map.json").topics.map(function (t) { return t.id; })), gone = []; ["lab", "lab2", "lab3", "lab4"].forEach(function (f) { const text = require("fs").readFileSync(__dirname + "/../web/guide/" + f + ".js", "utf8"); (text.match(/topics: \[[^\]]*\]/g) || []).forEach(function (m) { m.match(/"[^"]+"/g).forEach(function (x) { if (!map.has(x.slice(1, -1))) gone.push(x); }); }); });
check("every lab belongs to a topic of the course guide", !gone.length, gone);

// ---------- the labs of information security (web/guide/infosim.js) ----------
const I = require("../web/guide/infosim.js"), sara = { owner: true, group: true }, omar = { group: true }, huda = {};
check("rights: 640 is rw-r-----", I.letters(0o640) === "rw-r-----" && I.letters(0o711) === "rwx--x--x", I.letters(0o640));
check("rights: 640, the owner writes, the group reads, the others get nothing", I.mayI(0o640, sara, "w") && I.mayI(0o640, omar, "r") && !I.mayI(0o640, omar, "w") && !I.mayI(0o640, huda, "r"));
check("rights: the first yes decides, also when it is worse", !I.mayI(0o040, sara, "r") && I.mayI(0o040, omar, "r"));
const S12 = function (n, o) { return I.copyText("x".repeat(n), o || {}); };
check("stack: 11 letters fit, 12 don't", S12(11).end === "fine" && S12(12).end === "luck", [S12(11).end, S12(12).end]);
check("stack: with 20 letters, the zero lands in the return address (as in the lesson)", S12(19).end === "luck" && S12(20).end === "crash" && S12(20).bytes.findIndex(function (b) { return b.part === "back"; }) === 20);
check("stack: the canary sees it first, and a copy that counts never runs over", S12(12, { canary: true }).end === "canary" && S12(40, { counts: true }).end === "fine" && S12(40, { counts: true }).cut);
check("query: a name is found, O'Brien breaks the glued sentence, and the gap repairs it", I.askStaff("omar", "glue").rows[0][1] === 118 && /syntax error/.test(I.askStaff("O'Brien", "glue").error) && I.askStaff("O'Brien", "gap").rows[0][1] === 204);
check("query: with a gap, no text changes the sentence", ["Sara", "'", "x' y", "?"].every(function (n) { return I.askStaff(n, "gap").sql[0][0] === "SELECT room FROM staff WHERE name = ?" && !I.askStaff(n, "gap").error; }));
const orders = I.bankOrders(); check("race: six orders, four of them lose 100", orders.length === 6 && orders.filter(function (o) { return o.lost === 100; }).length === 4 && orders.every(function (o) { return o.lost === 0 || o.lost === 100; }), orders);
let never = true; for (let m = 0; m < 256; m++) { const b = new I.BankSim(true); for (let k = 0; k < 8; k++) b.step(m >> k & 1); if (b.lost) never = false; } check("race: with a lock, nothing is ever lost", never);
let same = true; for (let b = 0; b < 256; b++) if (I.toyBlock(I.toyBlock(b, false), true) !== b) same = false; check("modes: the small cipher can be undone", same);
const pic = I.allPoints(), damage = function (m) { const c = I.toyMode(pic, m, false); c[12 * 48 + 17] ^= 1; const d = I.toyMode(c, m, true); return d.map(function (v, i) { return v !== pic[i] ? i : -1; }).filter(function (i) { return i >= 0; }); };
check("modes: decrypted, the picture is the same again", ["ecb", "cbc", "ctr"].every(function (m) { return I.toyMode(I.toyMode(pic, m, false), m, true).join() === pic.join(); }));
check("modes: one broken point: a block in ECB, a block and one point in CBC, one point in CTR", damage("ecb").every(function (i) { return i >= 592 && i < 596; }) && damage("ecb").length > 1 && damage("cbc").filter(function (i) { return i >= 596; }).length === 1 && damage("ctr").length === 1, [damage("ecb"), damage("cbc"), damage("ctr")]);
const blocks = function (m) { const c = I.toyMode(pic, m, false), s = new Set(); for (let i = 0; i < c.length; i += 4) s.add(c.slice(i, i + 4).join("")); return s.size; }; check("modes: ECB repeats equal blocks, the others don't", blocks("ecb") < 20 && blocks("cbc") > 130 && blocks("ctr") > 130, [blocks("ecb"), blocks("cbc"), blocks("ctr")]);

console.log(failed ? failed + " failed" : "all good"); process.exit(failed ? 1 : 0);
