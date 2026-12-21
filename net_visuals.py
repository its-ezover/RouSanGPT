"""Pictures and animations for the Computer Networks course, after the figures in the
lecture slides (Kurose and Ross): encapsulation, HTTP response time, stop-and-wait
and pipelining, Go-Back-N and Selective Repeat in action, TCP RTT estimation and
congestion control, the Internet checksum, CRC, longest prefix matching, IP
fragmentation, address bits, Dijkstra's table, distance vectors, switch
self-learning, packet vs circuit switching and ALOHA.

Every number comes from a calculation here or from the networking calculators,
never from the AI. With no inputs, each kind shows the slides' own example.
"""
import ipaddress
import math
import re

import animation_tools as at
import device_icons
import extra_tools
import more_tools
import tools
import visual_kit as vk
from visual_kit import H, W, arrow, box, center, cross, fit_line, left, visible

N = "networks"


def _num(text, name):
    """'1e9', '1 Gbps', '30ms', '8000' -> a number (k, M, G = 10^3, 10^6, 10^9)."""
    s = str(text).strip().lower().replace(" ", "").replace(",", "")
    m = re.fullmatch(r"([-+]?\d*\.?\d+(?:e[-+]?\d+)?)([kmg]?)(?:bps|b|bits|bytes|ms|s)?", s)
    if not m:
        raise ValueError(f"{name}: '{text}' is not a number")
    return float(m.group(1)) * {"": 1, "k": 1e3, "m": 1e6, "g": 1e9}[m.group(2)]


def _int(text, name):
    v = _num(text, name)
    if not v.is_integer():
        raise ValueError(f"{name} must be a whole number")
    return int(v)


def _get(inputs, defaults):
    return list(inputs) + defaults[len(inputs):]


def _short(v):
    """A small number to 3 significant digits, as the figure rounds it: 0.008, 0.000267."""
    return f"{float(f'{v:.3g}'):g}" if v else "0"


def _fmt(v, digits=2):
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.{digits}f}"


# ---------- Chapter 1: encapsulation ----------

LAYERS = ["application", "transport", "network", "link", "physical"]
PDU = [("message", []), ("segment", ["Ht"]), ("datagram", ["Hn", "Ht"]), ("frame", ["Hl", "Hn", "Ht"])]


def _pdu(d, th, x, y, level, highlight=False):
    colors = {"Ht": th["accent"], "Hn": th["second"], "Hl": th["warn"]}
    for h in PDU[level][1]:
        box(d, x, y, 50, 46, th, colors[h], radius=6)
        center(d, x + 25, y + 23, h, 20, th, th["on_accent"], True)
        x += 52
    box(d, x, y, 70, 46, th, th["mark"] if highlight else th["head"], radius=6)
    center(d, x + 35, y + 23, "M", 22, th, th["text"], True)
    return x + 70


def _encapsulation(inputs):
    def draw(d, th, cur):
        rows = [150 + i * 86 for i in range(5)]
        lx, rx, sw = 80, W - 300, 220
        theme = "dark" if th is vk.DARK else "light"
        for side, x in (("source", lx), ("destination", rx)):
            device_icons.paste_icon(d, "pc", x + sw / 2 - 72, 126, 40, theme)
            left(d, x + sw / 2 - 44, 128, side + " host", 22, th, th["muted"], True)
            for i, name in enumerate(LAYERS):
                active = cur is not None and ((side == "source" and cur == i and i < 4) or
                                              (side == "destination" and cur == 8 - i and i < 4) or
                                              (i == 4 and cur == 4))
                box(d, x, rows[i], sw, 66, th, th["mark"] if active else None)
                center(d, x + sw / 2, rows[i] + 33, name, 24, th, th["text"], True)
        d.line([(lx + sw, rows[4] + 33), (rx, rows[4] + 33)], fill=th["line"], width=4)
        for i in range(4):
            if visible(cur, i):
                end = _pdu(d, th, lx + sw + 24, rows[i] + 10, i, cur == i)
                if cur is None:
                    left(d, end + 10, rows[i] + 33, PDU[i][0], 20, th, th["muted"])
            if visible(cur, 8 - i) and cur is not None and cur >= 5:
                _pdu(d, th, rx - 24 - (52 * len(PDU[i][1]) + 70), rows[i] + 10, i, cur == 8 - i)
        if cur is None:
            for i in range(4):
                _pdu(d, th, rx - 24 - (52 * len(PDU[i][1]) + 70), rows[i] + 10, i)
            arrow(d, lx - 30, rows[0] + 10, lx - 30, rows[4] + 50, th["accent"])
            arrow(d, rx + sw + 30, rows[4] + 50, rx + sw + 30, rows[0] + 10, th["accent"])
        if cur == 4:
            x = lx + sw + (rx - lx - sw) / 2 - 120
            _pdu(d, th, x, rows[4] + 10, 3, True)
        caption = ("each layer adds its header going down, and removes it going up" if cur is None else
                   ENCAPSULATION_STEPS[max(cur, 0)])
        fit_line(d, W / 2, H - 50, caption, th, 28, th["accent"])
    return dict(title="Encapsulation", steps=9, per_step=1.3, draw=draw,
                result="message -> segment (Ht) -> datagram (Hn) -> frame (Hl), and back up",
                step_texts=[
                    "at the source host, the application layer makes a message M",
                    "the transport layer adds its header Ht in front of M: now it is a segment",
                    "the network layer adds its header Hn in front of the segment: now it is a datagram",
                    "the link layer adds its header Hl in front of the datagram: now it is a frame",
                    "the physical layer sends the frame's bits over the wire to the destination host",
                    "at the destination, the link layer reads and removes Hl",
                    "the network layer reads and removes Hn",
                    "the transport layer reads and removes Ht",
                    "only the message M reaches the destination's application"])


ENCAPSULATION_STEPS = ["the application makes a message M", "transport adds Ht: a segment",
                       "network adds Hn: a datagram", "link adds Hl: a frame", "the physical layer sends the bits",
                       "link removes Hl", "network removes Hn", "transport removes Ht", "M reaches the application"]


# ---------- Chapter 1: packet switching vs circuit switching ----------

def _binomial(inputs):
    link, user, n, p = _get(inputs, ["1", "0.1", "35", "0.1"])
    link, user, p, n = _num(link, "link Mbps"), _num(user, "user Mbps"), _num(p, "p"), _int(n, "users")
    if not (0 < p < 1 and 1 <= n <= 200 and link > 0 and user > 0):
        raise ValueError("give link and user rates above 0, users from 1 to 200 and p between 0 and 1")
    limit = int(link / user + 1e-9)          # 1 / 0.1 is 9.999... in floating point
    probs = [math.comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(n + 1)]
    over = sum(probs[limit + 1:])
    shown = min(n, max(limit + 8, int(n * p * 3) + 4))
    top = max(probs[:shown + 1])

    def draw(d, th, cur):
        px = vk.chart_axes(d, th, (130, 150, W - 90, 560), shown + 1, top * 1.15, "number of active users k",
                           "P(k users active)", x_ticks=list(range(0, shown + 1, max(1, shown // 10))),
                           y_ticks=vk.nice_ticks(top * 1.1, 4))
        for k in range(shown + 1):
            if cur is not None and ((k > limit and cur < 1) or cur < 0):
                continue
            x0, y = px(k + 0.15, probs[k])
            x1, yb = px(k + 0.85, 0)
            at.gloss_rect(d, [x0, y, x1, yb], 2, th["bad"] if k > limit else th["accent"], light=th is vk.LIGHT)
        if limit < shown:                    # a link that fits every user has no "too many" line
            xl, _ = px(limit + 1, 0)
            d.line([(xl, 150), (xl, 560)], fill=th["warn"], width=3)
            left(d, min(xl + 8, W - 330), 165, f"more than {limit} active: too many", 20, th, th["warn"], True)
        if cur is None or cur >= 2:
            fit_line(d, W / 2, 650, f"Circuit switching: {limit} users.   Packet switching: {n} users, "
                     f"P(more than {limit} active) = {over:.6f}", th, 26, th["accent"])
    return dict(title="Packet vs circuit switching", steps=3, per_step=1.8, draw=draw,
                result=f"circuit switching supports {limit} users; with {n} users and p = {p}, "
                       f"P(more than {limit} active) = {over:.6f}",
                step_texts=[
                    f"each bar is the chance that exactly k of the {n} users are active at the same time "
                    f"(each is active with probability {p:g}); up to {limit} active users fit, because "
                    f"{_fmt(link)} Mbps / {_fmt(user)} Mbps = {limit}",
                    f"the red bars are more than {limit} users active at once: only then is the link overloaded"
                    if limit < n else f"no bar is red: even all {n} users active at once fit on the link",
                    f"circuit switching reserves {_fmt(user)} Mbps per user, so it supports only {limit} users; "
                    f"packet switching lets all {n} share the link, and the red bars add up to only {over:.4f}"])


# ---------- Chapter 2: HTTP response time ----------

def _http_timing(inputs):
    rtt, objects, trans, parallel, base_t = _get(inputs, ["100", "10", "0", "5", ""])
    rtt, trans = _num(rtt, "RTT ms"), _num(trans, "transmit ms")
    tb = trans if str(base_t).strip() == "" else _num(base_t, "base file transmit ms")
    objects, parallel = _int(objects, "objects"), max(1, _int(parallel, "parallel connections"))
    if rtt < 0 or trans < 0 or tb < 0 or not 0 <= objects <= 1000 or rtt + trans <= 0:
        raise ValueError("give an RTT and transmit times of 0 or more (not both 0) and 0 to 1000 objects")
    base = 2 * rtt + tb
    b = "tb" if tb != trans else "t"            # the base file's own transmit time, when it differs
    rounds = math.ceil(objects / parallel)
    cases = [
        ("non-persistent, one at a time", base + objects * (2 * rtt + trans),
         f"(1 + {objects}) x (2 RTT + t)" if b == "t" else f"(2 RTT + tb) + {objects} x (2 RTT + t)"),
        (f"non-persistent, {parallel} in parallel", base + rounds * (2 * rtt + trans),
         f"(2 RTT + {b}) + {rounds} x (2 RTT + t)"),
        ("persistent, no pipelining", base + objects * (rtt + trans), f"(2 RTT + {b}) + {objects} x (RTT + t)"),
        ("persistent, with pipelining", base + rtt + objects * trans, f"(2 RTT + {b}) + RTT + {objects} t"),
    ]
    top = max(c[1] for c in cases)

    def draw(d, th, cur):
        fit_line(d, W / 2, 140, f"RTT = {_fmt(rtt)} ms,  base file + {objects} objects,  "
                 f"transmit time t = {_fmt(trans)} ms per object" + (f", tb = {_fmt(tb)} ms for the base file"
                 if b == "tb" else ""), th, 24, th["muted"], False)
        for i, (name, total, formula) in enumerate(cases):
            if not visible(cur, i):
                continue
            y = 200 + i * 110
            left(d, 80, y, name, 24, th, th["text"], True)
            width = (W - 420) * total / top
            at.gloss_rect(d, [80, y + 22, 80 + max(width, 6), y + 62], 8,
                          th["accent"] if i < 2 else th["good"], light=th is vk.LIGHT)
            left(d, 90 + max(width, 6), y + 42, f"{_fmt(total)} ms", 24, th, th["text"], True)
            left(d, 80, y + 82, formula, 18, th, th["muted"])
        if cur is None:
            fit_line(d, W / 2, 660, "each new TCP connection costs one RTT, each request-response one more",
                     th, 24, th["accent"])
    return dict(title="HTTP response time", steps=4, per_step=1.6, draw=draw,
                result="; ".join(f"{n}: {_fmt(t)} ms" for n, t, _ in cases),
                step_texts=[f"{name}: {formula} = {_fmt(total)} ms (with RTT = {_fmt(rtt)} ms)"
                            for name, total, formula in cases],
                details={"cases": [{"case": n, "ms": round(t, 3), "formula": f} for n, t, f in cases]})


# ---------- Chapter 3: stop-and-wait vs pipelining ----------

def _stop_and_wait(inputs):
    length, rate, rtt, n = _get(inputs, ["8000", "1e9", "30", "3"])
    length, rate, rtt, n = _num(length, "L bits"), _num(rate, "R bps"), _num(rtt, "RTT ms"), _int(n, "N")
    if length <= 0 or rate <= 0 or rtt < 0 or not 1 <= n <= 8:
        raise ValueError("L and R must be above 0, RTT 0 or more, and N from 1 to 8")
    t = length / rate * 1000           # ms
    u1 = t / (rtt + t)
    un = min(1.0, n * t / (rtt + t))

    def timeline(d, th, x0, packets, show_ack, label):
        sx, rx, top = x0, x0 + 300, 190
        theme = "dark" if th is vk.DARK else "light"
        for x, name in ((sx, "sender"), (rx, "receiver")):
            device_icons.paste_icon(d, "pc", x - 66, 163, 36, theme)
            center(d, x + 6, 165, name, 22, th, th["muted"], True)
        d.line([(sx, top), (sx, 600)], fill=th["line"], width=3)
        d.line([(rx, top), (rx, 600)], fill=th["line"], width=3)
        band, travel = 26, 150
        for k in range(packets):
            y0 = top + 10 + k * band
            d.polygon([(sx, y0), (sx, y0 + band - 3), (rx, y0 + band - 3 + travel), (rx, y0 + travel)],
                      fill=th["accent"] if k == 0 else th["second"])
        if show_ack:
            # the ACK of the FIRST packet: it leaves when that packet's last bit arrives
            ya = top + 10 + travel + band
            arrow(d, rx, ya, sx, ya + travel, th["good"])
            d.text((sx - 12, ya + travel), "ACK arrives, send next:", font=at.font(17, True), fill=th["good"],
                   anchor="rs")
            d.text((sx - 12, ya + travel + 4), "t = RTT + L/R", font=at.font(17), fill=th["good"], anchor="rt")
        d.text((sx - 12, top + 12), "first bit sent, t = 0", font=at.font(17), fill=th["muted"], anchor="rm")
        d.text((sx - 12, top + 10 + band * packets), f"last bit sent, t = {packets} L/R" if packets > 1
               else "last bit sent, t = L/R", font=at.font(17), fill=th["muted"], anchor="rm")
        center(d, (sx + rx) / 2, 640, label, 24, th, th["accent"], True)

    def draw(d, th, cur):
        timeline(d, th, 260, 1, visible(cur, 1), f"stop-and-wait: U = {u1:.6f}" if visible(cur, 3)
                 else "stop-and-wait")
        if visible(cur, 2):
            timeline(d, th, 260 + 600, n, True, f"{n} pipelined: U = {un:.6f}" if visible(cur, 3)
                     else f"{n} packets pipelined")
        if visible(cur, 3):
            fit_line(d, W / 2, 685, f"L/R = {_fmt(t, 6)} ms,  U = (L/R) / (RTT + L/R),  "
                     f"pipelined U = N (L/R) / (RTT + L/R)", th, 20, th["muted"], False)
    return dict(title="Stop-and-wait vs pipelining", steps=4, per_step=1.8, draw=draw,
                result=f"L/R = {t:.6f} ms; stop-and-wait U = {u1:.6f}; {n} pipelined U = {un:.6f}",
                step_texts=[
                    f"stop-and-wait: the sender puts one packet of {_fmt(length)} bits on a "
                    f"{_fmt(rate / 1e6, 3)} Mbps link; that takes L/R = {_short(t)} ms",
                    f"then it waits: the ACK comes back one RTT ({_fmt(rtt)} ms) later, and only then "
                    "is the next packet sent",
                    f"with pipelining, the sender sends {n} packets one after the other before the first ACK "
                    "comes back" if n > 1 else "the right side shows the same single packet: with N = 1 there "
                    "is no pipelining",
                    f"utilization U = (L/R) / (RTT + L/R) = {_short(u1)} for stop-and-wait" + (
                        f"; {n} pipelined packets give {n} times as much, {_short(un)}" if n > 1 else "")])


# ---------- Chapter 1: end-to-end delay, store and forward ----------

def _end_to_end(inputs):
    """A packet of L bits over N store-and-forward links of R bps with d ms of propagation
    each: every router waits for the whole packet, so the delay is N (L/R + d)."""
    length, rate, prop, links = _get(inputs, ["12000", "1e7", "2", "3"])
    length, rate, prop, links = (_num(length, "L bits"), _num(rate, "R bps"), _num(prop, "d ms"),
                                 _int(links, "links"))
    if length <= 0 or rate <= 0 or prop < 0 or not 1 <= links <= 6:
        raise ValueError("L and R must be above 0, d 0 or more, and the links from 1 to 6")
    t = length / rate * 1000                     # transmission time of one link, ms
    total = links * (t + prop)
    xs = [250 + k * (800 / links) for k in range(links + 1)]
    top, bottom = 222, 590
    scale = (bottom - top) / total

    def draw(d, th, cur):
        theme = "dark" if th is vk.DARK else "light"
        for k, x in enumerate(xs):
            icon = "pc" if k == 0 else "web_server" if k == links else "router"
            name = "sender" if k == 0 else "receiver" if k == links else f"router {k}"
            device_icons.paste_icon(d, icon, x, 150, 40, theme)
            center(d, x, 192, name, 24, th, th["muted"], True)
            d.line([(x, top), (x, bottom + 8)], fill=th["line"], width=3)
        shown = links if visible(cur, 2) else 1 if visible(cur, 1) else 0
        for k in range(shown):
            start = top + k * (t + prop) * scale
            x1, x2 = xs[k], xs[k + 1]
            d.polygon([(x1, start), (x1, start + t * scale), (x2, start + (t + prop) * scale),
                       (x2, start + prop * scale)], fill=th["accent"] if k == 0 else th["second"])
            if k == 0:
                mid = (x1 + x2) / 2
                d.text((x1 - 10, start + t * scale / 2), f"L/R = {_fmt(t, 3)} ms", font=at.font(24, True),
                       fill=th["text"], anchor="rm")
                d.text((mid, start + (t + prop) * scale + 16), f"+ d = {_fmt(prop, 3)} ms",
                       font=at.font(24), fill=th["muted"], anchor="mm")
        if visible(cur, 3):
            end = top + total * scale
            d.line([(xs[-1] - 60, end), (xs[-1] + 10, end)], fill=th["good"], width=3)
            d.text((xs[-1] + 16, end), f"{_fmt(total, 3)} ms", font=at.font(26, True), fill=th["good"],
                   anchor="lm")
            fit_line(d, W / 2, 650, f"store and forward: {links} x (L/R + d) = {links} x "
                     f"({_fmt(t, 3)} + {_fmt(prop, 3)}) = {_fmt(total, 3)} ms", th, 26, th["accent"], True)
            fit_line(d, W / 2, 685, f"L = {_fmt(length)} bits, R = {_fmt(rate / 1e6, 3)} Mbps "
                     "(no queuing or processing delay)", th, 24, th["muted"], False)
    return dict(title="End-to-end delay", steps=4, per_step=1.8, draw=draw,
                result=f"L/R = {t:.3f} ms per link; total = {links} x ({t:.3f} + {prop:g}) = {total:.3f} ms",
                step_texts=[
                    f"the packet goes from the sender through {links - 1} router{'s' if links != 2 else ''} "
                    f"to the receiver: {links} links of {_fmt(rate / 1e6, 3)} Mbps",
                    f"on the first link: pushing all {_fmt(length)} bits out takes L/R = {_fmt(t, 3)} ms, "
                    f"then the last bit travels for d = {_fmt(prop, 3)} ms",
                    "each router waits for the whole packet before it sends it on (store and forward), "
                    "so every link adds L/R + d again",
                    f"in total: {links} x ({_fmt(t, 3)} + {_fmt(prop, 3)}) = {_fmt(total, 3)} ms"])


# ---------- Chapter 3: Go-Back-N and Selective Repeat in action ----------

DELAY, TIMEOUT = 3, 12      # ticks: one-way delay, and the timeout (after the slides' figures)


def _simulate(protocol, window, total, lost):
    sends, acks, rcv_notes, snd_notes = [], [], [], []
    base, nxt, t = 0, 0, 0
    timer = None
    sent_time, acked = {}, set()
    queue = []
    expected, rbase, buffered = 0, 0, set()
    used_loss = set()
    arrivals = {}            # tick -> [seq]
    ack_arrivals = {}        # tick -> [ackno]
    while t < 300:
        for a in ack_arrivals.pop(t, []):
            if protocol == "gbn":
                note = f"rcv ack{a}"
                if a >= base:
                    base = a + 1
                    timer = t if base < nxt else None
                snd_notes.append((t, note))
            else:
                acked.add(a)
                snd_notes.append((t, f"rcv ack{a}, mark pkt{a} acked"))
                while base in acked:
                    base += 1
        if protocol == "gbn" and timer is not None and t >= timer + TIMEOUT:
            snd_notes.append((t, f"pkt{base} timeout"))
            queue = list(range(base, nxt))
            timer = t
        if protocol == "sr":
            for seq, st in sorted(sent_time.items()):
                if seq not in acked and seq >= base and t >= st + TIMEOUT and seq not in queue:
                    snd_notes.append((t, f"pkt{seq} timeout"))
                    queue.append(seq)
                    sent_time[seq] = t
        seq = None
        if queue:
            seq = queue.pop(0)
            again = True
        elif nxt < min(base + window, total):
            seq, again = nxt, False
            nxt += 1
        if seq is not None:
            drop = seq in lost and seq not in used_loss
            if drop:
                used_loss.add(seq)
            sends.append((t, seq, drop, again))
            sent_time[seq] = t
            if protocol == "gbn" and timer is None:
                timer = t
            if not drop:
                arrivals.setdefault(t + DELAY, []).append(seq)
        for s in arrivals.pop(t, []):
            if protocol == "gbn":
                if s == expected:
                    expected += 1
                    note, ack = f"rcv pkt{s}, deliver, send ack{s}", s
                else:
                    note, ack = f"rcv pkt{s}, discard, (re)send ack{expected - 1}", expected - 1
            else:
                if rbase <= s < rbase + window:
                    buffered.add(s)
                    delivered = []
                    while rbase in buffered:
                        delivered.append(rbase)
                        rbase += 1
                    note = (f"rcv pkt{s}, deliver pkt{','.join(map(str, delivered))}, send ack{s}" if delivered
                            else f"rcv pkt{s}, buffer, send ack{s}")
                else:
                    note = f"rcv pkt{s} again, send ack{s}"
                ack = s
            rcv_notes.append((t, note))
            if ack >= 0:
                acks.append((t, ack))
                ack_arrivals.setdefault(t + DELAY, []).append(ack)
        t += 1
        if base >= total and not arrivals and not ack_arrivals and not queue:
            break
    return sends, acks, rcv_notes, snd_notes, t


TEXT = 26          # the text of the window figures: about 19 px once fitted into a video card


def _ranges(numbers):
    """[0, 1, 2, 5] -> "0–2, 5"."""
    out, run = [], []
    for n in sorted(set(numbers)):
        if run and n == run[-1] + 1:
            run.append(n)
        else:
            if run:
                out.append(f"{run[0]}–{run[-1]}" if len(run) > 1 else str(run[0]))
            run = [n]
    if run:
        out.append(f"{run[0]}–{run[-1]}" if len(run) > 1 else str(run[0]))
    return ", ".join(out)


def _bursts(events):
    """Events [(tick, text, extra)] of the same kind at following ticks become one label:
    [(first tick, [(tick, text), ...], extra)]. The kind is the text without its numbers."""
    groups = []
    for tick, text, extra in sorted(events, key=lambda e: e[0]):
        key = (re.sub(r"\d+", "#", text), extra)
        if groups and groups[-1]["key"] == key and tick - groups[-1]["items"][-1][0] <= 1:
            groups[-1]["items"].append((tick, text))
        else:
            groups.append({"key": key, "items": [(tick, text)], "extra": extra})
    return [(g["items"][0][0], g["items"], g["extra"]) for g in groups]


def _burst_text(items):
    """The label of a burst: "send pkt0–3", "pkt4–6: discard, ack2", "rcv ack2 (×3)"."""
    texts = [t for _, t in items]
    numbers = [list(map(int, re.findall(r"\d+", t))) for t in texts]
    parts = re.split(r"\d+", texts[0])
    out = parts[0]
    for k in range(len(parts) - 1):
        column = [n[k] for n in numbers if len(n) > k]
        out += _ranges(column) + parts[k + 1]
    if len(texts) > 1 and len(set(texts)) == 1:
        out += f" (×{len(texts)})"
    return out


def _short_note(note):
    """The receiver's note, short enough for big text."""
    note = note.replace("rcv pkt", "pkt").replace(", deliver, send ack", ": deliver, ack")
    note = note.replace(", discard, (re)send ack", ": discard, ack").replace(", buffer, send ack", ": buffer, ack")
    note = note.replace(" again, send ack", " again: ack").replace(", send ack", ", ack")
    return re.sub(r", deliver pkt(\d+(?:,\d+)*)",
                  lambda m: ": deliver " + _ranges(int(n) for n in m.group(1).split(",")), note)


def _said_note(note, gbn=True, duplicate=False):
    """A note of the window simulation as words: "rcv pkt3, discard, (re)send ack1" ->
    "the receiver gets packet 3, out of order: it discards it and sends ACK 1 again"."""
    m = re.fullmatch(r"rcv pkt(\d+), deliver, send ack(\d+)", note)
    if m:
        return f"the receiver gets packet {m[1]} in order, delivers it and sends ACK {m[2]}"
    m = re.fullmatch(r"rcv pkt(\d+), discard, \(re\)send ack(-?\d+)", note)
    if m:
        return (f"the receiver gets packet {m[1]} out of order: it discards it and sends ACK {m[2]} again"
                if int(m[2]) >= 0 else f"the receiver gets packet {m[1]} out of order and discards it")
    m = re.fullmatch(r"rcv pkt(\d+), deliver pkt([\d,]+), send ack(\d+)", note)
    if m:
        got = [int(n) for n in m[2].split(",")]
        if got == [int(m[1])]:
            return f"the receiver gets packet {m[1]} in order, delivers it and sends ACK {m[3]}"
        return (f"the receiver gets packet {m[1]}, the one it was missing: it delivers packets {_ranges(got)} "
                f"from its buffer and sends ACK {m[3]}")
    m = re.fullmatch(r"rcv pkt(\d+), buffer, send ack(\d+)", note)
    if m:
        return f"the receiver gets packet {m[1]} out of order: it keeps it in its buffer and sends ACK {m[2]}"
    m = re.fullmatch(r"rcv pkt(\d+) again, send ack(\d+)", note)
    if m:
        return f"the receiver gets packet {m[1]} again and sends ACK {m[2]} again"
    m = re.fullmatch(r"rcv ack(\d+)(?:, mark pkt\d+ acked)?", note)
    if m and duplicate:
        return f"a duplicate ACK {m[1]} reaches the sender: nothing new is acknowledged, the window stays"
    if m:
        return (f"ACK {m[1]} reaches the sender: everything up to packet {m[1]} is acknowledged and the window slides"
                if gbn else f"ACK {m[1]} reaches the sender: packet {m[1]} is marked as acknowledged")
    m = re.fullmatch(r"pkt(\d+) timeout", note)
    if m:
        return (f"the timer of packet {m[1]} runs out: the sender goes back and resends packet {m[1]} and every "
                "packet after it" if gbn else f"the timer of packet {m[1]} runs out: the sender resends only packet {m[1]}")
    return note


def _window_protocol(protocol):
    name = {"gbn": "Go-Back-N", "sr": "Selective Repeat"}[protocol]

    def make(inputs):
        window, total, lost = _get(inputs, ["4", "9", "2"])
        window, total = _int(window, "window"), _int(total, "packets")
        lost_set = {int(x) for x in re.findall(r"\d+", lost)}
        if not (1 <= window <= 8 and 2 <= total <= 12):
            raise ValueError("use a window of 1 to 8 and 2 to 12 packets")
        sends, acks, rnotes, snotes, ticks = _simulate(protocol, window, total, lost_set)
        retrans = sum(1 for s in sends if s[3])
        # one label per burst (packets sent one after the other, ACKs arriving together),
        # so the text can be big
        send_labels = _bursts([(ts, f"send pkt{seq}", again) for ts, seq, _, again in sends])
        rcv_labels = _bursts([(tn, _short_note(n), False) for tn, n in rnotes])
        snd_labels = _bursts([(tn, re.sub(r", mark pkt\d+ acked", "", n), "timeout" in n) for tn, n in snotes])
        # a tick with something happening gets a full row; a quiet one (waiting for the
        # timeout) a third of one. Lines stay straight between the rows.
        busy = {ts for ts, *_ in sends} | {tn for tn, _ in rnotes} | {tn for tn, _ in snotes}
        rows = [0.0]
        for tick in range(ticks + DELAY + 1):
            rows.append(rows[-1] + (1.0 if tick in busy else 0.35))

        def draw(d, th, cur):
            sx, rx, top = 420, 850, 165
            step = min(30, (H - top - 70) / rows[-1])
            now = ticks + DELAY if cur is None else cur

            def y(tick):
                whole = max(0, min(int(tick), len(rows) - 2))
                return top + 12 + (rows[whole] + (rows[whole + 1] - rows[whole]) * (tick - whole)) * step

            def labels(groups, put):
                last = -1e9                                  # labels of a column never overlap
                for first, items, extra in groups:
                    shown = [(t, text) for t, text in items if t <= now]
                    if not shown:
                        continue
                    at_y = max(y(first), last + TEXT + 6)
                    put(at_y, _burst_text(shown), extra)
                    last = at_y

            theme = "dark" if th is vk.DARK else "light"
            for x, label in ((sx, "sender"), (rx, "receiver")):
                device_icons.paste_icon(d, "pc", x - 72, top - 42, 38, theme)
                center(d, x + 14, top - 22, label, TEXT, th, th["muted"], True)
            d.line([(sx, top + 4), (sx, H - 60)], fill=th["line"], width=3)
            d.line([(rx, top + 4), (rx, H - 60)], fill=th["line"], width=3)
            left(d, 30, top - 22, f"window N = {window}", TEXT, th, th["accent"], True)
            for (ts, seq, drop, again) in sends:
                if ts > now:
                    continue
                end = ts + (DELAY / 2 if drop else DELAY)
                frac = min(1.0, (now - ts) / (end - ts))
                x2 = sx + (rx - sx) * frac * (0.5 if drop else 1)     # a lost packet stops halfway
                y2 = y(ts) + (y(end) - y(ts)) * frac
                color = th["warn"] if again else th["accent"]
                d.line([(sx, y(ts)), (x2, y2)], fill=color, width=3)
                if drop and frac >= 1:
                    cross(d, x2, y2, th["bad"], 12, 5)
            for (ta, a) in acks:
                if ta > now:
                    continue
                frac = min(1.0, (now - ta) / DELAY)
                d.line([(rx, y(ta)), (rx - (rx - sx) * frac, y(ta + DELAY * frac))],
                       fill=th["good"], width=2)
            labels(send_labels, lambda yy, text, again: d.text(
                (sx - 12, yy), text, font=at.font(TEXT, again), fill=th["warn"] if again else th["accent"],
                anchor="rm"))
            labels(rcv_labels, lambda yy, text, _: d.text(
                (rx + 14, yy), text, font=at.font(TEXT), fill=th["text"], anchor="lm"))
            labels(snd_labels, lambda yy, text, timeout: d.text(
                (sx - 215, yy + TEXT * 0.6), text, font=at.font(TEXT, timeout),
                fill=th["bad"] if timeout else th["muted"], anchor="rm"))
            if cur is None:
                left(d, 30, H - 34, f"{len(sends)} packets sent, {retrans} of them retransmitted", TEXT, th,
                     th["accent"], True)
        texts = [[] for _ in range(ticks + DELAY)]
        top_ack = -1                       # Go-Back-N: an ACK not above it is a duplicate
        for tn, note in snotes:            # first what the sender sees (an ACK, a timeout)...
            m = re.fullmatch(r"rcv ack(\d+)", note)
            dup = bool(m) and protocol == "gbn" and int(m[1]) <= top_ack
            if m:
                top_ack = max(top_ack, int(m[1]))
            texts[tn].append(_said_note(note, gbn=protocol == "gbn", duplicate=dup))
        for ts, seq, drop, again in sends:  # ...then what it sends because of it
            texts[ts].append(f"the sender {'sends packet ' + str(seq) + ' again' if again else 'sends packet ' + str(seq)}"
                             + (", but it is lost on the way" if drop else ""))
        for tn, note in rnotes:
            texts[tn].append(_said_note(note))
        return dict(title=f"{name} in action", steps=ticks + DELAY, per_step=0.32, draw=draw,
                    step_texts=["; ".join(t) for t in texts],
                    result=f"{name}, window {window}, {total} packets, lost {sorted(lost_set)}: "
                           f"{len(sends)} sends, {retrans} retransmissions",
                    details={"receiver": [n for _, n in rnotes], "sender": [n for _, n in snotes]})
    return make


# ---------- Chapter 3: TCP RTT estimation ----------

def _tcp_rtt(inputs):
    samples, est, dev, alpha, beta = _get(inputs, ["106, 120, 140, 90, 115", "100", "5", "0.125", "0.25"])
    xs = [_num(v, "SampleRTT") for v in re.split(r"[,\s]+", samples.strip()) if v]
    est, dev, alpha, beta = _num(est, "EstimatedRTT"), _num(dev, "DevRTT"), _num(alpha, "alpha"), _num(beta, "beta")
    if not xs or min(xs) <= 0 or est < 0 or dev < 0 or not (0 < alpha <= 1 and 0 < beta <= 1):
        raise ValueError("give SampleRTTs above 0, EstimatedRTT and DevRTT of 0 or more, "
                         "and alpha and beta between 0 and 1 (usually 0.125 and 0.25)")
    rows = []
    for i, s in enumerate(xs[:12], start=1):
        dev = (1 - beta) * dev + beta * abs(s - est)        # with the previous EstimatedRTT
        est = (1 - alpha) * est + alpha * s
        rows.append([str(i), _fmt(s), _fmt(dev), _fmt(est), _fmt(est + 4 * dev)])
    return vk.table_visual(
        "TCP round trip time and timeout", ["#", "SampleRTT", "DevRTT", "EstimatedRTT", "TimeoutInterval"], rows,
        f"TimeoutInterval = {rows[-1][3]} + 4 x {rows[-1][2]} = {rows[-1][4]} ms",
        note=f"DevRTT = (1-{beta:g}) DevRTT + {beta:g} |Sample - Est|,  then  Est = (1-{alpha:g}) Est + {alpha:g} Sample",
        per_step=1.3)


# ---------- Chapter 3: TCP congestion control ----------

def _cwnd_trace(ssthresh, rounds, events, variant):
    cwnd, trace = 1.0, []
    for r in range(1, rounds + 1):
        trace.append((r, cwnd, ssthresh))
        ev = events.get(r)
        if ev == "3dup":
            ssthresh = max(cwnd / 2, 1)
            cwnd = ssthresh + 3 if variant == "reno" else 1.0
        elif ev == "timeout":
            ssthresh = max(cwnd / 2, 1)
            cwnd = 1.0
        elif cwnd < ssthresh:
            cwnd = min(cwnd * 2, ssthresh)
        else:
            cwnd += 1
    return trace


def _tcp_congestion(inputs):
    ssthresh, rounds, events_text, variant = _get(inputs, ["8", "15", "8:3dup", "both"])
    ssthresh, rounds = _num(ssthresh, "ssthresh"), _int(rounds, "rounds")
    if not 2 <= rounds <= 40:
        raise ValueError("use 2 to 40 transmission rounds")
    events = {}
    for r, kind in re.findall(r"(\d+)\s*:\s*(3\s*dup|triple|timeout|to)", events_text.lower()):
        events[int(r)] = "timeout" if kind.startswith("t") and kind != "triple" else "3dup"
    variant = variant.strip().lower()
    names = ["reno", "tahoe"] if variant not in ("reno", "tahoe") else [variant]
    traces = {v: _cwnd_trace(ssthresh, rounds, events, v) for v in names}
    top = max(c for tr in traces.values() for _, c, _ in tr)

    def draw(d, th, cur):
        px = vk.chart_axes(d, th, (130, 150, W - 260, 600), rounds + 1, top * 1.15 + 1,
                           "transmission round", "cwnd (segments)", x_ticks=list(range(0, rounds + 1, 1 if rounds <= 20 else 2)),
                           y_ticks=vk.nice_ticks(top * 1.1, 5))
        colors = {"reno": th["accent"], "tahoe": th["second"]}
        for v, tr in traces.items():
            pts = [px(r, c) for r, c, _ in tr if visible(cur, r - 1)]
            if len(pts) > 1:
                d.line(pts, fill=colors[v], width=4)
            for x, y in pts:
                d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=colors[v])
        tr0 = traces[names[0]]
        for r, _, th_val in tr0:
            if visible(cur, r - 1) and r < rounds:
                (x1, y1), (x2, _) = px(r, th_val), px(r + 1, th_val)
                d.line([(x1, y1), (x2, y1)], fill=th["warn"], width=2)
        for r, kind in events.items():
            if r <= rounds and visible(cur, r - 1):
                x, y = px(r, [c for rr, c, _ in tr0 if rr == r][0])
                center(d, x, y - 26, "3 dup ACKs" if kind == "3dup" else "timeout", 16, th, th["bad"], True)
        for k, v in enumerate(names):
            ly = 190 + k * 40
            d.line([(W - 240, ly), (W - 200, ly)], fill=colors[v], width=4)
            left(d, W - 190, ly, "TCP " + v.capitalize(), 20, th, colors[v], True)
        d.line([(W - 240, 190 + len(names) * 40), (W - 200, 190 + len(names) * 40)], fill=th["warn"], width=2)
        left(d, W - 190, 190 + len(names) * 40, "ssthresh", 20, th, th["warn"], True)
    detail = {v: [f"round {r}: cwnd {_fmt(c)}, ssthresh {_fmt(s)}" for r, c, s in tr] for v, tr in traces.items()}
    texts = []
    for k, (r, c, s) in enumerate(traces[names[0]]):
        text = f"round {r}: cwnd = {_fmt(c)} segment{'' if c == 1 else 's'}, ssthresh = {_fmt(s)}"
        if len(names) > 1 and traces["tahoe"][k][1] != c:
            text += f" (Tahoe: {_fmt(traces['tahoe'][k][1])})"
        ev = events.get(r)
        if ev == "3dup":
            text += {"reno": "; three duplicate ACKs: ssthresh becomes half of cwnd, and Reno continues "
                             "from ssthresh + 3 (fast recovery)",
                     "tahoe": "; three duplicate ACKs: ssthresh becomes half of cwnd, and Tahoe drops cwnd to 1"
                     }.get(names[0]) if len(names) == 1 else (
                "; three duplicate ACKs: ssthresh becomes half of cwnd; Reno continues from ssthresh + 3, "
                "while Tahoe drops to 1")
        elif ev == "timeout":
            text += "; a timeout: ssthresh becomes half of cwnd and cwnd drops back to 1"
        elif c < s:
            text += "; slow start: cwnd doubles every round, up to ssthresh"
        else:
            text += "; congestion avoidance: cwnd grows by 1 every round"
        texts.append(text)
    return dict(title="TCP congestion control", steps=rounds, per_step=0.6, draw=draw,
                result=" | ".join(f"{v}: " + ", ".join(_fmt(c) for _, c, _ in tr) for v, tr in traces.items()),
                details={"rounds": detail}, step_texts=texts)


# ---------- Chapter 3 and 6: checksum and CRC ----------

def _checksum(inputs):
    words = inputs or ["0110011001100000", "0101010101010101", "1000111100001100"]
    r = extra_tools.internet_checksum_calculate(words)
    if "error" in r:
        raise ValueError(r["error"])
    rows = []
    for i, step in enumerate(r["steps"], start=1):
        m = re.match(r"\+ (\S+) -> (\S+)(.*)", step)
        rows.append([str(i), m.group(1), m.group(2), "carry wrapped around" if m.group(3).strip() else ""])
    rows.append(["", "flip every bit", r["checksum"], "checksum"])
    return vk.table_visual("Internet checksum", ["word", "add", "sum so far", ""], rows,
                           f"sum = {r['sum']},  checksum = {r['checksum']} ({r['checksum_hex']})",
                           note=f"{r['word_size_bits']}-bit words, one's complement addition",
                           marks={len(rows) - 1: "good"}, per_step=1.4)


def _crc(inputs):
    data, gen = _get(inputs, ["101110", "1001"])
    data, gen = data.replace(" ", ""), gen.replace(" ", "")
    check = more_tools.crc_calculate(data, gen)
    if "error" in check:
        raise ValueError(check["error"])
    r = len(gen) - 1
    work = list(data + "0" * r)
    lines = [("dividend", "".join(work), 0)]
    for i in range(len(work) - r):
        if work[i] == "1":
            for j in range(len(gen)):
                work[i + j] = "0" if work[i + j] == gen[j] else "1"
            lines.append(("xor", gen, i))
            lines.append(("result", "".join(work), i + len(gen)))
    remainder = "".join(work[-r:])
    if remainder != check["crc_remainder"]:
        raise ValueError("internal check failed")
    steps = (len(lines) - 1) // 2
    width = len(work)

    def draw(d, th, cur):
        cw = min(46, (W - 420) / width)
        x0 = (W - width * cw) / 2 + 60
        fit_line(d, W / 2, 140, f"D = {data},  G = {gen} (r = {r}): divide D followed by {r} zeros by G, "
                 "with XOR", th, 22, th["muted"], False)
        rh = min(44, 470 / len(lines))
        for k, (kind, bits, pos) in enumerate(lines):
            stepno = (k - 1) // 2
            if k > 0 and not visible(cur, stepno):
                continue
            y = 175 + k * rh
            if kind == "dividend":
                for i, b in enumerate(bits):
                    color = th["muted"] if i >= len(data) else th["text"]
                    center(d, x0 + i * cw + cw / 2, y + rh / 2, b, 26, th, color, True)
                left(d, x0 - 200, y + rh / 2, "D + zeros", 20, th, th["muted"])
            elif kind == "xor":
                d.text((x0 + pos * cw - 12, y + rh / 2), "XOR", font=at.font(18, True), fill=th["accent"],
                       anchor="rm")
                for i, b in enumerate(bits):
                    center(d, x0 + (pos + i) * cw + cw / 2, y + rh / 2, b, 26, th, th["accent"], True)
                d.line([(x0 + pos * cw, y + rh - 3), (x0 + (pos + len(bits)) * cw, y + rh - 3)],
                       fill=th["accent"], width=2)
            else:
                for i, b in enumerate(bits):
                    done = i < pos - len(gen) + 1
                    color = th["line"] if done and b == "0" else th["text"]
                    if cur is None and k == len(lines) - 1 and i >= width - r:
                        color = th["good"]
                    center(d, x0 + i * cw + cw / 2, y + rh / 2, b, 26, th, color, cur == stepno)
        if cur is None:
            fit_line(d, W / 2, H - 45, f"remainder R = {remainder},  send D followed by R: {data}{remainder}",
                     th, 28, th["accent"])
    texts = []
    for k in range(steps):
        _, _, pos = lines[2 * k + 1]
        texts.append(f"the first 1 left is bit {pos + 1}: write G = {gen} under it and XOR, which gives "
                     f"{lines[2 * k + 2][1]}")
    return dict(title="CRC: dividing by the generator", steps=steps, per_step=1.5, draw=draw,
                result=f"R = {remainder}; transmitted {data}{remainder}",
                step_texts=texts)


# ---------- Chapter 4: forwarding and addressing ----------

def _bits(addr):
    return format(int(ipaddress.IPv4Address(addr)), "032b")


def _octets(bits, prefix=None, star=False):
    out = []
    for i, b in enumerate(bits):
        out.append("*" if star and prefix is not None and i >= prefix else b)
    s = "".join(out)
    return " ".join(s[i:i + 8] for i in range(0, 32, 8))


def _is_address(text):
    try:
        ipaddress.IPv4Address(str(text).strip())
        return True
    except ValueError:
        return False


def _longest_prefix(inputs):
    """One to three destination addresses, then the table entries ("prefix/len:link",
    "default:link"). Each address gets its own "matches?" column and its own answer."""
    defaults = ["200.23.24.170", "200.23.16.0/21:0", "200.23.24.0/24:1", "200.23.24.0/21:2", "default:3"]
    inputs = [str(x).strip() for x in inputs]
    addresses = []
    while inputs and _is_address(inputs[0]):
        addresses.append(ipaddress.IPv4Address(inputs.pop(0)))
    addresses = addresses or [ipaddress.IPv4Address(defaults[0])]
    if len(addresses) > 3:
        raise ValueError("look up at most 3 addresses at once")
    table = inputs or defaults[1:]
    entries = []
    for e in table:
        prefix, _, link = e.partition(":")
        if prefix.strip().lower() in ("default", "otherwise", "0.0.0.0/0"):
            net = ipaddress.IPv4Network("0.0.0.0/0")
        else:
            net = ipaddress.IPv4Network(prefix.strip(), strict=False)
        entries.append((net, link.strip() or "?"))
    best = []
    for addr in addresses:
        matches = [(net.prefixlen, k) for k, (net, _) in enumerate(entries) if addr in net]
        if not matches:
            raise ValueError(f"no entry matches {addr}; add a default entry, e.g. 'default:3'")
        best.append(max(matches)[1])
    one = len(addresses) == 1
    names = ["matches?"] if one else [f"{chr(65 + j)} matches?" for j in range(len(addresses))]
    rows = []
    for net, link in entries:
        label = "otherwise" if net.prefixlen == 0 else _octets(_bits(str(net.network_address)), net.prefixlen, True)
        rows.append([label, f"/{net.prefixlen}", link] + ["yes" if addr in net else "no" for addr in addresses])
    if one:
        marks = {k: "good" if k == best[0] else ("muted" if addresses[0] in entries[k][0] else None)
                 for k in range(len(rows))}
        marks, cell_marks = {k: v for k, v in marks.items() if v}, {}
    else:                          # each address's own best match, in its own column
        marks = {}
        cell_marks = {(k, 3 + j): ("good" if k == best[j] else "muted")
                      for j, addr in enumerate(addresses) for k, (net, _) in enumerate(entries) if addr in net}
    label = (lambda j: str(addresses[j])) if one else (lambda j: f"{chr(65 + j)} = {addresses[j]}")
    result = ",   ".join(f"{addresses[j]} -> link {entries[best[j]][1]} (/{entries[best[j]][0].prefixlen})"
                         for j in range(len(addresses)))
    note = "\n".join(f"destination {label(j)} = {_octets(_bits(str(addresses[j])))}" for j in range(len(addresses)))
    visual = vk.table_visual("Longest prefix matching", ["destination address range", "length", "link"] + names,
                             rows, result if not one else
                             f"{addresses[0]} -> link {entries[best[0]][1]} (longest matching prefix "
                             f"/{entries[best[0]][0].prefixlen})", note=note, marks=marks, per_step=1.6,
                             cell_marks=cell_marks)
    texts = []
    for k, (net, link) in enumerate(entries):
        where = "the default entry, which every address matches" if net.prefixlen == 0 else \
            f"the entry {net} (its first {net.prefixlen} bits) for link {link}"
        said = [f"{addr} {'matches' if addr in net else 'does not match'}" + (
            "" if net.prefixlen == 0 else f": its first {net.prefixlen} bits are "
                                          f"{'the same' if addr in net else 'different'}")
            for addr in addresses]
        texts.append(f"{where}: " + "; ".join(said))
    visual["step_texts"] = texts
    table_draw = visual["draw"]

    def draw(d, th, cur):
        table_draw(d, th, cur)
        if cur is None and one:          # all rows said: the winning row is outlined (the longest match)
            won = vk.row_box(best[0])
            if won:
                vk.outline(d, won)
                vk.part("longest match", won)
    visual["draw"] = draw
    visual["result"] = "; ".join(f"{addresses[j]} matches {sum(addresses[j] in n for n, _ in entries)} entries "
                                 f"and the longest is /{entries[best[j]][0].prefixlen}, so it goes to link "
                                 f"{entries[best[j]][1]}" for j in range(len(addresses)))
    return visual


def _fragmentation(inputs):
    size, mtu, header, ident = _get(inputs, ["4000", "1500", "20", "777"])
    size, mtu, header = _int(size, "datagram bytes"), _int(mtu, "MTU"), _int(header, "header bytes")
    if not (header < mtu and header < size <= 65535):
        raise ValueError("the datagram must be bigger than its header, and the MTU bigger than the header")
    data = size - header
    per = (mtu - header) // 8 * 8
    frags, offset = [], 0
    while data > 0:
        part = min(per, data)
        data -= part
        frags.append((part + header, offset // 8, 1 if data > 0 else 0, part))
        offset += part
    rows = [[str(i + 1), str(length), ident, str(flag), str(off), f"{part} (bytes {off * 8}-{off * 8 + part - 1})"]
            for i, (length, off, flag, part) in enumerate(frags)]
    visual = vk.table_visual("IP fragmentation", ["fragment", "length", "ID", "fragflag", "offset", "data bytes"],
                             rows, f"{len(frags)} fragments; offset = data byte position / 8",
                             note=f"{size}-byte datagram ({size - header} data bytes + {header} header), MTU {mtu}: "
                                  f"at most {per} data bytes per fragment (a multiple of 8)",
                             per_step=1.6)
    table_draw = visual["draw"]

    def draw(d, th, cur):
        table_draw(d, th, cur)
        x0, total_w, y = 160, W - 320, 470
        if len(frags) <= 12:
            left(d, 60, y + 20, "data", 18, th, th["muted"], True)
            x = x0
            for k, (_, _, _, part) in enumerate(frags):
                w = total_w * part / (size - header)
                if not visible(cur, k):              # its place is there from the start, empty
                    d.rounded_rectangle([x, y, x + w - 3, y + 40], radius=6, outline=th["line"], width=2)
                if visible(cur, k):
                    at.gloss_rect(d, [x, y, x + w - 3, y + 40], 6, th["accent"] if k % 2 == 0 else th["second"],
                                  light=th is vk.LIGHT)
                    center(d, x + w / 2, y + 20, f"{part} B", 18, th, th["on_accent"], True)
                    vk.part(f"fragment {k + 1} data", (x, y, x + w - 3, y + 40))
                    if cur == k:             # this fragment's bytes, lit with its row
                        vk.outline(d, (x, y, x + w - 3, y + 40))
                x += w
    visual["draw"] = draw
    return visual


def _address_bits(inputs):
    """The whole address picture from the first second; each step lights one part of it:
    network bits, host bits, mask, network address, broadcast address, host range."""
    cidr = (inputs or ["200.23.16.42/23"])[0]
    info = tools.subnet_info(cidr)
    if "error" in info:
        raise ValueError(info["error"])
    addr = cidr.split("/")[0]
    prefix = info["prefix_length"]
    host_bits = 32 - prefix
    abits, mbits = _bits(addr), _bits(info["subnet_mask"])
    cw, gap = 30, 18
    x0 = (W - (32 * cw + 3 * gap)) / 2 + 60

    def bit_x(i):
        return x0 + i * cw + (i // 8) * gap

    def bits_box(y, first, last):
        return (bit_x(first) - 3, y - 3, bit_x(last) + cw, y + 39)

    def bit_row(d, th, y, bits, label):
        d.text((x0 - 14, y + 18), label, font=at.font(20, True), fill=th["muted"], anchor="rm")
        for i, b in enumerate(bits):
            box(d, bit_x(i), y, cw - 3, 36, th, th["accent"] if i < prefix else th["second"], radius=4)
            center(d, bit_x(i) + cw / 2 - 1, y + 18, b, 18, th, th["on_accent"], True)

    lines = [("network address", f"network address:  {info['network_address']}/{prefix}"),
             ("broadcast address", f"broadcast address:  {info['broadcast_address']}"),
             ("host range", f"usable hosts:  {info.get('first_usable_host', '-')}  to  "
                            f"{info.get('last_usable_host', '-')}   ({info['usable_hosts']} hosts)")]

    def draw(d, th, cur):
        parts = {}
        for k, o in enumerate(addr.split(".")):
            center(d, bit_x(8 * k) + 4 * cw, 168, o, 22, th, th["text"], True)
        bit_row(d, th, 190, abits, "address")
        parts["network bits"] = bits_box(190, 0, prefix - 1) if prefix else None
        parts["host bits"] = bits_box(190, prefix, 31) if host_bits else None
        bit_row(d, th, 260, mbits, "mask")
        center(d, W / 2 + 60, 320, f"mask {info['subnet_mask']} = /{prefix}", 20, th, th["muted"])
        parts["mask"] = (x0 - 110, 255, bit_x(31) + cw + 3, 334)
        left(d, 200, 370, f"network part: {prefix} bits", 22, th, th["accent"], True)
        left(d, 700, 370, f"host part: {host_bits} bits", 22, th, th["second"], True)
        for k, (name, line) in enumerate(lines):
            y = 450 + k * 50
            center(d, W / 2, y, line, 26, th, th["text"], k == 0)
            l, t, r, b = d.textbbox((W / 2, y), line, font=at.font(26, k == 0), anchor="mm")
            parts[name] = (l - 10, t - 8, r + 10, b + 8)
        names = [name for name in STEPS if parts.get(name)]
        for name in names:
            vk.part(name, parts[name])
        if isinstance(cur, int) and 0 <= cur < len(names):     # this step's part, lit while it is said
            vk.outline(d, parts[names[cur]])

    STEPS = ["network bits", "host bits", "mask", "network address", "broadcast address", "host range"]
    texts = {"network bits": f"the first {prefix} bits of {addr} are the network part: every host of this "
                             f"subnet has the same {prefix} bits",
             "host bits": f"the last {host_bits} bits are the host part: they number the hosts inside the subnet",
             "mask": f"the mask /{prefix} is {prefix} ones followed by {host_bits} zeros: {info['subnet_mask']}; "
                     "address AND mask keeps the network part",
             "network address": f"network address {info['network_address']}: the host bits all 0",
             "broadcast address": f"broadcast address {info['broadcast_address']}: the host bits all 1, it "
                                  "reaches every host of the subnet",
             "host range": f"usable hosts {info.get('first_usable_host', '-')} to {info.get('last_usable_host', '-')}"
                           f": 2^{host_bits} - 2 = {info['usable_hosts']} addresses (not the network or "
                           "broadcast address)"}
    steps = [name for name in STEPS if (name != "network bits" or prefix) and (name != "host bits" or host_bits)]
    return dict(title=f"IP address {cidr}", steps=len(steps), per_step=1.6, draw=draw, lit_steps=True,
                step_texts=[texts[name] for name in steps],
                result=f"network {info['network_address']}/{prefix}, broadcast {info['broadcast_address']}, "
                       f"{info['usable_hosts']} usable hosts")


# ---------- Chapter 5: routing ----------

def _graph(edges):
    graph = {}
    for e in edges:
        try:
            a, b, cost = more_tools._read_edge(e)
        except ValueError:
            raise ValueError(f"bad link '{e}': write it as 'A-B:cost'") from None
        more_tools._add_link(graph, a, b, cost)
        more_tools._add_link(graph, b, a, cost)
    return graph


def _dijkstra_table(inputs):
    defaults = ["u", "u-v:2", "u-x:1", "u-w:5", "v-x:2", "v-w:3", "x-w:3", "x-y:1", "w-y:1", "w-z:5", "y-z:2"]
    source, edges = (inputs[0], inputs[1:]) if len(inputs) > 1 else (defaults[0], defaults[1:])
    graph = _graph(edges)
    if source not in graph:
        raise ValueError(f"the source {source} is not in the graph")
    nodes = sorted(n for n in graph if n != source)
    dist, prev, done = {n: math.inf for n in graph}, {}, [source]
    dist[source] = 0
    for v, c in graph[source].items():
        dist[v], prev[v] = c, source
    rows = []

    def row(step):
        cells = [str(step), "".join(done)]
        for n in nodes:
            if n in done:                        # in N': its least cost is known
                cells.append("")
            elif dist[n] == math.inf:
                cells.append("inf")
            else:
                cells.append(f"{_fmt(dist[n])},{prev[n]}")
        return cells

    rows.append(row(0))
    while len(done) < len(graph):
        u = min((n for n in graph if n not in done and dist[n] < math.inf), key=lambda n: (dist[n], n), default=None)
        if u is None:
            break
        done.append(u)
        for v, c in graph[u].items():
            if v not in done and dist[u] + c < dist[v]:
                dist[v], prev[v] = dist[u] + c, u
        rows.append(row(len(done) - 1))
    check = more_tools.dijkstra_shortest_paths(edges, source)["shortest_distances"]
    if any(check[n] != (dist[n] if dist[n] < math.inf else "unreachable") for n in graph):
        raise ValueError("internal check failed")
    cell_marks = {}
    for i in range(1, len(rows)):
        col = nodes.index(done[i]) + 2 if done[i] in nodes else None
        if col is not None:
            cell_marks[(i - 1, col)] = "good"
    return vk.table_visual("Dijkstra's algorithm", ["step", "N'"] + [f"D({n}),p({n})" for n in nodes], rows,
                           "least costs: " + ", ".join(f"{n} {_fmt(dist[n])}" for n in nodes),
                           note=f"source {source};  ties are broken by name;  green = the node added next",
                           cell_marks=cell_marks, per_step=1.5)


def _distance_vector(inputs):
    graph = _graph(inputs or ["x-y:2", "y-z:1", "x-z:7"])
    nodes = sorted(graph)
    dv = {n: {m: (0 if m == n else graph[n].get(m, math.inf)) for m in nodes} for n in nodes}

    def vec(n):
        return "  ".join("inf" if dv[n][m] == math.inf else _fmt(dv[n][m]) for m in nodes)

    rows, cell_marks = [["0"] + [vec(n) for n in nodes]], {}
    for it in range(1, 12):
        new = {n: {m: (0 if m == n else min(c + dv[v][m] for v, c in graph[n].items())) for m in nodes}
               for n in nodes}
        changed = [n for n in nodes if new[n] != dv[n]]
        dv = new
        if not changed:
            break
        rows.append([str(it)] + [vec(n) for n in nodes])
        for n in changed:
            cell_marks[(len(rows) - 1, nodes.index(n) + 1)] = "good"
    return vk.table_visual("Distance vector (Bellman-Ford)", ["iteration"] + [f"D_{n}: to {' '.join(nodes)}" for n in nodes],
                           rows, f"converged after {len(rows) - 1} iteration(s)",
                           note="D_x(y) = min over neighbours v of { c(x,v) + D_v(y) };  green = changed",
                           cell_marks=cell_marks, per_step=1.8)


# ---------- Chapter 6: switch self-learning ----------

def _switch_learning(inputs):
    defaults = ["A:1, A':4, B:2, B':5, C:3, C':6", "A->A'", "A'->A", "C->A'"]
    if not inputs:
        inputs = defaults
    ports = {}
    for item in re.split(r"[,;]\s*", inputs[0]):
        if ":" in item:
            host, port = item.rsplit(":", 1)
            ports[host.strip()] = _int(port, "interface")
    frames = []
    for f in inputs[1:] or defaults[1:]:
        src, _, dst = f.partition("->")
        src, dst = src.strip(), dst.strip()
        if src not in ports or dst not in ports:
            raise ValueError(f"frame '{f}': both hosts must be in the port list {list(ports)}")
        frames.append((src, dst))
    table, events = {}, []
    for src, dst in frames:
        table[src] = ports[src]
        if dst in table:
            outs = [] if table[dst] == ports[src] else [table[dst]]
            action = f"{dst} is in the table: forward on interface {table[dst]} only" if outs else \
                     "destination is on the same interface: drop the frame"
        else:
            outs = sorted(p for p in set(ports.values()) if p != ports[src])
            action = f"{dst} is not in the table: flood on every other interface"
        events.append((src, dst, dict(table), outs, action))
    interfaces = sorted(set(ports.values()))

    def draw(d, th, cur):
        k = len(events) - 1 if cur is None else cur
        cx, cy = 400, 370
        theme = "dark" if th is vk.DARK else "light"
        device_icons.paste_icon(d, "switch", cx, cy, 170, theme)
        pos = {}
        half = math.ceil(len(interfaces) / 2)
        for i, p in enumerate(interfaces):
            top = i < half
            n = half if top else len(interfaces) - half
            j = i if top else i - half
            x = cx - 200 + (400 * (j + 0.5) / n)
            y = cy - 195 if top else cy + 170
            pos[p] = (x, y)
        src, dst, snapshot, outs, action = events[k] if k >= 0 else (None, None, {}, [], "")
        for host, p in ports.items():
            x, y = pos[p]
            top = y < cy
            edge_y = cy - 30 if top else cy + 52                 # the switch icon's top and bottom
            color = th["line"]
            if k >= 0 and p == ports[src]:
                color = th["accent"]
            elif k >= 0 and p in outs:
                color = th["good"]
            port_x = min(max(x, cx - 66), cx + 66)               # a point on the switch's edge
            d.line([(port_x, edge_y), (x, y + (66 if top else -38))], fill=color,
                   width=5 if color != th["line"] else 2)
            if k >= 0 and host in (src, dst):
                at.gloss_rect(d, [x - 44, y - 40, x + 44, y + 40], 12, th["mark"], light=th is vk.LIGHT)
            device_icons.paste_icon(d, "pc", x, y, 70, theme)
            center(d, x, y + 52, f"{host}  (port {p})", 18, th, th["text"], True)
        tx = 800
        left(d, tx, 160, "switch table", 24, th, th["muted"], True)
        draw_rows = [[h, str(p)] for h, p in snapshot.items()]
        vk.draw_table(d, th, ["MAC addr", "interface"], draw_rows or [["(empty)", ""]], None, {}, 190,
                      190 + 52 * (max(len(draw_rows), 1) + 1), x_left=tx, max_w=W - tx - 60)
        if k >= 0:
            fit_line(d, W / 2, 646, f"frame {src} -> {dst}: learn {src} on interface {ports[src]}", th, 26, th["accent"])
            fit_line(d, W / 2, 690, action, th, 24, th["text"], False)
    return dict(title="Switch self-learning", steps=len(events), per_step=2.4, draw=draw,
                step_texts=[f"frame {s} to {t}: the switch learns that {s} is on interface {ports[s]}; {a}"
                            for s, t, _, _, a in events],
                result=" | ".join(f"{s}->{t}: {a}" for s, t, _, _, a in events))


# ---------- Chapter 6: ALOHA efficiency ----------

def _aloha(inputs):
    n = _int((inputs or ["10"])[0], "nodes N")
    if not 2 <= n <= 200:
        raise ValueError("use 2 to 200 nodes")
    ps = [i / 400 for i in range(1, 401)]
    slotted = [n * p * (1 - p) ** (n - 1) for p in ps]
    pure = [n * p * (1 - p) ** (2 * (n - 1)) for p in ps]
    best_s = n * (1 / n) * (1 - 1 / n) ** (n - 1)
    best_p = max(pure)
    p_max = min(1.0, 6 / n)

    def draw(d, th, cur):
        px = vk.chart_axes(d, th, (130, 150, W - 300, 590), p_max, 0.45, "p (probability a node transmits)",
                           "efficiency", x_ticks=vk.nice_ticks(p_max, 5), y_ticks=[0.1, 0.2, 0.3, 0.4])
        for k, (vals, key, label) in enumerate(((slotted, "accent", "slotted ALOHA"), (pure, "second", "pure ALOHA"))):
            if not visible(cur, k):
                continue
            pts = [px(p, v) for p, v in zip(ps, vals) if p <= p_max]
            d.line(pts, fill=th[key], width=4)
            left(d, W - 280, 200 + 40 * k, label, 22, th, th[key], True)
        for k, (value, key) in enumerate(((1 / math.e, "accent"), (1 / (2 * math.e), "second"))):
            if visible(cur, k):
                _, y = px(0, value)
                d.line([(130, y), (W - 300, y)], fill=th[key], width=1)
                left(d, W - 290, y, f"{value:.2f} as N grows", 16, th, th[key])
        if cur is None:
            fit_line(d, W / 2, 665, f"N = {n}: best slotted {best_s:.3f} (at p = 1/N),  best pure {best_p:.3f}",
                     th, 26, th["accent"])
    return dict(title="ALOHA efficiency", steps=2, per_step=2.0, draw=draw,
                step_texts=[
                    f"slotted ALOHA with {n} nodes: efficiency N p (1 - p)^(N - 1); it is highest when p = 1/N, "
                    f"where it reaches {best_s:.3f}, and tends to 1/e = 0.37 as N grows",
                    f"pure ALOHA: N p (1 - p)^(2 (N - 1)), lower because a frame can collide with frames that "
                    f"start in a window twice as long; best {best_p:.3f}, tending to 1/(2e) = 0.18"],
                result=f"N = {n}: max slotted efficiency {best_s:.3f}, max pure {best_p:.3f}; limits 1/e = 0.37 and 1/(2e) = 0.18")


# ---------- Chapter 2: access link delay (the course's P9) ----------

def _access_delay(inputs):
    L, R, beta, net, miss = _get(inputs, ["850000", "15e6", "16", "3", "0.4"])
    L, R, beta, net, miss = _num(L, "L bits"), _num(R, "R bps"), _num(beta, "beta"), _num(net, "Internet s"), \
        _num(miss, "miss rate")
    if min(L, R) <= 0 or beta < 0 or net < 0 or not 0 <= miss <= 1 or not all(map(math.isfinite, (L, R, beta, net))):
        raise ValueError("L and R must be above 0, beta and the Internet delay 0 or more, the miss rate 0 to 1")
    D = L / R
    rho = D * beta
    if rho >= 1:
        raise ValueError(f"the traffic intensity D beta = {rho:.3f} is 1 or more: the queue grows without end")
    access, access_c = D / (1 - rho), D / (1 - miss * rho)
    total, miss_total = access + net, access_c + net
    avg = miss * miss_total
    cases = [("no cache", total, f"D/(1 - D beta) + {_fmt(net)} = {access:.2f} + {_fmt(net)}"),
             (f"a cache miss ({miss * 100:.0f}%)", miss_total,
              f"D/(1 - {miss:g} D beta) + {_fmt(net)} = {access_c:.3f} + {_fmt(net)}"),
             ("with the cache, on average", avg, f"{1 - miss:g} x 0 + {miss:g} x {miss_total:.3f}")]
    top = max(c[1] for c in cases)

    def draw(d, th, cur):
        fit_line(d, W / 2, 140, f"L = {_fmt(L)} bits,  R = {_fmt(R / 1e6)} Mbps,  beta = {_fmt(beta)} requests/s,  "
                 f"D = L/R = {D:.4f} s,  D beta = {rho:.3f}", th, 24, th["muted"], False)
        for i, (name, value, formula) in enumerate(cases):
            if not visible(cur, i):
                continue
            y = 210 + i * 130
            left(d, 80, y, name, 24, th, th["text"], True)
            width = (W - 420) * value / top
            at.gloss_rect(d, [80, y + 22, 80 + max(width, 6), y + 62], 8,
                          th["bad"] if i == 0 else th["accent"] if i == 1 else th["good"], light=th is vk.LIGHT)
            left(d, 90 + max(width, 6), y + 42, f"{value:.2f} s", 24, th, th["text"], True)
            left(d, 80, y + 84, formula, 18, th, th["muted"])
        if cur is None:
            fit_line(d, W / 2, 660, f"the cache cuts the average response time from {total:.2f} s to {avg:.2f} s",
                     th, 24, th["accent"])
    return dict(title="Access link delay", steps=3, per_step=1.8, draw=draw,
                result=f"no cache {total:.2f} s; with a cache (miss rate {miss:g}) {avg:.2f} s",
                step_texts=[f"no cache: D = {D:.4f} s, D beta = {rho:.3f}, access delay {access:.2f} s, total "
                            f"{total:.2f} s",
                            f"a miss with the cache: D beta drops to {miss * rho:.3f}, access delay {access_c:.3f} s, "
                            f"total {miss_total:.3f} s",
                            f"on average: {1 - miss:g} of the requests take about 0 s, {miss:g} take "
                            f"{miss_total:.3f} s: {avg:.2f} s"])


# ---------- Chapter 2: P2P file distribution time ----------

def _file_distribution(inputs):
    F, us, d_min, u, n = _get(inputs, ["15", "30", "2", "1", "100"])
    F, us, d_min, u, n = _num(F, "F Gbits") * 1000, _num(us, "us Mbps"), _num(d_min, "dmin Mbps"), _num(u, "u Mbps"), \
        _int(n, "N")
    if min(F, us, d_min) <= 0 or u < 0 or not 1 <= n <= 10000 or not all(map(math.isfinite, (F, us, d_min, u))):
        raise ValueError("F, us and dmin must be above 0, u 0 or more and N from 1 to 10000")
    cs = lambda k: max(k * F / us, F / d_min)
    p2p = lambda k: max(F / us, F / d_min, k * F / (us + k * u))
    ns = list(range(0, n + 1, max(1, n // 200)))
    top = max(cs(n), p2p(n))
    if not math.isfinite(top):
        raise ValueError("those sizes give no finite distribution time")

    def draw(d, th, cur):
        px = vk.chart_axes(d, th, (150, 150, W - 300, 580), n, top * 1.1, "N (number of peers)",
                           "minimum distribution time (s)", x_ticks=vk.nice_ticks(n, 5),
                           y_ticks=vk.nice_ticks(top * 1.05, 4))
        for k, (f, key, label) in enumerate(((cs, "bad", "client-server"), (p2p, "good", "P2P"))):
            if not visible(cur, k):
                continue
            d.line([px(x, f(x)) for x in ns], fill=th[key], width=4)
            left(d, W - 280, 200 + 40 * k, label, 22, th, th[key], True)
        if cur is None:
            fit_line(d, W / 2, 660, f"N = {n}: client-server {cs(n):.0f} s,  P2P {p2p(n):.0f} s", th, 26, th["accent"])
    return dict(title="File distribution time", steps=2, per_step=2.0, draw=draw,
                result=f"N = {n}: client-server {cs(n):.1f} s, P2P {p2p(n):.1f} s",
                step_texts=[f"client-server: max(N F/us, F/dmin) grows linearly with N, to {cs(n):.0f} s at N = {n}",
                            f"P2P: max(F/us, F/dmin, N F/(us + N u)) levels off below F/u = {F / u:.0f} s as each "
                            f"peer adds upload capacity: {p2p(n):.0f} s at N = {n}" if u else
                            f"P2P with peers that upload nothing is no better: {p2p(n):.0f} s"])


# ---------- the registry ----------


# ---------- Chapter 4: inside a router ----------

def _router_geometry(ports):
    """Where the parts of the router drawing go (shared by the router figures)."""
    top_y, bot_y = 300, 600
    gap = (bot_y - top_y) / ports
    return dict(ports=ports, top_y=top_y, bot_y=bot_y, rows=[top_y + gap * (k + 0.5) for k in range(ports)],
                in_x=70, fab_x=470, out_x=830, pw=340, ph=min(70, gap - 14), fab_w=830 - 470 - 60)


def _draw_router(d, th, g, mark_rp=False, mark_fabric=False, mark_in=(), mark_out=(), in_slots=None,
                 out_slots=None, labels=None, mark_parts=True):
    """The router: the routing processor above, input ports (queues on their right, the
    next one out nearest the fabric), the switching fabric (a crossbar), output ports.
    in_slots/out_slots: {port: [5 slot colours or None]}; labels: {(side, port, slot): text}.
    mark_parts: its parts are the figure's own (a figure about one of them marks its own)."""
    rows, in_x, fab_x, out_x, pw, ph, fab_w = (g[k] for k in ("rows", "in_x", "fab_x", "out_x", "pw", "ph", "fab_w"))
    top_y, bot_y, ports = g["top_y"], g["bot_y"], g["ports"]
    labels = labels or {}

    def port(x, y, label, k, active, queue_right, slots, side):
        box(d, x, y - ph / 2, pw, ph, th, th["mark"] if active else None)
        center(d, x + pw / 2, y - ph / 2 + 18, f"{label} {k}", 20, th, th["accent"], True)
        qx = x + (pw - 150 - 16 if queue_right else 16)          # the queue: slots, the next one out first
        for j in range(5):
            fill = slots[j] if slots else None
            d.rectangle([qx + j * 30, y + 2, qx + j * 30 + 24, y + ph / 2 - 8], outline=th["line"], width=2,
                        fill=fill)
            text = labels.get((side, k, j))
            if text:
                center(d, qx + j * 30 + 12, y + ph / 4 - 3, text, 16, th, th["on_accent"], True)
        left(d, x + (16 if queue_right else pw - 120), y + ph / 4 - 3, "queue", 18, th, th["muted"])

    rp = (W / 2 - 250, 130, W / 2 + 250, 210)
    box(d, rp[0], rp[1], rp[2] - rp[0], rp[3] - rp[1], th, th["mark"] if mark_rp else None)
    if mark_parts:
        vk.part("routing processor", rp)
        vk.part("input ports", (in_x, rows[0] - ph / 2, in_x + pw, rows[-1] + ph / 2))
        vk.part("switching fabric", (fab_x, top_y, fab_x + fab_w, bot_y))
        vk.part("output ports", (out_x - 30, rows[0] - ph / 2, out_x - 30 + pw, rows[-1] + ph / 2))
    center(d, W / 2, 158, "routing processor", 24, th, th["text"], True)
    center(d, W / 2, 188, "control plane: computes the forwarding table", 18, th, th["muted"])
    bus = in_x - 35                                              # it gives each input port the table
    d.line([(rp[0], (rp[1] + rp[3]) / 2), (bus, (rp[1] + rp[3]) / 2), (bus, rows[-1])], fill=th["line"], width=2)
    for y in rows:
        arrow(d, bus, y, in_x, y, th["line"], width=2, head=8)
    center(d, in_x + pw / 2, 250, "input ports", 24, th, th["muted"], True)
    center(d, out_x + pw / 2 - 30, 250, "output ports", 24, th, th["muted"], True)
    box(d, fab_x, top_y, fab_w, bot_y - top_y, th, th["mark"] if mark_fabric else None)
    center(d, fab_x + fab_w / 2, top_y + 20, "switching fabric", 20, th, th["accent"], True)
    for y in rows:
        d.line([(fab_x + 10, y), (fab_x + fab_w - 10, y)], fill=th["line"], width=2)
    for k in range(ports):
        x = fab_x + fab_w * (k + 1) / (ports + 1)
        d.line([(x, top_y + 40), (x, bot_y - 10)], fill=th["line"], width=2)
    for k, y in enumerate(rows, start=1):
        port(in_x, y, "input port", k, k in mark_in, True, (in_slots or {}).get(k), "in")
        port(out_x - 30, y, "output port", k, k in mark_out, False, (out_slots or {}).get(k), "out")
        arrow(d, in_x + pw, y, fab_x, y, th["line"])
        arrow(d, fab_x + fab_w, y, out_x - 30, y, th["line"])
        arrow(d, out_x - 30 + pw, y, W - 30, y, th["line"])


def _slot_box(g, side, port, slot):
    """The box of one queue slot of the router drawing."""
    y = g["rows"][port - 1]
    x = g["in_x"] if side == "in" else g["out_x"] - 30
    qx = x + (g["pw"] - 150 - 16 if side == "in" else 16)
    return (qx + slot * 30, y + 2, qx + slot * 30 + 24, y + g["ph"] / 2 - 8)


def _router_architecture(inputs):
    """Inside a router: input ports (with queues) -> switching fabric -> output ports
    (with queues), and the routing processor above. One datagram is followed from an
    input port to an output port. inputs: [ports, input port, output port]."""
    ports = _int(inputs[0], "ports") if len(inputs) > 0 else 3
    if not 2 <= ports <= 4:
        raise ValueError("ports must be 2 to 4")
    src = _int(inputs[1], "input port") if len(inputs) > 1 else 1
    dst = _int(inputs[2], "output port") if len(inputs) > 2 else ports
    if not (1 <= src <= ports and 1 <= dst <= ports):
        raise ValueError(f"the input and output ports must be 1 to {ports}")
    steps = [                                    # short: the lesson says the why
        "the routing processor computes the forwarding table (the control plane, in software)",
        f"a datagram arrives at input port {src}",
        f"input port {src} looks up its destination in the forwarding table: output port {dst}",
        f"the switching fabric moves it from input port {src} to output port {dst} (the data plane, in hardware)",
        f"it waits in the queue of output port {dst}; a full queue drops packets",
        f"output port {dst} sends it onto the next link",
    ]
    g = _router_geometry(ports)
    rows, in_x, fab_x, pw, fab_w = g["rows"], g["in_x"], g["fab_x"], g["pw"], g["fab_w"]

    def packet_at(d, th, x, y):
        d.rounded_rectangle([x - 22, y - 14, x + 22, y + 14], radius=6, fill=th["accent"], outline=th["text"],
                            width=2)

    def draw(d, th, cur):
        waiting = {dst: [th["accent"]] * 3 + [th["text"], None]} if cur == 4 else None
        _draw_router(d, th, g, mark_rp=cur == 0, mark_fabric=cur == 3,
                     mark_in={src} if cur in (1, 2) else (), mark_out={dst} if cur in (4, 5) else (),
                     out_slots=waiting)
        ys, yd = rows[src - 1], rows[dst - 1]
        if cur is not None and cur >= 1:                          # the datagram followed through the router
            if cur in (1, 2):
                packet_at(d, th, in_x + pw - 40 if cur == 2 else in_x - 10, ys)
            elif cur == 3:
                xc = fab_x + fab_w * src / (ports + 1)
                d.line([(fab_x + 10, ys), (xc, ys), (xc, yd), (fab_x + fab_w - 10, yd)], fill=th["accent"],
                       width=6)
                packet_at(d, th, xc, (ys + yd) / 2)
            elif cur == 5:
                packet_at(d, th, W - 60, yd)
        if cur is not None and cur >= 2:
            fit_line(d, W / 2, H - 45, f"destination looked up: leave by output port {dst}" if cur == 2 else
                     ["", "", "", "the fabric connects the two ports",
                      "our datagram (white) waits behind 3 others in the output queue",
                      "it leaves on the outgoing link"][cur], th, 24, th["accent"])
        elif cur is None:
            fit_line(d, W / 2, H - 45, f"input port {src} -> switching fabric -> output port {dst}", th, 26,
                     th["accent"])
    return dict(title="Inside a router", steps=len(steps), per_step=1.6, draw=draw,
                result=f"the datagram went from input port {src} through the switching fabric to output port {dst}",
                step_texts=steps)


def _no_inputs(inputs):
    if inputs and any(str(v).strip() for v in inputs):
        raise ValueError("this figure takes no inputs")


def _hol_blocking(inputs):
    """Queues at the input ports of the router drawing, and head-of-the-line (HOL)
    blocking: the datagram at the front of input port 1 waits for output port 3 (busy
    with input port 3's datagram), so the one behind it, for the free output port 2,
    cannot go either. inputs: none."""
    _no_inputs(inputs)
    steps = [
        "datagrams arrive faster than the switching fabric moves them: queues fill at the input ports",
        "the front datagrams of input ports 1 and 3 both want output port 3",
        "the fabric moves only one datagram to an output port at a time: input port 3's goes first",
        "input port 1's front datagram must wait for output port 3",
        "the datagram behind it wants output port 2, which is free, but it cannot pass: "
        "head-of-the-line (HOL) blocking",
        "the queue keeps growing; when its buffer is full, an arriving datagram is dropped",
    ]
    g = _router_geometry(3)
    front, behind = _slot_box(g, "in", 1, 4), _slot_box(g, "in", 1, 3)

    def draw(d, th, cur):
        a, b = th["accent"], th["second"]
        full = cur == 5
        gone = cur is not None and cur >= 2                    # input port 3's front has crossed the fabric
        slots = {1: [a if full else None, b, a, b, a],         # input port 1: the front (slot 4) is for port 3,
                 2: [None, None, None, b, a],                  # the one behind it for port 2
                 3: [None, None, b, a, None if gone else a]}
        labels = {("in", 1, 4): "3", ("in", 1, 3): "2", ("in", 1, 2): "3", ("in", 1, 1): "2", ("in", 2, 4): "1",
                  ("in", 2, 3): "2", ("in", 3, 3): "1", ("in", 3, 2): "2"}
        if not gone:
            labels[("in", 3, 4)] = "3"
        if full:
            labels[("in", 1, 0)] = "3"
        _draw_router(d, th, g, mark_fabric=cur == 2, mark_in={1} if cur in (3, 4, 5) else set(),
                     mark_out={2} if cur == 4 else set(), in_slots=slots, labels=labels, mark_parts=False)
        vk.part("switching fabric", (g["fab_x"], g["top_y"], g["fab_x"] + g["fab_w"], g["bot_y"]))
        vk.part("front datagram", front)
        vk.part("blocked datagram", behind)
        vk.part("input port 1 queue", (front[0] - 4 * 30, front[1], front[2], front[3]))
        marked = {1: [front, _slot_box(g, "in", 3, 4)], 3: [front], 4: [front, behind]}.get(cur, [])
        for b_ in marked:                                      # the datagrams this step is about
            d.rounded_rectangle([b_[0] - 5, b_[1] - 5, b_[2] + 5, b_[3] + 5], radius=5, outline=th["bad"], width=4)
        if cur is None or gone:                                # input port 3's datagram crosses to output port 3
            y3 = g["rows"][2]
            d.line([(g["fab_x"] + 10, y3), (g["fab_x"] + g["fab_w"] - 10, y3)], fill=th["accent"], width=6)
        if cur == 4 or cur is None:
            center(d, g["out_x"] - 30 + g["pw"] - 40, g["rows"][1] - g["ph"] / 2 + 18, "free", 18, th, th["good"],
                   True)
        if full or cur is None:
            x, y = g["in_x"] - 10, g["rows"][0]
            d.rounded_rectangle([x - 22, y - 14, x + 22, y + 14], radius=6, fill=th["accent"], outline=th["text"],
                                width=2)
            if full:
                cross(d, x, y, th["bad"], 18, 5)
        line = (["queues fill at the input ports", "both fronts want output port 3",
                 "one at a time: input port 3 goes first", "input port 1's front waits",
                 "the datagram for the free port 2 is stuck behind it: HOL blocking",
                 "the buffer is full: the arriving datagram is dropped"][cur] if cur is not None else
                "head-of-the-line blocking: the front datagram holds up the ones behind it")
        fit_line(d, W / 2, H - 45, line, th, 24, th["accent"])
        for k, (color, text) in enumerate(((a, "a datagram for output port 3 or 1 (its number)"),
                                           (b, "a datagram for output port 2"))):
            d.rectangle([90 + k * 520, 613, 108 + k * 520, 631], fill=color)
            left(d, 118 + k * 520, 622, text, 18, th, th["muted"])
    return dict(title="Input queues and head-of-the-line blocking", steps=len(steps), per_step=1.6, draw=draw,
                result="the datagram at the front of input port 1 blocks the one behind it, though output port 2 "
                       "is free: head-of-the-line blocking", step_texts=steps)


def _forwarding_routing(inputs):
    """The network layer's two functions side by side: forwarding (data plane: inside one
    router, a table lookup, nanoseconds, hardware) and routing (control plane: the
    whole path through the network, seconds, software). inputs: none."""
    _no_inputs(inputs)
    steps = [
        "forwarding: a datagram arrives at one router",
        "the router looks up the destination in its forwarding table: leave by link 2",
        "it moves the datagram to output link 2: forwarding is local, in hardware, in nanoseconds",
        "routing: the routers together find the whole path from the source to the destination",
        "routing algorithms fill every router's forwarding table: routing is network-wide, in software, in seconds",
    ]
    lx, rx, pw_, ph_, top = 50, 670, 560, 470, 120               # the two panels
    router = (lx + 190, 330, lx + 370, 410)
    table = (lx + 150, 175, lx + 410, 285)
    nodes = {"S": (rx + 50, 470), "R1": (rx + 150, 340), "R2": (rx + 170, 520), "R3": (rx + 300, 280),
             "R4": (rx + 320, 450), "R5": (rx + 450, 360), "D": (rx + 520, 500)}
    links = [("S", "R1"), ("S", "R2"), ("R1", "R3"), ("R1", "R4"), ("R2", "R4"), ("R3", "R5"), ("R4", "R5"),
             ("R5", "D")]
    path = [("S", "R1"), ("R1", "R3"), ("R3", "R5"), ("R5", "D")]

    def draw(d, th, cur):
        def on(k):
            return cur is None or cur >= k
        box(d, lx, top, pw_, ph_, th, th["mark"] if cur in (0, 1, 2) else None)
        box(d, rx, top, pw_, ph_, th, th["mark"] if cur in (3, 4) else None)
        vk.part("forwarding", (lx, top, lx + pw_, top + ph_))
        vk.part("routing", (rx, top, rx + pw_, top + ph_))
        center(d, lx + pw_ / 2, top + 28, "FORWARDING (data plane)", 26, th, th["accent"], True)
        center(d, rx + pw_ / 2, top + 28, "ROUTING (control plane)", 26, th, th["accent"], True)
        box(d, router[0], router[1], router[2] - router[0], router[3] - router[1], th)
        center(d, (router[0] + router[2]) / 2, (router[1] + router[3]) / 2, "router", 22, th, th["text"], True)
        vk.part("router", router)
        arrow(d, lx + 30, 370, router[0], 370, th["line"])
        left(d, lx + 20, 400, "link 1", 18, th, th["muted"])
        arrow(d, router[2], 350, lx + pw_ - 30, 300, th["line"])
        arrow(d, router[2], 390, lx + pw_ - 30, 450, th["line"])
        left(d, lx + pw_ - 110, 280, "link 2", 18, th, th["muted"])
        left(d, lx + pw_ - 110, 475, "link 3", 18, th, th["muted"])
        if on(1):
            box(d, table[0], table[1], table[2] - table[0], table[3] - table[1], th)
            vk.part("forwarding table", table)
            center(d, (table[0] + table[2]) / 2, table[1] + 20, "forwarding table", 18, th, th["muted"], True)
            for k, (dest, link) in enumerate((("200.23.16.0/21", "2"), ("200.23.24.0/24", "3"))):
                y = table[1] + 52 + k * 32
                if cur == 1 and k == 0:
                    d.rectangle([table[0] + 6, y - 14, table[2] - 6, y + 14], fill=th["mark"])
                left(d, table[0] + 14, y, dest, 18, th, th["text"])
                left(d, table[2] - 70, y, "link " + link, 18, th, th["text"])
            arrow(d, (table[0] + table[2]) / 2, table[3], (table[0] + table[2]) / 2, router[1], th["line"], 2, 10)
        packet = (lx + 95, 370) if cur in (0, 1) else (lx + pw_ - 70, 318)
        d.rounded_rectangle([packet[0] - 24, packet[1] - 14, packet[0] + 24, packet[1] + 14], radius=6,
                            fill=th["accent"], outline=th["text"], width=2)
        center(d, lx + pw_ / 2, top + ph_ - 30, "local: inside one router · hardware · nanoseconds", 19, th,
               th["muted"])
        if on(3):
            for a_, b_ in links:
                d.line([nodes[a_], nodes[b_]], fill=th["line"], width=3)
            for a_, b_ in path:
                d.line([nodes[a_], nodes[b_]], fill=th["accent"], width=7)
            for name, (x, y) in nodes.items():
                host = name in ("S", "D")
                d.ellipse([x - 24, y - 24, x + 24, y + 24], fill=th["second"] if host else th["cell"],
                          outline=th["text"] if host else th["accent"], width=3)
                center(d, x, y, name, 18, th, th["on_accent"] if host else th["text"], True)
                if on(4) and not host:
                    d.rectangle([x + 18, y - 40, x + 46, y - 22], fill=th["mark"], outline=th["line"])
            vk.part("path", (rx + 26, 256, rx + 544, 524))
            left(d, rx + 30, 205, "S: source host     D: destination host", 18, th, th["muted"])
            center(d, rx + pw_ / 2, top + ph_ - 30, "network-wide: the whole path · software · seconds", 19, th,
                   th["muted"])
        line = (["a datagram arrives", "look up the destination", "out of link 2", "the path from S to D",
                 "routing fills the forwarding tables (the small squares)"][cur] if cur is not None else
                "forwarding moves a datagram through ONE router; routing plans the WHOLE path")
        fit_line(d, W / 2, H - 45, line, th, 24, th["accent"])
    return dict(title="Forwarding vs routing", steps=len(steps), per_step=1.6, draw=draw,
                result="forwarding is local to one router (data plane); routing plans the path through the "
                       "whole network (control plane)", step_texts=steps)


def _switching_fabrics(inputs):
    """The three kinds of switching fabric side by side, one per step: via memory (the
    datagram is copied into memory and out again: two bus crossings), via a shared bus
    (one datagram on the bus at a time) and a crossbar (several datagrams at once, each
    through its own crosspoint). inputs: none."""
    _no_inputs(inputs)
    steps = [
        "switching via memory: the datagram is copied into the routing processor's memory, then out to its "
        "output port: it crosses the bus twice, so the memory's speed limits the router",
        "switching via a bus: the input port sends the datagram over one shared bus straight to its output "
        "port: only one datagram can use the bus at a time, so the bus's speed limits the router",
        "switching via a crossbar (an interconnection network): each input has its own line to each output, so "
        "datagrams going to different output ports cross at the same time",
    ]
    names = ["via memory", "via a bus", "crossbar"]
    pw_, gap, top, ph_ = 370, 25, 130, 440
    xs = [W / 2 - 1.5 * pw_ - gap + k * (pw_ + gap) for k in range(3)]

    def ports(d, th, x, y0, label, side):
        for j in range(3):
            y = y0 + j * 95
            box(d, x, y, 70, 46, th)
            center(d, x + 35, y + 23, f"{label}{j + 1}", 17, th, th["text"], True)
        center(d, x + 35, y0 - 22, "inputs" if side == "in" else "outputs", 16, th, th["muted"], True)

    def draw(d, th, cur):
        for k, x in enumerate(xs):
            lit = cur == k
            box(d, x, top, pw_, ph_, th, th["mark"] if lit else None)
            vk.part(f"switching {names[k]}" if k < 2 else "crossbar", (x, top, x + pw_, top + ph_))
            center(d, x + pw_ / 2, top + 26, ("SWITCHING " + names[k]).upper() if k < 2 else "CROSSBAR", 22, th,
                   th["accent"], True)
            if not visible(cur, k):
                center(d, x + pw_ / 2, top + ph_ / 2, "?", 60, th, th["muted"], True)
                continue
            ix, ox, y0 = x + 18, x + pw_ - 88, top + 120
            mid = x + pw_ / 2
            if k == 2:                   # crossbar: input lines across, output lines down, a crosspoint at each
                rows_y = [top + 95 + j * 72 for j in range(3)]
                cols_x = [mid - 30 + c * 70 for c in range(3)]
                for j, y in enumerate(rows_y):
                    box(d, ix, y - 20, 70, 40, th)
                    center(d, ix + 35, y, f"in{j + 1}", 17, th, th["text"], True)
                    d.line([(ix + 70, y), (cols_x[-1] + 22, y)], fill=th["line"], width=3)
                bottom_y = rows_y[-1] + 40
                for c, cx in enumerate(cols_x):
                    d.line([(cx, rows_y[0] - 22), (cx, bottom_y)], fill=th["line"], width=3)
                    box(d, cx - 30, bottom_y, 60, 38, th)
                    center(d, cx, bottom_y + 19, f"out{c + 1}", 16, th, th["text"], True)
                for (j, c, color) in ((0, 2, th["accent"]), (2, 0, th["second"])):   # two datagrams at once
                    d.line([(ix + 70, rows_y[j]), (cols_x[c], rows_y[j]), (cols_x[c], bottom_y)], fill=color,
                           width=6)
                    d.ellipse([cols_x[c] - 9, rows_y[j] - 9, cols_x[c] + 9, rows_y[j] + 9], fill=color)
                vk.part("crosspoints", (cols_x[0] - 14, rows_y[0] - 14, cols_x[-1] + 14, rows_y[-1] + 14))
                center(d, mid, top + ph_ - 58, "several datagrams at once", 17, th, th["text"], True)
                center(d, mid, top + ph_ - 30, "each through its own crosspoint", 17, th, th["muted"])
                continue
            ports(d, th, ix, y0, "in", "in")
            ports(d, th, ox, y0, "out", "out")
            if k == 0:                   # memory: in -> memory -> out
                mem = (mid - 55, top + 70, mid + 55, top + 130)
                box(d, mem[0], mem[1], 110, 60, th, th["second"])
                center(d, mid, mem[1] + 30, "memory", 18, th, th["on_accent"], True)
                vk.part("memory", mem)
                d.line([(ix + 70, y0 + 23), (mid - 30, y0 + 23), (mid - 30, mem[3])], fill=th["accent"], width=4)
                arrow(d, mid + 30, mem[3], ox, y0 + 2 * 95 + 23, th["accent"], 4)
                center(d, mid, top + ph_ - 58, "2 bus crossings per datagram", 17, th, th["text"], True)
                center(d, mid, top + ph_ - 30, "speed: limited by the memory", 17, th, th["muted"])
            elif k == 1:                 # one shared bus
                bus_y = y0 + 95 + 23
                d.line([(mid - 40, y0 - 5), (mid - 40, y0 + 2 * 95 + 50)], fill=th["line"], width=8)
                vk.part("bus", (mid - 52, y0 - 5, mid - 28, y0 + 2 * 95 + 50))
                center(d, mid - 40, y0 - 22, "bus", 16, th, th["muted"], True)
                for j in range(3):
                    d.line([(ix + 70, y0 + j * 95 + 23), (mid - 40, y0 + j * 95 + 23)], fill=th["line"], width=3)
                    d.line([(mid - 40, y0 + j * 95 + 23), (ox, y0 + j * 95 + 23)], fill=th["line"], width=3)
                d.line([(ix + 70, y0 + 23), (mid - 40, y0 + 23), (mid - 40, bus_y + 95)], fill=th["accent"],
                       width=5)
                arrow(d, mid - 40, bus_y + 95, ox, bus_y + 95, th["accent"], 5)
                center(d, mid, top + ph_ - 58, "one datagram on the bus at a time", 17, th, th["text"], True)
                center(d, mid, top + ph_ - 30, "speed: limited by the bus", 17, th, th["muted"])
        line = (["copied into memory and out again", "one shared bus", "each input has a line to each output"][cur]
                if cur is not None else "memory and bus send one datagram at a time; a crossbar sends several at once")
        fit_line(d, W / 2, H - 45, line, th, 24, th["accent"])
    return dict(title="Switching fabrics", steps=len(steps), per_step=1.6, draw=draw,
                result="memory and a bus move one datagram at a time; a crossbar moves datagrams to different "
                       "output ports at the same time, so it is the fastest", step_texts=steps)


def scheduled(arrivals, policy, weights=None):
    """The order in which queued packets leave the output port. arrivals: [(name, class)]
    in arrival order, all waiting at once; class "A" is the high priority one. policy:
    fifo, priority, round_robin or wfq (weights: {class: packets per round})."""
    if policy == "fifo":
        return [p for p, _ in arrivals]
    if policy == "priority":
        return [p for p, c in arrivals if c == "A"] + [p for p, c in arrivals if c != "A"]
    classes = list(dict.fromkeys(c for _, c in arrivals))
    queues = {c: [p for p, k in arrivals if k == c] for c in classes}
    share = weights if policy == "wfq" else {c: 1 for c in classes}
    out = []
    while any(queues.values()):
        for c in classes:
            for _ in range(share.get(c, 1)):
                if queues[c]:
                    out.append(queues[c].pop(0))
    return out


def _packet_scheduling(inputs):
    """Output port scheduling with a simple queue drawing: the same 5 waiting packets of
    two classes, and the order they leave for FIFO, priority, round robin and weighted
    fair queueing (one row each, one per step). inputs: none."""
    _no_inputs(inputs)
    arrivals = [("1", "A"), ("2", "B"), ("3", "A"), ("4", "A"), ("5", "B")]
    weights = {"A": 2, "B": 1}
    rows = [("FIFO", "first in, first out", "fifo", [None]),
            ("priority", "class A always first", "priority", ["A", "B"]),
            ("round robin", "one from each class in turn", "round_robin", ["A", "B"]),
            ("WFQ", "weighted fair queueing", "wfq", ["A", "B"])]
    orders = [scheduled(arrivals, policy, weights) for _, _, policy, _ in rows]
    kind = dict(arrivals)
    steps = [
        f"FIFO (first in, first out): the packets leave in the order they arrived: {', '.join(orders[0])}",
        f"priority scheduling: class A packets always go first: {', '.join(orders[1])}",
        f"round robin: the scheduler takes one packet from each class in turn: {', '.join(orders[2])}",
        f"weighted fair queueing (WFQ): each class gets its weight's share of the link; A (weight 2) sends 2 "
        f"packets for each 1 of B (weight 1): {', '.join(orders[3])}",
    ]

    def packet(d, th, x, y, name, w=40, h=30):
        fill = th["accent"] if kind[name] == "A" else th["second"]
        d.rounded_rectangle([x, y, x + w, y + h], radius=5, fill=fill, outline=th["text"], width=1)
        center(d, x + w / 2, y + h / 2, name, 17, th, th["on_accent"], True)

    def draw(d, th, cur):
        top = 128
        left(d, 60, top + 16, "waiting, in arrival order:", 19, th, th["muted"], True)
        for k, (name, _) in enumerate(arrivals):
            packet(d, th, 350 + k * 50, top, name)
        vk.part("arrivals", (345, top - 4, 350 + 5 * 50, top + 34))
        packet_key = 640
        d.rounded_rectangle([packet_key, top + 4, packet_key + 22, top + 26], radius=4, fill=th["accent"])
        left(d, packet_key + 30, top + 15, "class A (high priority)", 17, th, th["text"])
        d.rounded_rectangle([packet_key + 260, top + 4, packet_key + 282, top + 26], radius=4, fill=th["second"])
        left(d, packet_key + 290, top + 15, "class B", 17, th, th["text"])
        center(d, 1015, top + 58, "leaves the output port in this order", 17, th, th["muted"], True)
        y = top + 78
        for k, (name, note, policy, lanes) in enumerate(rows):
            h = 100
            box(d, 40, y, W - 80, h - 10, th, th["mark"] if cur == k else None)
            vk.part(name if name != "WFQ" else "weighted fair queueing", (40, y, W - 40, y + h - 10))
            left(d, 60, y + 30, name, 24, th, th["accent"], True)
            left(d, 60, y + 62, note, 15, th, th["muted"])
            if visible(cur, k):
                lane_h = 76 / len(lanes)
                for j, lane in enumerate(lanes):           # the queue(s): the front is on the right
                    ly = y + 6 + j * lane_h
                    d.rectangle([420, ly, 700, ly + lane_h - 6], outline=th["line"], width=2)
                    waiting = [p for p, c in arrivals if lane is None or c == lane]
                    for i, name_ in enumerate(reversed(waiting)):
                        packet(d, th, 700 - 46 * (i + 1), ly + (lane_h - 6 - min(30, lane_h - 10)) / 2, name_,
                               40, min(30, lane_h - 10))
                    if lane:
                        left(d, 350, ly + (lane_h - 6) / 2, f"class {lane}" + (f" ({weights[lane]})" if policy ==
                                                                              "wfq" else ""), 14, th, th["muted"])
                arrow(d, 712, y + 45, 800, y + 45, th["line"], 3, 12)
                for i, name_ in enumerate(orders[k]):
                    packet(d, th, 830 + i * 64, y + 28, name_, 46, 34)
                vk.part(f"{name} order", (825, y + 22, 830 + 5 * 64, y + 68))
            y += h
        line = (["first come, first served", "class A first", "one from each class in turn",
                 "A gets 2 turns for each 1 of B"][cur] if cur is not None else
                "the scheduler picks which waiting packet leaves next on the output link")
        fit_line(d, W / 2, H - 30, line, th, 22, th["accent"])
    return dict(title="Output port scheduling", steps=len(steps), per_step=1.6, draw=draw,
                result="the scheduler decides which waiting packet goes next: FIFO by arrival, priority by class, "
                       "round robin in turn, WFQ by each class's weight", step_texts=steps)


def _ipv6_tunneling(inputs):
    """IPv6 tunneling: IPv6 routers A, B and E, F with IPv4 routers C, D in the middle;
    B puts the IPv6 datagram inside an IPv4 datagram (an IPv4 header in front) and E
    takes it out again. inputs: none."""
    _no_inputs(inputs)
    steps = [
        "A and B, and E and F, speak IPv6; the routers C and D in the middle speak only IPv4",
        "A sends an IPv6 datagram, from A to F, to B",
        "B puts the whole IPv6 datagram inside an IPv4 datagram, from B to E: the tunnel",
        "C and D forward it as an ordinary IPv4 datagram: they never look inside",
        "E takes the IPv6 datagram out of the IPv4 datagram",
        "E sends the original IPv6 datagram on to F",
    ]
    names = ["A", "B", "C", "D", "E", "F"]
    xs = [110 + k * 212 for k in range(6)]
    y = 250
    v4 = {"C", "D"}

    def datagram(d, th, x, top, wrapped, highlight=False):
        """An IPv6 datagram (flow, source A, destination F, data), an IPv4 header in front when wrapped."""
        w6, h = 190, 150
        x0 = x - (w6 + (90 if wrapped else 0)) / 2
        if wrapped:
            box(d, x0, top, 90, h, th, th["second"])
            center(d, x0 + 45, top + 30, "IPv4", 18, th, th["on_accent"], True)
            center(d, x0 + 45, top + 70, "src: B", 16, th, th["on_accent"])
            center(d, x0 + 45, top + 100, "dest: E", 16, th, th["on_accent"])
            vk.part("IPv4 header", (x0, top, x0 + 90, top + h))
            x0 += 90
        box(d, x0, top, w6, h, th, th["mark"] if highlight else th["cell"])
        center(d, x0 + w6 / 2, top + 24, "IPv6 datagram", 18, th, th["accent"], True)
        for k, line in enumerate(("flow: X", "src: A   dest: F", "data")):
            center(d, x0 + w6 / 2, top + 58 + k * 30, line, 16, th, th["text"])
        vk.part("IPv6 datagram", (x0, top, x0 + w6, top + h))

    def draw(d, th, cur):
        def on(k):
            return cur is None or cur >= k
        box(d, xs[2] - 80, y - 85, xs[3] - xs[2] + 160, 175, th, th["mark"] if cur == 3 else None)
        center(d, (xs[2] + xs[3]) / 2, y - 62, "IPv4 only", 18, th, th["muted"], True)
        vk.part("IPv4 routers", (xs[2] - 80, y - 85, xs[3] + 80, y + 90))
        vk.part("IPv6 routers", (xs[0] - 40, y - 40, xs[5] + 40, y + 40))
        for k in range(5):
            d.line([(xs[k] + 38, y), (xs[k + 1] - 38, y)], fill=th["line"], width=4)
        if on(2):                                                # the tunnel from B to E, drawn above
            d.rounded_rectangle([xs[1], y - 140, xs[4], y - 100], radius=20, outline=th["accent"], width=4)
            center(d, (xs[1] + xs[4]) / 2, y - 120, "tunnel: IPv6 inside IPv4", 18, th, th["accent"], True)
            vk.part("tunnel", (xs[1], y - 140, xs[4], y - 100))
        for k, name in enumerate(names):
            d.ellipse([xs[k] - 36, y - 36, xs[k] + 36, y + 36], fill=th["second"] if name in v4 else th["accent"],
                      outline=th["text"], width=2)
            center(d, xs[k], y, name, 24, th, th["on_accent"], True)
            center(d, xs[k], y + 58, "IPv4" if name in v4 else "IPv6", 18, th, th["muted"], True)
        top = 360
        if on(1):
            datagram(d, th, (xs[0] + xs[1]) / 2, top, False, cur == 1)
            center(d, (xs[0] + xs[1]) / 2, top + 175, "A to B", 18, th, th["muted"])
        if on(2):
            datagram(d, th, (xs[2] + xs[3]) / 2, top, True, cur in (2, 3))
            center(d, (xs[2] + xs[3]) / 2, top + 175, "B to C, C to D, D to E", 18, th, th["muted"])
        if on(4):
            datagram(d, th, (xs[4] + xs[5]) / 2, top, False, cur in (4, 5))
            center(d, (xs[4] + xs[5]) / 2, top + 175, "E to F", 18, th, th["muted"])
        line = (["IPv6 at both ends, IPv4 in the middle", "an IPv6 datagram from A to F",
                 "B wraps it: an IPv4 header in front", "C and D see only an IPv4 datagram",
                 "E unwraps it", "F gets the original IPv6 datagram"][cur] if cur is not None else
                "the IPv6 datagram crosses the IPv4 routers inside an IPv4 datagram")
        fit_line(d, W / 2, H - 45, line, th, 24, th["accent"])
    return dict(title="IPv6 tunneling", steps=len(steps), per_step=1.6, draw=draw,
                result="the IPv6 datagram crossed the IPv4 routers C and D inside an IPv4 datagram from B to E",
                step_texts=steps)


def _nat(inputs):
    """NAT: a home network's hosts share one public address; the NAT router rewrites the
    source address and port of datagrams going out, keeps the pair in its translation
    table, and rewrites replies back. inputs: [private address:port, public address:port,
    server address:port]."""
    pairs = []
    for name, value in zip(("private", "public", "server"),
                           _get(inputs, ["10.0.0.1:3345", "138.76.29.7:5001", "128.119.40.186:80"])):
        addr, _, port_ = str(value).strip().rpartition(":")
        try:
            ipaddress.IPv4Address(addr)
            port_n = int(port_)
        except ValueError:
            raise ValueError(f"the {name} address must look like 10.0.0.1:3345") from None
        if not 0 < port_n < 65536:
            raise ValueError(f"the {name} port must be 1 to 65535")
        pairs.append((addr, str(port_n)))
    (pa, pp), (ua, up), (sa, sp) = pairs
    if not ipaddress.IPv4Address(pa).is_private:
        raise ValueError("the home host's address must be a private one (10.x, 172.16-31.x or 192.168.x)")
    steps = [
        f"host {pa} sends a datagram from port {pp} to the server {sa}, port {sp}",
        f"the NAT router changes the source to its one public address {ua} and a new port, {up}",
        f"it writes the pair in its NAT translation table: {ua}, {up} = {pa}, {pp}",
        f"the reply comes back to {ua}, port {up}",
        f"the router looks up port {up} in the table and changes the destination back to {pa}, port {pp}",
    ]
    home, nat, srv, table = (40, 130, 420, 470), (520, 250, 720, 350), (1000, 250, 1220, 350), (300, 520, 980, 610)
    lan = ".".join(pa.split(".")[:3]) + ".0/24"
    hosts = [".".join(pa.split(".")[:3] + [str(int(pa.split(".")[3]) + k)]) for k in range(3)]

    def label(d, th, x, y, src, dst, hot):
        box(d, x - 165, y - 30, 330, 60, th, th["mark"] if hot else th["cell"])
        center(d, x, y - 12, f"S: {src}", 17, th, th["text"])
        center(d, x, y + 13, f"D: {dst}", 17, th, th["text"])

    def draw(d, th, cur):
        box(d, home[0], home[1], home[2] - home[0], home[3] - home[1], th)
        center(d, (home[0] + home[2]) / 2, home[1] + 24, f"home network {lan}", 20, th, th["accent"], True)
        vk.part("home network", home)
        for k, host in enumerate(hosts):
            y = 200 + k * 90
            box(d, 70, y - 26, 170, 52, th, th["mark"] if (k == 0 and cur in (0, 4)) else None)
            center(d, 155, y, host, 18, th, th["text"], True)
            d.line([(240, y), (300, y), (300, 300), (nat[0], 300)], fill=th["line"], width=3)
        box(d, nat[0], nat[1], nat[2] - nat[0], nat[3] - nat[1], th, th["mark"] if cur in (1, 4) else None)
        center(d, (nat[0] + nat[2]) / 2, 285, "NAT router", 20, th, th["text"], True)
        center(d, (nat[0] + nat[2]) / 2, 318, ua, 17, th, th["muted"])
        vk.part("NAT router", nat)
        d.line([(nat[2], 300), (srv[0], 300)], fill=th["line"], width=3)
        center(d, 860, 282, "the Internet", 17, th, th["muted"])
        box(d, srv[0], srv[1], srv[2] - srv[0], srv[3] - srv[1], th)
        center(d, (srv[0] + srv[2]) / 2, 285, "web server", 20, th, th["text"], True)
        center(d, (srv[0] + srv[2]) / 2, 318, sa, 17, th, th["muted"])
        vk.part("server", srv)
        if cur == 0:
            label(d, th, 300, 420, f"{pa}, {pp}", f"{sa}, {sp}", True)
        if cur in (1, 2) or cur is None:
            label(d, th, 860, 420, f"{ua}, {up}", f"{sa}, {sp}", cur == 1)
        if cur == 3:
            label(d, th, 860, 420, f"{sa}, {sp}", f"{ua}, {up}", True)
        if cur == 4:
            label(d, th, 300, 420, f"{sa}, {sp}", f"{pa}, {pp}", True)
        if cur is None or cur >= 2:
            box(d, table[0], table[1], table[2] - table[0], table[3] - table[1], th,
                th["mark"] if cur in (2, 4) else None)
            vk.part("translation table", table)
            center(d, (table[0] + table[2]) / 2, table[1] + 22, "NAT translation table", 18, th, th["muted"], True)
            center(d, (table[0] + table[2]) / 2, table[1] + 58, f"WAN side: {ua}, {up}   =   LAN side: {pa}, {pp}",
                   20, th, th["text"], True)
        line = (["out from the home host", "the source becomes the public address", "remembered in the table",
                 "the reply comes to the public address", "and is sent back to the home host"][cur]
                if cur is not None else "every home host shares ONE public address; the port numbers tell them apart")
        fit_line(d, W / 2, H - 45, line, th, 24, th["accent"])
    return dict(title="NAT: network address translation", steps=len(steps), per_step=1.6, draw=draw,
                result=f"{pa}:{pp} went out as {ua}:{up}, and the reply was sent back to {pa}:{pp}",
                step_texts=steps)


def _flow_table(inputs):
    """Generalized forwarding (SDN): a flow table of match-plus-action rules, built row by
    row; one rule can make a box act as a router, a firewall or a switch. inputs: none."""
    _no_inputs(inputs)
    rows = [["1", "dest IP 51.6.0.8", "forward to port 6", "a router (by destination)"],
            ["2", "TCP dest port 22", "drop", "a firewall (blocks SSH)"],
            ["3", "src IP 128.119.1.1", "drop", "a firewall (blocks one host)"],
            ["4", "dest MAC 22:A7:23:11:E1:02", "forward to port 3", "a switch (by MAC address)"]]
    return vk.table_visual("Generalized forwarding: match plus action", ["rule", "match", "action", "acts like"],
                           rows, "one table of match-plus-action rules makes a box a router, a firewall or a switch",
                           note="each rule MATCHES header fields of any layer and gives an ACTION; a remote "
                                "controller (SDN) installs the rules", per_step=1.6)


vk.register("encapsulation", N, "Message going down the protocol stack (headers Ht, Hn, Hl added) and back up.",
            "[] (nothing needed)", _encapsulation, icon="pc")
vk.register("packet_vs_circuit", N, "Packet vs circuit switching: binomial chance that too many users are active.",
            '[link Mbps, Mbps per user, users, p active], default ["1", "0.1", "35", "0.1"]', _binomial, icon="cloud")
vk.register("http_response_time", N, "Non-persistent vs persistent HTTP response time, compared as bars.",
            '[RTT ms, objects, transmit ms per object, parallel connections, base file transmit ms (default: as an '
            'object)], default ["100", "10", "0", "5"]', _http_timing, icon="web_server")
vk.register("access_delay", N, "Access link delay D/(1 - D beta) plus the Internet delay, without and with a "
            "local cache (the course's P9), as bars.", '[L bits, R bps, beta requests/s, Internet delay s, miss '
            'rate], default ["850000", "15e6", "16", "3", "0.4"]', _access_delay, icon="router")
vk.register("file_distribution", N, "Client-server vs P2P minimum distribution time against N, as two curves.",
            '[F Gbits, us Mbps, dmin Mbps, u Mbps, N], default ["15", "30", "2", "1", "100"]', _file_distribution,
            icon="server")
vk.register("stop_and_wait", N, "rdt3.0 stop-and-wait AND N pipelined packets side by side, with both utilizations "
            "U: one scene shows both (give N the pipelined count, not 1).",
            '[L bits, R bps, RTT ms, N pipelined], default ["8000", "1e9", "30", "3"]', _stop_and_wait, icon="pc")
vk.register("end_to_end_delay", N, "End-to-end delay of one packet over N store-and-forward links: N (L/R + d).",
            '[L bits, R bps, propagation ms per link, links], default ["12000", "1e7", "2", "3"]', _end_to_end,
            icon="router")
vk.register("go_back_n", N, "Go-Back-N in action: sender/receiver timelines, a lost packet, timeout, resend all.",
            '[window, packets, lost packet numbers], default ["4", "9", "2"]', _window_protocol("gbn"), icon="pc")
vk.register("selective_repeat", N, "Selective Repeat in action: buffering, per-packet timeout, resend only the lost one.",
            '[window, packets, lost packet numbers], default ["4", "9", "2"]', _window_protocol("sr"), icon="pc")
vk.register("tcp_rtt", N, "TCP EstimatedRTT, DevRTT and TimeoutInterval table.",
            '[samples, initial EstimatedRTT, initial DevRTT, alpha, beta], default ["106, 120, 140, 90, 115", "100", "5", "0.125", "0.25"]',
            _tcp_rtt, icon="server")
vk.register("tcp_congestion", N, "TCP cwnd per transmission round: slow start, congestion avoidance, Reno vs Tahoe.",
            '[ssthresh, rounds, events like "8:3dup, 14:timeout", "reno"/"tahoe"/"both"], default ["8", "15", "8:3dup", "both"]',
            _tcp_congestion, icon="router")
vk.register("internet_checksum", N, "Internet checksum: one's complement addition with wraparound, then flip.",
            "[16-bit words as bits or 0x hex], default the textbook's three words", _checksum, icon="document")
vk.register("crc", N, "CRC long division with XOR, the remainder R.",
            '[data bits, generator bits], default ["101110", "1001"]', _crc, icon="document")
vk.register("longest_prefix_match", N, "Forwarding table lookup by longest prefix match, in binary.",
            '[1 to 3 addresses, then "prefix/len:link", ..., "default:link"], e.g. ["200.23.24.170", '
            '"200.23.20.1", "200.23.16.0/21:0", "200.23.24.0/24:1", "default:3"]; default the slides\' table and 200.23.24.170',
            _longest_prefix, icon="router")
vk.register("ip_fragmentation", N, "IP fragmentation: fragments with length, ID, fragflag and offset.",
            '[datagram bytes, MTU, header bytes, ID], default ["4000", "1500", "20", "777"]', _fragmentation, icon="router")
vk.register("router_architecture", N, "Inside a router: input ports with queues, switching fabric, output ports "
            "with queues, routing processor; one datagram followed through.",
            '["ports", "input port", "output port"], default ["3", "1", "3"]', _router_architecture, icon="router")
vk.register("hol_blocking", N, "Input port queues in the router drawing and head-of-the-line (HOL) blocking: "
            "the front datagram holds up the one behind it.", "no inputs", _hol_blocking, icon="router")
vk.register("forwarding_routing", N, "Forwarding (data plane, one router, a table lookup) vs routing (control plane, "
            "the whole path) side by side.", "no inputs", _forwarding_routing, icon="router")
vk.register("ipv6_tunneling", N, "IPv6 tunneling: IPv6 routers A, B, E, F and IPv4 routers C, D; the IPv6 datagram "
            "crosses inside an IPv4 datagram.", "no inputs", _ipv6_tunneling, icon="router")
vk.register("nat", N, "NAT: a home network shares one public address; the translation table and the rewritten "
            "addresses and ports.", '["private addr:port", "public addr:port", "server addr:port"], default '
            '["10.0.0.1:3345", "138.76.29.7:5001", "128.119.40.186:80"]', _nat, icon="router")
vk.register("flow_table", N, "Generalized forwarding (SDN): a flow table of match-plus-action rules, row by row.",
            "no inputs", _flow_table, icon="router")
vk.register("switching_fabrics", N, "The three switching fabrics side by side: via memory, via a bus, and a crossbar.",
            "no inputs", _switching_fabrics, icon="router")
vk.register("packet_scheduling", N, "Output port scheduling with a simple queue drawing: FIFO, priority, round robin "
            "and weighted fair queueing (WFQ), the order 5 packets leave.", "no inputs", _packet_scheduling,
            icon="router")
vk.register("ip_address", N, "An IPv4 address in bits: network and host part, mask, network, broadcast, hosts.",
            '[CIDR], default ["200.23.16.42/23"]', _address_bits, icon="pc")
vk.register("dijkstra_table", N, "Dijkstra's table (step, N', D(v),p(v)) as in the slides.",
            '[source, "A-B:cost", ...], default the slides\' u v w x y z graph', _dijkstra_table, icon="router")
vk.register("distance_vector", N, "Distance vector (Bellman-Ford) tables, iteration by iteration.",
            '["A-B:cost", ...], default ["x-y:2", "y-z:1", "x-z:7"]', _distance_vector, icon="router")
vk.register("switch_learning", N, "Switch self-learning: frames, flooding or forwarding, the table filling up.",
            '["host:interface, ...", "A->B", ...], default the slides\' A A\' B B\' C C\' example', _switch_learning, icon="switch")
vk.register("aloha", N, "Slotted vs pure ALOHA efficiency against p for N nodes.",
            '[N nodes], default ["10"]', _aloha, icon="access_point")
