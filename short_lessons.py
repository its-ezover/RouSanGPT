"""A spoken lesson for every topic of the course guide, put together from what the topic already has.

    lesson("nat")     -> a lesson in the format of lesson_plans/live, or None

The voice says the topic's first sentences, then the captions of its animations while they move, asks one
question of the practice bank, and ends with what to remember. The mascot reacts to the words. A topic
with a lesson file of its own (lesson_plans/live/<topic>.json) uses that one instead (lesson_player.load).
"""
import random
import re

import course_guide
import guide_films
import course_map
import courses
import practice

FIT = 0.88                    # the animations stand a little smaller, so captions and mascot cover nothing
PAUSE, TAIL = 0.55, 1.0       # quiet moments after a sentence and after a scene

# The first words of a lesson, where the first sentences of the topic's text do not lead into the animations
OPENING = {
    "r13_problem": "Three users share a link of 2 Mbps. Each one sends at 1 Mbps, but only 20 percent of the time. Can that work?",
    "p8_problem": "Users share a link of 3 Mbps. Each one needs 150 kbps, but only 10 percent of the time. How many of them can we let in?",
    "multiplexing": "Picture a client and a server, and many programs run on both at the same time. How does each message find the right one?",
    "control_plane_intro": "Forwarding moves a packet from a router's input to the right output. But who fills in the table that it uses? That is the job of the control plane.",
    "dijkstra": "You have the whole map: all routers, all links, and what each link costs. How does a router find the cheapest way to everybody else?",
    "distance_vector": "What if a router does not know the whole map? Then it asks its neighbours, again and again, until everybody knows the best ways.",
    "dv_link_cost_changes": "What happens in distance vector routing when the cost of a link changes? Good news travels fast, and bad news travels slowly.",
    "intra_as_routing": "The Internet is far too big for one map, and every owner wants to decide alone. So how can routing work at all? It is cut into autonomous systems.",
    "rip_ospf": "This part is only reading, it is not in the final exam. But RIP and OSPF show two very different ways to find a route.",
    "bgp": "Inside each autonomous system, RIP or OSPF finds the routes. But who connects these systems with each other? That is BGP.",
    "network_management": "Imagine you are responsible for the network of a university, with hundreds of switches and routers. How do you notice that something breaks?",
    "channel_partitioning": "Many computers share one channel. If two send at the same time, nobody understands anything. One way out: everybody gets a fixed piece of it.",
    "taking_turns": "Fixed pieces waste the time of silent stations, and random access has collisions. Is there something in between? Yes: the stations take turns.",
    "vlans": "One big switched LAN has two problems: every broadcast reaches everybody, and everybody can listen. Can one switch behave like several?",
    "data_center_networks": "When you search on Google or watch a video, your request lands in a data center. How do a hundred thousand servers there talk to each other?",
    "security_services_mechanisms": "You want to send a contract, and be sure that nobody changes it on the way. Which tool does that?",
    "cryptography_basics": "Julius Caesar already hid his letters, and today your phone does it hundreds of times every day. Here are the words that you need for this course.",
    "fermat_euler": "Take 2 to the power 4: that is 16, and modulo 5 it is 1. Take 3 to the power 4: that is 81, and the remainder is 1 again. Is that always so?",
    "finite_fields_gf_p": "In a field, we can add, subtract, multiply and divide, and always stay inside the same set of numbers. Can we choose any size for it?",
    "cfb_ofb": "Block modes always encrypt a whole block. But when you type in a remote terminal, every single letter must go out at once. How can a block cipher do that?",
    "steganography": "A postcard from the beach: the weather is nice, the food is good. Nobody would think that it carries a secret. But it does. How?",
    "public_key_principles": "Every cipher so far used one key for both sides. But how do two strangers share a key, when everybody can listen?",
    "rsa_computation": "RSA raises a number to a power, modulo n, and the powers have hundreds of digits. How can a computer do that at all?",
    "rsa_security": "How could someone break RSA? Nobody tries all the keys, there are far too many. The best attack is to split n into its two primes.",
    "message_authentication": "Your bank gets an order from Sara: pay Omar 100 dinars. Does it really come from her? And is it still exactly what she wrote?",
    "hash_functions": "A film has four gigabytes, and its fingerprint has only 256 bits. How can something so short stand for the whole film?",
    "hash_uses": "You send a message, and its hash next to it. Is it safe now? Trudy sits in the middle, and she smiles.",
    "simple_hashes": "Can we build a hash function ourselves? Let's try it with the simplest thing that we have: XOR.",
    "hash_requirements": "There are more messages than hashes. So some messages must share one. Is that the end of the hash function?",
    "hash_attacks": "How many people do you need in a room, until two of them have the same birthday? The answer is a danger for every hash function.",
    "hash_structure": "A hash function can take a whole film. But inside, there's only one small function, and it does the same thing again and again.",
    "sha512_blocks": "Let's look inside a real hash function: SHA-512. First, your message has to fit into blocks of 1024 bits, and it almost never does.",
    "sha512_round": "One round of SHA-512 looks terrible in the book. But most of it is only moving things around. Look.",
    "authentication_factors": "Who are you? And what may you do? These are two different questions, and a computer has to ask both of them.",
    "password_choice": "A password with 8 characters could be as strong as a real key. So why are they cracked every day?",
    "user_authentication": "The server has to check your password. But it shouldn't know it. How can that work?",
    "password_cracking": "A thief has a file with 1024 hashed passwords. How long does she need? Let's calculate it.",
    "biometrics": "You can forget a password, but you never forget your finger. Is that the perfect key?",
    "biometric_examples": "No two pictures of your eye are the same. So how can a computer know that it's really you?",
    "second_factor": "Trudy has recorded your login. Tomorrow, she plays it again. How do we make her recording worthless?",
    "access_control": "Now the computer knows who you are. The next question is: what may you do?",
    "mac_security": "How could an attacker break a MAC? He can guess the key, or he can guess the tag. He takes the easier way, of course.",
    "hmac": "Hash functions are fast, and every programming language has them. But a hash has no key. How do we get one into it?",
    "cmac": "In cipher block chaining, the last block depends on all the blocks before it. So can we simply use this last block as a tag?",
    "authenticated_encryption": "Most messages need both: nobody may read them, and nobody may change them. How do we do both in one step?",
    "packet_tracer_start": "You want to build a network, but you don't have any routers or switches. With Packet Tracer, you build it on the screen.",
    "packet_tracer_faults": "Somebody gives you a finished network, and it doesn't work. Where do you begin?",
    "wireshark_start": "Your computer sends hundreds of packets every minute. What if you could look into every single one of them? That's what Wireshark does.",
    "wireshark_filters": "In one minute, your computer sends thousands of packets. You want to see ten of them. How do you find them?",
    "wireshark_web": "You type a name, press Enter, and a page appears. What happens in between? Wireshark shows you every single packet.",
    "wireshark_tcp": "Everything you've learned about TCP is in your own packets: the handshake, the numbers, and the losses. How do you find it?",
    "wireshark_lan": "How does your computer get its address, and how does it find the router? In Wireshark, you can watch it happen.",
    "network_commands": "Something is wrong with the network, and you only have a black window with a cursor. Four commands tell you almost everything.",
    "linux_basics": "The security lab runs on Linux, and you work in the terminal. Don't be afraid of it: about fifteen commands are enough.",
    "lab_addressing": "You have a picture with two routers and two PCs. How many networks are there, and who gets which address? Ten minutes on paper save you an hour later.",
    "cisco_shortcuts": "Nobody knows all the commands of a router by heart. You don't have to, because the router helps you, if you know how to ask.",
    "packet_tracer_stp": "Two switches, and a second cable between them, just to be safe. A minute later, the whole network stands still. What happened?",
    "network_cables": "You have three grey cables with the same plug at both ends. They look the same, but only one of them works here. Which one?",
    "switch_ports": "Two people talk on one phone line. If both speak at the same time, nobody understands a word. A switch can do better. How?",
    "lab_ip_addresses": "Your table says 192.168.32.255 for a PC. Is that allowed? In one network it isn't, and in another one it is.",
    "router_inside": "You configure a router for an hour, somebody pulls the plug, and everything is gone. Where was your work, and where should it have been?",
    "routing_table": "D 10.1.1.0/24, then two numbers in brackets, then via. One line of a routing table tells you five things. Can you read them all?",
    "static_route_kinds": "You can end a static route with an address, with a port, or with both. All three work in the lab. So why are there three?",
    "rip_details": "Three routers wake up at the same time, and each one knows only its own cables. One minute later, all of them know everything. How?",
    "ospf_details": "Imagine two hikers. One follows the signs at every corner. The other one has a map. Which one is OSPF?",
    "ftp_rights": "You can log in to the server, you see the file, but you can't upload your own. The network is fine. So what's wrong?",
    "trunk_rules": "Every PC is in the right VLAN, every address is right, and still two PCs of the same VLAN can't ping each other. The mistake is on one single cable.",
    "dhcp_details": "Your PC has no address, and it doesn't know anybody here. How does it ask for one?",
    "nat_names": "Your PC says: I'm 192.168.10.10. The web server says: no, you're 209.165.200.226. Who is right?",
    "nat_lab": "The server has the address 192.168.10.254, and the whole world wants to visit it. But no router in the world knows the way to 192.168. What now?",
    "acl_wildcards": "0.0.0.255 looks like a mask that somebody has written backwards. It isn't a mistake. It's a question to every single bit.",
    "acl_standard": "One laptop must not reach the server, and everybody else may. Two lines are enough. But where do you hang them, and what if you need a third one?",
    "ipv6_kinds": "fe80, 2001, fd00, ff02. Four beginnings, and each one tells you at once what the address may do. Do you know them?",
    "ipv6_ospf": "In OSPF for IPv6, there's no network command any more. So how does the router know which ports take part?",
    "packet_tracer_acl": "Your networks can finally talk to each other. But should everybody reach everything? A router can have a list at its door.",
    "wireshark_measure": "In your report, it isn't enough to say that the download was fast. How long did it take, and how fast was it really? Wireshark knows.",
    "gns3_mikrotik": "Not every router in the world comes from Cisco. What if you sit in front of another one? You'll be surprised how much you know already.",
    "lab_exam_plan": "You have a picture, a list of tasks, and thirty minutes. You know all the commands. So why do so many people run out of time?",
    "lab_report": "You did the whole exercise, everything worked, and you only got half of the points. What was missing in your report?",
    "random_keys": "AES is so strong that nobody can break it. So why do attackers still read encrypted files? Because they can guess the key.",
    "env_variables": "Every program in Linux gets a pocket full of small notes when it starts. Who writes them? And what if it's the wrong person?",
    "stack_frame": "A text that is too long can change where a program goes next. To understand why, you must know what lies next to what in memory.",
    "stack_protections": "In the lecture, a buffer overflow looks easy. On your own computer, nothing happens. Who is stopping it?",
    "csrf_lab": "You're logged in at your bank, and you look at funny pictures in another tab. Suddenly, money is gone. And you never clicked on anything.",
    "openssl_modes": "The same cipher and the same key, but different modes. What happens to your file when a single byte breaks on the way?",
    "openssl_hash": "You've downloaded a big file. Did every single byte arrive? One short command tells you.",
    "openssl_aes": "How do you lock a file, so that nobody can read it without the password? One command is enough.",
    "openssl_rsa": "How do you sign a letter, so that everybody can check it, and nobody can fake it? You need two keys.",
    "cryptool_practice": "How long does it take to break the cipher of Julius Caesar? With the right trick, one minute.",
    "gpg_practice": "How do you send a letter that only Sara can read? And how can she be sure that it's from you? GPG does both.",
    "python_crypto": "How much work is it to encrypt a message in Python, and to do it right? Only a few lines.",
    **courses.topic_words("hello"),
}
_WORRIED = re.compile(r"\b(lost|loses?|collisions?|collide|attack(?:er|s|ed)?|broken|breaks?|fails?|failed|wrong|thrown away|dropped|steals?|stolen|too (?:big|late|fast|much|long|weak|small)|never arrives|errors?|overflow|congested|danger(?:ous)?|weak)\b", re.I)
_HAPPY = re.compile(r"\b(works?|safe|solved|faster|exactly|for free|at once|easy|simple|finished|arrived|correct|that is all|now it fits)\b", re.I)


def _plain(text):
    return re.sub(r"\s+", " ", re.sub(r"\*\*|`", "", str(text or ""))).strip()


def _spoken(caption):
    """A caption as a sentence: "Host A → Host B: SYN" is said "Host A to Host B: SYN"."""
    return _plain(caption).replace(" → ", " to ").replace(" ← ", " from ")


def _bare(word):
    return re.sub(r"[\W_]+", "", word.lower())


def _things(scene):
    """What the mascot can point at in a scene: {the word in a caption: its name on the stage}."""
    setup, found = scene.get("setup") or {}, {}
    if scene["stage"] == "network":
        named = [(n["id"], n.get("label") or n["id"]) for n in setup.get("nodes", []) if not n.get("hidden")]
    elif scene["stage"] == "timeline":
        named = [(h[1], h[1]) for h in setup.get("hosts", [])]
    elif scene["stage"] == "bus":
        named = [(s[0], s[0]) for s in setup.get("stations", [])]
    else:
        return {}
    for name, label in named:
        words = [_bare(w) for w in str(label).split() if _bare(w)]
        if words:
            found.setdefault(words[-1], []).append(name)
    return {word: names[0] for word, names in found.items() if len(names) == 1 and (len(word) > 1 or scene["stage"] == "bus")}


def _named(text, things):
    """[(name on the stage, "@word#2")] for the words of a caption that name a thing on the stage. "A" is also
    a small word: it only counts when it is written large and does not begin a sentence."""
    out, before, begins = [], [], True
    for written in text.split():
        word, bare = written.strip(".,:;!?\"'()"), _bare(written)
        before.append(bare)
        if bare in things and (len(bare) > 1 or word.isupper() and not (begins and word == "A")):
            out.append((things[bare], f"@{word}#{before.count(bare)}"))
        begins = written[-1] in ".?!"
    return out


def _life(scene, beats):
    """The mascot's part in a scene: moods that fit the words, and pointing at what is named."""
    things, mood, last = _things(scene), "calm", None
    for beat in beats:
        text, extra = beat["say"], []
        if "?" in text:
            sentences = re.split(r"(?<=[.?!])\s+", text)
            asked = next(k for k, s in enumerate(sentences) if "?" in s)
            if asked:                                                        # it begins to think when the question begins
                first = sentences[asked].split()[0].strip("\"'(")
                nth = sum(_bare(w) == _bare(first) for s in sentences[:asked] for w in s.split()) + 1
                extra += [*([["mood", "calm"]] if mood != "calm" else []), ["think", f"@{first}#{nth}"]]
            else:
                extra.append(["think"])
            mood = "thinking"
        else:
            now = "worried" if _WORRIED.search(text) else "happy" if _HAPPY.search(text) else "surprised" if "!" in text else "calm"
            if now != mood:
                extra.append(["mood", now])
                mood = now
        hit = next((n for n in _named(text, things) if n[0] != last), None)
        if hit and not any(a[0] == "point" for a in beat["do"]):
            extra.append(["point", hit[0], 2.0, hit[1]])
            last = hit[0]
        beat["do"] = extra + beat["do"]
    return beats


def _question(topic):
    """One written question of the topic, ready to click, or None."""
    bank = practice.bank().get(topic)
    if not bank:
        return None
    q = bank[0]
    choices = [{"text": _plain(t), "why": _plain(w)} for t, w in [q["right"], *q["wrong"][:3]]]
    right = choices[0]
    random.Random(topic).shuffle(choices)
    return {"say": _plain(q["q"]), "do": [["think"]], "question": {"choices": choices, "answer": choices.index(right)}}


def _hello(page, scenes):
    """The first scene: the mascot, large, says the first sentences of the topic. Beside it the question they ask,
    and the parts of the lesson."""
    parts = list(dict.fromkeys(s["title"] for s in scenes))
    parts = parts if len(parts) <= 5 else [*parts[:4], f"and {len(parts) - 4} more"]
    words, do = page.get("opening") or OPENING.get(page["id"]) or _plain(page["intro"]) or f"Let's look at {page['title']}.", [["wave"], ["mood", "happy"]]
    sentences = re.split(r"(?<=[.?!])\s+", words)
    asked = next((k for k, s in enumerate(sentences) if s.endswith("?")), None)
    if asked is not None:
        first = sentences[asked].split()[0].strip("\"'(")
        nth = sum(_bare(w) == _bare(first) for s in sentences[:asked] for w in s.split()) + 1
        short = asked and len(sentences[asked].split()) < 8                       # "Where does it come from?" needs the sentence before it
        do += [["question", (sentences[asked - 1] + " " if short else "") + sentences[asked], f"@{first}#{nth}"], ["think", f"@{first}#{nth}"]]
    parts = parts if len(parts) > 1 else []
    do += [["part", k, f"+{1.4 + .9 * k:.1f}"] for k in range(len(parts))]
    if asked is None and parts:
        do.append(["point", "parts", 2.4, "+1.6"])
    return {"title": "", "stage": "hello", "setup": {"title": page["title"], "parts": parts}, "beats": [{"say": words, "do": do, "pause": .6}]}


def _source(page):
    seen = sorted({(s["chapter"], s["slide"]) for x in page["sections"] for s in x["slides"]})
    if seen:
        first, last = seen[0], seen[-1]
        return f"Chapter {first[0]}, slide {first[1]}" if first == last else f"Chapter {first[0]}, slides {first[1]}-{last[1]}"
    if page.get("own"):
        return "Made by AI on request"
    if not course_map.from_book(page["course"], page["chapter"]):
        return page["place"] or page["chapter_title"]
    return f"Textbook, section {page['section']}" if page["section"] else page["chapter_title"]


def lesson(topic):
    entry = course_map.by_id(topic)
    page = course_guide.page(topic, lesson=False) if entry else None
    return compose(page, _question(topic)) if page else None


def _drawn(section, scenes):
    """The animation of a section as scenes of a lesson, behind the ones that are there."""
    for scene in (section["film"] or {"scenes": []})["scenes"]:
        if not scene.get("beats") or scene.get("continues") and not scenes:
            continue
        beats = [{"say": _spoken(b.get("say")), "do": [list(a) for a in b.get("do", [])], "pause": PAUSE} for b in scene["beats"] if b.get("say")]
        made = {"title": scene.get("title") or section["title"], "stage": scene["stage"], "setup": scene.get("setup") or {}, "section": section["index"], "fit": FIT, "tail": TAIL, "beats": beats}
        if scene.get("continues"):
            made["continues"] = True
        _life(made, beats)
        scenes.append(made)


def woven(lesson):
    """A lesson with a file of its own, and between its scenes the animations of the sections that it doesn't tell.
    (`# topic/3 live 1` in lesson_plans/films says that scene 1 of the file belongs to section 3.)"""
    films, page = guide_films.written().get(lesson["topic"], {}), course_guide.page(lesson["topic"], lesson=False)
    old, scenes, done = lesson["scenes"], [], 0
    for section in page["sections"] if page else []:
        film = films.get(str(section["index"])) or {}
        if "live" in film:
            last = max(done, film["live"][2] + 1)
            scenes += [{**s, "section": section["index"]} for s in old[done:last]]
            done = last
        elif film:
            _drawn(section, scenes)
    return {**lesson, "scenes": scenes + old[done:]}


def compose(page, question=None):
    """A lesson from a page of the guide: its first sentences, its animations, a question, and what to remember.
    (Also for the lessons that the AI writes on request: own_lessons.py.)"""
    scenes = []
    for section in page["sections"]:
        _drawn(section, scenes)
    if not scenes:
        return None
    if question:
        scenes[-1]["beats"].append(question)
    scenes.insert(0, _hello(page, scenes))
    keep = [_plain(r) for r in page["remember"]][:4]
    if keep:
        beats = [{"say": r if r[-1] in ".?!" else r + ".", "do": [["keep", r.rstrip(".")]], "pause": .4} for r in keep]
        first = beats[0]["say"]                                                             # a name stays large: "Bellman-Ford at every node"
        joined = ":" not in first and re.match(r"[A-Z][a-z]+(?:\s|$)", first)
        beats[0]["say"] = "Remember: " + first[0].lower() + first[1:] if joined else "Remember. " + first
        beats[0]["do"].insert(0, ["mood", "proud"])
        beats[-1]["do"].append(["cheer", "@end"])
        scenes.append({"title": "Remember", "stage": scenes[-1]["stage"], "continues": True, "fit": FIT, "beats": beats})
    check = page["question"] or {"question": "What did you learn about " + page["title"] + "?", "answer": "; ".join(keep)}
    return {"topic": page["id"], "title": page["title"], "source": _source(page), "short": True, "scenes": scenes, "remember": keep, "mistake": page["mistake"],
            "check": {"question": _plain(check["question"]), "answer": _plain(check["answer"])}}
