"""Calculators of the lesson plans: every number a plan says is worked out here from the
plan's inputs (or the student's own numbers), the same way its figure works it out.

Each calculator takes its inputs as keyword arguments (numbers may come as text) and
returns (facts, values): facts in words for the checks, values to fill the plan's
"{name}" templates. The values repeat the inputs, so a plan can say them too.
"""
import math
import re


def _f(v):
    return float(str(v).replace(",", ""))


def _i(v):
    return int(float(str(v).replace(",", "")))


def num(v, digits=3):
    """A number as the figures write it: 5, 0.25, 1.333 (never 5.0)."""
    v = float(v)
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.{digits}f}".rstrip("0").rstrip(".")


def _short(v):
    return f"{float(f'{v:.3g}'):g}" if v else "0"


def _mbps(bps):
    return num(_f(bps) / 1e6)


# ---------- Computer Networks ----------

def store_forward(L_bits=12000, R_bps=10_000_000, prop_ms=2, links=3, packets=1, **_):
    """One packet over N store-and-forward links: N (L/R + d); P packets: (N + P - 1) L/R
    plus N d (the end_to_end_delay figure's inputs are [L, R, d, links])."""
    L, R, d, n, p = _f(L_bits), _f(R_bps), _f(prop_ms), _i(links), _i(packets)
    if L <= 0 or R <= 0 or d < 0 or not 1 <= n <= 6 or p < 1:
        raise ValueError("L and R must be above 0, d 0 or more, links from 1 to 6, packets 1 or more")
    t = L / R * 1000
    total = n * (t + d)
    many = (n + p - 1) * t + n * d
    values = {"L": num(L), "R": num(R), "R_mbps": _mbps(R), "d": num(d), "links": str(n), "routers": str(n - 1),
              "packets": str(p), "trans": num(t), "hop": num(t + d), "total": num(total), "many": num(many),
              "fig_L": str(L_bits), "fig_R": str(R_bps)}
    facts = {"transmission": f"L/R = {num(L)} / {num(R)} = {num(t)} ms per link",
             "total": f"{n} x ({num(t)} + {num(d)}) = {num(total)} ms"}
    return facts, values


def packet_delay(L_bits=1000, R_bps=1_000_000, distance_km=2000, speed=2e8, rate_pps=500, **_):
    """The four sources of nodal delay with numbers: d_trans = L/R, d_prop = d/s, and the
    traffic intensity La/R."""
    L, R, dist, s, a = _f(L_bits), _f(R_bps), _f(distance_km), _f(speed), _f(rate_pps)
    if L <= 0 or R <= 0 or dist < 0 or s <= 0 or a < 0:
        raise ValueError("give L, R and s above 0, and a distance and arrival rate of 0 or more")
    trans, prop, rho = L / R * 1000, dist * 1000 / s * 1000, L * a / R
    values = {"L": num(L), "R": num(R), "R_mbps": _mbps(R), "dist": num(dist), "speed": f"{s:.0e}".replace("+0", ""),
              "a": num(a), "trans": num(trans), "prop": num(prop), "rho": num(rho, 2),
              "queue_word": "small" if rho < 0.5 else "large" if rho < 1 else "infinite: the queue keeps growing"}
    facts = {"d_trans": f"L/R = {num(trans)} ms", "d_prop": f"d/s = {num(prop)} ms", "La/R": num(rho, 2)}
    return facts, values


def packet_vs_circuit(link_mbps=1, user_mbps=0.1, users=35, p=0.1, **_):
    link, user, n, q = _f(link_mbps), _f(user_mbps), _i(users), _f(p)
    if not (0 < q < 1 and 1 <= n <= 200 and link > 0 and user > 0):
        raise ValueError("give link and user rates above 0, users from 1 to 200 and p between 0 and 1")
    limit = int(link / user + 1e-9)
    over = sum(math.comb(n, k) * q ** k * (1 - q) ** (n - k) for k in range(limit + 1, n + 1))
    mean, sd = n * q, math.sqrt(n * q * (1 - q))
    z = (limit + 1 - mean) / sd                                   # "limit + 1 or more" by the central limit theorem
    clt = 0.5 * math.erfc(z / math.sqrt(2))
    values = {"link": num(link), "user": num(user), "users": str(n), "p": num(q), "p_pct": num(q * 100),
              "limit": str(limit), "limit1": str(limit + 1), "over": f"{over:.4f}", "over6": f"{over:.6f}",
              "all": f"{q ** n:.3g}", "mean": num(mean), "sd": num(sd), "z": f"{z:.2f}", "phi": f"{1 - clt:.3f}",
              "clt": f"{clt:.3f}", "below": f"{1 - over:.5f}"}
    return {"circuit": f"{limit} users", "packet": f"P(more than {limit} active) = {over:.4f}"}, values


def ch1_homework(**_):
    """Every answer of the chapter 1 suggested questions (Ch1_suggested-questions.pdf), from the
    sheet's own numbers: Q2 file transfer, Q3 propagation vs transmission, Q4 voice packets, Q5
    binomial users, Q6 bandwidth-delay product, Q7 message segmentation."""
    v = {}
    # Q2: 100,000 bits over 5 Mbps, 45 ms propagation, 500-bit packets, 10 packets per 45 ms
    F, R, prop, L, burst = 100_000, 5e6, 45.0, 500, 10
    n = F // L
    v.update(q2_trans=num(F / R * 1000), q2a=num(F / R * 1000 + prop), q2_n=str(n), q2_pkt=num(L / R * 1000),
             q2_wait=num((n - 1) * 2 * prop / 1000, 3), q2b=num((n * L / R * 1000 + (n - 1) * 2 * prop + prop) / 1000, 3),
             q2_bursts=str(n // burst), q2c=num(n // burst * prop))
    # Q3 (e): s = 2.5e8 m/s, L = 1000 bits, R = 10 Mbps: d_prop = d_trans
    s, L3, R3 = 2.5e8, 1000, 10e6
    v.update(q3_trans=num(L3 / R3 * 1000, 3), q3_m=num(s * L3 / R3), q3_km=num(s * L3 / R3 / 1000))
    # Q4: 56 kbps voice, 100-byte packets, 1.54 Mbps link, 1 ms propagation
    pack, trans = 800 / 56e3 * 1000, 800 / 1.54e6 * 1000
    v.update(q4_pack=f"{pack:.2f}", q4_trans=f"{trans:.2f}", q4=f"{pack + trans + 1:.1f}", q4_exact=f"{pack + trans + 1:.3f}",
             q4_3km=f"{pack + trans + 3e3 / 3e8 * 1000:.2f}")
    # Q5: 3 Mbps link, 100 kbps per user, active 30% of the time, 40 users
    users, q, need = 40, 0.3, 30
    exactly = math.comb(users, need) * q ** need * (1 - q) ** (users - need)
    more = sum(math.comb(users, k) * q ** k * (1 - q) ** (users - k) for k in range(need + 1, users + 1))
    v.update(q5a=str(int(3e6 / 100e3 + 1e-9)), q5b=num(q), q5c=f"{exactly:.3g}", q5d=f"{more:.3g}")
    # Q6: 20 Mbps, 375,000 km at 3e8 m/s; a 900,000-bit file; 20 packets of 45,000 bits
    R6, d6, c = 20e6, 375_000e3, 3e8
    tprop = d6 / c
    v.update(q6_prop=num(tprop, 3), q6a=num(R6 * tprop / 1e6), q6c=num(c / R6), q6e=num(900_000 / R6 + tprop, 3),
             q6_pkt=num(45_000 / R6 * 1000, 3), q6f=num(20 * 45_000 / R6 + 19 * 2 * tprop + tprop, 3))
    # Q7: a 7.5 Mbit message over links of 3, 2.5 and 3 Mbps; packets of 3000 bits
    M, rates, P = 7.5e6, (3e6, 2.5e6, 3e6), 3000
    v.update(q7_first=num(M / rates[0]), q7a=num(sum(M / r for r in rates)), q7_pkt=num(P / rates[0] * 1000),
             q7_second=num(2 * P / rates[0] * 1000), q7_slow=num(P / rates[1] * 1000),
             q7c=num((P / rates[0] + 3000 * P / rates[1] + P / rates[2]), 3),
             q7c_2500=num((P / rates[0] + int(M / P) * P / rates[1] + P / rates[2]), 3), q7_count=str(int(M / P)),
             q7_first_end=num((P / rates[0] + P / rates[1] + P / rates[2]) * 1000))
    facts = {"Q2": f"{v['q2a']} ms; {v['q2b']} s; {v['q2c']} ms", "Q3": f"{v['q3_km']} km", "Q4": f"{v['q4']} ms",
             "Q5": f"{v['q5a']} users; p = {v['q5b']}; {v['q5c']}; {v['q5d']}",
             "Q6": f"{v['q6a']} Mb; {v['q6c']} m; {v['q6e']} s; {v['q6f']} s", "Q7": f"{v['q7a']} s; {v['q7c']} s"}
    return facts, v


def ch3_homework(**_):
    """The numeric answers of the chapter 3 exercises (Ch3 HW.pdf): Q1 stop-and-wait utilization
    and the window for 95%, Q2 segments and transfer time of a 50 MB file."""
    v = {}
    L, R, rtt = 1500 * 8, 10e6, 10.0                      # Q1: 1500-byte packets, 10 Mbps, RTT 10 ms
    t = L / R * 1000
    u = t / (rtt + t)
    n95 = math.ceil(0.95 * (rtt + t) / t)
    v.update(q1_bits=str(L), q1_t=num(t), q1_cycle=num(rtt + t), q1_u=f"{u * 100:.2f}", q1_n_exact=f"{0.95 * (rtt + t) / t:.2f}",
             q1_n=str(n95), q1_un=f"{min(1, n95 * u) * 100:.1f}", q1_u8=f"{8 * u * 100:.1f}")
    F, mss, hdr, R2 = 50e6, 1460, 75, 10e6                 # Q2: 50 MB, MSS 1460 bytes, 75 header bytes, 10 Mbps
    segs = math.ceil(F / mss)
    total = F + segs * hdr
    v.update(q2_exact=f"{F / mss:.1f}", q2_segs=str(segs), q2_hdr=num(segs * hdr), q2_total=num(total),
             q2_mb=f"{total / 1e6:.2f}", q2_s=f"{total * 8 / R2:.2f}", q2_bare=num(F * 8 / R2))
    facts = {"Q1": f"U = {v['q1_u']}%; N = {v['q1_n']}", "Q2": f"{segs} segments; {v['q2_mb']} MB; {v['q2_s']} s"}
    return facts, v


def throughput(Rs_mbps=2, Rc_mbps=1, R_mbps=10, connections=10, **_):
    rs, rc, r, n = _f(Rs_mbps), _f(Rc_mbps), _f(R_mbps), _i(connections)
    if min(rs, rc, r) <= 0 or n < 1:
        raise ValueError("rates must be above 0 and there is at least 1 connection")
    share = r / n
    best = min(rs, rc, share)
    name = "the server's link Rs" if best == rs else "the client's link Rc" if best == rc else "the shared link R/" + str(n)
    values = {"Rs": num(rs), "Rc": num(rc), "R": num(r), "n": str(n), "share": num(share), "tput": num(best),
              "bottleneck": name, "two": num(min(rs, rc)), "two_name": "Rs" if rs <= rc else "Rc"}
    return {"throughput": f"min({num(rs)}, {num(rc)}, {num(r)}/{n}) = {num(best)} Mbps"}, values


def http_response_time(rtt_ms=100, objects=10, transmit_ms=0, parallel=5, base_ms=None, **_):
    """The four HTTP cases of the slides (2-29 to 2-37) and the course's P10: the base file takes
    base_ms to transmit (default: transmit_ms, as each object), each object transmit_ms. Parallel
    connections each get the full rate (the slides' "no window limit" assumption)."""
    rtt, k, t, par = _f(rtt_ms), _i(objects), _f(transmit_ms), max(1, _i(parallel))
    tb = t if base_ms in (None, "") else _f(base_ms)
    if rtt < 0 or t < 0 or tb < 0 or not 0 <= k <= 1000 or rtt + t <= 0:
        raise ValueError("give an RTT and transmit times of 0 or more (not both 0) and 0 to 1000 objects")
    base = 2 * rtt + tb
    rounds = math.ceil(k / par)
    values = {"rtt": num(rtt), "objects": str(k), "t": num(t), "tb": num(tb), "parallel": str(par),
              "one": num(base), "obj_one": num(2 * rtt + t), "obj_p": num(rtt + t),
              "np_serial": num(base + k * (2 * rtt + t)), "rounds": str(rounds),
              "np_parallel": num(base + rounds * (2 * rtt + t)),
              "p_serial": num(base + k * (rtt + t)), "p_pipe": num(base + rtt + k * t), "k1": str(k + 1),
              "kt": num(k * t), "np_all": num(base + min(k, 1) * (2 * rtt + t))}    # every object in parallel
    for key in ("np_serial", "np_parallel", "np_all", "p_serial", "p_pipe", "one"):
        values[key + "_s"] = num(float(values[key]) / 1000, 3)
    return {"non-persistent": f"(2 RTT + tb) + {k} x (2 RTT + t) = {values['np_serial']} ms",
            "parallel": f"(2 RTT + tb) + {rounds} x (2 RTT + t) = {values['np_parallel']} ms",
            "persistent": f"{values['p_serial']} ms; pipelined {values['p_pipe']} ms"}, values


def access_delay(L_bits=850000, R_bps=15e6, beta=16, internet_s=3, miss=0.4, **_):
    """The course's P9 (Kurose P2.9, Figure 2.12): access delay D/(1 - D beta), D = L/R, plus the
    Internet delay; with a cache, only the misses cross the access link (a hit takes about 0 s)."""
    L, R, b, net, m = _f(L_bits), _f(R_bps), _f(beta), _f(internet_s), _f(miss)
    if min(L, R) <= 0 or b < 0 or net < 0 or not 0 <= m <= 1:
        raise ValueError("L and R must be above 0, beta and the Internet delay 0 or more, the miss rate 0 to 1")
    D = L / R
    rho = D * b
    if rho >= 1:
        raise ValueError(f"the traffic intensity D beta = {rho:.3f} is 1 or more: the queue grows without end")
    access = D / (1 - rho)
    rho_c = m * rho
    access_c = D / (1 - rho_c)
    miss_total = access_c + net
    values = {"L": num(L), "R_mbps": num(R / 1e6), "beta": num(b), "net": num(net), "miss": num(m),
              "hit": num(1 - m), "hit_pct": num((1 - m) * 100), "miss_pct": num(m * 100),
              "D": f"{D:.4f}", "rho": f"{rho:.3f}", "access": f"{access:.2f}", "total": f"{access + net:.2f}",
              "rho_c": f"{rho_c:.3f}", "access_c": f"{access_c:.3f}", "miss_total": f"{miss_total:.3f}",
              "avg_c": f"{m * miss_total:.2f}", "access1": f"{access:.1f}", "total1": f"{access + net:.1f}"}
    return {"no cache": f"D = {values['D']} s, D beta = {values['rho']}, access delay = {values['access']} s, "
                        f"total = {values['total']} s",
            "with cache": f"{m:g} x (D/(1 - {m:g} D beta) + {net:g}) = {m:g} x {values['miss_total']} = "
                          f"{values['avg_c']} s"}, values


def file_distribution(F_gbits=15, us_mbps=30, d_mbps=2, u_mbps=1, N=100, **_):
    """Client-server vs P2P: D_cs = max(NF/us, F/dmin), D_p2p = max(F/us, F/dmin, NF/(us + N u))."""
    F, us, d, u, n = _f(F_gbits) * 1000, _f(us_mbps), _f(d_mbps), _f(u_mbps), _i(N)
    if min(F, us, d) <= 0 or u < 0 or n < 1:
        raise ValueError("F, us and dmin must be above 0, u 0 or more and N at least 1")
    cs = max(n * F / us, F / d)
    p2p = max(F / us, F / d, n * F / (us + n * u))
    values = {"F": num(_f(F_gbits)), "F_mb": num(F), "us": num(us), "d": num(d), "u": num(u), "N": str(n),
              "cs_upload": num(n * F / us, 1), "cs_down": num(F / d, 1), "cs": num(cs, 1),
              "p2p_seed": num(F / us, 1), "p2p_all": num(n * F / (us + n * u), 1), "p2p": num(p2p, 1),
              "cs_min": num(cs / 60, 1), "p2p_min": num(p2p / 60, 1)}
    return {"client-server": f"{values['cs']} s", "P2P": f"{values['p2p']} s"}, values


def utilization(L_bits=8000, R_bps=1e9, rtt_ms=30, N=3, **_):
    L, R, rtt, n = _f(L_bits), _f(R_bps), _f(rtt_ms), _i(N)
    if L <= 0 or R <= 0 or rtt < 0 or not 1 <= n <= 8:
        raise ValueError("L and R must be above 0, RTT 0 or more, and N from 1 to 8")
    t = L / R * 1000
    u1, un = t / (rtt + t), min(1.0, n * t / (rtt + t))
    values = {"L": num(L), "R_gbps": num(R / 1e9), "R_mbps": num(R / 1e6), "rtt": num(rtt), "N": str(n),
              "t": _short(t), "u1": _short(u1), "un": _short(un), "cycle": num(rtt + t, 3),
              "rate_kbps": num(L / ((rtt + t) / 1000) / 1000, 0), "fig_R": str(R_bps)}
    return {"L/R": f"{_short(t)} ms", "U": f"{_short(u1)}; {n} pipelined: {_short(un)}"}, values


def tcp_rtt(samples="106, 120, 140, 90, 115", est=100, dev=5, alpha=0.125, beta=0.25, est_first=False, **_):
    """est_first=False is the solutions manual's order (DevRTT from the old EstimatedRTT, as RFC 6298);
    True updates EstimatedRTT first, as the course's chapter 3 answer sheet does."""
    xs = [_f(v) for v in re.split(r"[,\s]+", str(samples).strip()) if v]
    e, dv, a, b = _f(est), _f(dev), _f(alpha), _f(beta)
    if not xs or min(xs) <= 0 or e < 0 or dv < 0 or not (0 < a <= 1 and 0 < b <= 1):
        raise ValueError("give SampleRTTs above 0 and alpha and beta between 0 and 1")
    e0, d0 = e, dv
    rows = []
    first = str(est_first).strip().lower() in ("1", "true", "yes")
    for s in xs[:12]:
        if first:
            e = (1 - a) * e + a * s
            dv = (1 - b) * dv + b * abs(s - e)
        else:
            dv = (1 - b) * dv + b * abs(s - e)
            e = (1 - a) * e + a * s
        rows.append((s, dv, e, e + 4 * dv))
    def f2(v):
        return num(v, 2) if abs(v - round(v)) < 1e-9 else f"{v:.2f}"
    s1, dv1, e1, t1 = rows[0]
    values = {"samples": ", ".join(num(x) for x in xs), "est0": num(e0), "dev0": num(d0), "alpha": num(a),
              "beta": num(b), "s1": num(s1), "diff1": num(abs(s1 - e0)), "dev1": f2(dv1), "est1": f2(e1),
              "to1": f2(t1), "estN": f2(rows[-1][2]), "devN": f2(rows[-1][1]), "toN": f2(rows[-1][3]),
              "n": str(len(rows)), "a_keep": num(1 - a), "b_keep": num(1 - b)}
    for i, (_s, d_, e_, t_) in enumerate(rows[:5], 1):
        values.update({f"dev{i}_3": f"{d_:.3f}", f"est{i}_3": f"{e_:.3f}", f"to{i}_3": f"{t_:.3f}"})
    return {"first": f"Est = {f2(e1)}, Dev = {f2(dv1)}, Timeout = {f2(t1)}"}, values


def internet_checksum(words="0110011001100000 0101010101010101 1000111100001100", **_):
    ws = [w for w in re.split(r"[,\s]+", str(words).strip()) if w]
    vals = [int(w, 16) if w.lower().startswith("0x") else int(w, 2) for w in ws]
    if len(vals) < 2 or any(not 0 <= v < 1 << 16 for v in vals):
        raise ValueError("give at least two 16-bit words")
    total, wraps = 0, 0
    sums = []
    for v in vals:
        total += v
        if total >> 16:
            total = (total & 0xFFFF) + 1
            wraps += 1
        sums.append(format(total, "016b"))
    check = total ^ 0xFFFF
    values = {"w1": format(vals[0], "016b"), "w2": format(vals[1], "016b"), "count": str(len(vals)),
              "sum2": sums[1], "sum": sums[-1], "checksum": format(check, "016b"), "hex": f"0x{check:04X}",
              "wraps": str(wraps), "words_list": " ".join(format(v, "016b") for v in vals)}
    return {"checksum": values["checksum"]}, values


def crc(data="101110", generator="1001", **_):
    d, g = str(data).replace(" ", ""), str(generator).replace(" ", "")
    if not re.fullmatch(r"[01]+", d) or not re.fullmatch(r"1[01]+", g):
        raise ValueError("D and G are bits, and G starts with 1 and has at least 2 bits")
    r = len(g) - 1
    work = list(d + "0" * r)
    for i in range(len(d)):
        if work[i] == "1":
            for j in range(len(g)):
                work[i + j] = "0" if work[i + j] == g[j] else "1"
    rem = "".join(work[-r:])
    values = {"D": d, "G": g, "r": str(r), "zeros": "0" * r, "padded": d + "0" * r, "R": rem, "sent": d + rem}
    return {"R": rem}, values


def ip_fragmentation(size=4000, mtu=1500, header=20, ident=777, **_):
    size, mtu, header = _i(size), _i(mtu), _i(header)
    if not (header < mtu and header < size <= 65535):
        raise ValueError("the datagram must be bigger than its header, and the MTU bigger than the header")
    data = size - header
    per = (mtu - header) // 8 * 8
    frags, off, left = [], 0, data
    while left > 0:
        part = min(per, left)
        left -= part
        frags.append((part + header, off // 8, part))
        off += part
    last = frags[-1]
    values = {"size": str(size), "mtu": str(mtu), "header": str(header), "id": str(ident), "data": str(data),
              "per": str(per), "count": str(len(frags)), "first_len": str(frags[0][0]),
              "second_off": str(frags[1][1]) if len(frags) > 1 else "0", "last_len": str(last[0]),
              "last_off": str(last[1]), "last_data": str(last[2]), "per8": str(per // 8)}
    return {"fragments": f"{len(frags)} fragments"}, values


def tcp_congestion(ssthresh=8, rounds=15, events="8:3dup", variant="both", **_):
    """The same trace as the tcp_congestion figure (net_visuals._cwnd_trace)."""
    import net_visuals
    th, n = _f(ssthresh), _i(rounds)
    if not 2 <= th <= 64 or not 2 <= n <= 40:
        raise ValueError("ssthresh from 2 to 64 MSS and 2 to 40 rounds")
    m = re.match(r"\s*(\d+)\s*:\s*(\w+)", str(events))
    at = int(m.group(1)) if m else 8
    kind = "timeout" if m and m.group(2).lower().startswith("t") and m.group(2).lower() != "triple" else "3dup"
    reno = net_visuals._cwnd_trace(th, n, {at: kind}, "reno")
    tahoe = net_visuals._cwnd_trace(th, n, {at: kind}, "tahoe")
    loss = dict((r, c) for r, c, _ in reno).get(at, reno[-1][1])
    after = {r: c for r, c, _ in reno}
    values = {"ssthresh": num(th), "rounds": str(n), "at": str(at), "loss_cwnd": num(loss), "new_th": num(max(loss / 2, 1)),
              "reno_next": num(after.get(at + 1, max(loss / 2, 1) + 3)),
              "tahoe_next": num(dict((r, c) for r, c, _ in tahoe).get(at + 1, 1)),
              "slow": ", ".join(num(c) for r, c, _ in reno if c < th and r < at) or "1",
              "event": "three duplicate ACKs" if kind == "3dup" else "a timeout", "kind": kind,
              "events": str(events)}
    return {"loss": f"cwnd {values['loss_cwnd']} at round {at}; ssthresh becomes {values['new_th']}"}, values


def window_protocols(window=4, packets=9, lost=2, seq_bits=3, **_):
    """Go-Back-N and Selective Repeat with one lost packet (the go_back_n and selective_repeat
    figures' inputs are [window, packets, lost])."""
    w, n, x, m = _i(window), _i(packets), _i(lost), _i(seq_bits)
    if not 1 <= w <= 8 or not 2 <= n <= 20 or not 0 <= x < n or not 1 <= m <= 16:
        raise ValueError("window 1 to 8, 2 to 20 packets, a lost packet number below the count, 1 to 16 sequence bits")
    gbn = list(range(x, min(x + w, n)))
    values = {"window": str(w), "packets": str(n), "lost": str(x), "last": str(n - 1), "before": str(x - 1),
              "gbn_resend": ", ".join(map(str, gbn)), "gbn_count": str(len(gbn)), "after": str(x + 1),
              "window_end": str(min(x + w, n) - 1), "m": str(m), "seq": str(2 ** m),
              "gbn_max": str(2 ** m - 1), "sr_max": str(2 ** (m - 1))}
    return {"GBN": f"resend {values['gbn_resend']}", "SR": f"resend only {x}"}, values


def aloha(N=10, **_):
    n = _i(N)
    if not 2 <= n <= 1000:
        raise ValueError("N from 2 to 1000 nodes")
    p = 1 / n                                  # each formula at its best p, as the aloha figure draws it
    slotted = n * p * (1 - p) ** (n - 1)
    q = 1 / (2 * n - 1)
    pure = n * q * (1 - q) ** (2 * (n - 1))
    values = {"N": str(n), "p": num(p), "slotted": f"{slotted:.3f}", "pure": f"{pure:.3f}",
              "slotted_pct": num(slotted * 100, 1), "pure_pct": num(pure * 100, 1)}
    return {"efficiency": f"slotted {values['slotted']}, pure {values['pure']} (limits 0.37 and 0.18)"}, values


def nat(private="10.0.0.1:3345", public="138.76.29.7:5001", server="128.119.40.186:80", **_):
    try:
        (pa, pp), (ua, up), (sa, sp) = (str(x).rsplit(":", 1) for x in (private, public, server))
    except ValueError:
        raise ValueError("give addresses as address:port")
    values = {"priv": pa, "priv_port": pp, "pub": ua, "pub_port": up, "server": sa, "server_port": sp}
    return {"row": f"{ua}, {up} <-> {pa}, {pp}"}, values


# ---------- Cryptography ----------

def euclid(a=710, b=310, **_):
    a, b = _i(a), _i(b)
    if a <= 0 or b <= 0:
        raise ValueError("a and b must be above 0")
    x, y, steps = max(a, b), min(a, b), []
    while y:
        steps.append(f"{x} = {x // y} times {y} plus {x % y}")
        x, y = y, x % y
    values = {"a": str(a), "b": str(b), "gcd": str(x), "first_step": steps[0], "last_step": steps[-1],
              "steps": str(len(steps)), "story": ", then ".join(steps[:4]) + (", and so on" if len(steps) > 4 else "")}
    return {"gcd": f"gcd({a}, {b}) = {x}"}, values


def extended_euclid(a=1759, b=550, **_):
    a, b = _i(a), _i(b)
    if a <= 0 or b <= 0:
        raise ValueError("a and b must be above 0")
    r0, r1, x0, x1, y0, y1 = a, b, 1, 0, 0, 1
    while r1:
        q = r0 // r1
        r0, r1, x0, x1, y0, y1 = r1, r0 - q * r1, x1, x0 - q * x1, y1, y0 - q * y1
    values = {"a": str(a), "b": str(b), "gcd": str(r0), "x": str(x0), "y": str(y0),
              "check": f"{a} times {x0} plus {b} times {y0} = {a * x0 + b * y0}"}
    return {"bezout": f"{a}({x0}) + {b}({y0}) = {r0}"}, values


def modular_inverse(a=11, n=26, **_):
    a, n = _i(a), _i(n)
    if n < 2 or math.gcd(a, n) != 1:
        raise ValueError(f"{a} has no inverse mod {n}: gcd({a}, {n}) is not 1")
    inv = pow(a, -1, n)
    values = {"a": str(a), "n": str(n), "inv": str(inv), "prod": str(a * inv), "k": str(a * inv // n)}
    return {"inverse": f"{a}^-1 mod {n} = {inv}"}, values


def modular_power(base=20, exponent=62, modulus=77, **_):
    a, e, n = _i(base), _i(exponent), _i(modulus)
    if e < 1 or n < 2:
        raise ValueError("the exponent is 1 or more and the modulus 2 or more")
    bits = format(e, "b")
    values = {"base": str(a), "e": str(e), "n": str(n), "bits": bits, "nbits": str(len(bits)),
              "result": str(pow(a, e, n)), "squares": str(len(bits) - 1), "mults": str(bits.count("1") - 1)}
    return {"result": f"{a}^{e} mod {n} = {values['result']}"}, values


def miller_rabin(n=1729, a=671, **_):
    n, a = _i(n), _i(a)
    if n < 5 or n % 2 == 0 or not 1 < a < n - 1:
        raise ValueError("n is odd and at least 5, and 1 < a < n - 1")
    k, q = 0, n - 1
    while q % 2 == 0:
        k, q = k + 1, q // 2
    seq = [pow(a, q * 2 ** j, n) for j in range(k)]
    passes = seq[0] == 1 or (n - 1) in seq
    values = {"n": str(n), "a": str(a), "k": str(k), "q": str(q), "n1": str(n - 1), "first": str(seq[0]),
              "seq": ", ".join(str(s) for s in seq), "verdict": "inconclusive (n may be prime)" if passes else "composite"}
    return {"verdict": values["verdict"]}, values


def chinese_remainder(remainders="2, 3, 2", moduli="3, 5, 7", **_):
    rs = [_i(v) for v in re.split(r"[,\s]+", str(remainders).strip()) if v]
    ms = [_i(v) for v in re.split(r"[,\s]+", str(moduli).strip()) if v]
    if len(rs) != len(ms) or len(ms) < 2 or any(math.gcd(x, y) != 1 for i, x in enumerate(ms) for y in ms[i + 1:]):
        raise ValueError("as many remainders as moduli, and the moduli pairwise relatively prime")
    M = math.prod(ms)
    x = sum(r * (M // m) * pow(M // m, -1, m) for r, m in zip(rs, ms)) % M
    values = {"rs": ", ".join(map(str, rs)), "ms": ", ".join(map(str, ms)), "M": str(M), "x": str(x),
              "Ms": ", ".join(str(M // m) for m in ms), "invs": ", ".join(str(pow(M // m, -1, m)) for m in ms)}
    return {"x": f"x = {x} mod {M}"}, values


def _letters(text):
    return re.sub(r"[^a-z]", "", str(text).lower())


def caesar(text="meet me after the toga party", shift=3, **_):
    k = _i(shift) % 26
    p = _letters(text)
    if not p:
        raise ValueError("give a text with letters")
    c = "".join(chr((ord(ch) - 97 + k) % 26 + 97) for ch in p).upper()
    values = {"text": str(text), "shift": str(k), "cipher": c, "first": p[0], "first_c": c[0],
              "first_n": str(ord(p[0]) - 97), "first_cn": str(ord(c[0].lower()) - 97), "keys": "25"}
    return {"cipher": c}, values


def vigenere(text="we are discovered save yourself", keyword="deceptive", **_):
    p, kw = _letters(text), _letters(keyword)
    if not p or not kw:
        raise ValueError("give a text and a keyword with letters")
    key = (kw * (len(p) // len(kw) + 1))[:len(p)]
    c = "".join(chr((ord(a) + ord(b) - 194) % 26 + 97) for a, b in zip(p, key)).upper()
    values = {"text": str(text), "keyword": kw, "key": key, "cipher": c, "p0": p[0], "k0": key[0], "c0": c[0],
              "p0n": str(ord(p[0]) - 97), "k0n": str(ord(key[0]) - 97), "c0n": str(ord(c[0].lower()) - 97)}
    return {"cipher": c}, values


def rail_fence(text="meet me after the toga party", rails=2, **_):
    p, r = _letters(text), _i(rails)
    if not p or not 2 <= r <= 8:
        raise ValueError("give a text with letters and 2 to 8 rails")
    rows, k, step = [[] for _ in range(r)], 0, 1
    for ch in p:
        rows[k].append(ch)
        if r > 1:
            if k == 0:
                step = 1
            elif k == r - 1:
                step = -1
            k += step
    c = "".join("".join(x) for x in rows).upper()
    values = {"text": str(text), "rails": str(r), "cipher": c, "rail1": "".join(rows[0]).upper()}
    return {"cipher": c}, values


def gf_multiply(a="x^5 + x^2 + x", b="x^7 + x^4 + x^3 + x^2 + x", **_):
    """In GF(2^8) with the AES modulus x^8 + x^4 + x^3 + x + 1."""
    def poly(text):
        text = str(text).strip()
        if re.fullmatch(r"(0x)?[0-9a-fA-F]{1,2}", text) and "x^" not in text and not text.startswith("x"):
            return int(text, 16)
        v = 0
        for term in re.split(r"\s*\+\s*", text):
            term = term.strip()
            v ^= 1 if term == "1" else 2 if term == "x" else 1 << int(term.split("^")[1])
        return v
    import cipher_steps
    x, y = poly(a), poly(b)
    if not (0 <= x < 256 and 0 <= y < 256):
        raise ValueError("give polynomials of degree below 8")
    r = cipher_steps.gf_mul(x, y)
    def show(v):
        terms = [("x^%d" % k if k > 1 else "x" if k == 1 else "1") for k in range(7, -1, -1) if v >> k & 1]
        return " + ".join(terms) or "0"
    values = {"a": show(x), "b": show(y), "a_hex": f"{x:02X}", "b_hex": f"{y:02X}", "result": show(r),
              "result_hex": f"{r:02X}"}
    return {"product": f"{{{x:02X}}} x {{{y:02X}}} = {{{r:02X}}}"}, values


def rsa_numbers(p=17, q=11, e=7, m=88, **_):
    import cipher_steps
    wrong = cipher_steps.rsa_check(p, q, e, m)
    if wrong:
        raise ValueError(wrong)
    p, q, e, m = _i(p), _i(q), _i(e), _i(m)
    n, phi = p * q, (p - 1) * (q - 1)
    d = pow(e, -1, phi)
    c = pow(m, e, n)
    values = {"p": str(p), "q": str(q), "e": str(e), "m": str(m), "n": str(n), "phi": str(phi), "d": str(d),
              "c": str(c), "back": str(pow(c, d, n)), "p1": str(p - 1), "q1": str(q - 1), "ed": str(e * d),
              "k": str(e * d // phi)}
    return {"keys": f"PU = {{{e}, {n}}}, PR = {{{d}, {n}}}", "C": str(c)}, values


def block_modes(mode="CBC", plaintext="00000001 00000010", key="10110101", iv="01010101", **_):
    import cipher_steps
    r = cipher_steps.block_mode(str(mode).upper(), str(plaintext), str(key), str(iv))
    if "error" in r:
        raise ValueError(r["error"])
    cs = str(r.get("result", "")).split()
    values = {"mode": str(mode).upper(), "plaintext": str(plaintext), "key": str(key), "iv": str(iv),
              "c1": cs[0] if cs else "", "c2": cs[1] if len(cs) > 1 else "", "cipher": " ".join(cs)}
    return {"ciphertext": values["cipher"]}, values


def lfsr(taps="b1 b0", seed="0001", shifts=20, **_):
    import cipher_steps
    r = cipher_steps.lfsr(str(taps), str(seed), _i(shifts))
    if "error" in r:
        raise ValueError(r["error"])
    stream = r.get("key_stream") or ""
    stream = "".join(map(str, stream)) if not isinstance(stream, str) else stream
    values = {"taps": str(taps), "seed": str(seed), "shifts": str(shifts), "stream": stream,
              "period": str(r.get("period", "")), "first8": stream[:8], "cells": str(len(str(seed)))}
    return {"period": values["period"]}, values


def lcg(a=7, c=0, m=32, seed=1, count=10, **_):
    a, c, m, x, n = _i(a), _i(c), _i(m), _i(seed), _i(count)
    if m < 2 or n < 1:
        raise ValueError("m is 2 or more and the count 1 or more")
    out = []
    for _k in range(min(n, 40)):
        x = (a * x + c) % m
        out.append(x)
    period = len(set(out)) if out else 0
    values = {"a": str(a), "c": str(c), "m": str(m), "seed": str(_i(seed)), "x1": str(out[0]),
              "x2": str(out[1]) if len(out) > 1 else "", "seq": ", ".join(map(str, out[:8])), "distinct": str(period)}
    return {"sequence": values["seq"]}, values


def bbs(p=383, q=503, seed=101355, bits=10, **_):
    import cipher_steps
    r = cipher_steps.bbs(_i(p), _i(q), _i(seed), _i(bits))
    if "error" in r:
        raise ValueError(r["error"])
    out = r.get("bits") or ""
    out = "".join(map(str, out)) if not isinstance(out, str) else out
    values = {"p": str(p), "q": str(q), "n": str(_i(p) * _i(q)), "seed": str(seed), "bits": out,
              "x0": str(_i(seed) ** 2 % (_i(p) * _i(q))), "count": str(bits)}
    return {"bits": out}, values


def rc4(key="1 2 3 6", plaintext="1 2 2 2", size=8, **_):
    import cipher_steps
    r = cipher_steps.rc4(str(key), str(plaintext), _i(size))
    if "error" in r:
        raise ValueError(r["error"])
    def show(v):
        return " ".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v)
    values = {"key": str(key), "plaintext": str(plaintext), "size": str(size), "S": show(r.get("S_after_init", "")),
              "keystream": " ".join(row[3] for row in r.get("keystream", [])), "cipher": show(r.get("ciphertext", ""))}
    return {"ciphertext": values["cipher"]}, values


def aes_byte(byte="95", column="87 6e 46 a6", **_):
    import cipher_steps
    s = cipher_steps.aes_subbytes(str(byte))
    if "error" in s:
        raise ValueError(s["error"])
    mix = cipher_steps.aes_mixcolumn(str(column))
    if "error" in mix:
        raise ValueError(mix["error"])
    b = str(byte).upper().removeprefix("0X").zfill(2)
    if b == "00":
        raise ValueError("00 has no inverse (the S-box turns it into 63); choose another byte")

    def poly(text):
        v = int(text, 16)
        return " + ".join("x^%d" % k if k > 1 else "x" if k else "1" for k in range(7, -1, -1) if v >> k & 1)
    inv, box = str(s["inverse_in_GF(2^8)"]), str(s["result"])
    more = {"bits": f"{int(b, 16):08b}", "poly": poly(b), "inv_bits": f"{int(inv, 16):08b}", "inv_poly": poly(inv),
            "sbox_bits": f"{int(box, 16):08b}"}
    values = {"byte": b, "row": b[0], "col": b[1], "sbox": str(s.get("result", s.get("output", ""))).upper(),
              "inverse": str(s.get("inverse_in_GF(2^8)", "")).upper(), "column": " ".join(mix["column"]).upper(),
              "mixed": " ".join(mix["result"]).upper(), "m0": mix["result"][0].upper()}
    values.update(more)
    return {"subbytes": f"{b} -> {values['sbox']}", "mixcolumns": values["mixed"]}, values


CALCULATORS = {
    "store_forward": store_forward, "packet_delay": packet_delay, "packet_vs_circuit": packet_vs_circuit,
    "throughput": throughput, "ch1_homework": ch1_homework, "ch3_homework": ch3_homework, "http_response_time": http_response_time, "access_delay": access_delay, "file_distribution": file_distribution,
    "utilization": utilization, "tcp_rtt": tcp_rtt, "internet_checksum": internet_checksum, "crc": crc,
    "ip_fragmentation": ip_fragmentation, "tcp_congestion": tcp_congestion, "window_protocols": window_protocols, "aloha": aloha, "nat": nat,
    "euclid": euclid, "extended_euclid": extended_euclid, "modular_inverse": modular_inverse,
    "modular_power": modular_power, "miller_rabin": miller_rabin, "chinese_remainder": chinese_remainder,
    "caesar": caesar, "vigenere": vigenere, "rail_fence": rail_fence, "gf_multiply": gf_multiply,
    "rsa_numbers": rsa_numbers, "block_modes": block_modes, "lfsr": lfsr, "lcg": lcg, "bbs": bbs, "rc4": rc4,
    "aes_byte": aes_byte,
}
