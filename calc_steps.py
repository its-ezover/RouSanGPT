"""The way to a result, step by step, written by the app itself and not by the AI.

An AI can write a right result under wrong steps (24 December 2026: under 56^104 mod 187, a big chat app wrote six wrong
squares and then the right 67). So the numbers of a question are read here, worked out here, and shown here:

    read(question)         [(tool, what was asked, its inputs)]: only when the question gives every number clearly
    steps(tool, inputs)    the steps as Markdown, or "" (another tool, or too long to be useful)
    under(text, blocks)    the answer with these steps, above the question for the student

Every step is worked out again here and compared with the calculator's result. If the two ever differ, no steps are shown.
"""
import heapq
import re

TITLE = {"english": "**Step by step** (worked out by the app's own calculator, not by the AI)",
         "arabic": "**خطوة بخطوة** (حسبها التطبيق نفسه، مش الذكاء الاصطناعي)"}
MOST_ROWS = 14                                   # a longer table helps nobody

# ---------------------------------------------------------------- reading the question

_CIDR = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}\s?/\s?\d{1,2}(?!\d|\.\d)")
_POWER = re.compile(r"\b(\d{1,40})\s?(?:\^|\*\*)\s?\(?(\d{1,40})\)?\s?\(?mod(?:ulo)?\s?(\d{1,40})", re.I)
_INVERSE = re.compile(r"\binverse of\s(\d{1,40}),?\s?\(?(?:in\s)?(?:mod(?:ulo|ulus)?|Z_?)\s?(\d{1,40})", re.I)
_GENERATOR = re.compile(r"\b(?:generator|divisor)\b\D{0,25}?\b([01]{2,})\b|\bG\s?(?:=|is)\s?([01]{2,})\b")
_SIZE = re.compile(r"(?<![\w.^])(\d[\d,]*(?:\.\d+)?)[\s-]?(kbits?|mbits?|bits?|bytes?)\b(?!\s?(?:/|per\b))", re.I)
_RATE = re.compile(r"(?<![\w.^])(\d[\d,]*(?:\.\d+)?)\s?([kmg]?)(?:bps|bits?/s(?:ec)?|b/s)\b", re.I)
_WAY = re.compile(r"(?<![\w.^])(\d[\d,]*(?:\.\d+)?)\s?(km|kilomet(?:er|re)s?|m|met(?:er|re)s?)\b(?!\s?(?:/|per\b))", re.I)
_SPEED = re.compile(r"(\d(?:\.\d+)?)\s?[*x×·]\s?10\s?\^?\s?(\d)\s?(?:m/s|met(?:er|re)s?(?:/s| per second))", re.I)
_LINK = re.compile(r"(?<![\w-])([A-Za-z]\d?)\s?[-–]\s?([A-Za-z]\d?)\s?[:=(]?\s?(\d{1,6})(?!\w|\.\d)")
_PAIR = re.compile(r"(?<![\w-])[A-Za-z]\d?\s?[-–]\s?[A-Za-z]\d?(?![\w-])")
_FROM_TO = re.compile(r"\bfrom\s(?:node\s|router\s)?([A-Za-z]\d?)\s(?:to|and)\s(?:node\s|router\s)?([A-Za-z]\d?)\b")


def _crc(q):
    if not re.search(r"\bcrc\b|\bremainder\b", q, re.I) or re.search(r"\breceiv|\berrors?\b|\bpolynomial|\bcheck (?:if|whether)", q, re.I):
        return []
    bits, generator = re.findall(r"(?<![\w.])[01]{2,}(?!\w|\.\d)", q), _GENERATOR.search(q)
    if len(bits) != 2 or not generator:
        return []
    g = generator[1] or generator[2]
    data = bits[1] if bits[0] == g else bits[0]
    if g not in bits or g[0] != "1" or len(data) < 3 or len(g) > len(data) + 1:
        return []
    return [("crc_calculate", f"data {data}, generator {g}", {"data_bits": data, "generator_bits": g})]


def _checksum(q):
    if not re.search(r"\bchecksum\b", q, re.I) or re.search(r"\breceiv|\bverif|\berrors?\b|\bcheck (?:if|whether)|\bincluding\b", q, re.I):
        return []
    words = [w for w in re.findall(r"(?<!\w)(?:0x)?[0-9A-Fa-f]{4}(?!\w)", q) if re.search(r"\d|^0x|^[A-F]{4}$", w)]
    binary = re.findall(r"(?<![\w.])(?:[01]{16}|[01]{8})(?!\w|\.\d)", q)
    if len(binary) >= 2 and len({len(b) for b in binary}) == 1 and not words:
        return [("internet_checksum_calculate", " + ".join(binary), {"words": binary})]
    if len(words) >= 2 and not binary and re.search(r"\bhex|0x|16-bit|\d[A-Fa-f]|[A-Fa-f]\d", q):
        words = ["0x" + w.removeprefix("0x").upper() for w in words]
        return [("internet_checksum_calculate", " + ".join(w[2:] for w in words), {"words": words})]
    return []


def _number(text):
    return float(text.replace(",", ""))


def _delay(q):
    if not re.search(r"\bdelay\b|\bhow long\b", q, re.I) or re.search(
            r"\brouters?\b|\bswitch|\bhops?\b|\bqueu|\bpackets\b|\bfile\b|\blinks\b|\btwo\b|\bthree\b|\bround|\brtt\b|\bproxy|\bcircuit", q, re.I):
        return []
    size, rate, way, speed = (p.findall(q) for p in (_SIZE, _RATE, _WAY, _SPEED))
    if not len(size) == len(rate) == len(way) == len(speed) == 1:
        return []                                # (without the speed, books take different ones)
    bits = _number(size[0][0]) * {"k": 1e3, "m": 1e6}.get(size[0][1][0].lower() if "bit" in size[0][1].lower() and size[0][1][0].lower() in "km" else "", 1) \
        * (8 if "byte" in size[0][1].lower() else 1)
    bps = _number(rate[0][0]) * {"": 1, "k": 1e3, "m": 1e6, "g": 1e9}[rate[0][1].lower()]
    metres = _number(way[0][0]) * (1000 if way[0][1].lower().startswith("k") else 1)
    mps = float(speed[0][0]) * 10 ** int(speed[0][1])
    if not bps or not mps:
        return []
    return [("delay_calculation", f"{_g(bits)} bits, {_g(bps)} bit/s, {_g(metres)} m, {_g(mps)} m/s",
             {"packet_size_bits": bits, "link_rate_bps": bps, "distance_m": metres, "propagation_speed_mps": mps})]


def _path(q):
    links, ends = _LINK.findall(q), _FROM_TO.search(q)
    if len(links) < 3 or not ends or not re.search(r"\bpaths?\b|\bdijkstra\b|\broutes?\b|\bcheapest\b|\bshortest\b", q, re.I) \
            or re.search(r"\bdirected\b|\bone[- ]way\b|\bdistance[- ]vector\b|\bbellman|\banimate\b|\bdraw\b|->|→", q, re.I):
        return []
    if len(_PAIR.findall(q)) != len(links):
        return []                                # a link that was not understood: then every path could be wrong
    nodes = {n for a, b, _ in links for n in (a, b)}
    if ends[1] not in nodes or ends[2] not in nodes or len(nodes) > 10:
        return []
    return [("dijkstra_shortest_paths", f"from {ends[1]} to {ends[2]}", {"edges": [f"{a}-{b}:{c}" for a, b, c in links], "source": ends[1], "to": ends[2]})]


def read(question):
    """The calculations that a question gives with all their numbers, three of each kind at most."""
    q = str(question or "")
    if len(q) > 2000:
        return []                                # (a whole text, not a question)
    found = [("subnet_info", c.replace(" ", ""), {"cidr": c.replace(" ", "")}) for c in dict.fromkeys(_CIDR.findall(q))][:3]
    found += [("modular_power", f"{b}^{e} mod {m}", {"base": b, "exponent": e, "modulus": m}) for b, e, m in _POWER.findall(q)][:3]
    found += [("modular_inverse", f"the inverse of {a} mod {m}", {"a": a, "n": m}) for a, m in _INVERSE.findall(q)][:3]
    for part in (_crc, _checksum, _delay, _path):
        found += part(q)
    return found


def result(name, inputs):
    """What the calculator says. (For a path: only what was asked, the rest is in the steps.)"""
    import extra_tools
    import more_tools
    import number_theory_tools
    import tools
    given = {k: v for k, v in inputs.items() if k != "to"}
    if name == "subnet_info":
        return tools.subnet_info(next(iter(given.values())))
    module = {"modular_power": number_theory_tools, "modular_inverse": number_theory_tools, "crc_calculate": more_tools,
              "dijkstra_shortest_paths": more_tools, "internet_checksum_calculate": extra_tools, "delay_calculation": tools}[name]
    out = getattr(module, name)(**given)
    to = inputs.get("to")
    if to and "error" not in out:
        return {"from": given["source"], "to": to, "cost": out["shortest_distances"][to], "path": out["shortest_paths"][to]}
    return out


# ---------------------------------------------------------------- the steps

def _table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(str(c) for c in row) + " |" for row in rows)])


def _power(i):
    a, e, m = int(i["base"]), int(i["exponent"]), int(i["modulus"])
    bits = f"{e:b}"
    if m < 2 or m > 10 ** 7 or a > 10 ** 7 or e < 2 or len(bits) > MOST_ROWS:
        return "", None
    rows, value = [], 1
    for bit in bits:
        square = value * value % m
        left = f"{value}² = {value * value}" + (f" → {square}" if value * value != square else "")
        after = square * (a % m) % m if bit == "1" else square
        rows.append((bit, left, f"{square} × {a % m} = {square * (a % m)}" + (f" → {after}" if square * (a % m) != after else "") if bit == "1" else "", f"**{after}**"))
        value = after
    first = f"Square and multiply. {e} in binary is **{bits}**. " + (f"{a} mod {m} = {a % m}. " if a >= m else "") + \
        f"Start with 1 and go through the bits from the left: always square, and when the bit is 1, also multiply by {a % m}. The arrow means \"mod {m}\"."
    return f"{first}\n\n{_table(('bit', 'square', f'× {a % m}', 'now'), rows)}\n\nThe last number is the result: {a}^{e} mod {m} = **{value}**.", value


def _inverse(i):
    a, n = int(i["a"]), int(i["n"])
    rows, r1, r2, t1, t2 = [], n, a % n if n else 0, 0, 1
    if n < 2 or n > 10 ** 9:
        return "", None
    while r2:
        q = r1 // r2
        rows.append((q, r1, r2, r1 - q * r2, t1, t2, t1 - q * t2))
        r1, r2, t1, t2 = r2, r1 - q * r2, t2, t1 - q * t2
    if r1 != 1 or len(rows) > MOST_ROWS:
        return "", None
    right = t1 % n
    return ("The extended Euclidean algorithm. In every row: q = r1 ÷ r2 (without the rest), r = r1 − q·r2, t = t1 − q·t2. The next row moves everything one place to the left.\n\n"
            + _table(("q", "r1", "r2", "r", "t1", "t2", "t"), rows)
            + f"\n\nr1 ends at 1, so there is an inverse. t1 ends at {t1}" + (f", and {t1} + {n} = **{right}**" if t1 < 0 else f": **{right}**" if t1 == right else f", and {t1} mod {n} = **{right}**")
            + f".\n\nCheck: {a} × {right} = {a * right} = {a * right // n} × {n} + {a * right % n}."), right


def _subnet(i):
    text = next(iter(i.values()))
    address, prefix = text.split("/")
    parts, p = [int(x) for x in address.split(".")], int(prefix)
    if max(parts) > 255 or not 1 <= p <= 30:
        return "", None
    k, free = (p - 1) // 8, 32 - p
    size = 2 ** (8 * (k + 1) - p)
    start = parts[k] // size * size
    mask = ".".join(str((0xffffffff << free & 0xffffffff) >> s & 255) for s in (24, 16, 8, 0))
    network = ".".join(map(str, parts[:k] + [start] + [0] * (3 - k)))
    last = ".".join(map(str, parts[:k] + [start + size - 1] + [255] * (3 - k)))
    place = ("first", "second", "third", "fourth")[k]
    lines = [f"/{p} means: the first {p} bits belong to the network, and {free} bits are left for the hosts. The mask is {mask}."]
    if p % 8:
        lines += [f"The border is inside the {place} number. The blocks there have the size 256 − {256 - size} = **{size}**: they start at 0, {size}, {2 * size}{' ...' if 2 * size < 256 - size else ''}",
                  f"{parts[k]} lies in the block from **{start}** to **{start + size - 1}**."]
    else:
        lines += [f"The border is exactly behind the {place} number, so the numbers before it stay as they are."]
    lines += [f"Network address (all host bits 0): **{network}**", f"Broadcast address (all host bits 1): **{last}**",
              f"Hosts: 2^{free} − 2 = **{2 ** free - 2}**, because these two addresses are not for hosts."]
    return "\n".join(f"{n}. {x}" for n, x in enumerate(lines, 1)), (network, last)


def _division(i):
    d, g = i["data_bits"].replace(" ", ""), i["generator_bits"].replace(" ", "")
    n = len(g) - 1
    if set(d + g) - {"0", "1"} or not g.startswith("1") or n < 1 or len(d) > 24:
        return "", None
    work, rows = [int(b) for b in d + "0" * n], [d + "0" * n]
    for at in range(len(d)):
        if work[at]:
            for j, b in enumerate(g):
                work[at + j] ^= int(b)
            rows += [" " * at + g, " " * at + "-" * len(g), " " * (at + 1) + "".join(map(str, work[at + 1:]))]
    rest = "".join(map(str, work[-n:]))
    rows[-1] = " " * (len(d + g) - 1 - n) + rest
    steps = (len(rows) - 1) // 3
    return (f"1. The generator {g} has {n + 1} bits, so {n} zeros go behind the data: {d} **{'0' * n}**\n2. Divide without carrying (XOR). The generator always goes under the "
            f"first 1 that is left:\n\n```\n" + "\n".join(rows) + f"\n```\n\n3. After {steps} XOR step{'s' if steps != 1 else ''}, {n} bits are left: the CRC is **{rest}**. "
            f"The sender transmits {d} **{rest}**, without the gap."), rest


def _sum(i):
    words = [w.replace(" ", "") for w in i["words"]]
    binary = all(set(w) <= {"0", "1"} for w in words)
    bits = (8 if all(len(w) == 8 for w in words) else 16) if binary else 16
    if i.get("word_size_bits") not in (None, 0, bits) or not 2 <= len(words) <= 10:
        return "", None
    try:
        values = [int(w, 2 if binary else 16) for w in words]
    except ValueError:
        return "", None
    if max(values) >= 1 << bits:
        return "", None

    def show(v):
        return f"{v:0{bits}b}" if binary else f"{v:04X}"
    total, lines, top = values[0], [], (1 << bits) - 1
    for v in values[1:]:
        new = total + v
        line = f"Add: {show(total)} + {show(v)} = {show(new)}"
        if new > top:
            line += f". That is one digit too many: the carry 1 is added at the end, {show(new & top)} + 1 = **{show((new & top) + 1)}**"
            new = (new & top) + 1
        else:
            line += " (no carry)"
        lines.append(line)
        total = new
    right = top ^ total
    lines.append("Turn every bit around (one's complement): " + (f"{show(total)} → **{show(right)}**" if binary else f"FFFF − {show(total)} = **{show(right)}**"))
    return "\n".join(f"{n}. {x}" for n, x in enumerate(lines, 1)), right


def _g(x):
    """12500000.0 -> 12,500,000 and 0.2 -> 0.2, with 6 digits at most behind the point."""
    return f"{x:,.6f}".rstrip("0").rstrip(".")


def _times(i):
    bits, rate, way, speed = (float(i.get(k, 2e8)) for k in ("packet_size_bits", "link_rate_bps", "distance_m", "propagation_speed_mps"))
    if rate <= 0 or speed <= 0 or min(bits, way) < 0:
        return "", None
    send, travel = bits / rate * 1000, way / speed * 1000
    return "\n".join([f"1. Transmission delay (to put all the bits on the link) = L / R = {_g(bits)} bits / {_g(rate)} bit/s = {_g(send / 1000)} s = **{_g(send)} ms**" if send >= 1e-3 else
                      f"1. Transmission delay = L / R = {_g(bits)} bits / {_g(rate)} bit/s = **{send:.4g} ms**",
                      f"2. Propagation delay (one bit travels along the link) = d / s = {_g(way)} m / {_g(speed)} m/s = **{_g(travel)} ms**" if travel >= 1e-3 else
                      f"2. Propagation delay = d / s = {_g(way)} m / {_g(speed)} m/s = **{travel:.4g} ms**",
                      f"3. Together: {_g(send)} + {_g(travel)} = **{_g(send + travel)} ms**"]), send + travel


def _dijkstra(i):
    graph = {}
    for edge in i["edges"]:
        m = re.fullmatch(r"\s*(\w+)\s*-\s*(\w+)\s*:\s*(\d+)\s*", edge)
        if not m:
            return "", None
        a, b, c = m[1], m[2], int(m[3])
        for x, y in ((a, b), (b, a)) if not i.get("directed") else ((a, b),):
            graph.setdefault(x, {})[y] = min(c, graph.get(x, {}).get(y, c))
            graph.setdefault(y, {})
    start, to = i["source"], i.get("to")
    if start not in graph or len(graph) > 9:
        return "", None
    others = sorted(n for n in graph if n != start)
    best, before, done, rows, queue = {start: 0}, {}, set(), [], [(0, 0, start)]
    order = {n: k for k, n in enumerate(graph)}
    while queue:
        cost, _, node = heapq.heappop(queue)
        if node in done:
            continue
        done.add(node)
        for other, c in graph[node].items():
            if other not in done and cost + c < best.get(other, float("inf")):
                best[other], before[other] = cost + c, node
                heapq.heappush(queue, (cost + c, order[other], other))
        rows.append((len(rows), node, *("✓" if n in done and n != node else f"**{best[n]}** ✓" if n == node else f"{best[n]}, {before[n]}" if n in best else "∞" for n in others)))
        if node == to:
            break

    def way(n):
        out = [n]
        while out[-1] in before:
            out.append(before[out[-1]])
        return " → ".join(reversed(out))
    text = (f"Dijkstra's algorithm from {start}. In every row, the node with the lowest cost is taken for good (✓). Then the app looks if its neighbours become cheaper "
            "through it. \"8, u\" means: cost 8, and the node before is u.\n\n" + _table(("step", "taken", *others), rows))
    if to:
        if to not in best:
            return "", None
        return f"{text}\n\n{to} is taken with the cost **{best[to]}**. Going back through the nodes before gives the path **{way(to)}**.", best[to]
    return text + "\n\n" + "\n".join(f"- {start} to {n}: cost **{best[n]}**, path {way(n)}" for n in others if n in best), None


_STEPS = {"modular_power": _power, "modular_inverse": _inverse, "subnet_info": _subnet, "crc_calculate": _division, "internet_checksum_calculate": _sum,
          "delay_calculation": _times, "dijkstra_shortest_paths": _dijkstra}


def _agree(name, inputs, mine):
    """Does the calculator say the same as these steps?"""
    says = result(name, inputs)
    if not isinstance(says, dict) or "error" in says:
        return False
    if name == "modular_power":
        return int(says["result"]) == mine
    if name == "modular_inverse":
        return int(says["inverse"]) == mine
    if name == "subnet_info":
        return (says["network_address"], says["broadcast_address"]) == mine
    if name == "crc_calculate":
        return says["crc_remainder"] == mine
    if name == "internet_checksum_calculate":
        return int(says["checksum"], 2) == mine
    if name == "delay_calculation":
        return abs(says["total_delay_ms"] - mine) <= 1e-9 * max(1, mine)
    return mine is None or says.get("cost") == mine


def steps(name, inputs):
    """The steps of one calculation as Markdown, or ""."""
    if name not in _STEPS:
        return ""
    try:
        text, mine = _STEPS[name](inputs)
        return text if text and _agree(name, inputs, mine) else ""
    except Exception as e:                       # (unusual inputs of the AI: then there are no steps)
        print(f"  (no steps for {name}: {type(e).__name__}: {str(e)[:80]})", flush=True)
        return ""


def from_question(inputs, question):
    """Are the numbers of a calculator call the student's own? (An AI also calls one with numbers that it made up.)"""
    said = set(re.findall(r"\w+", str(question).lower()))
    used = re.findall(r"\w+", " ".join(map(str, inputs.values() if isinstance(inputs, dict) else inputs)).lower())
    long = [u for u in used if len(u) > 2 and re.search(r"\d", u)]
    return bool(long) and all(u in said or u.removeprefix("0x") in said for u in long)


def blocks(calculations, language="english", most=2):
    """The steps of these [(tool, what was asked, inputs)] as one piece for the answer."""
    made = [(asked, text) for name, asked, inputs in calculations if (text := steps(name, inputs))][:most]
    if not made:
        return ""
    return TITLE.get(language, TITLE["english"]) + "\n\n" + "\n\n".join((f"**{asked}**\n\n" if len(made) > 1 else "") + text for asked, text in made)


def under(text, block):
    """The answer with the steps: above the question for the student, which stays the last thing."""
    marks = list(re.finditer(r"(?m)(?:^[\s>]*\**|\*\*)(?:check yourself|quick check|your turn|دورك|سؤال)\b", text, re.I))
    if not block:
        return text
    at = marks[-1].start() if marks else len(text)
    return "\n\n".join(x for x in (text[:at].rstrip(), block, text[at:].strip()) if x)
