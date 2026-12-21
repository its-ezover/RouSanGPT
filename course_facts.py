"""Numbers worked out by code, for video scripts: the AI is given them and told to use
them exactly, never to compute or round numbers itself.

Each calculator returns {fact name: "value, said as written"} for the course's own
example, or the student's numbers. facts_for(topic) gives the facts of every calculator
whose topic words match.
"""
import math
import re

SAID_DIGITS = 12            # a longer number is not written out: its length is said


def _pct(x):
    return f"{x * 100:.2g}%"


def web_caching(object_bits=100e3, requests_per_s=15, access_bps=1.54e6, internet_delay_s=2.0, hit_rate=0.4,
                lan_bps=1e9, upgraded_bps=154e6, light_access_delay_s=0.01):
    """The course's web caching example (Kurose): an institution's 1.54 Mbps access link,
    without a cache, with a 154 Mbps link, and with a local cache. light_access_delay_s is
    "msecs", the access delay of a lightly used link: the course takes 0.01 s (2.01 s a miss)."""
    traffic = object_bits * requests_per_s                        # bits/s the browsers ask for
    u_none = traffic / access_bps
    u_fast = traffic / upgraded_bps
    u_lan = traffic / lan_bps
    miss = 1 - hit_rate
    u_cache = miss * traffic / access_bps
    origin = internet_delay_s + light_access_delay_s              # a miss: the Internet delay plus msecs
    total_cache = miss * origin                                   # a hit takes msecs: about 0
    return {
        "traffic to browsers": f"{object_bits / 1e3:g}K bits x {requests_per_s:g} requests/s = {traffic / 1e6:.2f} Mbps",
        "LAN utilization": f"{traffic / 1e6:.2f}/{lan_bps / 1e9:g} Gbps = {u_lan:.4f} ({_pct(u_lan)})",
        "access link utilization without cache": f"{traffic / 1e6:.2f}/{access_bps / 1e6:.2f} = {u_none:.2f} "
                                                 f"({u_none * 100:.0f}%, never 100%)",
        "access delay without cache": "grows to minutes (the utilization is close to 1, so the queue builds up)",
        "total delay without cache": f"{internet_delay_s:g} sec + minutes + usecs",
        "access link utilization with a 154 Mbps link": f"{traffic / 1e6:.2f}/{upgraded_bps / 1e6:g} = {u_fast:.4f} "
                                                        f"({_pct(u_fast)})",
        "total delay with a 154 Mbps link": f"about {internet_delay_s:g} seconds ({internet_delay_s:g} sec + msecs + "
                                            "usecs): much better than minutes, but the faster link is expensive",
        "requests served by the cache": f"hit rate {hit_rate:g}: {hit_rate * 100:.0f}% at the cache, "
                                        f"{miss * 100:.0f}% from the origin servers",
        "access link traffic with cache": f"{miss:g} x {traffic / 1e6:.2f} Mbps = {miss * traffic / 1e6:.1f} Mbps",
        "access link utilization with cache": f"{miss * traffic / 1e6:.1f}/{access_bps / 1e6:.2f} = {u_cache:.2f}",
        "total delay with cache": f"{miss:g} x {origin:.2f} + {hit_rate:g} x msecs = "
                                  f"about {total_cache:.1f} s: faster than the 154 Mbps link, and much cheaper",
    }


CALCULATORS = [
    (re.compile(r"\b(?:web\s*)?cach\w*|\bproxy\b|conditional get", re.I), web_caching),
]


def ip_subnet(cidr="200.23.16.42/23", isp_block="200.23.16.0/20", org_prefix=23):
    """A CIDR address worked out (network, broadcast, mask, hosts), and the course's ISP
    example: a /20 block cut into /23 blocks for organizations."""
    import ipaddress
    net = ipaddress.ip_interface(cidr).network
    host_bits = 32 - net.prefixlen
    isp = ipaddress.ip_network(isp_block)
    orgs = list(isp.subnets(new_prefix=int(org_prefix)))
    values = {"cidr": cidr, "address": cidr.split("/")[0], "prefix": str(net.prefixlen),
              "network": str(net.network_address), "broadcast": str(net.broadcast_address),
              "mask": str(net.netmask), "host_bits": str(host_bits), "addresses": str(2 ** host_bits),
              "hosts": str(2 ** host_bits - 2), "isp_block": isp_block, "org_prefix": str(org_prefix),
              "isp_block_said": isp_block.replace("/", " slash "),
              "org_bits": str(int(org_prefix) - isp.prefixlen), "orgs": str(len(orgs)),
              "org_1": str(orgs[1]) if len(orgs) > 1 else "", "org_7": str(orgs[7]) if len(orgs) > 7 else "",
              "org_0": str(orgs[0])}
    facts = {
        "subnet part and host part": f"{cidr}: the first {net.prefixlen} bits are the subnet part, the last "
                                     f"{host_bits} bits the host part",
        "subnet mask": f"/{net.prefixlen} is the mask {net.netmask} ({net.prefixlen} ones, then {host_bits} zeros)",
        "network address": f"{net.network_address} (all host bits 0)",
        "broadcast address": f"{net.broadcast_address} (all host bits 1)",
        "usable hosts": f"2^{host_bits} - 2 = {2 ** host_bits - 2} hosts ({2 ** host_bits} addresses, minus the "
                        "network and broadcast addresses)",
        "ISP blocks": f"the ISP's {isp_block} cut into /{org_prefix} blocks: {int(org_prefix) - isp.prefixlen} more "
                      f"bits give 2^{int(org_prefix) - isp.prefixlen} = {len(orgs)} organizations "
                      f"({orgs[0]}, {orgs[1]}, ... {orgs[-1]})",
    }
    return facts, values


def tcp_handshake(client_isn="x", server_isn="y"):
    """The three segments of TCP's 3-way handshake with their flags and numbers (the
    course writes the initial sequence numbers as x and y)."""
    def plus_one(v):
        return str(int(v) + 1) if str(v).isdigit() else f"{v}+1"
    values = {"x": str(client_isn), "y": str(server_isn), "x1": plus_one(client_isn), "y1": plus_one(server_isn)}
    facts = {
        "SYN": f"the client sends SYN: SYNbit=1, Seq={client_isn} (its initial sequence number)",
        "SYNACK": f"the server answers SYNACK: SYNbit=1, Seq={server_isn}, ACKbit=1, ACKnum={values['x1']}",
        "ACK": f"the client sends ACK: ACKbit=1, ACKnum={values['y1']}; this segment may carry data",
        "states": "client: LISTEN, SYNSENT, ESTAB; server: LISTEN, SYN RCVD, ESTAB",
    }
    return facts, values


def inverse_story(e, phi):
    """How the extended Euclidean algorithm finds d = e^-1 mod phi, said in words: the
    divisions, then the coefficient of e and, when it is negative, phi added to it
    ("40 = 13 times 3 plus 1, so 3 times minus 13 leaves a remainder of 1, and minus 13
    plus 40 = 27")."""
    def num(v):
        return f"minus {-v}" if v < 0 else str(v)
    a, b, steps = phi, e, []
    while b:
        steps.append(f"{a} = {a // b} times {b} plus {a % b}")
        a, b = b, a % b
    old_r, r, old_t, t = phi, e, 0, 1
    while r:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_t, t = t, old_t - q * t
    coef = old_t                                  # e x coef leaves a remainder of 1 mod phi
    divisions = [s for s in steps if not s.endswith(" plus 0")]
    said = ", then ".join(divisions)
    tail = (f"{e} times {num(coef)} leaves a remainder of 1" +
            (f", and {num(coef)} plus {phi} = {coef % phi}" if coef < 0 else ""))
    return f"{said}, so {tail}"


def power(base, exponent):
    """base^exponent as a video or an answer can show it: the number itself, or how long it is
    (9^3533 has 3372 digits: nobody reads that aloud, and Python will not even print 9^5003)."""
    digits = 1 if base < 2 else int(exponent * math.log10(base)) + 1
    return str(base ** exponent) if digits <= SAID_DIGITS else f"a number of {digits} digits"


def rsa(p=5, q=11, e=3, m=9):
    """RSA worked out: n, phi(n), d, the ciphertext and the decryption."""
    n, phi = p * q, (p - 1) * (q - 1)
    d = pow(e, -1, phi)
    k = (e * d - 1) // phi
    c = pow(m, e, n)
    values = {"p": str(p), "q": str(q), "e": str(e), "m": str(m), "n": str(n), "phi": str(phi), "d": str(d),
              "c": str(c), "ed": str(e * d), "k": str(k), "me": power(m, e), "inverse_story": inverse_story(e, phi),
              "d_binary": bin(d)[2:]}
    facts = {
        "n": f"n = p x q = {p} x {q} = {n}",
        "phi": f"phi(n) = (p - 1)(q - 1) = {p - 1} x {q - 1} = {phi}",
        "e": f"e = {e}: gcd({e}, {phi}) = 1",
        "d": f"d = {d}, because {e} x {d} = {e * d} = {k} x {phi} + 1 (d is the inverse of e mod {phi})",
        "public and private key": f"public key (e, n) = ({e}, {n}); private key (d, n) = ({d}, {n})",
        "encryption": f"c = m^e mod n = {m}^{e} mod {n} = " +
                      (f"{power(m, e)} mod {n} = " if power(m, e).isdigit() else "") + f"{c}",
        "decryption": f"m = c^d mod n = {c}^{d} mod {n} = {m}",
    }
    return facts, values


def _web_caching(hit_rate=0.4, **_):
    """The web caching facts, and their values for a lesson plan's "{name}"."""
    traffic, access, fast, hit, delay = 100e3 * 15, 1.54e6, 154e6, float(hit_rate), 2.0
    miss = 1 - hit
    values = {"object_kbits": "100", "requests": "15", "traffic_mbps": f"{traffic / 1e6:.2f}",
              "access_mbps": "1.54", "upgraded_mbps": "154", "lan_gbps": "1",
              "lan_util_pct": f"{traffic / 1e9 * 100:.2g}", "util_none": f"{traffic / access:.2f}",
              "util_none_pct": f"{traffic / access * 100:.0f}", "util_fast_pct": f"{traffic / fast * 100:.2g}",
              "hit_rate": f"{hit:g}", "hit_pct": f"{hit * 100:.0f}", "miss_pct": f"{miss * 100:.0f}",
              "cache_mbps": f"{miss * traffic / 1e6:.1f}", "util_cache": f"{miss * traffic / access:.2f}",
              "delay_cache": f"{miss * (delay + 0.01):.1f}", "internet_delay": f"{delay:g}"}
    return web_caching(hit_rate=hit), values


# a lesson plan's scene names its calculator: name -> function(**inputs) -> (facts, values)
CALCULATOR_BY_NAME = {"web_caching": _web_caching, "ip_subnet": ip_subnet, "tcp_handshake": tcp_handshake,
                      "rsa": rsa}
import topic_calculators  # noqa: E402  (the calculators of the other lesson plans)
CALCULATOR_BY_NAME.update(topic_calculators.CALCULATORS)


class BadNumbers(ValueError):
    """The student's numbers cannot make this example (said to them, never used)."""


def asked_inputs(name, request, defaults=None):
    """The calculator's inputs the student's request gives (RSA's p, q, e and m; a CIDR
    address; a hit rate; "name = value" for any input the plan names), {} when none."""
    text = str(request or "")
    got = {}
    for key in (defaults or {}):                                 # "x = 10", "hit_rate = 0.6"
        m = re.search(rf"\b{re.escape(key)}\s*=\s*([\w./-]+)", text)
        if m:
            got[key] = m.group(1)
    if name == "rsa":
        for k in ("p", "q", "e", "m"):
            m = re.search(rf"\b{k}\s*=\s*(-?\d+)", text)
            if m:
                got[k] = int(m.group(1))
    elif name == "ip_subnet":
        m = re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}/\d{1,2}\b", text)
        if m:
            got["cidr"] = m.group(0)
    elif name == "tcp_handshake":
        m = re.search(r"\bclient\D{0,30}?(\d+)\D{1,40}?server\D{0,30}?(\d+)", text, re.I)
        if m:
            got.update(client_isn=int(m.group(1)), server_isn=int(m.group(2)))
    elif name == "web_caching":
        m = re.search(r"hit (?:rate|ratio)\D{0,10}?(\d+(?:\.\d+)?)\s*(%?)", text, re.I)
        if m:
            v = float(m.group(1))
            got["hit_rate"] = v / 100 if m.group(2) or v > 1 else v
    return got


def check_inputs(name, inputs):
    """"" when the inputs make a correct example, else what is wrong."""
    try:
        if name == "rsa":
            import cipher_steps
            return cipher_steps.rsa_check(inputs.get("p", 5), inputs.get("q", 11), inputs.get("e", 3), inputs.get("m", 9))
        if name == "ip_subnet":
            import ipaddress
            iface = ipaddress.ip_interface(str(inputs.get("cidr", "200.23.16.42/23")))
            if iface.network.prefixlen > 30:
                return f"/{iface.network.prefixlen} leaves no room for hosts (use /30 or shorter)"
            return ""
        if name == "tcp_handshake":
            for k in ("client_isn", "server_isn"):
                v = inputs.get(k)
                if v is not None and str(v).isdigit() and not 0 <= int(v) < 2 ** 32:
                    return f"a sequence number is 32 bits: {v} is too big"
            return ""
        if name == "web_caching":
            v = float(inputs.get("hit_rate", 0.4))
            return "" if 0 <= v < 1 else f"a hit rate is between 0 and 1 (got {v:g})"
    except ValueError as e:
        return str(e)
    return ""


def calculate(name, request="", defaults=None, strict=False):
    """(facts, values) of a named calculator: with the lesson plan's example (defaults),
    and the student's own numbers when the request gives them; ({}, {}) when unknown.
    strict: the student's numbers that do not work raise BadNumbers (else the course's
    example is used)."""
    calculate_it = CALCULATOR_BY_NAME.get(name)
    if not calculate_it:
        return {}, {}
    inputs = {**dict(defaults or {}), **asked_inputs(name, request, defaults)}
    wrong = check_inputs(name, inputs)
    if wrong and strict:
        raise BadNumbers(wrong)
    try:
        if wrong:
            raise ValueError(wrong)
        return calculate_it(**inputs)
    except BadNumbers:
        raise
    except Exception as e:                      # the student's numbers do not work: the course's own
        if strict:
            raise BadNumbers(str(e)[:120])
        print(f"  (calculator {name} with {inputs}: {str(e)[:80]}; the course's example instead)", flush=True)
        try:
            return calculate_it(**dict(defaults or {}))
        except Exception:
            return {}, {}


def facts_for(topic):
    """{name: value} of the calculators about this topic (none: {})."""
    out = {}
    for words, calculate in CALCULATORS:
        if words.search(str(topic or "")):
            try:
                out.update(calculate())
            except Exception as e:                  # a fact never stops a video
                print(f"  (facts not worked out: {str(e)[:80]})", flush=True)
    return out


def facts_text(topic):
    """The facts as the script prompt reads them, or ""."""
    facts = facts_for(topic)
    if not facts:
        return ""
    lines = "\n".join(f"  - {name}: {value}" for name, value in facts.items())
    return ("\nFACTS (worked out by the app's calculator from the course's example; use these numbers EXACTLY as "
            "written, never compute or round a number yourself, and never say one that is not here or on the "
            "scene's picture or slide):\n" + lines)


# ---------- key facts a video must SAY (key_facts.json) ----------
import json as _json  # noqa: E402
from pathlib import Path as _Path  # noqa: E402

KEY_FACTS_FILE = _Path(__file__).resolve().parent / "key_facts.json"
_key_cache = {}


def _all_key_facts():
    try:
        mtime = KEY_FACTS_FILE.stat().st_mtime
    except OSError:
        return {}
    if _key_cache.get("mtime") != mtime:
        try:
            data = _json.loads(KEY_FACTS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"  (key_facts.json not read: {str(e)[:80]})", flush=True)
            data = {}
        _key_cache.update(mtime=mtime, data={k: v for k, v in data.items() if not k.startswith("_")})
    return _key_cache["data"]


def key_facts(topic):
    """The key facts entry of a topic ({"facts", "conclusion", "prediction"}), or None."""
    for entry in _all_key_facts().values():
        if re.search(entry.get("topic", "^$"), str(topic or ""), re.I):
            return entry
    return None


def key_facts_id(topic):
    """The name (key_facts.json key, a course map id) of the topic's key facts, or ""."""
    for name, entry in _all_key_facts().items():
        if re.search(entry.get("topic", "^$"), str(topic or ""), re.I):
            return name
    return ""


def said(fact, text):
    """True when every one of the fact's patterns is in the text."""
    return all(re.search(p, str(text), re.I) for p in fact.get("said") or [])


def scene_text(scene):
    """What a scene is about, for finding a fact's scene: its title (counted three times),
    bullets, narration and its slide's lines."""
    lines = ""
    if getattr(scene, "diagram_type", "") == "course_slide":
        try:
            import slide_lines
            lines = " ".join(line["text"] for line in slide_lines.lines(scene.slide_file, scene.slide_number,
                                                                        read_pictures=False))
        except Exception:
            lines = ""
    return " ".join([scene.title] * 3 + list(scene.bullets) + [scene.narration, lines])


def fact_scene(fact, scenes, middle):
    """The index of the scene a fact belongs to: of the middle scenes, the one whose text
    matches the fact's scene patterns most often (the first pattern that matches any
    scene decides), or None."""
    for pattern in fact.get("scene") or []:
        hits = [(len(re.findall(pattern, scene_text(scenes[k]), re.I)), -k, k) for k in middle]
        best = max(hits, default=(0, 0, None))
        if best[0]:
            return best[2]
    return None


def missing_facts(topic, scenes):
    """[(fact, scene index)] of the topic's key facts (and its conclusion) that their
    scene does not say. A fact with no scene of its own is checked in the whole video
    (scene index None)."""
    entry = key_facts(topic)
    if not entry or len(scenes) < 3:
        return []
    middle = list(range(1, len(scenes) - 1))
    out = []
    for fact in list(entry.get("facts") or []) + ([entry["conclusion"]] if entry.get("conclusion") else []):
        k = fact_scene(fact, scenes, middle)
        text = scenes[k].narration if k is not None else " ".join(s.narration for s in scenes)
        if not said(fact, text):
            out.append((fact, k))
    return out


def prediction(topic, scenes):
    """(question, answer, scene index it comes before) of the topic's prediction, or None."""
    entry = key_facts(topic)
    if not entry or not entry.get("prediction") or len(scenes) < 3:
        return None
    pred = entry["prediction"]
    shown = [k for k in range(1, len(scenes) - 1) if getattr(scenes[k], "diagram_type", "none") != "none"]
    k = fact_scene(pred, scenes, shown)        # only a scene with a picture: the Predict card shows it
    return (pred["question"], pred["answer"], k) if k is not None else None


# ---------- worked examples: a topic with calculations shows one, with its explainer ----------
# each calculating explainer kind (visual_kit) and the topics it works out; "[]" inputs
# show the course's own example
WORKED_EXAMPLES = [
    ("ip_address", r"subnet|\bcidr\b|ip address(?:es|ing)?|network mask|netmask"),
    ("longest_prefix_match", r"longest prefix|forwarding table lookup"),
    ("ip_fragmentation", r"fragment"),
    ("nat", r"\bnat\b|network address translation"),
    ("dijkstra_table", r"dijkstra|link[- ]state"),
    ("distance_vector", r"distance[- ]vector|bellman[- ]ford"),
    ("internet_checksum", r"checksum"),
    ("crc", r"\bcrc\b|cyclic redundancy"),
    ("tcp_rtt", r"estimated ?rtt|timeout interval|rtt estimat|devrtt"),
    ("tcp_congestion", r"congestion (?:control|window|avoidance)|slow start|\bcwnd\b|\breno\b|\btahoe\b"),
    ("go_back_n", r"go[- ]back[- ]n"),
    ("selective_repeat", r"selective repeat"),
    ("stop_and_wait", r"stop[- ]and[- ]wait|rdt ?3|pipelin"),
    ("end_to_end_delay", r"end[- ]to[- ]end delay|transmission delay|propagation delay|store[- ]and[- ]forward"),
    ("http_response_time", r"persistent http|http response time"),
    ("packet_vs_circuit", r"circuit switching|packet switching"),
    ("switch_learning", r"self[- ]learning|switch table"),
    ("aloha", r"aloha"),
    ("packet_scheduling", r"scheduling|weighted fair|round robin"),
    ("gcd", r"\bgcd\b|greatest common divisor|euclid(?!.*extended)"),
    ("extended_euclid", r"extended euclid"),
    ("modular_inverse", r"(?:modular|multiplicative) inverse"),
    ("modular_power", r"modular exponent|square[- ]and[- ]multiply|fast exponent"),
    ("miller_rabin", r"miller[- ]rabin|primality"),
    ("chinese_remainder", r"chinese remainder|\bcrt\b"),
    ("gf2n_multiply", r"gf\(2|galois field|finite field"),
    ("caesar", r"caesar"),
    ("vigenere", r"vigen[eè]re"),
    ("playfair", r"playfair"),
    ("rail_fence", r"rail[- ]fence"),
    ("row_transposition", r"(?:row|columnar) transposition"),
    ("vernam", r"vernam|one[- ]time pad"),
    ("feistel", r"feistel"),
]


def worked_kind(topic):
    """The explainer kind that works out the topic's calculation, or "" (no calculation)."""
    for kind, words in WORKED_EXAMPLES:
        if re.search(words, str(topic or ""), re.I):
            return kind
    return ""


def shows(scene, picture):
    """True when a scene is drawn with the picture: {"kind": explainer kind}, or
    {"sequence": name} (a message exchange of video_tools.SEQUENCES, with all its messages)."""
    picture = picture or {}
    if picture.get("sequence"):
        import video_tools
        wanted = (video_tools.SEQUENCES.get(picture["sequence"]) or (None, None, None, []))[3]
        return getattr(scene, "diagram_type", "") in ("sequence", "anim_message_exchange") and \
            bool(wanted) and list(getattr(scene, "sequence_messages", [])) == list(wanted)
    return getattr(scene, "diagram_type", "") in ("explainer", "anim_explainer") and \
        getattr(scene, "explainer_kind", "") == picture.get("kind")


def _teaches(need, scene):
    return said(need, " ".join([scene.title, *scene.bullets, scene.narration])) and \
        (not need.get("picture") or shows(scene, need["picture"]))


def missing_topics(topic, scenes, worked_example=None):
    """The topic's must-cover sub-topics (key_facts.json "must_cover") that no scene
    teaches: its title, bullets and narration together say all its patterns, drawn with
    its "picture" when it names one ({"kind", "inputs"}: an explainer). And for any topic
    with a calculation in the course (worked_kind) whose video works out nothing
    (worked_example(scene) is False for every scene, and no must-cover names a picture):
    a worked example with that explainer, on the course's own example."""
    entry = key_facts(topic) or {}
    needs = list(entry.get("must_cover") or [])
    out = [m for m in needs if not any(_teaches(m, s) for s in scenes)]
    kind = worked_kind(topic)
    if kind and not any(m.get("picture") for m in needs) and worked_example is not None \
            and not any(worked_example(s) for s in scenes[1:-1]):
        import visual_kit
        about = (visual_kit.KINDS.get(kind) or {}).get("about", kind)
        out.append({"name": f"a worked example ({kind})", "search": f"{topic} example",
                    "about": f"a worked example with numbers, step by step: {about} Use the course's own example "
                             "and say every number it works out, then what the result means",
                    "said": [], "picture": {"kind": kind, "inputs": []}})
    return out


# ---------- "Pause and think" with numbers, worked out by code ----------
def _subnet_hosts(seed):
    """How many usable hosts a /p subnet has: 2^(32 - p) - 2 (never the video's own /23)."""
    p = [26, 27, 25, 28, 29, 22, 24][seed % 7]
    bits = 32 - p
    return (f"How many usable hosts are in a /{p} subnet?",
            f"{2 ** bits - 2} hosts: a /{p} leaves {bits} host bits, so 2^{bits} = {2 ** bits} addresses, "
            f"minus the network and broadcast addresses.")


THINK_CALCULATORS = {"subnet_hosts": _subnet_hosts}


def think_question(topic, seed=0):
    """(question, answer) of the topic's numeric "Pause and think" (key_facts.json "think":
    {"calculator": name}), worked out by code, or None."""
    entry = key_facts(topic) or {}
    calculate = THINK_CALCULATORS.get((entry.get("think") or {}).get("calculator", ""))
    return calculate(int(seed)) if calculate else None
