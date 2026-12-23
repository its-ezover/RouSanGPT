// The checks of the lab "Build a firewall": put them back into tests/test_labs.js together with the lab.
// ---------- the firewall ----------
const wall = function (ids) { const rules = ids.split(" ").map(function (id) { return { id: id, on: true }; }); return N.FW_PACKETS.map(function (p) { return N.wallDecides(rules, p[4]).act === "ACCEPT" ? 1 : 0; }).join(""); }, wanted = N.FW_PACKETS.map(function (p) { return p[3] ? 1 : 0; }).join("");
check("firewall: at the start, the answers don't come in", wall("lo ssh all") === "00101", wall("lo ssh all"));
check("firewall: --sport 443 lets a stranger in", wall("lo ssh port all") === "11101", wall("lo ssh port all"));
check("firewall: with a memory, every packet gets what it should", wall("lo ssh state all") === wanted, wall("lo ssh state all"));
check("firewall: DROP at the top stops everything", wall("all lo ssh state") === "00000", wall("all lo ssh state"));
check("firewall: without DROP, everybody comes in", wall("lo ssh state") === "11111");
