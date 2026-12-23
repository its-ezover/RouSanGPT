"""A whole chapter as one long lesson, and one topic in full.

The short lesson of a topic (short_lessons.py) only shows what has an animation. A whole chapter also says what
stands between them: lesson_plans/more/*.txt has a few sentences for every other section, and Packo tells them,
large, with the points of the section beside him. Their voice is a file of its own, "<topic>_more".

    more("nat")                 -> the lesson of these sections, or None
    full("nat")                 -> one topic, everything in the order of its sections
    chapter("networks", 4)      -> the same for all topics of a chapter
    asked("make a video about chapter 4")  -> ("networks", 4), or None

The page puts the pieces together (web/player/chapter.js): it plays them as one lesson, without a gap.
"""
import re
from functools import lru_cache

import course_guide
import course_map
import courses
import lesson_player
import short_lessons
from app_paths import CODE_DIR

MORE = CODE_DIR / "lesson_plans" / "more"
ENDING = "_more"
FIRST, LAST = "chapter_", "chapter_end"          # the lessons that open a chapter ("chapter_networks_3") and close it

# how Packo opens each chapter
OPENINGS = {
    ("networks", 1): "Welcome to computer networks! In this chapter, we look at what the Internet is made of, how your data travels through it, and why it's sometimes slow.",
    ("networks", 2): "Every day, you use the web, e-mail and videos. In this chapter, we listen to what these programs really say to each other.",
    ("networks", 3): "The network below us loses packets, delays them, and mixes them up. And still, your files arrive complete. This chapter shows how that works.",
    ("networks", 4): "On its way, every packet passes many routers. In this chapter, we open one of them, and we find out how every device gets its address.",
    ("networks", 5): "How does a router know which way is the best one? This chapter is about the brain of the network: the methods that find the paths.",
    ("networks", 6): "A packet crosses the world one link at a time. In this chapter, we look at one single link: how a frame gets over it, and how switches build a local network.",
    ("crypto", 1): "Before we lock anything, we have to know what we protect, and from whom. That's what this chapter is about.",
    ("crypto", 2): "Modern cryptography is made of numbers. Don't worry: we go slowly, with small numbers, and you can follow every step with a pencil.",
    ("crypto", 3): "People have hidden their messages for more than 2000 years. In this chapter, we learn the old ciphers, and we break them. Their ideas are still used today.",
    ("crypto", 4): "Now the age of computers begins. We see how a cipher works on whole blocks of bits, and we meet DES, the standard for more than 20 years.",
    ("crypto", 5): "AES calculates in a strange world, where almost every number has a partner, and no result ever gets too big. This chapter builds that world, step by step.",
    ("crypto", 6): "AES protects your messages, your bank and your Wi-Fi. In this chapter, we go through it step by step. Nothing about it is secret, except the key.",
    ("crypto", 7): "AES encrypts 16 bytes. But your photo has millions of them. This chapter shows how to use a block cipher for long messages, and which way is dangerous.",
    ("crypto", 8): "Every key starts with random numbers. But a computer only follows orders. So where does chance come from? That's what this chapter is about.",
    ("crypto", 9): "How can two people who have never met share a secret, while everybody listens? The answer changed the world, and it's the subject of this chapter.",
    ("crypto", 11): "A whole film has a fingerprint, and it's shorter than this sentence. In this chapter, we make such fingerprints, we try to forge them, and we look inside SHA-512.",
    ("crypto", 12): "Encryption hides a message. But how do we know that nobody changed it? In this chapter, we learn how to prove that a message is real.",
    ("crypto", 13): "A cipher keeps strangers out. But who is a stranger? In this chapter, a computer finds out who you are, and we calculate how long your password would survive.",
    ("crypto", 40): "Now it's your turn. In this part, you use real crypto tools: OpenSSL, CrypTool, GPG, and a few lines of Python. Open them next to me, and do every step yourself.",
    ("security", 1): "You know the ciphers, and they're strong. So why are there still attacks every day? Because nobody attacks the cipher. In this chapter, we look for the open doors around it.",
    ("security", 10): "Two people have never met, and everybody listens to them. Still, they agree on a secret key. It sounds impossible, and every web page you open does it.",
    ("security", 13): "Anybody can write a name under a message. In this chapter, we make a signature that nobody can copy, and that nobody can take back.",
    ("security", 15): "Your cipher is only as good as the key, and somebody has to bring it to the right person. This chapter is about keys: how they travel, and how you know whose key it is.",
    ("security", 16): "Your password must never travel over the network, not even encrypted. So how do you prove who you are? This chapter shows some clever ways.",
    ("security", 17): "Now everything comes together: the key exchange, the signature, the certificate and the cipher. Together, they are the lock in your browser.",
    ("security", 19): "An e-mail is like a postcard: many computers can read it, and anybody can write any sender on it. This chapter shows how to repair that.",
    ("security", 20): "TLS protects one program. In this chapter, we protect every packet between two places, and no program has to know about it. That's how a VPN works.",
    ("security", 21): "In the last chapter, we stand at the door of the network. Who may come in? And what do we do when somebody is already inside?",
    ("netlab", 0): "Welcome to the networks lab! Now you build everything from the lectures yourself, first in Packet Tracer, and at the end on real routers. Open the program next to me, and do every step yourself.",
    ("netlab", 1): "In this chapter, you build your first network, you talk to a router, and you watch the packets on their way. Open Packet Tracer next to me, and do every step yourself.",
    ("netlab", 2): "Two networks want to talk, and the routers don't know the way yet. In this chapter, you teach them, and then you give your network addresses, files, and a door to the Internet.",
    ("netlab", 3): "One switch can be two networks, and one port can have two addresses. In this chapter, you make both, and you check that they really work.",
    ("netlab", 4): "Until now, you had to believe what the lectures say about packets. In this chapter, you see them with your own eyes. Open Wireshark next to me.",
    ("netlab", 5): "Now it gets real. You stand in front of a router with cables in your hand, and something doesn't work. This chapter shows how to start, and how to find the mistake.",
    ("infolab", 0): "Welcome to the information security lab! You see how small mistakes in programs and web pages become big holes, and how to close them. Do the exercises only in the virtual machine of the lab.",
    ("infolab", 1): "Before we break anything, we need a safe place for it. In this chapter, you set up your lab, you learn the commands of Linux, and you decide who may do what.",
    ("infolab", 2): "You know the ciphers from the lectures. Now you use them yourself, and you see with your own eyes what happens when somebody uses them in the wrong way.",
    ("infolab", 3): "A program does exactly what is written in it, also the mistakes. In this chapter, we look at three small mistakes that open the whole system.",
    ("infolab", 4): "A web page takes text from strangers, all day long. In this chapter, you see what happens when this text suddenly becomes a command, and how to stop it.",
    ("seclab", 0): "Welcome to the network security lab! You build a firewall, you watch for intruders, and you see how attacks on the network work, so that you can stop them. Do the exercises only in the virtual machines of the lab.",
    ("seclab", 1): "In this chapter, you stand at the door of a network. You decide who may come in, you write your own alarms, and you make certificates that others can trust.",
    ("seclab", 2): "The old protocols believe everything they are told. In this chapter, you see what that means, one protocol after the other, and how to protect a network that is built on them.",
    ("seclab", 3): "Every open door is an invitation. In this chapter, you find the open doors of a computer, you build a trap, and you look at one of the biggest holes of all time.",
    ("seclab", 4): "How do people get into your network, and who decides that? In this chapter, you protect a Wi-Fi, you give every person his own login, you build a VPN, and at the end, you write the rules for it all.",
    **courses.chapter_words("hello"),
}


@lru_cache(maxsize=1)
def written():
    """{topic: {number of the section: what the voice says}}"""
    out = {}
    for path in [*sorted(MORE.glob("*.txt")), *courses.files("words.txt")]:
        topic = None
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            head, section = re.fullmatch(r"# ([a-z0-9_]+)", line.strip()), re.match(r"(\d+): (.+)$", line)
            if head:
                topic = head[1]
                out.setdefault(topic, {})
            elif section and topic:
                out[topic][int(section[1])] = section[2].strip()
            elif topic and line.strip() and not line.startswith("//"):
                raise ValueError(f"{path.name}, line {n}: what is {line[:60]!r}?")
    return out


_LOWERED, _LOW = re.compile(r"(?<![A-Za-z_])([A-Za-z])_([0-9ijkn])(?![A-Za-z0-9])"), str.maketrans("0123456789ijkn", "₀₁₂₃₄₅₆₇₈₉ᵢⱼₖₙ")        # c_i -> cᵢ


def more(topic):
    """The sections of a topic that have no animation, as a lesson in the format of lesson_plans/live, or None."""
    texts, page = written().get(topic), course_guide.page(topic, lesson=False)
    if not texts or page is None:
        return None
    scenes, points = [], course_guide.points(topic)
    for section in page["sections"]:
        text = texts.get(section["index"])
        if not text:
            continue
        sentences = [s for s in re.split(r"(?<=[.?!])\s+(?=[A-Z0-9])", text) if s]
        cards, beats = [_LOWERED.sub(lambda m: m[1] + m[2].translate(_LOW), c) for c in points.get(section["index"], [])[:4]], []
        for i, s in enumerate(sentences):
            due = [k for k in range(len(cards)) if k * len(sentences) // max(1, len(cards)) == i]
            beats.append({"say": s, "do": [["part", k, f"+{.5 + .9 * n:.1f}"] for n, k in enumerate(due)], "pause": short_lessons.PAUSE if i + 1 == len(sentences) else .28})
        scene = {"title": section["title"], "stage": "talk", "setup": {"small": page["title"], "title": section["title"], "parts": cards}, "section": section["index"], "tail": .9, "beats": beats}
        short_lessons._life(scene, beats)
        scenes.append(scene)
    if not scenes:
        return None
    return {"topic": topic + ENDING, "title": page["title"], "source": "", "short": True, "scenes": scenes, "remember": [], "mistake": "", "check": {}}


def _in(course, number):
    """The topics of a chapter. Chapter 0 of a lab is the whole lab."""
    return [t for t in course_guide.topics() if course_map.inside(t, course, number)]


def _title(course, number, small=False):
    topics = _in(course, number)
    return course_map.COURSES[course] if number == 0 else topics[0]["chapter_title"] if small else course_map.chapter_name(topics[0])


def opening(course, number):
    """The lesson that opens a chapter: Packo says what it is about, and how a long lesson works."""
    topics = _in(course, number)
    if not topics or (course, number) not in OPENINGS:
        return None
    name, count = _title(course, number, True), len(topics)
    said = [s for s in re.split(r"(?<=[.?!])\s+(?=[A-Z0-9])", OPENINGS[course, number]) if s]
    beats = [{"say": s, "do": [], "pause": .3} for s in said]
    beats[0]["do"] = [["wave"], ["mood", "happy"]]
    beats += [{"say": f"There are {count} topics, and after each one there's a question for you.", "do": [["part", 0, "@topics"], ["part", 1, "@question"]], "pause": .3},
              {"say": "You can stop at any time. Next time, we go on from there.", "do": [["part", 2, "@time"]]}]
    small = course_map.CODES[course] if number == 0 else "Hands-on" if number >= course_map.HANDS_ON else f"Chapter {number}"
    scene = {"title": "", "stage": "hello", "setup": {"title": name, "small": small, "parts": [f"{count} topics", "A question after each one", "Stop at any time, and go on later"]}, "beats": beats}
    return {"topic": f"{FIRST}{course}_{number}", "title": name, "source": small, "short": True, "scenes": [scene], "remember": [], "mistake": "", "check": {}}


def closing():
    """The lesson that closes every chapter."""
    parts = ["Practise with new numbers", "Try the labs", "Ask me when something isn't clear"]
    beats = [{"say": "That was the whole chapter. Well done for staying with me!", "do": [["cheer", "@Well"], ["mood", "happy"]], "pause": .3},
             {"say": "Now practise: the app asks you questions about this chapter, with new numbers every time.", "do": [["part", 0, "@practise"]], "pause": .3},
             {"say": "In the labs, you can try things out yourself.", "do": [["part", 1, "@labs"]], "pause": .3},
             {"say": "And if something isn't clear yet, just ask me.", "do": [["part", 2, "@ask"], ["wave", "@me"]]}]
    return {"topic": LAST, "title": "The end of the chapter", "source": "", "short": True, "remember": [], "mistake": "", "check": {},
            "scenes": [{"title": "The end", "stage": "talk", "setup": {"small": "The end of the chapter", "title": "You made it!", "parts": parts}, "beats": beats}]}


def extra(name):
    """One of the lessons that only a whole chapter has: "nat_more", "chapter_networks_3" or "chapter_end"."""
    if name == LAST:
        return closing()
    first = re.fullmatch(FIRST + r"([a-z][a-z0-9_]*?)_(\d+)", name)
    return opening(first[1], int(first[2])) if first else more(name.removesuffix(ENDING)) if name.endswith(ENDING) else None


def extras():
    """The names of all of them."""
    chapters = dict.fromkeys((t["course"], t["chapter"]) for t in course_guide.topics())
    return [*(t["id"] + ENDING for t in course_guide.topics() if t["id"] in written()), *(f"{FIRST}{c}_{n}" for c, n in [*chapters, *((lab, 0) for lab in sorted(course_map.LABS))] if (c, n) in OPENINGS), LAST]


def full(topic):
    """One topic with everything: {"id", "title", "items": [{"topic", "title", "lesson", "more"}], "minutes"}, or None."""
    lesson = lesson_player.ready(topic)
    return _together("full-" + topic, lesson["title"], [topic]) if lesson else None


def chapter(course, number):
    """All topics of a chapter, one after the other, or None."""
    topics = _in(course, number)
    if not topics:
        return None
    made = _together(f"chapter-{course}-{number}", _title(course, number), _with_own(topics, course, number))
    first, last = lesson_player.ready(f"{FIRST}{course}_{number}"), lesson_player.ready(LAST)
    heard = all(i["lesson"]["voice"] for i in made["items"])
    made["first"], made["last"] = (x if x and (x["voice"] or not heard) else None for x in (first, last))
    return made


def _with_own(topics, course, number):
    """Their ids, with the lessons from the student's own slides between them (new_slides.py)."""
    import new_slides
    return new_slides.with_placed([t["id"] for t in topics], course, number)


def _together(name, title, topics):
    items = []
    for t in topics:
        lesson, rest = lesson_player.ready(t), lesson_player.ready(t + ENDING)
        if rest and not rest["voice"] and lesson["voice"]:
            rest = None                                        # (not recorded yet: the lesson alone plays with its voice)
        items.append({"topic": t, "title": lesson["title"], "lesson": lesson, "more": rest})
    return {"id": name, "title": title, "items": items, "minutes": minutes(topics)}


def minutes(topics):
    """How long these topics take, in full."""
    known, seconds = lesson_player.seconds(), 0
    for t in topics:
        seconds += known.get(t, 60) + known.get(t + ENDING, 0)
    return max(1, round(seconds / 60))


def card(course, number):
    """What the chat shows for a whole chapter, or None: {"topic", "title", "source", "minutes", "chapter"}."""
    topics = _in(course, number)
    if not topics:
        return None
    return {"topic": f"chapter-{course}-{number}", "title": _title(course, number), "source": f"{len(topics)} topics", "minutes": minutes(_with_own(topics, course, number)), "short": False, "chapter": True, "lab": number == 0}


_CHAPTER = re.compile(r"\b(?:chapter|chap|ch)\.?\s*(\d{1,2})\b|(?:شابتر|تشابتر|الفصل|فصل|الوحدة|وحدة)\s*(\d{1,2})", re.I)
_SAYS_CHAPTER = re.compile(r"\bchapters?\b|شابتر|تشابتر|الفصل|الوحدة", re.I)
_ONE_SLIDE = re.compile(r"\bslides?\b|سلايد|\b(?:question|problem|exercise|homework|figure|page|section|example)s?\s*\d|\b[PR]\d+\b", re.I)      # only a piece of it
# a chapter by its name: "the whole chapter about the transport layer"
_NAMES = [(("networks", 1), r"introduction|internet basics"), (("networks", 2), r"application layer"), (("networks", 3), r"transport layer"),
          (("networks", 4), r"data plane|network layer"), (("networks", 5), r"control plane"), (("networks", 6), r"link layer|\blans?\b"),
          (("crypto", 1), r"security concepts"), (("crypto", 2), r"number theory"), (("crypto", 3), r"classical (?:encryption|ciphers?)"),
          (("crypto", 4), r"block ciphers? and des"), (("crypto", 5), r"finite fields?"), (("crypto", 6), r"\baes\b|advanced encryption standard"),
          (("crypto", 7), r"block cipher operation|modes of operation"), (("crypto", 8), r"random (?:bit|number)s?(?: generation)?|stream ciphers?"),
          (("crypto", 9), r"public[- ]key"), (("crypto", 11), r"(?:cryptographic )?hash functions?|\bhashes\b"), (("crypto", 12), r"message authentication codes?|\bmacs? and\b|\bhmac\b"), (("crypto", 13), r"access control|(?:user )?authentication(?! codes?)|biometrics?|passwords?"),
          (("security", 10), r"key exchange|diffie"), (("security", 13), r"digital signatures?"), (("security", 15), r"key (?:management|distribution)|certificates?|\bpki\b"),
          (("security", 16), r"kerberos"), (("security", 17), r"transport[- ](?:level|layer) security|\btls\b|\bssh\b"), (("security", 19), r"e-?mail security"),
          (("security", 20), r"\bip security|\bipsec\b|\bvpns?\b"), (("security", 21), r"firewalls?|end ?point security|intrusion"),
          (("netlab", 4), r"\bwireshark\b"), (("infolab", 3), r"software security|system security"), (("infolab", 4), r"\bweb security"),
          *(((c["course"], n), rf"\b{re.escape(ch['title'])}\b") for c in courses.added() for n, ch in c["chapters"].items())]
# "the whole security lab", "everything hands-on about Wireshark"
_PRACTICAL = re.compile(r"\b(?:whole|entire|full|complete|all(?: of)?|everything)\b[^.?!\n]{0,40}\b(?:labs?|hands[- ]on|practical|tools)\b|\b(?:hands[- ]on|practical) (?:part|side)"
                        r"|(?:لاب|مختبر)[^.?!؟\n]{0,40}(?:كامل|كله)|(?:كل|كامل) (?:ال)?(?:لاب|مختبر)", re.I)
_PARTS = [*(((course, 0), name.pattern) for course, name in courses.named() if course in course_map.LABS),
          (("crypto", 40), r"crypto(?:graphy)? tools?|\bopenssl\b|\bcryptool\b"), (("netlab", 4), r"\bwireshark\b"),
          (("infolab", 0), r"\binfo(?:rmation)?[- ]?sec|\bnes ?455\b|\boverflow|\binjection|\bsoftware\b|المعلومات"),
          (("seclab", 0), r"\bsecurity\b|\bnes ?456\b|\battacks?\b|\bfirewall|سكيور|أمن"),
          (("netlab", 0), r"\bnetwork(?:s|ing)?\b|\bnes ?413\b|packet tracer|\bcisco\b|\brouters?\b|نتورك|نت ورك|شبكات")]


def asked(text, before=()):
    """The chapter that a request names as a whole: ("networks", 3), or None. "" when it means a chapter, but does
    not say which one. before: what the student asked earlier, the newest last ("a video of the whole chapter").
    A topic in the request comes first: "the NAT part of chapter 4" is not the whole chapter."""
    import topic_pack
    text = text or ""
    if _PRACTICAL.search(text) and not _SAYS_CHAPTER.search(text) and not _ONE_SLIDE.search(text):
        return next((which for which, name in _PARTS if re.search(name, text, re.I)), "")
    if not _SAYS_CHAPTER.search(text) and not _CHAPTER.search(text) or _ONE_SLIDE.search(text):
        return None
    have = list(dict.fromkeys((t["course"], t["chapter"]) for t in course_guide.topics()))
    names = [(which, name) for which, name in _NAMES if which in have]
    found = _CHAPTER.search(text)
    rest = _CHAPTER.sub(" ", text)
    named = next((which for which, name in names if re.search(name, rest, re.I)), None)
    for _, name in names:
        rest = re.sub(name, " ", rest, flags=re.I)
    for _, name in courses.named():
        rest = name.sub(" ", rest)
    rest = re.sub(r"\b(?:computer networks?|network security|information security|networks?|cryptography|crypto|security)(?: (?:course|lab(?:oratory)?))?\b", " ", rest, flags=re.I)      # the name of a course is no topic
    if topic_pack.find(rest):
        return None
    if found:                                    # a number that more courses have means networks, unless the words name another one
        number = int(found[1] or found[2])
        order = [*course_map.named(text)[:1], *([named[0]] if named else []), *course_map.named(text), *(c for c in course_map.COURSES if c not in course_map.LABS)]
        return next(((c, number) for c in order if (c, number) in have), "")
    if named:
        return named
    entry = next((e for q in reversed(before) if (e := topic_pack.find(q))), None)
    return (entry["course"], entry["chapter"]) if entry and (entry["course"], entry["chapter"]) in have else ""


def names():
    """The chapters, for a question back: ["Computer Networks: 1 Introduction", ...]"""
    return [(t["course"], t["chapter"], course_map.chapter_name(t)) for t in {(t["course"], t["chapter"]): t for t in reversed(course_guide.topics())}.values()]
