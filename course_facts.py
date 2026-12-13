"""Numbers worked out by code, for video scripts: the AI is given them and told to use
them exactly, never to compute or round numbers itself.

Each calculator returns {fact name: "value, said as written"} for the course's own
example, or the student's numbers. facts_for(topic) gives the facts of every calculator
whose topic words match.
"""
import re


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
    """True when a scene is drawn with the picture ({"kind": explainer kind})."""
    return getattr(scene, "diagram_type", "") in ("explainer", "anim_explainer") and \
        getattr(scene, "explainer_kind", "") == (picture or {}).get("kind")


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
