import bisect
import contextvars
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import textwrap
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed, wait
from pathlib import Path
from typing import Literal

from google.genai import types
from PIL import Image, ImageChops, ImageDraw, ImageFont
from pydantic import BaseModel, ConfigDict

import animation_tools
import binaries
import cancel
import course_sequences
import diagram_tools
import explainers
import looks
import mascot
import rich_text as rich
import gemini_client
import gemini_models
import knowledge
import providers
import settings
import slide_images
import slide_lines
import tts
import video_beats
import video_cards
import video_fx
import video_rules
import visual_kit
from quiz import _course_excerpts   # finds course material (slides and books only)

client = gemini_client.LazyClient(timeout_ms=90000)   # uses the key from Settings or .env
# short answers (one scene's beats): a model that has not answered by then is stuck or
# overloaded, and the next model is tried at once instead of waiting a minute or more
fast_client = gemini_client.LazyClient(timeout_ms=40000)
VOICES = ["en-US-AvaMultilingualNeural", "en-US-AriaNeural"]   # tried in this order
VOICE_RATE = "-10%"    # slower, like a patient teacher (students found -5% too fast for the maths)
W, H = 1280, 720

# Where progress messages go while a video is made ("Scene 2 of 5 ready"). The chat sets
# it for the tools Gemini calls (agent.py), so the page shows how far the video is.
STATUS = contextvars.ContextVar("video_status", default=None)
# The student's own message (set by agent.py): the script follows what it asks for, not
# only the short topic Gemini passes to create_video (its details were lost before).
REQUEST = contextvars.ContextVar("video_request", default="")
LESSON = contextvars.ContextVar("video_lesson", default="")   # the tutor's last explanation in the chat
# plans made or changed while answering the student's current message: the student has
# not seen them yet, so they are not made into a video in the same answer
NEW_PLANS = contextvars.ContextVar("new_plans", default=None)


def _say(on_status, message, quiet=False):
    """Print a progress message and pass it on (a failing page never stops the video)."""
    if not quiet:
        print(f"  ({message})", flush=True)
    if on_status:
        try:
            on_status(message)
        except Exception:
            pass


# ---------- 1. The script ----------

class Beat(BaseModel):
    """One narration sentence and the one thing on screen that goes with it (plan C2)."""
    sentence: str
    step: int                          # the step of the picture it shows, or -1
    mood: str                          # the mascot's mood (video_beats.MOODS)
    point_at: str                      # an anchor to point at, or ""
    on_word: str                       # the word at which the pointer appears, or ""
    effect: str                        # how it is shown (video_beats.EFFECTS), or ""
    board: str = ""                    # a short note written on the board while it is said, or ""


class BeatAnswer(BaseModel):
    """A beat as Gemini writes it (every field asked for: no defaults in an answer schema).
    A Beat is accepted too (its fields are read)."""
    model_config = ConfigDict(from_attributes=True)
    sentence: str
    step: int
    mood: str
    point_at: str
    on_word: str
    effect: str
    board: str


class SceneDraft(BaseModel):
    """A scene as Gemini first writes it (without beats)."""
    title: str
    bullets: list[str]
    narration: str
    diagram_type: Literal[
        "none", "explainer", "anim_explainer", "sequence", "packet_header", "topology", "flowchart",
        "anim_message_exchange", "anim_packet_flow", "anim_sliding_window", "anim_dijkstra", "course_slide",
    ]
    explainer_kind: str                # "explainer" and "anim_explainer"
    explainer_inputs: list[str]        # "explainer" and "anim_explainer"
    sequence_participants: list[str]   # "sequence" and "anim_message_exchange"
    sequence_messages: list[str]       # "sequence" and "anim_message_exchange"
    header_fields: list[str]           # "packet_header"
    topology_dot: str                  # "topology" and "flowchart"
    flow_nodes: list[str]              # "anim_packet_flow"
    flow_packets: int                  # "anim_packet_flow"
    window_total: int                  # "anim_sliding_window"
    window_size: int                   # "anim_sliding_window"
    graph_edges: list[str]             # "anim_dijkstra"
    graph_source: str                  # "anim_dijkstra"
    slide_file: str                    # "course_slide": a lecture file of the course
    slide_number: int                  # "course_slide"
    slide_zoom: list[float]            # "course_slide": [] or [left, top, right, bottom], 0 to 1


class Scene(SceneDraft):
    beats: list[Beat] = []             # the narration as beats (empty: as before)
    step_frames: list[int] = []        # the animation step where each step of the beats starts
    fast_frames: list[int] = []        # animation steps shown quickly without words, before the result
    fast_steps: list[str] = []         # and their captions


class StoryboardDraft(BaseModel):
    video_title: str
    scenes: list[SceneDraft]
    think_question: str                # plan E2: "Pause and think" at the end
    think_answer: str
    predict_question: str              # a worked example: the student guesses its result first ("" if none)
    predict_answer: str
    predict_before: int                # the scene (from 1) whose result it asks about; 0: none


class Storyboard(BaseModel):
    video_title: str
    scenes: list[Scene]
    think_question: str = ""           # "" (and in scripts from before): no question card
    think_answer: str = ""
    predict_question: str = ""         # "Predict": asked before scene predict_before, with a 3-2-1 countdown
    predict_answer: str = ""
    predict_before: int = 0
    detail: str = ""                   # quick, normal or detailed ("": the one in Settings)
    chapter: str = ""                  # a whole-chapter video: "Networks chapter 4: ..." (its own pace)
    sections: list[str] = []           # a chapter video: what each scene after the first covers
    length: str = ""                   # fit or full (no word limit); "": fit
    topics: list[str] = []             # a chapter video: every topic of the chapter (all parts), as in sections
    pictures: list[str] = []           # a chapter video: the picture each scene after the first must have
    part: int = 0                      # a chapter series: this part's number, and how many there are
    parts: int = 0
    next_part: str = ""                # a chapter series: "Part 2 covers: ...", said at the end of the summary
    glossary: list[str] = []           # "scene<TAB>term<TAB>explanation": a term explained where first used (kept)
    must_lines: list[str] = []         # "sub-topic<TAB>pattern<TAB>sentence": what a must-cover scene says (kept)
    lesson_plan: str = ""              # the topic of the lesson plan it follows (lesson_plans.py), or ""


def course_slides(topic, limit=8):
    """[(file, slide number, its first words)]: lecture slides about the topic that can
    be shown in a video (plan step E1)."""
    try:
        found = knowledge.search(topic, [("slides", knowledge.SOURCES.get("slides", []), limit)])
    except Exception as e:
        print(f"  (no lecture slides for the video: {str(e)[:80]})")
        return []
    slides = []
    import topic_scope
    about = f"{topic} {REQUEST.get() or ''}"
    for _, text, meta in found:
        match = re.fullmatch(r"(?:slide|page) (\d+)", str(meta.get("location", "")))
        name = str(meta.get("source", ""))
        if match and Path(name).suffix.lower() in slide_images.PICTURED and not knowledge.is_toc(text) \
                and not re.search(r"\bNEXT\b|\d\.\d\s+\w+\s+\d\.\d", text[:60]):   # no contents slides
            slides.append((name, int(match.group(1)), " ".join(text.split())[:90]))
    try:                                      # the topic's own section first (topic_scope), all of it
        have = {(name, n) for name, n, _ in slides}
        slides = [(name, n, topic_scope.slide_title(name, n)) for name, n in sorted(topic_scope.section_slides(about)
                                                                                    or ()) if (name, n) not in have] + slides
        slides.sort(key=lambda x: not topic_scope.in_section(about, x[0], x[1]))
    except Exception as e:
        print(f"  (slides not sorted by section: {str(e)[:80]})", flush=True)
    return slides[:max(limit, sum(1 for name, n, _ in slides if topic_scope.in_section(about, name, n)))]


def _slide_words(name, number, words, most=260):
    """What a listed slide says: its own text lines when they are known (so the slide
    with the scene's numbers is chosen), else its first words."""
    try:
        found = slide_lines.lines(name, number, read_pictures=False)
    except Exception:
        found = []
    text = " | ".join(line["text"] for line in found) if found else words
    return text[:most] + (" ..." if len(text) > most else "")


def _slides_text(slides, topic=""):
    if not slides:
        return '- "course_slide": not available for this topic (never use it).'
    import topic_scope
    about = f"{topic} {REQUEST.get() or ''}" if topic else ""
    elsewhere = {(name, n) for name, n, _ in slides if about and not topic_scope.in_section(about, name, n)}
    listed = "\n".join(f'    slide_file "{name}", slide_number {n}: {_slide_words(name, n, words)}'
                        + (" [ANOTHER SECTION]" if (name, n) in elsewhere else "")
                        for name, n, words in slides)
    if elsewhere:
        listed += ("\n  A slide marked [ANOTHER SECTION] only MENTIONS the topic: use at most ONE of them in the "
                   "whole video, and only for a scene about exactly what that slide shows. Prefer the others.")
    return f"""- "course_slide": a real slide of the student's own lecture, shown in the video.
  Students recognise their slides, so when one of the slides below is a figure or
  a table about a scene, show it in that scene (never the first or the last scene;
  each slide once) and let the narration walk through its lines: the video zooms in on
  each line as it is explained. Choose the slide whose text has the scene's numbers,
  and say only numbers written on it. When a slide below teaches a part of the topic
  that no other scene covers (a follow-up idea, such as how a cache checks that its copy
  is still fresh), give it a scene of its own. slide_file and slide_number must be one
  of these:
{listed}
  slide_zoom is [] (the whole slide: the video zooms in on each line by itself)."""


# ---------- 1b. A whole chapter ----------
# "Explain chapter 4": the chapter's section headings come from the course materials
# (its slide titles, or its notes' headings), Gemini groups them into main sections,
# and the video has one scene per main section, between a short intro and a summary.

CHAPTER_SECTIONS = 6          # main sections in one video: with the intro and the summary, 8 scenes


def _sections_most():
    """Main sections one chapter video holds: CHAPTER_SECTIONS, or every one in Full details."""
    return 10 ** 6 if _scale["full"] else CHAPTER_SECTIONS
CHAPTER_WORDS = (80, 110)     # what each scene says: about 30 to 45 seconds (the whole video about 5 minutes)
CHAPTER_DETAIL = "quick"      # one short sentence per step, unless the student asked for more


class ChapterSections(BaseModel):
    subjects: list[str]                # the chapter's main subjects, in order
    heading_subject: list[int]         # for each heading (in order): the number of its subject, from 1


_WHOLE = {"chapter", "chap", "ch", "whole", "entire", "all", "full", "everything", "summary", "summarize",
          "summarise", "overview", "course", "part", "series", "lecture", "lectures", "slides", "cover", "teach",
          "go", "through", "over", "this", "that", "our", "video", "videos", "material", "notes", "explain",
          "the", "of", "about", "me", "please", "make", "a", "an", "in", "on", "and", "to"}
_COURSE_WORDS = {"networks", "network", "networking", "computer", "crypto", "cryptography", "security"}
_SECTIONS_CACHE = {}


def _content_words(text):
    return [w for w in (re.sub(r"(?:ies)$", "y", re.sub(r"(?<=[a-z]{3})s$", "", w))
                        for w in re.findall(r"[a-z0-9]+", str(text).lower()))
            if w not in _WHOLE and not w.isdigit() and len(w) > 1]


def _group_fallback(headings, groups):
    """Headings in `groups` runs of about the same size, in order (when Gemini cannot)."""
    size = -(-len(headings) // max(1, groups))
    return [{"title": run[0][:60], "headings": run} for run in
            (headings[k:k + size] for k in range(0, len(headings), size))]


MOST_HEADINGS = 6             # a main section with more is too much for one scene: it is split


def _split_big(section):
    """A section with too many headings, as two: cut where the two parts share the fewest
    words (the second part is named after its first heading)."""
    heads = section["headings"]
    if len(heads) <= MOST_HEADINGS:
        return [section]
    words = [set(_content_words(h)) for h in heads]

    def shared(k):
        return len(set().union(*words[:k]) & set().union(*words[k:]))
    cut = min(range(2, len(heads) - 1), key=lambda k: (shared(k), abs(len(heads) / 2 - k)))
    second = re.sub(r"\s*\([^)]*\)|:.*$", "", heads[cut]).strip()[:60] or heads[cut][:60]
    return _split_big({"title": section["title"], "headings": heads[:cut]}) + \
        _split_big({"title": second, "headings": heads[cut:]})


def _fewer(sections, limit=None):
    """More main sections than one video holds: neighbours about the same thing (their
    titles share a word, or the same picture fits both) are joined while there are too
    many, the smallest pair first. What is left over makes a series."""
    limit = _sections_most() if limit is None else limit
    sections = [dict(s) for s in sections]
    while len(sections) > limit:
        pairs = []
        counts = {}
        for sec in sections:
            for w in set(_content_words(sec["title"])):
                counts[w] = counts.get(w, 0) + 1
        common = {w for w, n in counts.items() if n >= 3}     # "IP" in most titles says nothing

        def named_by(sec):
            return set(_content_words(sec["title"])) - common
        for k in range(len(sections) - 1):
            a, b = sections[k], sections[k + 1]
            size = len(a["headings"]) + len(b["headings"])
            named = bool(named_by(a) & named_by(b))
            drawn = bool(set(_pictures_for(a)) & set(_pictures_for(b)))
            if (named or drawn) and size <= MOST_HEADINGS + 1:
                pairs.append((not (named and drawn), not drawn, size, k))   # both alike first, then the same picture
        if not pairs:
            break
        k = min(pairs)[-1]
        a, b = sections[k], sections.pop(k + 1)
        title = a["title"] if set(_content_words(b["title"])) <= set(_content_words(a["title"])) else \
            f'{a["title"]} and {b["title"] if b["title"][1:2].isupper() else b["title"][0].lower() + b["title"][1:]}'
        sections[k] = {"title": title[:80], "headings": a["headings"] + b["headings"]}
    return sections


def chapter_sections(chapter):
    """The chapter's main sections, in order: [{"title", "headings"}]. Gemini groups the
    headings (a topic with its details, examples and calculations); the answer is kept."""
    key = (chapter["file"], tuple(chapter["headings"]))
    if key in _SECTIONS_CACHE:
        return _SECTIONS_CACHE[key]
    heads = chapter["headings"]
    listed = "\n".join(f"{k}. {h}" for k, h in enumerate(heads, start=1))
    prompt = f"""These are the {len(heads)} section headings of {chapter['course']} chapter {chapter['chapter']}
"{chapter['title']}", in the order of the lecture:
{listed}

A video gives each MAIN SUBJECT of this chapter one scene of about 40 seconds.
1. subjects: the chapter's main subjects, in the order they come, usually 5 to 7.
   Each is ONE subject a teacher explains in about 40 seconds, named as a student
   would (at most 7 words, for example "Router architecture" or "IPv4 addressing:
   subnets, CIDR, DHCP, NAT"). Two subjects that each have their own name are two
   subjects (for example "forwarding versus routing" and "the parts of a router", or
   "IPv6" and "SDN"). Never two subjects about the same thing. A subject has at most
   5 headings: more is too much for 40 seconds, so it is two subjects.
2. heading_subject: for EACH of the {len(heads)} headings, in order, the number (from 1)
   of the subject it belongs to. A heading that is a detail, an example, a
   calculation or a side note of a subject gets that subject's number."""
    sections = []
    for _ in range(2):
        answer = _ask_json(prompt, ChapterSections, "chapter sections")
        if not answer or len(answer.heading_subject) != len(heads) or not answer.subjects:
            continue
        groups = {}
        for h, k in zip(heads, answer.heading_subject):
            k = k if 1 <= k <= len(answer.subjects) else (max(groups) if groups else 1)
            groups.setdefault(k, []).append(h)
        sections = [{"title": " ".join(answer.subjects[k - 1].split())[:70], "headings": groups[k]}
                    for k in sorted(groups, key=lambda k: heads.index(groups[k][0]))]
        if len(sections) >= 2:
            sections = _fewer([part for sec in sections for part in _split_big(sec)])
            break
    if not sections:                          # Gemini could not: runs of headings (not kept, asked again next time)
        return _group_fallback(heads, min(_sections_most(), max(3, len(heads) // 3)))
    _SECTIONS_CACHE[key] = sections
    return sections


_PART_ASKED = re.compile(r"\bpart\s*(\d+)\b|\b(second|third|fourth|next)\s+part\b", re.I)


def _pictures_in(text):
    """The pictures a heading (or a label in its notes) names, the most specific first:
    "packet_header:IPv4", "sequence:dhcp", "explainer:nat"."""
    found = []
    if re.search(r"datagram format|segment (?:format|structure)|header format|\bheader\b", text, re.I):
        protocol = ("IPv6" if re.search(r"ipv6", text, re.I) else "TCP" if re.search(r"\btcp\b", text, re.I) else
                    "UDP" if re.search(r"\budp\b", text, re.I) else
                    "IPv4" if re.search(r"\bip(?:v4)?\b|datagram", text, re.I) else "")
        if protocol:
            found.append(f"packet_header:{protocol}")
    found += [f"sequence:{name}" for name, (words, *_rest) in SEQUENCES.items() if re.search(words, text, re.I)]
    found += [f"explainer:{kind}" for kind, words in video_rules.DRAWS.items() if re.search(words, text, re.I)]
    if any(p in found for p in ("sequence:arp", "sequence:dhcp")):     # an address's protocol, not the address
        found = [p for p in found if p != "explainer:ip_address"] + \
            (["explainer:ip_address"] if "explainer:ip_address" in found and "sequence:arp" not in found else [])
    return found


def _pictures_for(section):
    """The pictures that fit a section, from what its headings name."""
    text = section["title"] + " | " + " | ".join(section["headings"])
    return [("explainer_kind " + p.split(":", 1)[1]) if p.startswith("explainer:") else p.split(":")[0]
            for p in _pictures_in(text)]


# message exchanges a chapter's headings name: {name: (heading words, title, participants,
# messages, what Gemini is told)}
SEQUENCES = {}
_DHCP = (["Arriving client", "DHCP server"],
         ["Arriving client -> DHCP server: DHCP discover (broadcast: is there a DHCP server out there?)",
          "DHCP server -> Arriving client: DHCP offer (you can use IP address 223.1.2.4)",
          "Arriving client -> DHCP server: DHCP request (I take IP address 223.1.2.4)",
          "DHCP server -> Arriving client: DHCP ACK (223.1.2.4 is yours, for a lease time)"])
SEQUENCES["dhcp"] = (r"\bdhcp\b", "DHCP: how a host gets an IP address", *_DHCP,
                     "the arriving client and the DHCP server exchange DHCP discover, offer, request and ACK")
SEQUENCES["arp"] = (r"\barp\b|address resolution", "ARP: finding the MAC address of an IP address",
                    *video_rules.ARP_EXCHANGE, "host A broadcasts an ARP request to FF-FF-FF-FF-FF-FF (who has "
                    "this IP address?) and host B answers with a unicast ARP reply (its MAC address)")
SEQUENCES["dns"] = (r"dns name resolution|iterated|recursive quer", "DNS: resolving a name step by step",
                    ["cis.poly.edu", "Local DNS", "Root DNS", "TLD DNS", "Authoritative DNS"],
                    ["cis.poly.edu -> Local DNS: where is gaia.cs.umass.edu?",
                     "Local DNS -> Root DNS: where is gaia.cs.umass.edu?",
                     "Root DNS -> Local DNS: ask the .edu TLD server",
                     "Local DNS -> TLD DNS: where is gaia.cs.umass.edu?",
                     "TLD DNS -> Local DNS: ask dns.umass.edu",
                     "Local DNS -> Authoritative DNS: where is gaia.cs.umass.edu?",
                     "Authoritative DNS -> Local DNS: 128.119.245.12",
                     "Local DNS -> cis.poly.edu: 128.119.245.12"],
                    "an iterated DNS query: host cis.poly.edu asks its local DNS server for gaia.cs.umass.edu, and the "
                    "local server asks the root, the TLD and the authoritative server in turn, each answering")
SEQUENCES["handshake"] = (r"3.way handshake|three.way handshake|connection management",
                          "TCP connection setup: the 3-way handshake", ["Client", "Server"],
                          ["Client -> Server: SYN (seq = x)", "Server -> Client: SYNACK (seq = y, ACK = x + 1)",
                           "Client -> Server: ACK (ACK = y + 1), may carry data"],
                          "the client and the server exchange SYN, SYNACK and ACK to open a TCP connection")
# (the exchanges below are drawn when a lesson plan names them; their words are narrow on purpose,
# so a chapter heading never picks them for a video the AI plans)
SEQUENCES["smtp"] = (r"\bsmtp dialogue\b", "SMTP: the greeting and the addresses",
                     ["crepes.fr", "hamburger.edu"],
                     ["hamburger.edu -> crepes.fr: 220 hamburger.edu",
                      "crepes.fr -> hamburger.edu: HELO crepes.fr",
                      "hamburger.edu -> crepes.fr: 250 Hello crepes.fr, pleased to meet you",
                      "crepes.fr -> hamburger.edu: MAIL FROM: <alice@crepes.fr>",
                      "hamburger.edu -> crepes.fr: 250 alice@crepes.fr ... Sender ok",
                      "crepes.fr -> hamburger.edu: RCPT TO: <bob@hamburger.edu>",
                      "hamburger.edu -> crepes.fr: 250 bob@hamburger.edu ... Recipient ok"],
                     "the SMTP client crepes.fr and the SMTP server hamburger.edu: 220, HELO, MAIL FROM and RCPT TO, "
                     "each answered with 250")
SEQUENCES["smtp_data"] = (r"\bsmtp message transfer\b", "SMTP: the message, then QUIT",
                          ["crepes.fr", "hamburger.edu"],
                          ["crepes.fr -> hamburger.edu: DATA",
                           "hamburger.edu -> crepes.fr: 354 Enter mail, end with \".\" on a line by itself",
                           "crepes.fr -> hamburger.edu: Do you like ketchup? How about pickles?",
                           "crepes.fr -> hamburger.edu: .",
                           "hamburger.edu -> crepes.fr: 250 Message accepted for delivery",
                           "crepes.fr -> hamburger.edu: QUIT",
                           "hamburger.edu -> crepes.fr: 221 hamburger.edu closing connection"],
                          "the SMTP client sends DATA, the message and a line with only a period, then QUIT; the server "
                          "answers 354, 250 and 221")
SEQUENCES["tls"] = (r"\btls handshake\b", "TLS: the TCP handshake, then the TLS handshake", ["Client", "Server"],
                    ["Client -> Server: SYN",
                     "Server -> Client: SYN ACK",
                     "Client -> Server: ACK (the TCP connection is open)",
                     "Client -> Server: Client Hello",
                     "Server -> Client: Server Hello, Certificate, Server Hello Done",
                     "Client -> Server: Client Key Exchange (both sides generate the keys)",
                     "Client -> Server: Cipher Exchange, Finished",
                     "Server -> Client: Cipher Exchange, Finished"],
                    "the slide's timeline: TCP SYN, SYN ACK and ACK, then the TLS handshake: Client Hello; Server Hello, "
                    "Certificate and Server Hello Done; Client Key Exchange; Cipher Exchange and Finished both ways")
SEQUENCES["cdn"] = (r"\bcdn redirect\b", "CDN: DNS redirects the request to a KingCDN server",
                    ["User's host", "Local DNS", "NetCinema DNS", "KingCDN DNS", "KingCDN server"],
                    ["User's host -> Local DNS: where is video.netcinema.com?",
                     "Local DNS -> NetCinema DNS: where is video.netcinema.com?",
                     "NetCinema DNS -> Local DNS: ask for a1105.kingcdn.com instead",
                     "Local DNS -> KingCDN DNS: where is a1105.kingcdn.com?",
                     "KingCDN DNS -> Local DNS: the IP address of a KingCDN content server",
                     "Local DNS -> User's host: the IP address of the KingCDN content server",
                     "User's host -> KingCDN server: HTTP GET for the video",
                     "KingCDN server -> User's host: the manifest file, then the video in chunks"],
                    "the textbook's Figure 2.25: NetCinema's authoritative DNS server hands the query to KingCDN by "
                    "answering with a1105.kingcdn.com; KingCDN's DNS returns a content server's address")
SEQUENCES["tcp_echo"] = (r"\btcp echo exchange\b", "The slide's TCP echo client and server",
                         ["Client", "Server"],
                         ["Client -> Server: connect to 127.0.0.1, port 65432 (SYN)",
                          "Server -> Client: SYNACK (accept returns a new connection socket)",
                          "Client -> Server: ACK",
                          "Client -> Server: sendall: the message the user typed",
                          "Server -> Client: sendall: the same bytes back",
                          "Client -> Server: close the connection"],
                         "slide 70's Python echo server on 127.0.0.1 port 65432: connect, accept, sendall, recv, and "
                         "the server sends every message back")
SEQUENCES["tcp_seven_send"] = (r"\btcp seven packets\b", "Seven packets, P300 lost (chapter 3 exercise 5)",
                               ["Host A", "Host B"],
                               ["Host A -> Host B: t = 0, P100 (start the timer)",
                                "Host A -> Host B: t = 0.1, P200",
                                "Host A -> Host B: t = 0.2, P300 (lost)",
                                "Host A -> Host B: t = 0.3, P400",
                                "Host A -> Host B: t = 0.4, P500",
                                "Host A -> Host B: t = 0.5, P600",
                                "Host A -> Host B: t = 0.6, P700",
                                "Host B -> Host A: t = 1.1, ACK300 for P100 and P200 (lost)"],
                               "host A sends P100 to P700 back to back, 0.1 s apart; P300 and B's ACK300 are lost")
SEQUENCES["tcp_seven_acks"] = (r"\btcp seven acks\b", "Duplicate ACKs and fast retransmit (chapter 3 exercise 5)",
                               ["Host A", "Host B"],
                               ["Host B -> Host A: t = 1.3, P400 buffered: ACK300 (arrives t = 2.3)",
                                "Host B -> Host A: t = 1.4, P500 buffered: ACK300 again",
                                "Host B -> Host A: t = 1.5, P600 buffered: ACK300 again",
                                "Host B -> Host A: t = 1.6, P700 buffered: ACK300 again (arrives t = 2.6)",
                                "Host A -> Host B: t = 2.6, third duplicate: fast retransmit P300",
                                "Host B -> Host A: t = 3.6, deliver P300 to P700, ACK800 (arrives t = 4.6)"],
                               "B buffers P400 to P700 and repeats ACK300; on the third duplicate A resends P300 and "
                               "gets ACK800")
SEQUENCES.update(course_sequences.SEQUENCES)


def picture_title(picture, label=""):
    """What a picture topic is called: the figure's own title, else the notes' label."""
    kind, _, name = str(picture).partition(":")
    if kind == "explainer":
        try:
            import explainers  # noqa: F401
            import visual_kit
            return visual_kit.build(name, [])["title"]
        except Exception:
            return label or name.replace("_", " ")
    if kind == "packet_header":
        return label or f"{name} datagram format"
    if kind == "sequence" and name in SEQUENCES:
        return SEQUENCES[name][1]
    return label


CHAPTER_INPUTS = {"modular_inverse": ["3", "7"]}     # a chapter figure whose slides' example does not fit
                                                    # its section: GF(p) needs a prime modulus, not 26


def _clean_heading(text):
    return re.sub(r"\s*(?::\s*(?:an?\s+)?(?:introduction|overview)|\boverview)\s*$", "", text, flags=re.I).strip()


def picture_topics(section, chapter):
    """A section as ONE-PICTURE topics, in order: [{"title", "headings", "shown",
    "picture"}]. A heading goes to the topic of the picture it names; a heading that
    names none goes with the topic before it (or the next one), as context only; a
    heading whose notes have several labelled pictures ("IPv6": its datagram format and
    tunneling) gives one topic for each. shown: the headings the picture shows."""
    topics, pending = [], []

    def topic_for(picture):
        return next((t for t in topics if t["picture"] == picture), None)

    def add(picture, heading, title=""):
        t = topic_for(picture)
        if t:
            t["headings"] += [h for h in pending + [heading] if h not in t["headings"]]
            if heading not in t["shown"]:
                t["shown"].append(heading)
        else:
            topics.append({"title": title, "headings": pending + [heading], "shown": [heading], "picture": picture})
        pending.clear()

    for heading in section["headings"]:
        found = _pictures_in(heading)
        if found:
            add(found[0], heading)
            continue
        labelled = []
        try:
            notes = knowledge.section_text(chapter["file"], [heading])
        except Exception:
            notes = ""
        own = set(_content_words(heading))
        for label in re.findall(r"\*\*([^*\n]{2,80}?):\*\*", notes):
            if not own & set(_content_words(label)):     # a label about something else ("Congestion control")
                continue
            for picture in _pictures_in(label)[:1]:
                if picture not in [p for p, _ in labelled]:
                    labelled.append((picture, label.strip()))
        if labelled:
            for picture, label in labelled:
                add(picture, heading, picture_title(picture, label))
            continue
        (topics[-1]["headings"].append(heading) if topics else pending.append(heading))
    if pending:
        if topics:
            topics[-1]["headings"] += pending
        else:
            topics.append({"title": section["title"], "headings": list(pending), "shown": list(pending),
                           "picture": ""})
    for t in topics:
        if len(topics) == 1:
            t["title"] = section["title"]
        elif not t["title"]:                  # its heading, unless that is long or a question: the picture's title
            heading = _clean_heading(t["shown"][0])
            wordy = len(re.sub(r"\([^)]*\)", "", heading).split()) > 5 or re.match(r"how|what|why", heading, re.I)
            t["title"] = (picture_title(t["picture"], heading) if wordy and t["picture"] else heading)[:70] \
                if t["picture"] else section["title"]
    return topics


def _picture_sort(topic):
    """Pictures of the same sort (two headers) are not both in part 1 of a series."""
    picture = topic["picture"]
    return picture.split(":")[0] if picture.startswith("packet_header") else picture or id(topic)


SERIES_FILE = Path("videos") / "chapter_series.json"     # a chapter's parts, kept: part 2 is what part 1 promised


SERIES_VERSION = 4            # raise it only when chapters are split into parts differently


def _series_key(chapter):
    heads = hashlib.sha1("\n".join(chapter["headings"]).encode("utf-8")).hexdigest()[:12]
    return f"s{SERIES_VERSION}|{chapter['file']}|{heads}"


def _kept_series(chapter):
    try:
        return json.loads(SERIES_FILE.read_text(encoding="utf-8")).get(_series_key(chapter))
    except (OSError, ValueError, AttributeError):
        return None


def _keep_series(chapter, series):
    try:
        kept = json.loads(SERIES_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        kept = {}
    kept[_series_key(chapter)] = series
    try:
        SERIES_FILE.parent.mkdir(parents=True, exist_ok=True)
        SERIES_FILE.write_text(json.dumps(kept, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def chapter_series(chapter):
    """The chapter as videos of one-picture topics: [[topic, ...], ...]. One video when
    they fit (CHAPTER_SECTIONS); else part 1 has the first topic of each main area, and
    the next parts the rest, in the chapter's order. Once Gemini has grouped it, the
    answer is kept (SERIES_FILE), so part 2 is always what part 1's summary promised."""
    kept = _kept_series(chapter)
    if kept:
        return kept
    series = _chapter_series(chapter)
    if (chapter["file"], tuple(chapter["headings"])) in _SECTIONS_CACHE:    # not the fallback grouping
        _keep_series(chapter, series)
    return series


def _chapter_series(chapter):
    per_section = []
    seen = {}
    for sec in chapter_sections(chapter):
        mine = []
        for t in picture_topics(sec, chapter):
            if t["picture"] and t["picture"] in seen:          # the same picture again: one topic
                first = seen[t["picture"]]
                first["headings"] += [h for h in t["headings"] if h not in first["headings"]]
                first["shown"] += [h for h in t["shown"] if h not in first["shown"]]
                continue
            if t["picture"]:
                seen[t["picture"]] = t
            mine.append(t)
        if mine:
            per_section.append(mine)
    every = [t for mine in per_section for t in mine]
    place = {h: k for k, h in enumerate(chapter["headings"])}
    every.sort(key=lambda t: place.get(t["shown"][0], len(place)))  # the lecture's order (a section may jump)
    if len(every) > _sections_most():         # a series: a side note without a picture goes with the topic before
        for t in [t for t in every[1:] if not t["picture"] and len(t["headings"]) == 1]:
            before = every[every.index(t) - 1]
            before["headings"] += t["headings"]
            every.remove(t)
    held = []      # a series: a deeper look at a device another topic draws is planned with the topic before
    drawn = {t["picture"] for t in every}       # it (as if it were one of its headings) and made in the last part
    if len(every) > _sections_most():
        for t in [t for t in every[1:] if DEEPER.get(t["picture"]) in drawn]:
            before = every[every.index(t) - 1]
            held.append((t, before, list(before["headings"]), list(before["shown"])))
            before["headings"], before["shown"] = before["headings"] + t["headings"], before["shown"] + t["shown"]
            every.remove(t)
    parts = _series_parts(chapter, every, per_section)
    for t, before, headings, shown in reversed(held):
        before["headings"], before["shown"] = headings, shown
    later = [t for t, _, _, _ in held]
    return parts + [later[k:k + _sections_most()] for k in range(0, len(later), _sections_most())]


# a picture that looks deeper into a device another picture draws: in a series it comes
# in the last part (after the chapter's main topics), when the chapter has that picture
DEEPER = {"explainer:switching_fabrics": "explainer:router_architecture",
          "explainer:packet_scheduling": "explainer:router_architecture"}


def _series_parts(chapter, every, per_section):
    """The chapter's topics (in the lecture's order) split into parts of at most
    CHAPTER_SECTIONS: part 1 has the main areas' first topics, the rest follow."""
    if len(every) <= _sections_most():
        return [every]
    starts = _area_starts(chapter, every) or [every.index(next(t for t in mine if t in every))   # Gemini could not:
                                              for mine in per_section if any(t in every for t in mine)]
    big = sorted(k for k, t in enumerate(every) if len(t["shown"]) >= BIG_TOPIC)                   # its sections
    starts = sorted(set(starts) | set(big))
    if len(starts) > _sections_most():        # too many for part 1: the big subjects first, then the earliest
        keep = set(big[:CHAPTER_SECTIONS])
        starts = sorted(keep | set([k for k in starts if k not in keep][:CHAPTER_SECTIONS - len(keep)]))
    first = _varied([every[k] for k in starts], every)
    rest = [t for t in every if t not in first]
    while len(first) < CHAPTER_SECTIONS and rest:  # room left: the next topics, a new sort of picture first
        sorts = {_picture_sort(t) for t in first}
        first.append(rest.pop(next((k for k, t in enumerate(rest) if _picture_sort(t) not in sorts), 0)))
    first.sort(key=every.index)
    return [first] + [rest[k:k + CHAPTER_SECTIONS] for k in range(0, len(rest), CHAPTER_SECTIONS)]


class TopicAreas(BaseModel):
    area_of_topic: list[int]           # for each topic, in order: the number (from 1) of its area


_AREAS_CACHE = {}


BIG_TOPIC = 3                 # a topic the notes give this many headings is a main subject: it starts an area


def _area_starts(chapter, every):
    """Where the chapter's main areas start (topic numbers from 0): part 1 of a series
    has the first topic of each area (what a student must know first). Gemini groups
    the one-picture topics (whole, in order) into areas: "IP: its datagram, its
    fragmentation", "addressing: subnets, DHCP, NAT"; the other topics of an area
    build on its first and wait for part 2. [] when Gemini cannot answer."""
    key = (chapter["file"], tuple(t["title"] for t in every))
    if key not in _AREAS_CACHE:
        listed = "\n".join(f'{k}. {t["title"]} (picture: {picture_title(t["picture"]) if t["picture"] else "bullets"}'
                           f'; covers: {"; ".join(t["shown"])})' for k, t in enumerate(every, start=1))
        prompt = f"""These are the {len(every)} topics of {chapter['course']} chapter {chapter['chapter']}
"{chapter['title']}", in the order of the lecture. Each one is one scene of a video:
{listed}

Group them into the chapter's MAIN AREAS, usually 5 to 7. An area is a run of
neighbouring topics about one big subject: its first topic is the subject itself, the
next ones build on it (a detail, a special case, a protocol that uses it). For example
"the IP datagram format" then "IP fragmentation" is one area; "IP addressing" then
"DHCP" then "NAT" is one area; "IPv6 datagram format" and "IPv6 tunneling" are one area.
area_of_topic: for EACH of the {len(every)} topics, in order, the number (from 1) of its
area. Areas never go back: the numbers only stay the same or grow by 1."""
        answer = _ask_json(prompt, TopicAreas, "chapter areas")
        areas = list(answer.area_of_topic) if answer else []
        if len(areas) != len(every) or len(set(areas)) < 3:
            return []
        _AREAS_CACHE[key] = areas
    areas = _AREAS_CACHE[key]
    return [k for k in range(len(every)) if k == 0 or areas[k] != areas[k - 1]]


def _varied(first, every):
    """Part 1 without two pictures of the same sort (two headers) when another topic of
    the same heading has a different picture ("IPv6": its tunneling, not its header)."""
    first = list(first)
    for k, t in enumerate(first):
        if not any(_picture_sort(o) == _picture_sort(t) for o in first[:k]):
            continue
        other = next((o for o in every if o not in first and set(o["shown"]) & set(t["shown"])
                      and _picture_sort(o) not in {_picture_sort(f) for f in first}), None)
        first[k] = other                      # none: it waits for part 2
    return [t for t in first if t]


def force_pictures(board):
    """A chapter storyboard with the picture each topic needs (a scene drawn with another
    picture talks about another topic): the planned picture replaces it. Any storyboard: a message exchange whose requests are not
    answered gets their reply arrows (video_rules.with_replies)."""
    board = video_rules.with_replies(board)
    pictures = list(getattr(board, "pictures", []) or [])
    if not pictures or len(board.scenes) != len(pictures) + 2:     # scenes added or taken away: not this plan
        return board
    import teaching
    scenes = list(board.scenes)
    for k, picture in enumerate(pictures, start=1):
        if not picture or k >= len(scenes) - 1:
            continue
        scene, (kind, _, name) = scenes[k], picture.partition(":")
        if kind == "explainer":
            if scene.diagram_type in ("explainer", "anim_explainer") and scene.explainer_kind == name:
                try:
                    visual_kit.build(name, scene.explainer_inputs)
                    continue
                except Exception:                 # its numbers cannot be drawn: the chapter's own example
                    scenes[k] = scene.model_copy(update={"explainer_inputs": list(CHAPTER_INPUTS.get(name, []))})
                    continue
            update = {"diagram_type": "explainer", "explainer_kind": name,
                      "explainer_inputs": list(CHAPTER_INPUTS.get(name, []))}
        elif kind == "packet_header":
            want = {"IPv4": "ip", "IPv6": "ipv6", "TCP": "tcp", "UDP": "udp"}.get(name)
            if scene.diagram_type == "packet_header" and scene.header_fields and \
                    teaching._header_protocol([f.rsplit(":", 1)[0] for f in scene.header_fields]) == want:
                continue
            update = {"diagram_type": "packet_header", "header_fields": list(video_rules.STANDARD_HEADERS[name])}
        elif kind == "sequence" and name in SEQUENCES:
            words, _, parties, messages, _ = SEQUENCES[name]
            mark = {"handshake": r"\bsyn\b", "arp": r"ff[-:]ff"}.get(name, words)
            if scene.diagram_type in ("sequence", "anim_message_exchange") and \
                    any(re.search(mark, m, re.I) for m in scene.sequence_messages):
                continue
            update = {"diagram_type": "sequence", "sequence_participants": list(parties),
                      "sequence_messages": list(messages)}
        else:
            continue
        blank = {f: ([] if isinstance(v, list) else 0 if isinstance(v, int) else "")
                 for f, v in scene.model_dump().items()
                 if f not in ("title", "bullets", "narration", "diagram_type", "beats", "step_frames")}
        print(f"  (scene {k + 1} gets its planned picture: {picture})", flush=True)
        scenes[k] = scene.model_copy(update={**blank, **update})
    return board.model_copy(update={"scenes": scenes})


def _words(detail, chapter, length):
    """(fewest, None) words of a scene's narration, or None (its detail level's fewest).
    No video has a length limit (video_rules.VIDEO_RULES), so most is always None."""
    if chapter:
        return CHAPTER_WORDS[0], None
    return video_beats.DETAILS[video_beats.detail_level(detail)]["words"][0], None


def length_asked(length, detail=""):
    """"fit" or "full" when the student chose one (a detailed video asked for is never
    cut short: "full"), else ""."""
    length = str(length or "").strip().lower()
    if length in settings.VIDEO_LENGTHS:
        return length
    return "full" if str(detail or "").strip().lower() in ("detailed", "full") else ""


def scene_words(board):
    """(fewest, most) words of a scene's narration in this video, or None (its detail
    level's); most is None for a video with no length limit (Settings > Videos > Length)."""
    return _words(board.detail, getattr(board, "chapter", ""), getattr(board, "length", "") or "fit")


FULL = "full"             # the "Full details" level: everything and extras, never cut short
FULL_SCENES = 1000        # Full details: no limit on scenes (as many as the AI writes)
_scale = {"full": False}  # a Full-details video is being made: its prompts never ask for anything short

_SHORT_WORDS = [            # what a prompt says about size, and what a Full-details video's prompt says instead
    (r"\bshort educational video scripts\b", "long, full-scale educational video scripts"),
    (r"\ba short educational video\b", "a long, full-scale educational video"),
    (r"\ba short video\b", "a long, full-scale video"),
    (r"\bshort educational video\b", "long, full-scale educational video"),
    (r"\bshort video\b", "full-scale video"),
    (r"\ba short introduction\b", "an introduction"),
    (r"\ba short summary\b", "a complete summary"),
    (r"\bshort sentences?\b", lambda m: "clear sentence" + ("s" if m.group(0).endswith("s") else "")),
    (r"\bshort question\b", "question"),
    (r"\bkeep it short\b|\bbe brief\b|\bbriefly\b", "in full"),
    (r"\bshort\b", "full"),
]


def full_scale(on):
    """Prompts from now on are for a Full-details video (on) or not."""
    _scale["full"] = bool(on)


def _full_text(text):
    if not _scale["full"] or not isinstance(text, str):
        return text
    for pattern, words in _SHORT_WORDS:
        text = re.sub(pattern, words, text, flags=re.I)
    return text + ("\n\nTHIS IS A FULL-DETAILS VIDEO: a big, long, full-scale lesson. Cover everything in "
                   "depth, never cut anything to save time; there is no time limit (an hour or more is fine).")


def _ask_json(prompt, schema, what, fast=False):
    """Gemini's answer as a schema object, trying the models in order; then Groq's (best
    first) when Groq is on in Settings. None if all fail. fast: a short answer, with a
    shorter time limit (fast_client). Which provider and model answered is recorded
    (the video's .json keeps it)."""
    cancel.check()
    prompt = [_full_text(p) for p in prompt] if isinstance(prompt, list) else _full_text(prompt)
    first = providers.groq_first()            # Groq chosen at the top of the window: it is asked first
    answer = None if first else _ask_gemini_json(prompt, schema, what, fast)
    if answer is not None or not providers.groq_on():
        return answer
    images = [p.inline_data.data for p in prompt if getattr(p, "inline_data", None)] if isinstance(prompt, list) else []
    text = " ".join(p for p in prompt if isinstance(p, str)) if isinstance(prompt, list) else prompt
    try:
        got = providers.ask_groq(text, schema, images or None, "vision" if images else "json")
    except Exception as e:
        print(f"  ({what}: Groq did not answer{'' if first else ' either'}: {str(e)[:80]})", flush=True)
        return _ask_gemini_json(prompt, schema, what, fast) if first else None
    providers.record(got)
    print(f"  ({what}: answered by {got.label})", flush=True)
    return got.value


HEDGE_AFTER = 10          # seconds: a model that has not answered by then is joined by the next one
HEDGE_AFTER_FAST = 8      # (for a short answer)
HEDGE_MOST = 3            # models asked at the same time, at most


def _ask_gemini_json(prompt, schema, what, fast=False):
    """Gemini's answer as a schema object, or None. The models are asked best first; a
    model that fails passes on to the next, and one that is slow (no answer after
    HEDGE_AFTER seconds: a model that hangs until its 90 s limit) is joined by the next
    one, at the same time: the first good answer is used. (Measured: a hanging model
    held the script for 89 s, when the next one wrote it in 5 s.)"""
    from concurrent.futures import FIRST_COMPLETED, wait
    models = list(gemini_models.order())
    stop = threading.Event()                 # an answer came, or Gemini cannot answer at all

    def one(model):
        if stop.is_set():
            return None
        try:
            response = (fast_client if fast else client).models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
            answer = schema.model_validate_json(response.text)
            gemini_models.worked(model)
            return answer
        except Exception as e:
            gemini_models.failed(model, e)
            print(f"  ({what}: {model} failed: {str(e)[:70]})", flush=True)
            if gemini_client.is_offline(e) or gemini_client.is_bad_key(e) or isinstance(e, gemini_client.NoApiKey):
                if not stop.is_set():
                    print(f"  ({what}: no internet, or no working Gemini key)", flush=True)
                stop.set()                   # every other model fails the same way
            return None

    pool = ThreadPoolExecutor(max_workers=HEDGE_MOST, thread_name_prefix="gemini-json")
    running, queue = {}, list(models)

    def ask_next():
        if queue and not stop.is_set() and len(running) < HEDGE_MOST:
            model = queue.pop(0)
            running[pool.submit(one, model)] = model
            return True
        return False
    try:
        ask_next()
        while running:
            done, _ = wait(running, timeout=HEDGE_AFTER_FAST if fast else HEDGE_AFTER, return_when=FIRST_COMPLETED)
            if not done:                     # slow: the next model is asked too
                slow = ", ".join(running.values())
                if ask_next():
                    print(f"  ({what}: {slow} is slow, asking {list(running.values())[-1]} too)", flush=True)
                continue
            for future in done:
                model = running.pop(future)
                answer = future.result()
                if answer is not None:
                    stop.set()
                    providers.record(providers.Answer(answer, "gemini", model))
                    return answer
                ask_next()                   # it failed: the next model at once
        return None
    finally:
        pool.shutdown(wait=False)            # a slow model finishes in the background (and is marked busy)


class PictureLine(BaseModel):
    text: str
    box_2d: list[int]                  # [ymin, xmin, ymax, xmax], 0 to 1000


class PictureLines(BaseModel):
    lines: list[PictureLine]


PICTURE_LINES_PROMPT = """This is a picture taken from a lecture slide. List every line
of text in it, top to bottom, exactly as written (keep every number and symbol). A
bullet that wraps onto two or three rows is ONE line. For each, give box_2d: [ymin,
xmin, ymax, xmax] of that line, from 0 to 1000 of the picture. No text: an empty list."""


def _read_picture_lines(png):
    """slide_lines.ASK: the text lines Gemini reads in a picture pasted on a slide (a
    screenshot of formulas), with their boxes as fractions of the picture."""
    answer = _ask_json([types.Part.from_bytes(data=png, mime_type="image/png"), PICTURE_LINES_PROMPT],
                       PictureLines, "reading a slide picture")
    if answer is None:
        return None                                   # not read: tried again next time
    out = []
    for line in (answer.lines if answer else []):
        if len(line.box_2d) == 4:
            y0, x0, y1, x1 = (max(0, min(1000, v)) / 1000 for v in line.box_2d)
            out.append({"text": line.text, "box": [x0, y0, x1, y1]})
    return out


slide_lines.ASK = _read_picture_lines


class FixedScenes(BaseModel):
    scenes: list[SceneDraft]


FIX_PROMPT = """You wrote this video script about "{topic}", but some scenes have problems.
Rewrite ONLY the scenes listed below, following the rules below (warm, spoken
narration that refers to the picture; fill only the fields of the chosen
diagram_type). Fix every problem listed; if a picture cannot be fixed, choose another
diagram_type that is not used by any other scene, or "none".

{rules}

Use ONLY facts supported by these course excerpts:
{context}

THE WHOLE SCRIPT (JSON):
{script}

PROBLEMS:
{problems}

Answer with the fixed scenes only, in the order of the scene numbers: {numbers}."""


class SceneBeats(BaseModel):
    number: int
    beats: list[BeatAnswer]


class BeatsAnswer(BaseModel):
    scenes: list[SceneBeats]


RETRY_NOTE = """
YOUR LAST ANSWER FOR THIS SCENE COULD NOT BE USED ({why}). Every step must start with
its own sentence (with that step's number), in step order, without skipping steps,
within the number of sentences allowed; each beat is exactly one sentence."""

BEAT_WORKERS = 4           # scenes whose beats are asked for at the same time (more hits the
                           # free key's requests-per-minute limit: 429 errors, then weaker models)


def _fixed_beats(scene, detail, points=()):
    """The beats of a scene whose narration a lesson plan wrote: its sentences word for word,
    without the AI (its words are reviewed, so a scripted video never waits for Gemini nor uses
    its quota). video_beats.aim_beats finds what each sentence points at and the step of the
    picture it tells. points: what the lesson plan says each sentence points at (PlanScene.points)."""
    sentences = video_beats.split_sentences(scene.narration)
    if not sentences:
        return None
    points = list(points) if len(points) == len(sentences) else [""] * len(sentences)
    lines = [video_beats.line_called(scene, p) if p not in ("", "-") else "" for p in points]
    n_steps = len(video_beats.scene_steps(scene, detail)["steps"])
    beats = [Beat(sentence=x, step=min(n_steps - 1, i * n_steps // len(sentences)) if n_steps else -1,
                  mood=video_beats.mood_of(x), point_at=line, on_word="", effect="")
             for i, (x, line) in enumerate(zip(sentences, lines))]
    out, shown = [], -1
    for b, p in zip(video_beats.aim_beats(scene, beats, detail), points):
        if p == "-":
            b = b.model_copy(update={"point_at": "", "on_word": "", "effect": ""})
        if b.step <= shown:                   # the same step goes on: only its first sentence has the number
            b = b.model_copy(update={"step": -1})     # (else a bullet came with its last, and arrows all at once)
        shown = max(shown, b.step)
        out.append(b)
    return video_beats.walked(scene, out, detail)


def _scene_beats(topic, scene, detail, known=None, most_words=None, teach_bullets=False, section="", whole=False,
                 others=None, role="", opening=""):
    """The beats of one scene: asked for up to twice. Beats that follow the detail level
    are used; else the best usable ones (a thin explanation is better than none); else None."""
    fallback, why = None, ""
    if most_words and section and not isinstance(most_words, video_beats.Budget):   # room for its topics too
        most_words = max(most_words, 25 * len(video_beats.section_headings(section)))
    for attempt in range(2):
        prompt = video_beats.beats_prompt(topic, [scene], detail, known, most_words, teach_bullets, section, whole,
                                          others, role=role, opening=opening)
        if attempt:
            prompt += RETRY_NOTE.format(why=why)
        try:
            answer = _ask_json(prompt, BeatsAnswer, "video beats", fast=True)
        except Exception as e:
            print(f"  (video beats failed: {str(e)[:70]})")
            answer = None
        if not answer or not answer.scenes:
            why = "there was no answer"
            continue
        beats = video_beats.clean_beats(scene, answer.scenes[0].beats, detail)
        if not beats:
            why = "the beats did not fit the steps"
            if not video_beats.scene_steps(scene, detail)["steps"]:
                break                         # without steps: the narration is timed anyway
            continue
        why = video_beats.thin(scene, beats, detail, known, most_words, teach_bullets, section, whole, others, role)
        if not why:
            return beats
        print(f"  (beats of '{scene.title[:30]}' too thin: {why})", flush=True)
        if video_beats.picture_mismatch(scene, " ".join(b.sentence for b in beats)):
            continue                          # it describes another picture: never used
        beats = video_beats.unnumbered(beats)        # never "Step 0 shows..."
        if most_words:
            beats = video_beats.trim_to(beats, video_beats.room_for(scene, most_words))
        if fallback is None or (video_beats.problems_left(scene, beats, teach_bullets, detail, section), -len(beats)) \
                < (video_beats.problems_left(scene, fallback, teach_bullets, detail, section), -len(fallback)):
            fallback = beats                  # the one that leaves out the fewest parts and bullets
    if not fallback:
        return fallback
    if teach_bullets and others:              # never a sentence about another scene's topic
        fallback = video_beats.drop_off_picture(scene, fallback, section, others)
    fallback = video_beats.on_slide_only(scene, fallback)     # never a number the slide does not show
    fallback = video_beats.without_internal(fallback)          # never "line 4" or "the box"
    return video_beats.fill_parts(scene, fallback)


def add_beats(topic, board, on_status=None, on_scene=None):
    """Plan step C2: Gemini writes each scene's narration again as beats: the sentences
    of each step of its picture, at the board's detail level (one request per scene, all
    at the same time, so each answer stays short). A scene that already has beats keeps
    them; a scene that gets no usable beats keeps its narration (and is made as
    before). on_scene(scene): told about each scene as soon as its narration is final
    (the voice can start then)."""
    _say(on_status, "Writing the step-by-step explanation...")
    detail = video_beats.detail_level(board.detail)
    scenes = list(board.scenes)
    about = video_beats.video_about(f"{topic} {REQUEST.get() or ''}")
    keep = key_sentence(topic, board)
    import lesson_plans
    plan = lesson_plans.board_plan(board)     # a lesson plan's must_say sentences are kept too
    todo = [k for k, sc in enumerate(scenes) if not sc.beats]
    done = 0
    sections = list(getattr(board, "sections", []) or [])          # a chapter: scene k teaches section k - 1
    every = list(getattr(board, "topics", []) or [])               # and the other topics are not its own

    def section_of(k):
        return sections[k - 1] if 0 < k <= len(sections) else ""

    def others_of(k):
        return [t for t in every if t != section_of(k)] if section_of(k) else []

    def passes(k, beats):
        """The text passes over a scene's beats (never over a written plan scene)."""
        if beats and k == 0 and len(scenes) > 2 and scenes[k].diagram_type == "none":
            beats = video_beats.short_intro(beats, scenes[k].bullets)   # one question, then a sentence a bullet
        elif beats and k > 0:
            beats = video_beats.no_second_welcome(beats)
        if beats and k == len(scenes) - 1 and len(scenes) > 2 and scenes[k].diagram_type == "none":
            beats = video_beats.short_summary(beats, scenes[k].bullets)  # a sentence a bullet, and one to close
        if beats:                             # never again what an earlier scene said, nor a second opening question
            earlier = [sentence for sc in scenes[:k] for sentence in video_beats.split_sentences(sc.narration)]
            beats = video_beats.not_said_before(beats, earlier, first=k == 0,
                                                summary=k == len(scenes) - 1 and len(scenes) > 2)
        if beats:                             # what a must-cover sub-topic (or the lesson plan) says, the beats say too
            try:
                beats = video_beats.keep_said(beats, scenes[k].narration, must_say(topic, scenes[k]) +
                                              (lesson_plans.scene_patterns(plan, k, REQUEST.get() or "")
                                               if plan else []))
            except Exception as e:
                print(f"  (must-cover not checked in the beats: {str(e)[:80]})", flush=True)
        if beats:                             # a term explained where it is first used stays explained
            beats = video_beats.keep_terms(beats, [g.split("\t")[1:] for g in board.glossary
                                                   if g.split("\t")[0] == str(k)])
        if beats:                             # no padding (video_rules.VIDEO_RULES), the key facts kept
            beats = video_beats.without_padding(beats, scenes[k], about, keep)
        if beats:                             # never a footer read or an empty "Look at host." (even when every
            beats = video_beats.without_empty_talk(scenes[k], beats)   # rewrite failed)
        if beats:                             # never the same idea twice in the scene (the first is kept)
            beats = video_beats.ideas_once(beats)
            beats = video_beats.parts_said(scenes[k], beats)   # "97 percent": the part that shows 97% is lit
        if beats:                             # the topic's key facts SAID, a worked example ends with what it means
            try:
                beats = required_beats(topic, scenes, k, beats)
            except Exception as e:
                print(f"  (key facts not checked: {str(e)[:100]})", flush=True)
        return beats

    def finished(k, beats):
        nonlocal done
        fixed = lesson_plans.scene_written(plan, k)      # a lesson plan's written words: kept
        if beats and not fixed:
            beats = passes(k, beats)
        if beats:
            done += 1
            info = video_beats.scene_steps(scenes[k], detail)
            frames = info["frames"] or []
            fast = info.get("fast") or []
            said = " ".join(b.sentence for b in beats)
            bullets = list(scenes[k].bullets)
            if 0 < k < len(scenes) - 1 and scenes[k].diagram_type != "none" and not fixed:   # (bullets are steps)
                # a bullet still not taught is not shown: no broken promise; nor one about another scene's topic
                untaught = set(video_beats.untaught_bullets(scenes[k], said, beats, detail))
                untaught |= {b for b, _ in video_beats.off_picture(scenes[k], ". ".join(bullets) + ".",
                                                                    section_of(k), others_of(k))}
                bullets = [b for b in bullets if b not in untaught and b.rstrip(".") + "." not in untaught]
            if k == len(scenes) - 1 and k > 0 and getattr(board, "next_part", ""):
                beats = with_next_part(beats, board.next_part)       # a series: "Part 2 covers: ..." ends it
                said = " ".join(b.sentence for b in beats)
            scenes[k] = scenes[k].model_copy(update={"beats": beats, "step_frames": frames, "narration": said,
                                                     "bullets": bullets, "fast_frames": [f for f, _ in fast],
                                                     "fast_steps": [c for _, c in fast]})
        if on_scene:
            on_scene(scenes[k])

    for k, sc in enumerate(scenes):
        if k not in todo and on_scene:
            on_scene(sc)
    if todo:
        with ThreadPoolExecutor(max_workers=BEAT_WORKERS) as pool:
            known = video_beats.taught_before(scenes, detail)     # terms a scene before it teaches
            last = len(scenes) - 1

            def role(k):
                return "intro" if k == 0 and last > 1 else "summary" if k == last and last > 1 else ""

            most = None                       # no length limit (video_rules.VIDEO_RULES)
            middle = {k for k in todo if 0 < k < len(scenes) - 1}    # not the intro or the summary
            whole = True                      # every scene explains everything it shows
            jobs = {pool.submit(cancel.carried(_fixed_beats), scenes[k], detail,
                                plan.scenes[k].points) if lesson_plans.scene_written(plan, k) else
                    pool.submit(cancel.carried(_scene_beats), topic, scenes[k], detail, known[k], most, k in middle,
                                section_of(k) if k in middle else "", whole, others_of(k) if k in middle else None,
                                role(k), scenes[0].narration if k else ""): k
                    for k in todo}
            for job in as_completed(jobs):
                try:
                    beats = job.result()
                except Exception as e:
                    print(f"  (video beats failed: {str(e)[:70]})", flush=True)
                    beats = None
                finished(jobs[job], beats)
    print(f"  (beats used in {done} of {len(todo)} scenes)", flush=True)
    if not done:
        return board
    return board.model_copy(update={"scenes": scenes})


class AddedBeat(BaseModel):
    after: int                         # the sentence it comes after (0: before the first)
    sentence: str
    point_at: str                      # "line k" of the slide, or ""


ADD_BEAT_PROMPT = """This is one scene of a short educational video about "{topic}".
Its narration, one sentence per number:
{numbered}
{lines}
The scene must also {must}

Write ONE new sentence for it: a warm teacher's voice, at most 20 words, numbers in
digits, the numbers exactly as given, never "line 3", "the box" or "zoom". Give "after":
the number of the sentence it comes after (0: before the first){where}. point_at: the
slide line it explains ("line k"), or ""."""


def _best_line(scene, text):
    """The slide line ("line k") that shares the most numbers with a text, or ""."""
    lines = video_beats.slide_text_lines(scene)
    wanted = set(slide_lines.numbers_in(text))
    best = max(((len(wanted & set(slide_lines.numbers_in(line["text"]))), -k, k)
                for k, line in enumerate(lines, start=1)), default=(0, 0, 0))
    return f"line {best[2]}" if best[0] else ""


def _add_beat(topic, scene, beats, must, check, at_end=False):
    """beats with one sentence that does `must` (asked from Gemini, once more if its answer
    fails check(sentence)), or None when no usable sentence came."""
    lines = video_beats.slide_text_lines(scene)
    numbered = "\n".join(f"{k}. {b.sentence}" for k, b in enumerate(beats, start=1))
    prompt = ADD_BEAT_PROMPT.format(
        topic=topic, numbered=numbered, must=must,
        lines=("SLIDE LINES:\n" + slide_lines.as_text(lines)) if lines else "",
        where=f" (it must be the LAST sentence: after = {len(beats)})" if at_end else ", where it fits")
    for attempt in range(2):
        answer = _ask_json(prompt + ("\n\nYour last sentence did not do it: try again." if attempt else ""),
                           AddedBeat, "adding a sentence", fast=True)
        if not answer:
            continue
        sentence = video_beats.unlined(video_rules.plain_words(" ".join(answer.sentence.split())))
        if not sentence or not check(sentence) or video_beats.internal_talk(sentence) or \
                video_beats.off_slide_numbers(scene, sentence):
            continue
        after = len(beats) if at_end else max(0, min(len(beats), answer.after))
        point = answer.point_at if answer.point_at in {f"line {k}" for k in range(1, len(lines) + 1)} else ""
        return _insert_beat(beats, after, sentence, point)
    return None


def _insert_beat(beats, after, sentence, point=""):
    beat = Beat(sentence=sentence if sentence[-1] in ".!?" else sentence + ".", step=-1, mood="calm",
                point_at=point, on_word="", effect="")
    return list(beats[:after]) + [beat] + list(beats[after:])


def must_say(topic, scene):
    """The "said" patterns of the topic's must-cover sub-topics that a scene's script
    teaches (key_facts.json): what its beats must keep saying."""
    import course_facts
    entry = course_facts.key_facts(f"{topic} {REQUEST.get() or ''}") or {}
    text = " ".join([scene.title, *scene.bullets, scene.narration])
    return [p for need in entry.get("must_cover") or [] if need.get("said") and course_facts.said(need, text)
            for p in need["said"]]


def required_beats(topic, scenes, k, beats):
    """A scene's beats with every key fact of the topic that belongs to it SAID (from
    key_facts.json), and a worked example ending with what its result means ("So ...").
    A missing one is asked from Gemini (and once more); if it still is not said, the
    fact's own sentence is put in (a key fact is never left out)."""
    import course_facts
    middle = list(range(1, len(scenes) - 1))
    if k not in middle:
        return beats
    entry = course_facts.key_facts(topic) or {}
    scene = scenes[k]
    facts = [f for f in entry.get("facts") or [] if course_facts.fact_scene(f, scenes, middle) == k]
    for fact in facts:
        text = " ".join(b.sentence for b in beats)
        if course_facts.said(fact, text):
            continue
        added = _add_beat(topic, scene, beats, f"say this ({fact['name']}): {fact['say']}",
                          lambda sentence, fact=fact: course_facts.said(fact, text + " " + sentence))
        if added is None:
            print(f"  (key fact put in by the app: {fact['name']})", flush=True)
            added = _insert_beat(beats, _fact_place(beats, facts, fact), fact["say"], _best_line(scene, fact["say"]))
        beats = added
    ending = entry.get("conclusion")
    own = ending and course_facts.fact_scene(ending, scenes, middle) == k
    if own and not (course_facts.said(ending, beats[-1].sentence) and video_beats.ends_with_meaning(beats)):
        if video_beats.ends_with_meaning(beats) and beats[-1].step < 0 and len(beats) > 1:
            beats = beats[:-1]                # a "So ..." that misses part of it: replaced, never two
        added = _add_beat(topic, scene, beats, f"END with what the result means, starting with \"So\": "
                                               f"{ending['say']}",
                          lambda sentence: course_facts.said(ending, sentence) and bool(
                              video_beats.MEANING.search(sentence)), at_end=True)
        beats = added or _insert_beat(beats, len(beats), ending["say"])
    elif not own and video_beats.worked_example(scene) and not video_beats.ends_with_meaning(beats):
        beats = _add_beat(topic, scene, beats, "END with one sentence that says what the result means, starting "
                                               "with \"So\"", lambda sentence: bool(video_beats.MEANING.search(sentence)),
                          at_end=True) or beats
    return beats


def _fact_place(beats, facts, fact):
    """Where a key fact goes when the app puts it in: after the sentence that says the fact
    before it, else before the closing "So ..." sentence, else at the end."""
    import course_facts
    before = facts[:facts.index(fact)]
    for i in range(len(beats) - 1, -1, -1):
        if any(course_facts.said(f, beats[i].sentence) for f in before):
            return i + 1
    return len(beats) - 1 if beats and video_beats.ends_with_meaning(beats) else len(beats)


def with_next_part(beats, text):
    """The summary's beats ending with the series' next part ("Part 2 covers: ...")."""
    if not beats or re.search(r"\bpart\s*\d+\s+covers\b", beats[-1].sentence, re.I):
        return beats
    kept = [b for b in beats if not re.search(r"\bpart\s*\d+\b", b.sentence, re.I)] or beats[:1]
    return kept + [kept[-1].model_copy(update={"sentence": text, "step": -1, "point_at": "", "on_word": "",
                                               "board": ""})]


def check_and_fix(topic, board, on_status=None):
    """Plan step A2: check the storyboard; ask Gemini once to fix the scenes with
    problems; whatever is still wrong is made safe (the picture becomes bullets, a
    known mistake is left out). Never fails: returns a storyboard that can be made.
    Headers of TCP, UDP and IP get their real field sizes first, and the code's word
    "explainer" never reaches the student."""
    given = board
    board = _check_and_fix(topic, video_rules.use_standard_headers(board), on_status)
    scenes = [s.model_copy(update={"narration": video_rules.plain_words(s.narration),
                                   "bullets": [video_rules.plain_words(b) for b in s.bullets]})
              for s in board.scenes]
    board = board.model_copy(update={"scenes": scenes})
    return given if board.model_dump() == given.model_dump() else board   # nothing to change: the same one


def _check_and_fix(topic, board, on_status=None):
    request = REQUEST.get() or ""
    problems = video_rules.check_storyboard(board, request, topic)
    if not problems:
        return board
    numbers = sorted({i for i, _, _ in problems})
    print("  (script problems:\n" + video_rules.as_text(problems) + ")", flush=True)
    _say(on_status, "Checking the script...")
    try:
        about = " ".join(board.scenes[i - 1].title for i in numbers) if board.chapter else topic
        fixed = _ask_json(FIX_PROMPT.format(
            topic=topic, context=_course_excerpts(about), script=board.model_dump_json(indent=1),
            rules=_script_rules(topic, board.detail, scene_words(board)),
            problems=video_rules.as_text(problems), numbers=", ".join(map(str, numbers))),
            FixedScenes, "fixing the video script")
    except Exception as e:
        print(f"  (fixing the video script failed: {str(e)[:70]})")
        fixed = None
    if fixed and len(fixed.scenes) == len(numbers):
        scenes = list(board.scenes)
        for i, scene in zip(numbers, fixed.scenes):
            scenes[i - 1] = Scene.model_validate(scene.model_dump())
        board = video_rules.use_standard_headers(board.model_copy(update={"scenes": scenes}))
        problems = video_rules.check_storyboard(board, request, topic)
    if problems:
        print("  (still wrong, made safe:\n" + video_rules.as_text(problems) + ")", flush=True)
        board = video_rules.make_safe(board, problems, request)
    return board


# ---------- 2. The voice ----------

_VOICE_LOCK = threading.Lock()
_VOICE_BUSY = {}           # key -> Event, while that text is being spoken


def _voice_dir():
    folder = Path("videos") / ".voice"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _voice_key(text):
    return hashlib.sha256(json.dumps([text, VOICES, VOICE_RATE, tts.reader(text), 2]).encode("utf-8")).hexdigest()[:32]


def text_to_speech(text, out_path):
    """Speak the text into an MP3. Returns when each word is said: [(word, start_s, end_s)].
    A text spoken before (for example while the plan was shown) is taken from
    videos/.voice; a text being spoken right now is waited for, not spoken twice."""
    key = _voice_key(text)
    mp3, timing = _voice_dir() / f"{key}.mp3", _voice_dir() / f"{key}.json"
    while True:
        with _VOICE_LOCK:
            if mp3.exists() and timing.exists() and mp3.stat().st_size > 0:   # an empty one: spoken again
                try:
                    words = json.loads(timing.read_text(encoding="utf-8"))
                    shutil.copyfile(mp3, out_path)
                    os.utime(mp3)                    # just used: kept longer
                    return [tuple(w) for w in words]
                except (OSError, ValueError):
                    pass
            busy = _VOICE_BUSY.get(key)
            if busy is None:
                busy = _VOICE_BUSY[key] = threading.Event()
                break
        busy.wait(120)                               # someone else is speaking it
    try:
        words = []
        tts.synthesize(text, out_path, VOICES, rate=VOICE_RATE, words=words)
        try:
            if Path(out_path).stat().st_size == 0:
                raise OSError("no sound was made")       # never kept
            part = mp3.with_suffix(".part")
            shutil.copyfile(out_path, part)
            timing.write_text(json.dumps([list(w) for w in words]), encoding="utf-8")
            part.replace(mp3)
        except OSError:
            pass
        return words
    finally:
        with _VOICE_LOCK:
            _VOICE_BUSY.pop(key, None)
        busy.set()


_KEPT_VOICE = text_to_speech
VOICE_WORKERS = 6
_voice_pool = ThreadPoolExecutor(max_workers=VOICE_WORKERS)


def warm_voice(text):
    """Start speaking a text in the background, so it is ready when the scene needs it
    (only with the real, kept voice: a stand-in voice in a test is not kept)."""
    if not str(text or "").strip() or text_to_speech is not _KEPT_VOICE:
        return None

    def speak():
        out = _voice_dir() / f"warm_{threading.get_ident()}_{time.time_ns()}.mp3"
        try:
            text_to_speech(text, out)
        except Exception as e:
            print(f"  (voice not ready early: {str(e)[:70]})", flush=True)
        finally:
            out.unlink(missing_ok=True)
    return _voice_pool.submit(speak)


def warm_cards(board):
    """The question card's two voices, early."""
    if board.think_question.strip() and board.think_answer.strip():
        warm_voice("Pause and think. " + board.think_question.strip())
        warm_voice("Here's the answer. " + board.think_answer.strip())


def voice_timing(scene, mp3, timing_file):
    """Speak a scene's narration (plan step C1). Returns the sentence times
    [(sentence, start_s, end_s)], also saved as timing_file, or None when they are
    missing (then the scene is made as before)."""
    words = text_to_speech(scene.narration, mp3)
    try:
        words = [(str(w), float(a), float(b)) for w, a, b in words or []]
        times = video_beats.sentence_times(scene.narration, words) if words else None
    except (TypeError, ValueError):            # timing in an unknown shape: not used
        words, times = [], None
    try:
        timing_file.write_text(json.dumps({"words": words or [], "sentences": times}), encoding="utf-8")
    except OSError:
        pass
    return times


FAST_STEP = 1.0           # seconds each step shown without words stays on screen
FAST_MOST = 12.0          # seconds all of them take at most (many letters: each a little shorter)


def quick_steps_gap(scene, mp3, timing_file, times, work):
    """A scene with steps shown quickly (scene.fast_frames): FAST_STEP seconds of silence for
    each, put in the voice just before the sentence that tells the result; the timing file
    then has the times moved and "fast": [(caption, start, end)]. Returns the sentence times
    (moved). Without a result sentence, or when anything fails, the voice stays as it was."""
    fast = list(zip(scene.fast_frames, scene.fast_steps))
    if not fast or not times or len(times) != len(scene.beats) or not scene.step_frames:
        return times
    result = len(scene.step_frames) - 1                       # the last step is the result
    at = next((k for k, b in enumerate(scene.beats) if b.step == result), None)
    if at is None:
        return times
    start = float(times[at][1]) - 0.15
    step = min(FAST_STEP, FAST_MOST / len(fast))
    gap = step * len(fast)
    try:
        _ffmpeg(["-i", str(mp3), "-filter_complex",
                 f"[0:a]atrim=0:{start:.3f},asetpts=PTS-STARTPTS[a];"
                 f"[0:a]atrim=start={start:.3f},asetpts=PTS-STARTPTS,adelay={int(gap * 1000)}:all=1[b];"
                 "[a][b]concat=n=2:v=0:a=1[out]", "-map", "[out]", str(work)])
        shutil.move(str(work), str(mp3))
        data = json.loads(timing_file.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"    (quick steps shown with words: {str(e)[:80]})", flush=True)
        return times

    def moved(t):
        return float(t) + gap if float(t) >= start else float(t)
    data["words"] = [(w, moved(a), moved(b)) for w, a, b in data.get("words") or []]
    data["sentences"] = [(text, moved(a), moved(b)) for text, a, b in data.get("sentences") or times]
    data["fast"] = [(caption, start + k * step, start + (k + 1) * step, frame)
                    for k, (frame, caption) in enumerate(fast)]
    timing_file.write_text(json.dumps(data), encoding="utf-8")
    return [tuple(x) for x in data["sentences"]]


def thinking_pauses(scene, mp3, timing_file, times, work):
    """Silence after each sentence that needs time to sink in (video_beats.thinking_pause:
    bits, a calculation, what a result means), so a beginner can follow the maths; the
    words and sentences after it move with it, so the pictures stay with the voice.
    Returns the sentence times (moved); when anything fails, the voice stays as it was."""
    if not times:
        return times
    pauses = [(float(end) + 0.05, video_beats.thinking_pause(text)) for text, _, end in times[:-1]]
    pauses = [(at, gap) for at, gap in pauses if gap > 0]
    if not pauses:
        return times
    try:
        data = json.loads(timing_file.read_text(encoding="utf-8"))
        for at, gap in reversed(pauses):                 # the last first: earlier times do not move
            _ffmpeg(["-i", str(mp3), "-filter_complex",
                     f"[0:a]atrim=0:{at:.3f},asetpts=PTS-STARTPTS[a];"
                     f"[0:a]atrim=start={at:.3f},asetpts=PTS-STARTPTS,adelay={int(gap * 1000)}:all=1[b];"
                     "[a][b]concat=n=2:v=0:a=1[out]", "-map", "[out]", str(work)])
            shutil.move(str(work), str(mp3))
    except Exception as e:
        print(f"    (no pauses to think: {str(e)[:80]})", flush=True)
        return times

    def moved(t):
        return float(t) + sum(gap for at, gap in pauses if float(t) >= at)
    data["words"] = [(w, moved(a), moved(b)) for w, a, b in data.get("words") or []]
    data["sentences"] = [(text, moved(a), moved(b)) for text, a, b in data.get("sentences") or times]
    if data.get("fast"):
        data["fast"] = [(c, moved(a), moved(b), *rest) for c, a, b, *rest in data["fast"]]
    timing_file.write_text(json.dumps(data), encoding="utf-8")
    return [tuple(x) for x in data["sentences"]]


def _audio_seconds(path):
    return binaries.media_seconds(path, default=10.0)


# ---------- 3. The pictures ----------

def make_scene_diagram(scene, number, anchors=None):
    """Draw the still diagram of a scene. Returns a PNG path, or None. anchors: a dict
    that gets the boxes of the diagram's parts (in pixels of the PNG), when given."""
    if scene.diagram_type == "none" or scene.diagram_type.startswith("anim_"):
        return None
    original = diagram_tools._open_image
    diagram_tools._open_image = lambda path: None     # do not pop up windows
    try:
        name = f"video_{int(time.time())}_{number}"
        if scene.diagram_type == "sequence" and scene.sequence_participants and scene.sequence_messages:
            result = diagram_tools.sequence_picture(           # shaped like the card, no title
                scene.title, scene.sequence_participants, scene.sequence_messages, name, big=True)
            for points in (17, 19, 21, 23):                    # labels at least MESSAGE_LABEL_PX at 720p
                if "error" in result or message_label_px(result, scene.title) >= video_rules.MESSAGE_LABEL_PX:
                    break
                result = diagram_tools.sequence_picture(scene.title, scene.sequence_participants,
                                                        scene.sequence_messages, name, big=True, label_points=points)
        elif scene.diagram_type == "packet_header" and scene.header_fields:
            result = diagram_tools.header_picture(scene.title, scene.header_fields, name, big=True)
        elif scene.diagram_type in ("topology", "flowchart") and scene.topology_dot.strip():
            result = topology_for_card(scene, name)
        elif scene.diagram_type == "explainer" and scene.explainer_kind.strip():
            with visual_kit.bare():                    # the scene shows the title: give the figure the room
                result = explainers.draw_explainer(scene.explainer_kind, scene.explainer_inputs, name)
        elif scene.diagram_type == "course_slide":
            result = course_slide_png(scene, name)
        else:
            return None
        if "error" in result:
            print(f"    (diagram skipped: {result['error'][:80]})")
            return None
        if scene.diagram_type != "course_slide" and result.get("saved_to"):
            _, use = card_fit(result["saved_to"], scene.title)
            if use < CARD_USE_LEAST:          # a thin strip in the card cannot be read: the scene shows bullets
                print(f"    (diagram skipped: it fills only {use:.0%} of the card's height)", flush=True)
                return None
        if anchors is not None:
            anchors.update(result.get("anchors") or {})
        return result.get("saved_to")
    except Exception as e:
        print(f"    (diagram skipped: {str(e)[:80]})")
        return None
    finally:
        diagram_tools._open_image = original


def _figure_in_card(scene, number, total, captured):
    """An animated course figure drawn bare (no title of its own, margins cut) inside the
    slide's picture card, like a still figure: the scene's title above it, and the
    captions and the mascot clear of it. Same (frame_fn, length, step_times, anchors)."""
    frame_fn, natural, step_times, anchors = (tuple(captured) + (None, None))[:4]

    def bare_frame(t):
        with visual_kit.bare():
            return frame_fn(t)
    final = bare_frame(natural + 10)                    # everything drawn: the box that holds it all
    crop = visual_kit.content_box(final, visual_kit.bare_theme() is visual_kit.LIGHT)
    Path("diagrams").mkdir(exist_ok=True)
    still = Path("diagrams") / f"video_anim_{int(time.time() * 1000)}_{number}.png"
    final.crop(crop).save(still)
    slide, layout = draw_slide(scene.title, [], number, total, None, str(still))
    still.unlink(missing_ok=True)
    x1, y1, x2, y2 = layout["picture"]
    scale = layout["picture_scale"]
    size = (x2 - x1, y2 - y1)
    inner = layout["picture_crop"]
    crop = (crop[0] + inner[0], crop[1] + inner[1], crop[0] + inner[2], crop[1] + inner[3])

    last = {}

    def framed(t):
        if last.get("t") != t:                # the same moment again (a held step): the same frame
            img = slide.copy()
            img.paste(bare_frame(t).crop(crop).resize(size, Image.Resampling.BILINEAR), (x1, y1))
            last["t"], last["img"] = t, img
        return last["img"]

    def moved(box):
        if box is None:
            return None
        bx1, by1, bx2, by2 = box
        return (max(x1, x1 + (bx1 - crop[0]) * scale), max(y1, y1 + (by1 - crop[1]) * scale),
                min(x2, x1 + (bx2 - crop[0]) * scale), min(y2, y1 + (by2 - crop[1]) * scale))
    def bare_box(f, t):
        with visual_kit.bare():
            return f(t)
    placed = {name: ((lambda t, f=box: moved(bare_box(f, t))) if callable(box) else moved(box))
              for name, box in (anchors or {}).items() if name != "picture"}
    placed["picture"] = (x1, y1, x2, y2)
    return framed, natural, step_times, placed


SLIDE_WIDTH = 2800         # pixels of a lecture slide in a video: sharp when zoomed in on one line


CARD_USE_LEAST = 0.4       # nor one that fills less than this much of the card's height
GRAPHVIZ_PX = 96 / 72      # pixels a point at Graphviz's 96 dpi


def message_label_px(result, title):
    """How tall a still message diagram's labels are at 720p in the card (diagram_tools
    draws them at result["label_points"] points, 150 dpi)."""
    scale, _ = card_fit(result["saved_to"], title)
    return result.get("label_points", 15) * 150 / 72 * scale


def card_fit(png, title):
    """(scale, share of the card's height it fills) of a picture placed in a slide's card
    (as _place_picture places it)."""
    pic = Image.open(png).convert("RGB")
    pic = pic.crop(picture_margins(pic))
    _, room = _card(title)
    scale = min((_right() - 110) / pic.width, (room - 30) / pic.height, 1.5)
    return scale, pic.height * scale / room


def _dot_nodes(dot_code):
    """The node names of DOT code in the order its links name them."""
    names = []
    for stmt in re.split(r"[;\n{}]", re.sub(r"\[[^\]]*\]", "", dot_code)):
        parts = [p.strip() for p in re.split(r"--|->", stmt)]
        if len(parts) > 1:
            names += [p for p in parts if p]
    return list(dict.fromkeys(names))


def _dot_with(dot_code, extra):
    """The DOT code without its own rankdir, with these statements first in the graph."""
    code = re.sub(r"\brankdir\s*=\s*\"?\w+\"?\s*;?", "", dot_code)
    i = code.find("{")
    return code[:i + 1] + " " + extra + " " + code[i + 1:] if i != -1 else code


def topology_for_card(scene, name):
    """A network or flowchart drawn to fill the video's card: left to right, top down, or
    a long chain wrapped into 2 or 3 rows, with bigger text; the layout whose labels are
    biggest (at least LABEL_PX_GOOD when one can) while it fills at least CARD_USE_LEAST
    of the card's height. A picture whose labels would still be under LABEL_PX_LEAST, or
    that fills too little of the card, is not used (an error: the scene shows bullets)."""
    dot = scene.topology_dot
    nodes = _dot_nodes(dot)
    layouts = ["rankdir=LR;", "rankdir=TB;"]
    for rows in (2, 3):
        if len(nodes) >= 2 * rows:
            size = -(-len(nodes) // rows)
            groups = [nodes[i:i + size] for i in range(0, len(nodes), size)]
            layouts.append("rankdir=TB; " + " ".join("{rank=same; " + "; ".join(g) + ";}" for g in groups))
    best, tried = None, 0
    for k, layout in enumerate(layouts):
        for font in (18, 22, 26, 30, 34):
            code = _dot_with(dot, f"node [fontsize={font}]; edge [fontsize={font}]; nodesep=0.35; ranksep=0.45; "
                                  f"{layout}")              # (the sizes first: a row names its nodes)
            result = diagram_tools.draw_topology(code, f"{name}_{k}_{font}")
            tried += 1
            if "error" in result:
                continue
            scale, use = card_fit(result["saved_to"], scene.title)
            label = font * GRAPHVIZ_PX * scale
            fits = label >= LABEL_PX_GOOD and use >= CARD_USE_LEAST
            score = (fits, min(label, 30) + 20 * min(use, 1.0))
            if best is None or score > best[0]:
                best = (score, result, label, use)
    if best is None:
        return diagram_tools.draw_topology(dot, name)          # (its own error)
    _, result, label, use = best
    print(f"    (network drawn: labels {label:.0f} px, {use:.0%} of the card's height, best of {tried})", flush=True)
    if label < LABEL_PX_LEAST or use < CARD_USE_LEAST:
        return {"error": f"the picture would be too small to read (labels {label:.0f} px, {use:.0%} of the card)"}
    return result


def course_slide_png(scene, name):
    """The lecture slide of a "course_slide" scene, or only a part of it, saved as a
    PNG (plan step E1), with the box of each of its text lines ("line 3") as anchors,
    so the video can zoom in on the line being explained. If it cannot be drawn the
    scene shows its bullets."""
    png = slide_images.slide_png(scene.slide_file, scene.slide_number, width=SLIDE_WIDTH,
                                 on_convert=lambda: _say(STATUS.get(), "Getting a lecture slide ready..."))
    if not png:
        return {"error": f"no picture of {scene.slide_file}, slide {scene.slide_number}"}
    img = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = img.size
    zoom = video_rules.zoom_box(scene.slide_zoom) or (0.0, 0.0, 1.0, 1.0)
    if zoom != (0.0, 0.0, 1.0, 1.0):
        img = img.crop((int(zoom[0] * w), int(zoom[1] * h), int(zoom[2] * w), int(zoom[3] * h)))
    anchors = {}
    for k, line in enumerate(slide_lines.lines(scene.slide_file, scene.slide_number), start=1):
        l, t, r, b = line["box"]
        if l < zoom[0] or r > zoom[2] or t < zoom[1] or b > zoom[3]:
            continue                                  # not in the part shown
        anchors[f"line {k}"] = ((l - zoom[0]) * w, (t - zoom[1]) * h, (r - zoom[0]) * w, (b - zoom[1]) * h)
    out = Path("diagrams") / f"{name}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return {"saved_to": str(out), "anchors": anchors}


def make_scene_animation(scene, number=1, total=1):
    """For an animated scene, returns (drawing_function, natural_length_in_seconds,
    step_times or None).
    Returns None if the scene is not animated or the animation could not be built.
    An animated course figure is shown in the slide's card, under the scene's title."""
    kind = scene.diagram_type
    if not kind.startswith("anim_"):
        return None
    captured = []
    animation_tools._CAPTURE = captured
    try:
        if kind == "anim_message_exchange":
            result = animation_tools.animate_message_exchange(
                scene.title, scene.sequence_participants, scene.sequence_messages)
        elif kind == "anim_packet_flow":
            result = animation_tools.animate_packet_flow(
                scene.title, scene.flow_nodes, scene.flow_packets or 4)
        elif kind == "anim_sliding_window":
            result = animation_tools.animate_sliding_window(
                scene.window_total or 8, scene.window_size or 3)
        elif kind == "anim_dijkstra":
            result = animation_tools.animate_dijkstra(scene.graph_edges, scene.graph_source)
        elif kind == "anim_explainer":
            result = explainers.animate_explainer(scene.explainer_kind, scene.explainer_inputs)
        else:
            return None
        if "error" in result or not captured:
            print(f"    (animation skipped: {str(result.get('error', 'unknown'))[:80]})")
            return None
        if kind in ("anim_explainer", "anim_message_exchange"):   # in the picture card, margins cut
            return _figure_in_card(scene, number, total, captured[0])
        return captured[0]
    except Exception as e:
        print(f"    (animation skipped: {str(e)[:80]})")
        return None
    finally:
        animation_tools._CAPTURE = None


def render_animation_clip(frame_fn, natural, narration_seconds, out_path):
    """Speed the animation up or down (0.5x to 2x) so it fits the narration."""
    target = narration_seconds + 0.5
    speed = max(0.5, min(2.0, natural / target))
    duration = max(target, natural / speed)
    animation_tools.render_video(lambda t: frame_fn(t * speed), duration, out_path)


def title_lines(title, width):
    """A scene's title on at most two lines; a longer one ends with "..." (never cut in silence)."""
    return [line.replace(", ...", " ...") for line in textwrap.wrap(title, width=width, max_lines=2, placeholder=" ...")]


def _draw_slide_classic(title, bullets, number, total, out_path, diagram_png=None, shown=None, board=False):
    X_TEXT = 115
    dots_look = "classic"
    layout = {}
    img = Image.new("RGB", (W, H), "#0f172a")
    d = ImageDraw.Draw(img)
    regular = animation_tools.font_path()
    f_small = ImageFont.truetype(regular, 22)

    d.rectangle([0, 0, W, 12], fill="#38bdf8")
    small = bool(diagram_png) or board          # a board has its figure's title: nothing moves when it swaps
    y = 60 if small else 70
    top = y
    lines = title_lines(title, 34 if small else 30)
    for line in lines:
        rich.draw(d, (80, y), line, 46 if small else 54, "white", True, "la")   # math as math
        y += 58 if small else 66
    layout["title"] = (70, top - 6, _title_right(lines, animation_tools.font(46 if small else 54, True)), y)

    if diagram_png:
        # a big white card with the diagram inside
        card_top, room = _card(title)
        d.rounded_rectangle([80, card_top, _right(), card_top + room], radius=18, fill="white")
        layout.update(_place_picture(img, diagram_png, card_top, room))
    else:
        y += 30
        recap = video_cards.is_recap(number, total, bullets, diagram_png) and not board
        size, line_h, wrapped, gap = bullet_layout(bullets, y, X_TEXT)     # they always end above the captions
        mid = line_h // 2
        for k, (bullet, lines) in enumerate(zip(bullets, wrapped)):
            top = y
            visible = shown is None or (k < shown if isinstance(shown, int) else k in shown)
            if recap:                            # plan E2: a checklist, ticked as it is said
                video_cards.check_box(d, 92, y + mid, visible, "classic")
            elif visible:
                d.ellipse([80, y + mid - 7, 94, y + mid + 7], fill="#38bdf8")
            right = 0
            for line in lines:
                if visible or recap:
                    rich.draw(d, (115, y + mid), line, size, "#e2e8f0", False, "lm")
                right = max(right, 125 + d.textlength(line, font=animation_tools.font(size)))   # the widest line
                y += line_h
            layout[f"bullet {k + 1}"] = (70, top + 2, min(1210, int(right)), y + 2)
            y += gap

    d.text((80, H - 50), "RouSanGPT", font=f_small, fill="#94a3b8")
    # progress dots (plan E2), at the top when the mascot stands in the bottom-right corner
    video_cards.progress_dots(d, number, total, W - 80, 52 if mascot.enabled() else H - 38, dots_look)
    if out_path:
        img.save(out_path)
    return img, layout


def _wrap_px(text, size, width):
    """The text in lines that are each at most `width` pixels wide at this size."""
    font = animation_tools.font(size)
    lines, line = [], ""
    for word in str(text).split():
        trial = f"{line} {word}".strip()
        if line and font.getlength(trial) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + ([line] if line else [])


BULLET_SIZES = (48, 44, 40, 36, 33, 30, 28, 26, 24, 22, 20)


BULLET_GAP = 18, 44       # px between two bullets: at least, and at most when there is room


def bullet_layout(bullets, y_start, x_text=135):
    """(text size, line height, [lines of each bullet], gap) of a slide's bullets: as big as 48 px,
    smaller when they would reach the caption strip, measured in pixels. A bullet takes at
    most 2 lines; when even the smallest size does not fit, the last bullets are left out
    (fewer bullets, never one over the captions)."""
    width = _right() - x_text - 10
    bullets = list(bullets[:5])
    while bullets:
        for size in BULLET_SIZES:
            line_h = int(size * 1.33)
            wrapped = [_wrap_px(b, size, width) for b in bullets]
            if size != BULLET_SIZES[-1] and any(len(lines) > 2 or len(lines) == 2 and len(lines[1]) < 8
                                                for lines in wrapped):
                continue                      # (never a second line with only "= 40" on it)
            wrapped = [lines[:2] for lines in wrapped]
            text = sum(len(lines) * line_h for lines in wrapped)
            spare = (bottom() - y_start - text) // len(bullets)
            if spare >= BULLET_GAP[0]:
                return size, line_h, wrapped, min(spare, BULLET_GAP[1])
        bullets = bullets[:-1]
    return BULLET_SIZES[-1], int(BULLET_SIZES[-1] * 1.33), [], BULLET_GAP[0]


def picture_margins(pic, pad=20):
    """The box around what is drawn on a picture (the pixels that differ from its
    background, the colour of its corners), plus pad pixels."""
    corner = pic.getpixel((1, 1))
    empty = Image.new("RGB", pic.size, corner)
    mask = ImageChops.difference(pic, empty).convert("L").point(lambda v: 255 if v > 24 else 0)
    box = mask.getbbox()
    if not box:
        return (0, 0, pic.width, pic.height)
    return (max(0, box[0] - pad), max(0, box[1] - pad), min(pic.width, box[2] + pad), min(pic.height, box[3] + pad))


def _place_picture(img, diagram_png, card_top, room):
    """Paste a figure in the slide's card, its empty margins cut off first so it is as big
    as it can be. Returns the layout: "picture" (its box on the slide), "picture_scale"
    and "picture_crop" (the part of the PNG that is shown), so the boxes of the figure's
    parts can be found on the slide."""
    pic = Image.open(diagram_png).convert("RGB")
    crop = picture_margins(pic)
    pic = pic.crop(crop)
    scale = min((_right() - 110) / pic.width, (room - 30) / pic.height, 1.5)
    pic = pic.resize((max(1, int(pic.width * scale)), max(1, int(pic.height * scale))), Image.Resampling.LANCZOS)
    at = (80 + (_right() - 80 - pic.width) // 2, card_top + (room - pic.height) // 2)
    img.paste(pic, at)
    return {"picture": (at[0], at[1], at[0] + pic.width, at[1] + pic.height), "picture_scale": scale,
            "picture_crop": crop}


def picture_box(layout, box):
    """A box in pixels of the figure's PNG -> the same part on the slide (None if cut off)."""
    x0, y0 = layout["picture"][:2]
    sc = layout["picture_scale"]
    cx, cy = layout.get("picture_crop", (0, 0))[:2]
    a, b, c, d = box
    out = (x0 + (a - cx) * sc, y0 + (b - cy) * sc, x0 + (c - cx) * sc, y0 + (d - cy) * sc)
    px1, py1, px2, py2 = layout["picture"]
    if out[2] <= px1 or out[0] >= px2 or out[3] <= py1 or out[1] >= py2:
        return None
    return (max(px1, out[0]), max(py1, out[1]), min(px2, out[2]), min(py2, out[3]))


def _title_right(lines, font):
    """Where the title's text ends (its box for pointers: a ring around the title, not
    around the whole top of the slide), never past the progress dots."""
    width = max((font.getlength(line) for line in lines), default=200)
    return int(min(_right() - 60, 80 + width + 14))


def _card(title):
    """(top, height) of a slide's picture card: it starts right under the title (one line
    of title leaves more room for the picture) and ends above the captions."""
    top = 60 + 58 * len(title_lines(title, 34)) + 14
    return top, _room() + 190 - top


CAPTION_STRIP = 110        # px at the bottom of every scene kept for the captions


def bottom():
    """Where a scene's pictures, cards and bullets must end: above the caption strip."""
    return H - CAPTION_STRIP if settings.captions() else H - 55


def _room():
    """How tall the picture area is (from y = 190): it ends above the caption strip."""
    return bottom() - 10 - 190


NARROW = contextvars.ContextVar("narrow_slide", default=0)    # a bullet slide that leaves room for the notebook


def _right():
    """The right edge of a slide's card: a margin before the mascot in the corner when it is on,
    or before the notebook's page (NARROW)."""
    right = 1200 if not mascot.enabled() else min(1060, mascot.place()[0] + mascot._offset()[0] - 20)
    return min(right, NARROW.get()) if NARROW.get() else right


def notebook_room(scene):
    """Where a scene of bullets must end so that the notebook's page never covers them (0: no page)."""
    import notebook
    if scene.diagram_type != "none" or not scene.beats or not settings.notebook() or \
            not notebook.calculations(scene.beats):
        return 0
    return notebook.layout((W, H), slide_card(scene.title))[1][0] - 20


def draw_slide(title, bullets, number, total, out_path, diagram_png=None, shown=None, board=False):
    """A slide in the look chosen in Settings (Minimal, Classic, Frutiger Aero, Cybercore or Y2K).
    shown: how many bullets are shown, or the set of their numbers from 0 (None: all). Saved to out_path when it is given.
    board: the bullets are a lesson's board notes (never drawn as a recap checklist).
    Returns (picture, layout): layout has the box of the title, of each bullet
    ("bullet 1"...) and of the picture, in pixels."""
    look = settings.look()
    if look == "classic":
        return _draw_slide_classic(title, bullets, number, total, out_path, diagram_png, shown, board)
    return _draw_slide_styled(title, bullets, number, total, out_path, diagram_png, look, shown, board)


def _draw_slide_styled(title, bullets, number, total, out_path, diagram_png=None, look="aero", shown=None,
                       board=False):
    """A slide in the Minimal, Aero, Cybercore or Y2K look: the look's background, a panel
    behind the bullets (or a card around the picture), its bullets and title effect."""
    X_TEXT = 135
    dots_look = look
    img = looks.background(look, False).copy()
    if diagram_png:
        card_top, room = _card(title)
        img = looks.panel(img, [80, card_top, _right(), card_top + room], look, card=True)
    elif bullets:
        img = looks.panel(img, [60, 215, _right() + 20, bottom() - 4], look)
    d = ImageDraw.Draw(img)
    regular = animation_tools.font_path()
    f_small = ImageFont.truetype(regular, 22)

    looks.title(d, "", look, False)                     # the look's top bar
    layout = {}
    small = bool(diagram_png) or board          # a board has its figure's title: nothing moves when it swaps
    y = 60 if small else 70
    top = y
    size = (42 if small else 50) if look == "cybercore" else (46 if small else 54)
    lines = title_lines(title, 34 if small else 30)
    title_font = animation_tools.mono_font if look == "cybercore" else animation_tools.font
    for line in lines:                                                      # never upper case (math)
        looks.title_text(d, (80, y), line, size, look, False, title_font)
        y += 58 if small else 66
    layout["title"] = (70, top - 6, _title_right(lines, title_font(size, True)), y)

    if diagram_png:
        layout.update(_place_picture(img, diagram_png, card_top, room))
    else:
        y = max(y + 30, 245)
        recap = video_cards.is_recap(number, total, bullets, diagram_png) and not board
        size, line_h, wrapped, gap = bullet_layout(bullets, y, X_TEXT)     # they always end above the captions
        mid = line_h // 2
        for k, (bullet, lines) in enumerate(zip(bullets, wrapped)):
            top = y
            visible = shown is None or (k < shown if isinstance(shown, int) else k in shown)
            if recap:                            # plan E2: a checklist, ticked as it is said
                video_cards.check_box(d, 106, y + mid, visible, look)
            elif visible:
                looks.bullet(d, 106, y + mid, look)
            right = 0
            for line in lines:
                if visible or recap:
                    rich.draw(d, (135, y + mid), line, size, looks.slide_text_color(look), anchor="lm")
                right = max(right, 145 + d.textlength(line, font=animation_tools.font(size)))   # the widest line
                y += line_h
            layout[f"bullet {k + 1}"] = (80, top + 2, min(1210, int(right)), y + 2)
            y += gap

    d.text((80, H - 50), "RouSanGPT", font=f_small, fill="#94a3b8")
    # progress dots (plan E2), at the top when the mascot stands in the bottom-right corner
    video_cards.progress_dots(d, number, total, W - 80, 52 if mascot.enabled() else H - 38, dots_look)
    if out_path:
        img.save(out_path)
    return img, layout


# ---------- 4. Putting it together ----------

def _x264():
    """The encoder settings of the chosen video quality (Settings > Videos)."""
    return binaries.x264_args(settings.light_videos())


FFMPEG_TIMEOUT = 900          # an encoding that takes this long has hung (normal ones finish in minutes)


def _ffmpeg(args, cwd=None):
    binaries.run_ffmpeg(args, timeout=FFMPEG_TIMEOUT, cwd=cwd)


def _open_file(path):
    binaries.open_file(path)


SCENE_WORKERS = 3          # scenes made at the same time


def _make_clip(i, scene, animation, diagram_png, total, tmp, diagram_anchors=None):
    """The narrated clip of one scene. Returns its path. With the mascot on, it is made
    with the mascot; if that fails, again without it."""
    clip, mp3 = tmp / f"s{i}.mp4", tmp / f"s{i}.mp3"
    timing_file = tmp / f"s{i}.timing.json"
    times = voice_timing(scene, mp3, timing_file)
    times = quick_steps_gap(scene, mp3, timing_file, times, tmp / f"s{i}.gap.mp3")
    times = thinking_pauses(scene, mp3, timing_file, times, tmp / f"s{i}.pause.mp3")
    seconds = _audio_seconds(mp3)
    for with_mascot in ([True, False] if mascot.enabled() else [False]):
        try:
            _clip_pictures(i, scene, animation, diagram_png, total, tmp, diagram_anchors, mp3, clip, timing_file,
                           times, seconds, with_mascot)
            return clip
        except Exception as e:
            if not with_mascot:
                raise
            print(f"    (scene {i} made without the mascot: {str(e)[:100]})", flush=True)
    return clip


def _clip_pictures(i, scene, animation, diagram_png, total, tmp, diagram_anchors, mp3, clip, timing_file,
                   times, seconds, with_mascot):
    holder = {}
    source = (lambda t, box: holder["mascot"].hand(t, box) if "mascot" in holder else None) if with_mascot else None
    timed = None
    if scene.beats and times and len(times) == len(scene.beats):
        try:
            kept = json.loads(timing_file.read_text(encoding="utf-8"))
            words = kept.get("words") or []
            timed = scene_frames(scene, i, total, animation, diagram_png, times, seconds,
                                 words=words, diagram_anchors=diagram_anchors, pointer_source=source,
                                 quick=kept.get("fast") or None)
        except Exception as e:
            print(f"    (scene {i} not timed to the voice: {str(e)[:100]})", flush=True)
    pointing = None
    if timed:
        frame_fn, duration, pointing = timed
        frame_fn, pointing = _with_notebook(scene, times, frame_fn, pointing)
    elif animation:
        speed, duration = _fit(animation[1], seconds)
    else:
        duration = seconds + PAUSE
    overlay = None
    if with_mascot:                        # plan D: the talking mascot, laid over the scene
        holder["mascot"] = mascot.Timeline(duration, mp3, _mood_at(scene, i, total, times), pointing,
                                           seed=i * 7919 + len(scene.narration), light=settings.light_videos())
        pattern = holder["mascot"].write(tmp / f"m{i}")
        overlay = (tmp / f"m{i}" / pattern, *mascot.place(), mascot.FPS)
    silent = tmp / f"a{i}.mp4"
    if timed:                              # plan C: the pictures follow the voice
        animation_tools.render_video(frame_fn, duration, silent, overlay)
        _with_voice(silent, mp3, clip)
    elif animation:
        frame_fn = animation[0]
        sped = (lambda t: frame_fn(t * speed))
        if scene.beats and times:             # its calculations in the notebook too
            sped, _ = _with_notebook(scene, times, sped, None)
        animation_tools.render_video(sped, duration, silent, overlay)
        _with_voice(silent, mp3, clip)
    else:
        png = tmp / f"s{i}.png"
        draw_slide(scene.title, scene.bullets, i, total, png, diagram_png)
        still_clip(png, mp3, clip, overlay=overlay)


def _with_notebook(scene, times, frame_fn, pointing):
    """The scene with the notebook (notebook.py): from its first calculation on, the slide
    moves left and each calculation is written on a page beside it as it is said; the
    mascot's hand follows what moved. Unchanged when the scene works nothing out or the
    notebook is off in Settings."""
    import notebook
    if not settings.notebook():
        return frame_fn, pointing
    card = slide_card(scene.title)
    still = bool(notebook_room(scene))        # its bullets end before the page: nothing has to move
    page_bottom = mascot.place()[1] + mascot._offset()[1] - 12 if mascot.enabled() else bottom()
    framed, q = notebook.with_notebook(scene.beats, times, frame_fn, card, page_bottom, still)
    if framed is frame_fn:
        return frame_fn, pointing
    print(f"    (notebook: {len(notebook.calculations(scene.beats))} calculations written beside the slide)", flush=True)
    if pointing is None:
        return framed, None
    if still:
        return framed, pointing
    return framed, lambda t: notebook.moved(pointing(t), card, q(t), (W, H), page_bottom)


def _fit(natural, narration_seconds):
    """(speed, duration) of an animation sped up or slowed down (0.5x to 2x) to fit the voice."""
    target = narration_seconds + 0.5
    speed = max(0.5, min(2.0, natural / target))
    return speed, max(target, natural / speed)


def _mood_at(scene, i, total, times):
    """The mascot's mood at each moment: the mood of the beat being spoken (a check stamp
    makes it proud, a cross nervous: plan D2), else happy in the first scene, proud in
    the last and calm in between."""
    default = "happy" if i == 1 else "proud" if i == total else "calm"
    beats = scene.beats
    if not (beats and times and len(times) == len(beats)):
        return lambda t: default
    starts = [start for _, start, _ in times]
    moods = ["proud" if b.effect == "check" else "nervous" if b.effect == "cross" else b.mood for b in beats]

    def at(t):
        k = bisect.bisect_right(starts, t) - 1
        return moods[max(k, 0)]
    return at


def _with_voice(silent, mp3, clip):
    _ffmpeg([
        "-i", str(silent), "-i", str(mp3),
        "-af", "apad",                  # silence after the narration
        "-c:v", "copy", "-c:a", "aac", "-ar", "44100", "-ac", "2",
        "-shortest", str(clip),
    ])


PAUSE = 0.6                # seconds after the narration of a slide


def _zoomed(img, t, duration):
    """The slow zoom of plan B2, drawn here (so pointers drawn later stay in place)."""
    z = 1 + ZOOM * min(1.0, t / max(duration, 0.1))
    w, h = W / z, H / z
    return img.resize((W, H), Image.Resampling.BILINEAR,
                      box=((W - w) / 2, (H - h) / 2, (W + w) / 2, (H + h) / 2))


def scene_frames(scene, i, total, animation, diagram_png, times, seconds, words=None,
                 diagram_anchors=None, pointer_source=None, quick=None):
    """Plans C2 to C4: (frame_function, duration) of a scene whose pictures follow its
    beats, or None when there is nothing to time (then it is made as before).
    times: [(sentence, start_s, end_s)] of the beats' sentences; words: the spoken words
    (for "look HERE"); diagram_anchors: the boxes of a still diagram's parts.
    pointer_source(t, box): where a pointer comes from (the mascot's hand), or None."""
    beats = scene.beats
    light = settings.light_videos()
    if animation:
        frame_fn, natural, step_times, anchors = (tuple(animation) + (None, None))[:4]
        anchors = anchors or {}
        pairs = video_beats.step_anchors(beats, times, step_times, scene.step_frames or None)
        if pairs and quick and step_times:            # the quick steps: one every FAST_STEP seconds, in the gap
            extra = [(float(start), step_times[frame]) for _, start, _, frame in quick if frame < len(step_times)]
            merged = sorted(pairs + extra)
            if all(r1 > r0 and a1 > a0 for (r0, a0), (r1, a1) in zip(merged, merged[1:])):
                pairs = merged
        end = seconds + 0.5
        if pairs:
            at = video_beats.warp(pairs, natural, end)
            duration = max(end, pairs[-1][0] + (natural - pairs[-1][1]))
        else:                                 # nothing to time: speed it to fit, as before
            if not any(b.point_at or b.effect for b in beats):
                return None
            speed = max(0.5, min(2.0, natural / end))
            duration = max(end, natural / speed)
            at = (lambda t: t * speed)

        last = {}

        def figure_at(t):
            a = at(t)                         # while the voice holds a step, a stays the same:
            if last.get("a") != a:            # the frame is drawn once and reused
                last["a"], last["img"] = a, frame_fn(a)
            return last["img"], 1.0
        base, board_end = _with_board(scene, i, total, times, figure_at)

        def box_of(name, t):
            value = anchors.get(name)
            return value(at(t)) if callable(value) else value
        names = list(anchors)
    else:
        base, slide_boxes, duration = _slide_base(scene, i, total, diagram_png, times, seconds, light,
                                                  diagram_anchors)
        names = list(slide_boxes)

        def box_of(name, t):
            return slide_boxes.get(name)
    lookup = {n.lower(): n for n in names}
    items = _overlay_items(scene, times, words, duration)
    if animation:                             # nothing of the figure is pointed at while the board shows
        items = [item for item in items if item["start"] >= board_end]
    slide_zoom = not animation and not light
    camera = None
    if not animation and diagram_png and scene.diagram_type == "course_slide":
        lens, rows, card = _slide_lens(scene, i, total, diagram_png)
        moving = slide_camera(beats, times, slide_boxes, rows, duration, card)
        if moving:                            # zoom in on each line as it is explained, then out
            camera, arrival, out_at = moving
            for item in items:                # a line's box is drawn once the camera is on it
                item["start"] = arrival(item["start"])
                item["end"] = max(item["start"] + video_fx.EFFECT, min(item["end"], out_at))

            def base(t):
                cam = camera(t)
                return lens(cam), cam

    def zoom_at(t):
        if camera:
            return camera(t)
        return 1 + ZOOM * min(1.0, t / max(duration, 0.1)) if slide_zoom else 1.0

    def on_screen(item):
        """The item from when its target is drawn (a figure's part may come in a later
        step), or None when it never is while the item lasts."""
        name = lookup.get(item["target"].lower())
        t = item["start"]
        while name and t < item["end"]:
            if box_of(name, t) is not None:
                return {**item, "start": t, "end": max(item["end"], t + 1.0)} if t > item["start"] else item
            t += 0.1
        return None
    items = [seen for seen in map(on_screen, items) if seen]

    def pointing(t):
        """The middle of what is being pointed at now (the mascot points there), or None."""
        for item in items:
            if item["kind"] == "pointer" and item["start"] <= t < item["end"]:
                name = lookup.get(item["target"].lower())
                box = _zoom_box(box_of(name, t), zoom_at(t)) if name else None
                if box:
                    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        return None
    default_style = video_fx.LOOK_POINTER.get(settings.look(), "arrow")

    def frame(t):
        img, z = base(t)
        for item in items:
            if not item["start"] <= t < item["end"] + video_fx.FADE_OUT:
                continue
            name = lookup.get(item["target"].lower())
            box = _zoom_box(box_of(name, t), z) if name else None
            if box is None:
                continue
            if camera and not (box[0] >= card[0] - 4 and box[2] <= card[2] + 4 and box[1] >= card[1] - 4 and
                               box[3] <= card[3] + 4):
                continue                      # a part the camera does not show now: never drawn over the title
            since = t - item["start"]
            alpha = 1.0 if t < item["end"] else 1 - (t - item["end"]) / video_fx.FADE_OUT
            if item["kind"] == "emphasis":
                img = video_fx.emphasis(img, item["effect"], box, since / video_fx.EFFECT, alpha)
            elif item["kind"] == "motion":
                start = item.get("from")
                start_box = _zoom_box(box_of(lookup.get(start.lower()), t), z) if start and lookup.get(
                    start.lower()) else None
                origin = video_fx._center(start_box) if start_box else (60, H / 2)
                img = video_fx.packet(img, origin, video_fx._center(box), since / 1.0)
            else:
                style = item["effect"] if item["effect"] in video_beats.POINTERS else default_style
                source, tip = (pointer_source(t, box) if pointer_source else None), None
                if style == "arrow" and name.lower().startswith("bullet"):
                    beside, tip = video_fx.bullet_arrow(box)          # to the middle of the whole bullet's right side,
                    source = source or beside                          # from the mascot's hand or from the right
                if style == "arrow":                                   # one that would cross a label: a circle
                    if "style" not in item:                            # (decided once, where it starts)
                        t0 = item["start"]
                        box0 = _zoom_box(box_of(name, t0), zoom_at(t0)) or box
                        start0 = (pointer_source(t0, box0) if pointer_source else None) or \
                            (video_fx.bullet_arrow(box0)[0] if tip else video_fx.default_source(box0))
                        labels = [_zoom_box(box_of(n, t0), zoom_at(t0)) for n in names if n != name]
                        item["style"] = video_fx.arrow_or_circle(box0, start0, labels,
                                                                 video_fx.bullet_arrow(box0)[1] if tip else None)
                    style = item["style"]
                avoid = [_zoom_box(box_of(n, t), z) for n in names
                         if n != name and n.lower().startswith("bullet")]     # never cross out a bullet
                img = video_fx.pointer(img, style, box, since, alpha, source, label=name, light=light,
                                       avoid=avoid, tip=tip if style == "arrow" else None)
        return img
    return frame, duration, pointing


BOARD_SWAP = 0.6       # seconds the board takes to give way to the figure
BOARD_FIRST = False    # a lesson's board before its figure: off (a scene with a picture opens on it, and its
                       # empty structure waits for the steps; never on a lone bullet)


def _with_board(scene, i, total, times, figure_at):
    """While a scene's lesson is taught before its figure (what GF means, what mod
    means...), the screen is a board on which each term is written as it is said, like
    a teacher's; the figure comes in when the narration turns to it. Returns
    (base(t), time the board ends: 0 without a board)."""
    if not BOARD_FIRST:                       # the picture is on screen from the first second
        return figure_at, 0.0
    try:
        lesson = video_beats.scene_steps(scene).get("lesson")
    except Exception:
        lesson = None
    notes, end = video_beats.board_notes(scene, scene.beats, lesson)
    if not notes or end >= len(times):
        return figure_at, 0.0
    board_end = times[end][1]
    timed = [(times[k][1], note) for k, note in notes if times[k][1] < board_end]
    if not timed:
        return figure_at, 0.0
    boards = {}

    def board(n):
        """The board with the first n notes (the last 5 shown), and its layout."""
        if n not in boards:
            shown = [note for _, note in timed[:n]][-5:]
            boards[n] = draw_slide(scene.title, shown, i, total, None, board=True)
        return boards[n]

    def base(t):
        if t >= board_end + BOARD_SWAP:
            return figure_at(t)
        n = max(1, sum(1 for start, _ in timed if start <= t))     # never a blank board: the first note is up
        img, layout = board(n)
        since = (t - timed[n - 1][0]) / video_fx.EFFECT
        if n > 1 and 0 <= since < 1:          # the newest note is written
            before = board(n - 1)[0]
            box = layout.get(f"bullet {n}") if n <= 5 else None
            img = video_fx.reveal(before, img, box, "fade_in", since) if box else \
                Image.blend(before.convert("RGB"), img.convert("RGB"), video_fx.ease(since))
        if t >= board_end:                   # the board gives way to the figure
            figure = figure_at(t)[0]
            q = video_fx.ease((t - board_end) / BOARD_SWAP)
            img = Image.blend(img.convert("RGB"), figure.convert("RGB"), q)
        return img, 1.0
    return base, board_end


def _zoom_box(box, z):
    """A box of the slide after the slow zoom z (around the middle of the frame), or after
    a camera (x0, y0, z): the frame shows from (x0, y0), z times bigger."""
    if box is None:
        return None
    if isinstance(z, tuple):
        x0, y0, zz, cx, cy = z
        return tuple((cx if k % 2 == 0 else cy) + (v - (x0 if k % 2 == 0 else y0)) * zz for k, v in enumerate(box))
    if z == 1.0:
        return box
    cx, cy = W / 2, H / 2
    x1, y1, x2, y2 = box
    return (cx + (x1 - cx) * z, cy + (y1 - cy) * z, cx + (x2 - cx) * z, cy + (y2 - cy) * z)


# ---------- A lecture slide: the camera zooms in on the line being explained ----------
LINE_TEXT_PX = 24          # the text of the line explained is about this tall when zoomed in (at 720p)
LINE_TEXT_MOST = 28        # and never taller
LINE_TEXT_LEAST = 18       # nor smaller, unless the whole line would not fit in the card
LINE_ZOOM_MOST = 3.0
LINE_ZOOM_LEAST = 1.15     # a zoom smaller than this is not worth the move
LINE_MARGIN = 40           # pixels around the line, inside the card
CAMERA_MOVE = 0.8          # seconds a zoom takes
CAMERA_HI = 2              # the zoomed card is cut from a picture this many times bigger: sharp text
LETTER = 1.0               # a line's text is as tall as its row box (measured on the frames: smaller made it too big)

# A camera is (x0, y0, z, cx, cy): the card's content from (x0, y0) is shown z times bigger
# in the card, whose top left corner is (cx, cy). Only the card zooms: the title, the
# captions and the mascot's corner stay as they are.


def slide_card(title):
    """(left, top, right, bottom) of a slide's picture card."""
    top, room = _card(title)
    return (80, top, _right(), top + room)


ZOOM_LOG = []      # what each line zoom showed, while a video is made (video_rules.write_check reads it)


def zoom_record(sentence, name, boxes, camera, card):
    """{"sentence", "line", "cut"}: the lines a zoom's window cuts at its edge (none: [])."""
    cw, ch = card[2] - card[0], card[3] - card[1]
    x0, y0, z = camera[0], camera[1], camera[2]
    window = (x0, y0, x0 + cw / z, y0 + ch / z)
    cut = [n for n, b in boxes.items() if n.lower().startswith("line ") and _cuts(window, b)]
    return {"sentence": sentence, "line": name, "zoom": round(z, 2), "cut": cut}


def card_out(card):
    """The camera that shows the whole card."""
    return (float(card[0]), float(card[1]), 1.0, float(card[0]), float(card[1]))


OUT = card_out((0, 0, W, H))   # (the whole frame: kept for callers without a card)


def _cuts(window, line, slack=2.0):
    """True when a text line is partly inside the window: it would be cut at its edge."""
    inside = (min(window[2], line[2]) - max(window[0], line[0]) > slack and
              min(window[3], line[3]) - max(window[1], line[1]) > slack)
    whole = (line[0] >= window[0] - slack and line[2] <= window[2] + slack and
             line[1] >= window[1] - slack and line[3] <= window[3] + slack)
    return inside and not whole


def line_camera(box, row_px, card=(0, 0, W, H), others=()):
    """The camera that shows a line of a slide (its box on the frame, its text rows row_px
    tall) with its text about LINE_TEXT_PX tall (never more than LINE_TEXT_MOST), the
    whole line and LINE_MARGIN around it inside the card, as near its middle as the card
    allows. No other text line (others: their boxes) is cut at the window's edge: the
    window takes it in whole (zooming out as needed). A line too wide: the whole card."""
    cw, ch = card[2] - card[0], card[3] - card[1]
    letters = max(1.0, row_px * LETTER)
    z = min(LINE_TEXT_PX / letters, LINE_TEXT_MOST / letters, LINE_ZOOM_MOST)
    want = list(box)                                   # what must be seen whole
    for _ in range(12):
        bw, bh = max(1.0, want[2] - want[0]), max(1.0, want[3] - want[1])
        z = min(z, (cw - 2 * LINE_MARGIN) / bw, (ch - 2 * LINE_MARGIN) / bh)
        if z < LINE_ZOOM_LEAST:
            return card_out(card)
        cx, cy = (want[0] + want[2]) / 2, (want[1] + want[3]) / 2
        x0 = min(max(float(card[0]), cx - cw / 2 / z), card[2] - cw / z)
        y0 = min(max(float(card[1]), cy - ch / 2 / z), card[3] - ch / z)
        window = (x0, y0, x0 + cw / z, y0 + ch / z)
        cut = [o for o in others if _cuts(window, o)]
        if not cut:
            return (x0, y0, z, float(card[0]), float(card[1]))
        for o in cut:                                  # take the cut line in whole, and look again
            want = [min(want[0], o[0]), min(want[1], o[1]), max(want[2], o[2]), max(want[3], o[3])]
    return card_out(card)


def _between(a, b, q, card=(0, 0, W, H)):
    """The camera part of the way (q from 0 to 1) from a to b: its middle and its zoom
    move smoothly (the zoom evenly in steps that feel the same, big or small)."""
    if q <= 0:
        return a
    if q >= 1:
        return b
    import math
    cw, ch = card[2] - card[0], card[3] - card[1]
    za, zb = a[2], b[2]
    z = math.exp(math.log(za) + (math.log(zb) - math.log(za)) * q)
    ca = (a[0] + cw / 2 / za, a[1] + ch / 2 / za)
    cb = (b[0] + cw / 2 / zb, b[1] + ch / 2 / zb)
    mx, my = ca[0] + (cb[0] - ca[0]) * q, ca[1] + (cb[1] - ca[1]) * q
    x0 = min(max(float(card[0]), mx - cw / 2 / z), card[2] - cw / z)       # never past the card's edges
    y0 = min(max(float(card[1]), my - ch / 2 / z), card[3] - ch / z)
    return (x0, y0, z, a[3], a[4])


def slide_camera(beats, times, boxes, rows, duration, card=(0, 0, W, H)):
    """(camera(t), arrival(t), when it zooms out) of a lecture slide scene: the camera
    starts on the whole card, moves to the line each sentence explains (its point_at
    "line k") so that it arrives as the sentence starts, holds there over the sentences
    that name no line, and zooms back out at the end. arrival(t): when the move going on
    at t is over (a line's box is drawn once the camera is there). None when no sentence
    names a line."""
    out = card_out(card)
    moves, current, last_start = [], out, -1.0
    for k, beat in enumerate(beats):
        name = beat.point_at
        if not name.lower().startswith("line ") or name not in boxes:
            continue
        others = [b for n, b in boxes.items() if n != name and n.lower().startswith("line ")]
        target = line_camera(boxes[name], rows.get(name, boxes[name][3] - boxes[name][1]), card, others)
        ZOOM_LOG.append(zoom_record(beat.sentence, name, boxes, target, card))   # for the video's check
        start = times[k][1]
        if target == current:
            continue
        begin = max(last_start + 0.4, start - CAMERA_MOVE * 0.6, 0.0)
        moves.append((begin, current, target))
        current, last_start = target, start
    if not moves:
        return None
    end_begin = max(moves[-1][0] + CAMERA_MOVE, min(times[-1][2], duration - CAMERA_MOVE - 0.1))
    moves.append((end_begin, current, out))

    def camera(t):
        cam = out
        for begin, frm, to in moves:
            if t < begin:
                break
            cam = _between(frm, to, video_fx.ease((t - begin) / CAMERA_MOVE), card)
        return cam

    def arrival(t):
        for begin, _, _ in moves:
            if begin <= t < begin + CAMERA_MOVE:
                return begin + CAMERA_MOVE
        return t
    return camera, arrival, end_begin


def _slide_lens(scene, i, total, diagram_png):
    """(frame(camera), {line: its row height on the frame}, card) of a lecture slide
    scene: the frame with its card seen through the camera, cut from a card CAMERA_HI times
    bigger whose slide is drawn from its full picture, so the text stays sharp when zoomed
    in. The title, the captions' strip and the mascot's corner never change."""
    img, layout = draw_slide(scene.title, scene.bullets, i, total, None, diagram_png)
    card = slide_card(scene.title)
    big = img.resize((W * CAMERA_HI, H * CAMERA_HI), Image.Resampling.BICUBIC)
    rows = {}
    if "picture" in layout:
        pic = Image.open(diagram_png).convert("RGB")
        crop = layout.get("picture_crop") or (0, 0, pic.width, pic.height)
        x1, y1, x2, y2 = layout["picture"]
        pic = pic.crop(crop).resize((int((x2 - x1) * CAMERA_HI), int((y2 - y1) * CAMERA_HI)),
                                    Image.Resampling.LANCZOS)
        big.paste(pic, (int(x1 * CAMERA_HI), int(y1 * CAMERA_HI)))
        zoom = video_rules.zoom_box(scene.slide_zoom) or (0.0, 0.0, 1.0, 1.0)
        shown_h = (zoom[3] - zoom[1])
        scale = layout["picture_scale"] * Image.open(diagram_png).height / max(shown_h, 1e-6)   # frame px per slide
        for k, line in enumerate(slide_lines.lines(scene.slide_file, scene.slide_number), start=1):
            rows[f"line {k}"] = float(line.get("size") or (line["box"][3] - line["box"][1])) * scale
    cw, ch = int(card[2] - card[0]), int(card[3] - card[1])
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw - 1, ch - 1], radius=18, fill=255)
    last = {}

    def frame(cam):
        if last.get("cam") != cam:
            x0, y0, z = cam[:3]
            if z == 1.0 and (x0, y0) == (card[0], card[1]):
                shown = img
            else:
                box = tuple(v * CAMERA_HI for v in (x0, y0, x0 + cw / z, y0 + ch / z))
                inside = big.resize((cw, ch), Image.Resampling.BILINEAR, box=box)
                shown = img.copy()
                shown.paste(inside, (int(card[0]), int(card[1])), mask)
            last["cam"], last["img"] = cam, shown
        return last["img"]
    return frame, rows, card

HIGHLIGHT_PICTURES = ("packet_header", "explainer", "anim_explainer")   # their parts get a box, never an arrow
PART_PICTURES = ("course_slide", "topology", "flowchart")   # a box around the line or part being explained, and
                                                            # never around (or an arrow at) the whole picture
_POINTING = re.compile(r"\b(?:look|here|notice|see|watch)\b", re.I)    # a sentence that points
_POINTING_SOFT = re.compile(r"\b(?:this|these)\b(?! (?:chapter|video|part|lesson|scene|course|week|section|"
                            r"topic|time|way|means|matters)\b)", re.I)     # "in this chapter" points at nothing


def _overlay_items(scene, times, words, duration):
    """What is drawn over the picture, and when: emphasis, pointers and motion paths
    (plans C3 and C4), from the beats.
    - A picture that highlights its parts (a header's field, a figure's part or row)
      gets a box around the part, never an arrow too.
    - Other pictures: an arrow only on a sentence that points ("look", "here", "this",
      "notice"), at most POINTERS_PER_SCENE in a scene, and only once its target is
      on screen (a bullet after it appears)."""
    items, previous, pointers = [], None, []
    beats = scene.beats
    lecture = scene.diagram_type in PART_PICTURES      # its lines or parts get a box, never an arrow
    highlighted = scene.diagram_type in HIGHLIGHT_PICTURES or lecture
    appear = {}                               # a bullet slide: when each bullet appears
    if scene.diagram_type == "none":
        for k, beat in enumerate(beats):
            if beat.step >= 0:
                appear.setdefault(f"bullet {beat.step + 1}", times[k][1])
    for k, beat in enumerate(beats):
        start, said = times[k][1], times[k][2]
        nxt = times[k + 1][1] if k + 1 < len(beats) else duration
        target = beat.point_at
        if not target and 0 <= beat.step and scene.diagram_type == "none":
            target = f"bullet {beat.step + 1}"
        if target.lower() == "picture" and scene.diagram_type == "anim_explainer":
            target = "row"            # the row highlighted in this step: the figure's own box
        elif target.lower() == "picture" and scene.diagram_type == "explainer":
            target = ""               # an arrow at the whole card points at its empty corner
        elif lecture and target.lower() == "picture" or scene.diagram_type == "course_slide" and \
                not target.lower().startswith("line "):
            target = ""               # never a box, tint or arrow around the whole slide or picture: only its parts
        if not target:
            continue
        if beat.effect in video_beats.EMPHASIS and beat.effect != "count_up" and not lecture:
            items.append({"kind": "emphasis", "effect": beat.effect, "target": target, "start": start,
                          "end": max(nxt - 0.1, start + video_fx.EFFECT)})
        elif highlighted and target.lower() not in ("row", "title"):
            last = items[-1] if items else None
            if last and last["kind"] == "emphasis" and last["target"] == target and last["end"] >= start - 0.3:
                last["end"] = max(nxt - 0.1, start + video_fx.EFFECT)     # a sentence cut in two: one box on
            else:
                items.append({"kind": "emphasis", "effect": "box", "target": target, "start": start,
                              "end": max(nxt - 0.1, start + video_fx.EFFECT)})
        if beat.effect == "motion_path" and not lecture:
            items.append({"kind": "motion", "effect": "", "target": target, "from": previous or "",
                          "start": start, "end": start + 1.0})
        if highlighted or target.lower() == "title":            # a box already, or the title: no arrow
            continue
        strength = 0 if _POINTING.search(beat.sentence) else 1 if _POINTING_SOFT.search(beat.sentence) else \
            2 if beat.effect in video_beats.POINTERS else None    # (asked for: after the sentences that point)
        if strength is None:                                    # it does not point: the bullet appearing is enough
            continue
        when = video_beats.word_time(scene.narration, words, k, beat.on_word) if beat.on_word else None
        when = start if when is None else when
        if target in appear:                                    # never before the bullet is there
            when = max(when, appear[target] + video_fx.EFFECT)
        pointers.append((strength, k, {"kind": "pointer", "effect": beat.effect, "target": target, "start": when,
                                       "end": max(said + 0.3, when + 1.0)}))
        previous = target
    chosen = sorted(pointers, key=lambda p: (p[0], p[1]))[:POINTERS_PER_SCENE]
    return items + [item for _, _, item in sorted(chosen, key=lambda p: p[1])]


NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _slide_base(scene, i, total, diagram_png, times, seconds, light, diagram_anchors):
    """A slide whose bullets appear (and leave) with their beats, with the effect each
    beat asks for (plan C3), and the slow zoom in Normal quality. Returns
    (base(t) -> (picture, zoom), boxes of its parts, duration)."""
    beats = scene.beats
    bullets = scene.bullets[:5] if not diagram_png else []
    duration = seconds + PAUSE
    appear = {k: 0.0 for k in range(len(bullets))}
    entrance, leave, count = {}, {}, {}
    for k, beat in enumerate(beats):
        if 0 <= beat.step < len(bullets):
            appear[beat.step] = times[k][1]
            nxt = times[k + 1][1] if k + 1 < len(beats) else None
            if beat.effect in video_beats.EXIT and nxt is not None:
                leave[beat.step] = (nxt, beat.effect)
            elif beat.effect == "count_up" and NUMBER.search(bullets[beat.step]):
                count[beat.step] = times[k][1]
            else:
                entrance[beat.step] = beat.effect if beat.effect in video_beats.ENTRANCE else "fade_in"
    told = sorted(b.step for b in beats if 0 <= b.step < len(bullets))
    for k in appear:                               # a bullet no sentence starts comes with the one before it
        if told and k not in told:
            appear[k] = appear[max((s for s in told if s < k), default=told[0])]
    pictures = {}
    room = 0 if diagram_png else notebook_room(scene)

    def picture(visible, texts=None):
        key = (frozenset(visible), texts)
        if key not in pictures:
            shown_bullets = list(texts) if texts else scene.bullets
            token = NARROW.set(room)
            try:
                pictures[key] = draw_slide(scene.title, shown_bullets, i, total, None, diagram_png,
                                           shown=set(visible))[0]
            finally:
                NARROW.reset(token)
        return pictures[key]
    token = NARROW.set(room)
    try:
        first, layout = draw_slide(scene.title, scene.bullets, i, total, None, diagram_png)
    finally:
        NARROW.reset(token)
    boxes = {name: box for name, box in layout.items() if name not in ("picture_scale", "picture_crop")}
    recap = video_cards.is_recap(i, total, scene.bullets, diagram_png)
    for k in range(0 if recap else len(bullets)):  # each bullet's own box: the pixels it adds
        tight = ImageChops.difference(picture(set(range(len(bullets))) - {k}), first).getbbox()
        if tight:
            boxes[f"bullet {k + 1}"] = (tight[0] - 6, tight[1] - 4, tight[2] + 6, tight[3] + 4)
    if diagram_png and "picture" in layout:
        for name, part in (diagram_anchors or {}).items():
            placed = picture_box(layout, part)
            if placed:
                boxes.setdefault(name, placed)
    zoom = not light

    def base(t):
        visible = {k for k, a in appear.items() if a <= t and not (k in leave and t >= leave[k][0] + video_fx.EFFECT)}
        texts = None
        for k, start in count.items():              # a number counts up (plan C3)
            if start <= t < start + 0.8:
                q = video_fx.ease((t - start) / 0.8)
                texts = tuple(NUMBER.sub(lambda m: _counted(m.group(0), q), b, count=1) if j == k else b
                              for j, b in enumerate(scene.bullets))
        img = picture(visible, texts)
        for k, effect in entrance.items():
            if appear[k] <= t < appear[k] + video_fx.EFFECT and k in visible:
                img = video_fx.reveal(picture(visible - {k}, texts), img, layout[f"bullet {k + 1}"], effect,
                                      (t - appear[k]) / video_fx.EFFECT)
                break
        for k, (start, effect) in leave.items():
            if start <= t < start + video_fx.EFFECT:
                img = video_fx.reveal(picture(visible - {k}, texts), picture(visible | {k}, texts),
                                      layout[f"bullet {k + 1}"], effect, (t - start) / video_fx.EFFECT, leaving=True)
                break
        if not zoom:
            return img, 1.0
        z = 1 + ZOOM * min(1.0, t / max(duration, 0.1))
        return _zoomed(img, t, duration), z
    return base, boxes, duration


def _counted(text, q):
    value = float(text) * q
    return f"{value:.{len(text.split('.')[1])}f}" if "." in text else str(int(round(value)))


ZOOM = 0.06                # a still slide grows by 6 % while it is shown (Normal quality)


def still_clip(png, mp3, clip, pause=0.6, overlay=None):
    """A still slide with its narration and a short pause after it. In the Normal video
    quality the slide slowly zooms in (plan step B2); in Light it stays still.
    overlay: (picture pattern, x, y, fps) of the mascot's strip, laid over the slide."""
    audio = ["-c:a", "aac", "-ar", "44100", "-ac", "2", "-shortest", str(clip)]
    # the exact length, not -shortest: with a looped picture FFmpeg 6.1 never stopped by itself
    timed = ["-c:a", "aac", "-ar", "44100", "-ac", "2", "-t", f"{_audio_seconds(mp3) + pause:.3f}", str(clip)]
    strip = ["-framerate", str(overlay[3]), "-i", str(overlay[0])] if overlay else []
    over = f";[v0][2:v]overlay={overlay[1]}:{overlay[2]}:eof_action=repeat,format=yuv420p[v]" if overlay else ""
    if settings.light_videos():
        _ffmpeg(["-loop", "1", "-framerate", "30", "-i", str(png), "-i", str(mp3), *strip,
                 "-filter_complex", f"[0:v]format=yuv420p[{'v0' if overlay else 'v'}]{over};"
                                    f"[1:a]apad=pad_dur={pause}[a]",
                 "-map", "[v]", "-map", "[a]", *_x264(), "-tune", "stillimage", *timed])
        return
    frames = max(1, round((_audio_seconds(mp3) + pause) * 30))
    # drawn twice as big first, so the slow zoom moves smoothly instead of in 1-pixel steps
    zoom = (f"[0:v]scale=2560:1440,zoompan=z='min(1+{ZOOM}*on/{frames},{1 + ZOOM})'"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1280x720:fps=30,format=yuv420p"
            f"[{'v0' if overlay else 'v'}]{over};[1:a]apad=pad_dur={pause}[a]")
    _ffmpeg(["-i", str(png), "-i", str(mp3), *strip, "-filter_complex", zoom, "-map", "[v]", "-map", "[a]",
             *_x264(), *audio])


# ---------- Scene cache (plan step A3) ----------
# A finished scene clip is kept in videos/.cache/<key>.mp4 and used again when the same
# scene is made again in the same way (same text and picture, look, voice, quality and
# mascot): making a video again, or changing one scene, then takes seconds.
CACHE_DAYS = 30            # clips not used for this long are deleted
CACHE_VERSION = 32         # raise it when scenes are drawn differently: old clips are not used


def _cache_dir():
    return Path("videos") / ".cache"


def scene_key(scene, number, total):
    """Everything that changes how a scene clip looks or sounds, as one short hash."""
    data = {"version": CACHE_VERSION, "scene": scene.model_dump(), "number": number, "total": total,
            "look": settings.look(), "voices": VOICES, "rate": VOICE_RATE, "reader": tts.reader(),
            "quality": settings.video_quality(), "mascot": mascot.enabled(), "captions": settings.captions(),
            "notebook": settings.notebook()}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode("utf-8")).hexdigest()[:32]


def _cached_clip(key):
    """The kept clip of this key (marked as just used), or None."""
    path = _cache_dir() / f"{key}.mp4"
    try:
        if path.stat().st_size > 0:
            os.utime(path)
            return path
    except OSError:
        pass
    return None


def _keep_clip(key, clip):
    """Keep a finished clip for next time (a full copy, or nothing)."""
    try:
        _cache_dir().mkdir(parents=True, exist_ok=True)
        part = _cache_dir() / f"{key}.{threading.get_ident()}.part"
        shutil.copyfile(clip, part)
        part.replace(_cache_dir() / f"{key}.mp4")
        timing = Path(clip).with_suffix(".timing.json")
        if timing.exists():
            shutil.copyfile(timing, _cache_dir() / f"{key}.timing.json")
    except OSError as e:
        print(f"    (scene not kept for next time: {str(e)[:80]})")


def clean_cache(days=CACHE_DAYS):
    """Delete the kept clips, voices and plans that were not used for `days` days. What goes
    is reported, never silent (an old review's O8), so a disappearing plan is explainable."""
    old = time.time() - days * 86400
    gone = {"plans": 0, "voices": 0, "clips": 0}
    try:
        for f in _drafts().glob("*.json"):           # plans never made, and their prepared parts
            if f.stat().st_mtime < old:
                f.unlink(missing_ok=True)
                gone["plans"] += 1
    except OSError as e:
        print(f"  (clean_cache: the drafts folder could not be read: {str(e)[:100]})", flush=True)
    try:
        for f in _voice_dir().iterdir():
            if f.is_file() and f.stat().st_mtime < old:
                f.unlink(missing_ok=True)
                gone["voices"] += 1
    except OSError as e:
        print(f"  (clean_cache: the voice folder could not be read: {str(e)[:100]})", flush=True)
    try:
        for f in _cache_dir().iterdir():
            if f.name.endswith(".timing.json"):     # goes with its clip
                if not (_cache_dir() / f.name.replace(".timing.json", ".mp4")).exists():
                    f.unlink(missing_ok=True)
            elif f.is_file() and f.stat().st_mtime < old:
                f.unlink(missing_ok=True)
                gone["clips"] += 1
                if f.suffix == ".mp4":
                    f.with_suffix(".timing.json").unlink(missing_ok=True)
    except OSError as e:
        print(f"  (clean_cache: the clip folder could not be read: {str(e)[:100]})", flush=True)
    if any(gone.values()):
        print(f"  (cleaned after {days} days unused: {gone['plans']} plans, {gone['voices']} voices, "
              f"{gone['clips']} clips)", flush=True)


def _render(scenes, out_file, on_status=None, extras=None):
    """Make the MP4 of these scenes in the chosen look (raises when it cannot).
    on_status(message) is told how far it is. extras: {"title", "question", "answer"}
    for the intro and end cards and the "Pause and think" question (plan E2)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # 1. pictures and animations, one scene after the other (the drawing tools
        #    are switched into "capture" mode for this, which is not thread-safe)
        clean_cache()
        plans, cached, diagram_anchors = [], {}, {}
        with animation_tools.RENDER_LOCK:
            for i, scene in enumerate(scenes, start=1):
                key = scene_key(scene, i, len(scenes))
                kept = _cached_clip(key)
                if kept:
                    print(f"  (scene {i}/{len(scenes)}: {scene.title} [made before])", flush=True)
                    cached[i] = kept
                    plans.append((i, scene, None, None, key))
                    continue
                animation = make_scene_animation(scene, i, len(scenes))
                diagram_anchors[i] = {}
                diagram_png = None if animation else make_scene_diagram(scene, i, diagram_anchors[i])
                kind = scene.diagram_type if (animation or diagram_png) else "bullets"
                print(f"  (scene {i}/{len(scenes)}: {scene.title} [{kind}])", flush=True)
                _say(on_status, f"Drawing the pictures: scene {i} of {len(scenes)}", quiet=True)
                drawn = kind != "bullets" or scene.diagram_type == "none"
                plans.append((i, scene, animation, diagram_png, key if drawn else None))
        # 2. voice and video of several scenes at the same time: they mostly wait
        #    for the voice service and for FFmpeg. Same clips, in the same order.
        ready, ready_lock = [0], threading.Lock()

        def clip_of(plan):
            i, scene, animation, diagram_png, key = plan
            if i in cached:
                clip = tmp / f"s{i}.mp4"          # next to the list: names only
                shutil.copyfile(cached[i], clip)
                timing = cached[i].with_suffix(".timing.json")
                if timing.exists():
                    shutil.copyfile(timing, clip.with_suffix(".timing.json"))
            else:
                clip = _make_clip(i, scene, animation, diagram_png, len(scenes), tmp, diagram_anchors.get(i))
                if key:                           # not when its picture failed: try again next time
                    _keep_clip(key, clip)
            with ready_lock:
                ready[0] += 1
                _say(on_status, f"Scene {ready[0]} of {len(scenes)} ready")
            return clip

        with ThreadPoolExecutor(max_workers=SCENE_WORKERS) as pool:
            clips = list(pool.map(cancel.carried(clip_of), plans))

        captions = [scene_captions(scene, Path(c)) for scene, c in zip(scenes, clips)]
        place = list(range(len(scenes)))          # where each scene's clip is in the joined list
        predict = (extras or {}).get("predict")
        if predict:                               # "Predict": before the scene whose result it asks about
            question, answer, before = predict
            try:
                _say(on_status, "Making the prediction question...", quiet=True)
                asked = scenes[before - 1]
                picture = None if slide_tells(asked, question, answer) else \
                    scene_picture(asked, clips[before - 1], tmp)
                card, said = _question_clip(question, answer, settings.look(), tmp, on_status, PREDICT, picture)
                k = before - 1
                clips.insert(k, card)
                captions.insert(k, said)
                place = [j if j < k else j + 1 for j in place]
            except Exception as e:
                print(f"  (prediction card left out: {str(e)[:100]})", flush=True)
        front = []
        if extras:
            front, back = _extra_clips(extras, len(scenes), tmp, on_status)
            clips = [c for c, _ in front] + clips + [c for c, _ in back]
            captions = [cap for _, cap in front] + captions + [cap for _, cap in back]
        _say(on_status, "Joining the scenes...")
        starts = join_clips(clips, out_file, tmp, captions if settings.captions() else None) or []
        scene_starts = [round(starts[len(front) + j], 2) for j in place if len(front) + j < len(starts)]
        return {"scene_starts": scene_starts, "poster": _poster(out_file, 1.6 if front else 0.8)}


def _poster(video, at):
    """A small picture of the video (the intro card) for the chat to show before it is
    played (plan F3), saved as name.poster.jpg. None if it cannot be made."""
    poster = Path(video).with_suffix(".poster.jpg")
    try:
        _ffmpeg(["-ss", f"{at:.2f}", "-i", str(Path(video).resolve()), "-frames:v", "1", "-vf", "scale=640:-2",
                 "-q:v", "4", str(poster.resolve())])
        return str(poster) if poster.exists() else None
    except Exception as e:
        print(f"  (no thumbnail: {str(e)[:80]})", flush=True)
        return None


def _save_script(out_file, board, rendered):
    """The script next to the video, with where each scene starts (for the scene buttons)
    and the AI providers and models that wrote it."""
    data = board.model_dump()
    data["scene_starts"] = (rendered or {}).get("scene_starts") or []
    data["providers"] = providers.recorded()
    Path(out_file).with_suffix(".json").write_text(json.dumps(data, indent=2), encoding="utf-8")


# ---------- Intro, question and end cards (plan step E2) ----------
def _extra_clips(extras, count, tmp, on_status=None):
    """([(clip, captions)] before the scenes, [(clip, captions)] after them). A card
    that cannot be made is left out."""
    look = settings.look()
    front, back = [], []
    title = (extras.get("title") or "").strip()
    question, answer = (extras.get("question") or "").strip(), (extras.get("answer") or "").strip()
    jobs = [("intro", front, lambda: (_card_clip("intro", *video_cards.intro_frames(title, count, look), tmp,
                                                 "happy"), []))] if title else []
    if question and answer:
        jobs.append(("question", back, lambda: _question_clip(question, answer, look, tmp, on_status)))
    if title:
        jobs.append(("end", back, lambda: (_card_clip("end", *video_cards.end_frames(title, look), tmp, "proud"), [])))
    for name, where, make in jobs:
        try:
            where.append(make())
        except Exception as e:
            print(f"  ({name} card left out: {str(e)[:100]})", flush=True)
    return front, back


def _card_overlay(name, duration, voice, mood_at, tmp):
    """The mascot's strip for a card, or None (mascot off, or it cannot be drawn)."""
    if not mascot.enabled():
        return None
    try:
        line = mascot.Timeline(duration, voice, mood_at, seed=len(name), light=voice is None or settings.light_videos())
        return tmp / name / line.write(tmp / name), *mascot.place(), mascot.FPS
    except Exception as e:
        print(f"    ({name} card made without the mascot: {str(e)[:80]})", flush=True)
        return None


def _card_clip(name, frame_fn, duration, tmp, mood):
    """A silent card (with a silent sound track, so it joins like the scenes)."""
    silent, clip = tmp / f"{name}_v.mp4", tmp / f"{name}.mp4"
    animation_tools.render_video(frame_fn, duration, silent, _card_overlay(f"m_{name}", duration, None,
                                                                           lambda t: mood, tmp))
    _ffmpeg(["-i", str(silent), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-c:v", "copy",
             "-c:a", "aac", "-shortest", str(clip)])
    return clip


def slide_tells(scene, question, answer):
    """True when the scene's lecture slide has the answer written on it: half of the answer's
    words that the question does not already say, or two of them. The Predict card then has
    no picture (a drawn figure is fine: its first frame is from before its steps)."""
    if scene.diagram_type != "course_slide":
        return False

    def words(text):
        return {w[:6] if w[0].isalpha() else w             # "demultiplexes", "demultiplexed"; an address is one word:
                for w in re.findall(r"\d+(?:\.\d+)+(?:/\d+)?|[a-z0-9]+", str(text).lower())    # 223.1.2.6 has no "6"
                if (len(w) > 3 or w.isdigit()) and w not in _PLAIN_WORDS}
    new = words(answer) - words(question)
    if not new:                              # "Only packet 2.": nothing to look for, so the slide may well show it
        import video_script
        return not video_script.needs_picture(question)
    shown = words(" ".join(x["text"] for x in video_beats.slide_text_lines(scene)
                           if not video_beats.FOOTER.match(x["text"])))
    return len(new & shown) >= min(2, len(new) / 2)


_PLAIN_WORDS = {"about", "because", "every", "from", "have", "into", "only", "that", "their", "them", "then",
                "they", "this", "what", "when", "which", "while", "with"}


def scene_picture(scene, clip, tmp):
    """The picture of a scene as it looks at its start (before its steps and its
    notebook: the end would show the answer the student is asked to guess), cut to the
    scene's picture card, for the Predict card that comes before it; None for a scene
    without a picture or when the frame cannot be read."""
    if scene.diagram_type == "none":
        return None
    if scene.diagram_type == "course_slide" and not slide_images.slide_count(scene.slide_file):
        return None                           # no slide file on this computer: its bullets would tell the answer
    still = Path(tmp) / f"picture_{Path(clip).stem}.png"
    try:
        _ffmpeg(["-ss", f"{PREDICT_PICTURE_AT:.2f}", "-i", str(clip), "-frames:v", "1", str(still)])
        frame = Image.open(still).convert("RGB").resize((W, H))
    except Exception as e:
        print(f"  (the prediction card has no picture: {str(e)[:80]})", flush=True)
        return None
    left, top, right, bottom = slide_card(scene.title)
    return frame.crop((int(left), int(top), int(right), int(bottom)))


PREDICT_PICTURE_AT = 0.1     # seconds into the scene: its picture before anything is worked out
PREDICT = ("Predict", "Make a prediction. ", "Let's see. ")      # the card's heading, what is said before
THINK = ("Pause and think", "Pause and think. ", "Here's the answer. ")   # the question, and before the answer


def _question_clip(question, answer, look, tmp, on_status=None, kind=THINK, picture=None):
    """The "Pause and think" card with its voice: the question, a 3-2-1 countdown, the
    answer. Kept in the scene cache like a scene. The countdown is only drawn: one
    written into the text ("3, 2, 1.") is never shown or said. picture: the figure a
    Predict question is about (a PIL image), on the card while the student guesses."""
    question, answer = video_rules.no_countdown(question), video_rules.no_countdown(answer)
    heading, ask, tell = kind
    seen = hashlib.sha256(picture.tobytes()).hexdigest()[:16] if picture is not None else ""
    key = hashlib.sha256(json.dumps(["think2", CACHE_VERSION, heading, question, answer, look, VOICES, VOICE_RATE, tts.reader(),
                                     settings.video_quality(), mascot.enabled(), seen]).encode()).hexdigest()[:24]
    clip = tmp / f"{'question' if kind == THINK else 'predict'}.mp4"
    kept = _cached_clip(key)
    timing = None
    if kept:
        shutil.copyfile(kept, clip)
        try:
            timing = json.loads(kept.with_suffix(".timing.json").read_text(encoding="utf-8"))["card"]
        except (OSError, ValueError, KeyError):
            timing = None
    if timing is None:
        _say(on_status, "Making the question at the end...", quiet=True)
        asked, told = tmp / f"q{len(heading)}.mp3", tmp / f"a{len(heading)}.mp3"
        text_to_speech(ask + question, asked)
        text_to_speech(tell + answer, told)
        question_end = _audio_seconds(asked) + 0.3
        answer_start = question_end + video_cards.COUNTDOWN
        answer_len = _audio_seconds(told)
        duration = answer_start + answer_len + 0.8
        voice = tmp / f"think{len(heading)}.m4a"
        _ffmpeg(["-i", str(asked), "-i", str(told), "-filter_complex",
                 f"[0:a]aresample=44100,aformat=channel_layouts=mono,apad=whole_dur={answer_start:.3f}[q];"
                 f"[1:a]aresample=44100,aformat=channel_layouts=mono,apad=pad_dur=0.8[a];"
                 "[q][a]concat=n=2:v=0:a=1[o]", "-map", "[o]", "-c:a", "aac", str(voice)])
        silent = tmp / f"question_v{len(heading)}.mp4"
        overlay = _card_overlay(f"m_question{len(heading)}", duration, voice,
                                lambda t: "thinking" if t < answer_start else "happy", tmp)
        animation_tools.render_video(video_cards.think_frames(question, answer, question_end, look, heading,
                                                             picture), duration, silent, overlay)
        _with_voice(silent, voice, clip)
        timing = [question_end, answer_start, answer_start + answer_len + 0.3]
        clip.with_suffix(".timing.json").write_text(json.dumps({"card": timing}), encoding="utf-8")
        _keep_clip(key, clip)
    question_end, answer_start, answer_end = timing
    return clip, [(ask + question, 0.0, question_end),
                  (tell + answer, answer_start, answer_end)]


# ---------- Transitions between scenes (plan step B1) ----------
FADE = 0.5                 # seconds of each transition
TRANSITIONS = {"minimal": "fade", "classic": "slideleft", "aero": "smoothleft",
               "cybercore": "pixelize", "y2k": "circleopen"}


def transition_offsets(lengths, fade=FADE):
    """When transition k starts (from 1): the clips before it, less the earlier overlaps."""
    return [sum(lengths[:k]) - k * fade for k in range(1, len(lengths))]


def join_clips(clips, out_file, tmp, captions=None):
    """Join the scene clips with the look's transition (FFmpeg xfade). The audio is not
    faded: each clip but the last gives up FADE seconds of the silence at its end, so
    the voice is never cut and stays in step with the pictures. If that fails, the
    clips are simply put one after the other, as before.
    captions: for each clip [(text, start_s, end_s)], burnt into the video (plan C5)
    and saved next to it as an .srt file; without them if that fails.
    Returns when each clip starts in the joined video, in seconds."""
    out_file = Path(out_file).resolve()
    lengths = [binaries.media_seconds(c, default=0.0) for c in clips]
    for burn in ([True, False] if captions else [False]):
        srt = None
        try:
            if len(clips) < 2:
                raise ValueError("one clip: nothing to fade")
            if min(lengths) <= 2 * FADE:
                raise ValueError(f"a clip is too short for a transition: {lengths}")
            starts = [0.0] + transition_offsets(lengths)
            srt = _write_srt(captions, starts, tmp) if burn else None
            _ffmpeg(_xfade_args([Path(c).name for c in clips], lengths, out_file, srt), cwd=tmp)
        except Exception as e:
            print(f"  (no transitions{' with captions' if burn else ''}: {str(e)[:120]})", flush=True)
            try:
                starts = [sum(lengths[:k]) for k in range(len(clips))]
                srt = _write_srt(captions, starts, tmp) if burn else None
                _concat(clips, out_file, tmp, srt)
            except Exception as e2:
                if not burn:
                    raise
                print(f"  (captions skipped: {str(e2)[:120]})", flush=True)
                continue
        if srt:
            try:
                shutil.copyfile(Path(tmp) / srt, out_file.with_suffix(".srt"))
            except OSError:
                pass
        return starts                       # where each clip starts in the video (plan F3)


# ---------- Captions (plan step C5) ----------
# libass measures an .srt on a 384 x 288 canvas: x 3.33 for our 1280 x 720 pixels. The right
# margins (about 230 px) keep the captions clear of the mascot and of the "RouSanGPT" label.
CAPTION_STYLE = ("FontName=DejaVu Sans,FontSize=11,PrimaryColour=&H00FFFFFF,OutlineColour=&H90101010,"
                 "BorderStyle=3,Outline=2,Shadow=0,Alignment=2,MarginV=8,MarginL=69,MarginR=69")


def scene_captions(scene, clip):
    """[(sentence, start_s, end_s)] of a scene clip: from its voice timing (C1), or, when
    that is missing, spread over the voice by the number of words."""
    try:
        times = json.loads(Path(clip).with_suffix(".timing.json").read_text(encoding="utf-8")).get("sentences")
    except (OSError, ValueError):
        times = None
    try:
        quick = json.loads(Path(clip).with_suffix(".timing.json").read_text(encoding="utf-8")).get("fast") or []
    except (OSError, ValueError):
        quick = []
    sentences = video_beats.split_sentences(scene.narration)
    if times and len(times) == len(sentences):
        timed = sorted([(float(a), float(b), clean_caption(text)) for text, a, b in times] +
                       [(float(a), float(b), clean_caption(text)) for text, a, b, *_ in quick])
        out = []
        for k, (start, end, text) in enumerate(timed):
            nxt = timed[k + 1][0] if k + 1 < len(timed) else end + 0.6
            out.append((text, start, max(min(end + 0.2, nxt), min(nxt, end + 1.0))))
        return out
    seconds = max(1.0, binaries.media_seconds(clip, default=1.0) - PAUSE)
    counts = [max(1, video_rules.words(s)) for s in sentences]
    out, t = [], 0.0
    for text, n in zip(sentences, counts):
        span = seconds * n / sum(counts)
        out.append((text, t, t + span))
        t += span
    return out


def clean_caption(text):
    """A caption never starts with a step's number ("0 729 divided by 55...")."""
    import rich_text
    text = video_beats._NUMBERED.sub("", str(text)).strip()
    return rich_text.unicode(text) if "^" in text else text      # x^7: a raised 7, as in the picture


def _srt_time(seconds):
    ms = int(round(max(0.0, seconds) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def _for_libass(text):
    """Caption text as libass shows it as written: it reads {...} as style codes and \\n,
    \\N, \\h as line breaks and spaces (a word joiner after a backslash stops that)."""
    return text.replace("\\", "\\\u2060").replace("{", "\\{").replace("}", "\\}")


CAPTION_PX = 28         # the captions' font size on the 1280 x 720 frame (FontSize 11 on libass's 288 rows)
CAPTION_LINE = 800      # px one caption line may take (1280 minus the 230 px margins, less a little)
_CAPTION_FONT = []


def caption_width(text):
    """How wide `text` is in the captions' font, on one line, in pixels."""
    if not _CAPTION_FONT:
        try:
            from PIL import ImageFont
            _CAPTION_FONT.append(ImageFont.truetype(animation_tools.font_path(), CAPTION_PX))
        except Exception:
            _CAPTION_FONT.append(None)
    font = _CAPTION_FONT[0]
    return font.getlength(text) if font else len(text) * CAPTION_PX * 0.55


def caption_pieces(text, start, end, lines=video_rules.CAPTION_LINES):
    """A caption cut into pieces that each fit on `lines` lines (one after the other, the
    time shared by their length), cut after a comma, colon or semicolon where one is near."""
    words = str(text).split()
    room = lines * CAPTION_LINE * 0.9        # libass breaks lines at words: keep some room
    if not words or caption_width(" ".join(words)) <= room:
        return [(text, start, end)]
    # the fewest pieces; then cuts after a comma, colon or semicolon; then pieces of even size
    best = {0: (0, 0.0, [])}
    for i in range(1, len(words) + 1):
        for j in range(i - 1, -1, -1):
            wide = caption_width(" ".join(words[j:i]))
            if wide > room and i - j > 1:
                break
            if j not in best:
                continue
            count, cost, cuts = best[j]
            cost += wide * wide + (0 if i == len(words) or words[i - 1][-1] in ",;:" else 1e5)
            if i not in best or (count + 1, cost) < best[i][:2]:
                best[i] = (count + 1, cost, cuts + [i])
    bounds = [0] + best[len(words)][2]
    pieces = [words[a:b] for a, b in zip(bounds, bounds[1:])]
    sizes = [len(" ".join(p)) for p in pieces]
    out, t = [], start
    for piece, size in zip(pieces, sizes):
        span = (end - start) * size / sum(sizes)
        out.append((" ".join(piece), t, t + span))
        t += span
    return out


def _write_srt(captions, starts, tmp, name="captions.srt"):
    """The captions of every clip, shifted to where each clip starts in the video: `name`
    as written (kept next to the video) and `name` with burn_ in front, for ffmpeg."""
    lines, burn, n = [], [], 0
    events = sorted(((offset + start, offset + end, text) for clip_captions, offset in zip(captions, starts)
                     for text, start, end in clip_captions or []), key=lambda e: e[0])
    events = [(a, b, piece) for start, end, text in events                       # never more than 2 lines
              for piece, a, b in caption_pieces(text, start, end)]
    # never two at once (the clips overlap in each transition): libass would push the new
    # one up, over the picture, for all its time; each ends just before the next starts
    ends = [min(b, events[k + 1][0] - 0.05) if k + 1 < len(events) else b for k, (a, b, _) in enumerate(events)]
    ends = [max(e, min(a + 0.3, events[k + 1][0] - 0.01) if k + 1 < len(events) else a + 0.3)
            for k, ((a, _, _), e) in enumerate(zip(events, ends))]
    for (start, _, text), end in zip(events, ends):
        n += 1
        when = f"{_srt_time(start)} --> {_srt_time(end)}"
        lines += [str(n), when, text, ""]
        burn += [str(n), when, _for_libass(text), ""]
    (Path(tmp) / name).write_text("\n".join(lines), encoding="utf-8")
    (Path(tmp) / f"burn_{name}").write_text("\n".join(burn), encoding="utf-8")
    try:              # the slides' own font (from matplotlib) for libass, on every system
        (Path(tmp) / "fonts").mkdir(exist_ok=True)
        shutil.copyfile(animation_tools.font_path(), Path(tmp) / "fonts" / Path(animation_tools.font_path()).name)
    except OSError:
        pass                                  # libass then picks a font of the system
    return name


def _xfade_args(names, lengths, out_file, srt=None):
    effect = TRANSITIONS.get(settings.look(), "fade")
    parts, n = [], len(names)
    for i, length in enumerate(lengths):
        # same size, rate and time base for every clip; exactly `length` seconds long
        parts.append(f"[{i}:v]fps=30,scale=1280:720,setsar=1,format=yuv420p,"
                     f"tpad=stop_mode=clone:stop_duration=1,trim=duration={length:.3f},"
                     f"setpts=PTS-STARTPTS,settb=AVTB[v{i}]")
        keep = length if i == n - 1 else length - FADE
        parts.append(f"[{i}:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                     f"apad,atrim=duration={keep:.3f},asetpts=PTS-STARTPTS[a{i}]")
    last = "v0"
    for k, offset in enumerate(transition_offsets(lengths), start=1):
        parts.append(f"[{last}][v{k}]xfade=transition={effect}:duration={FADE}:offset={offset:.3f}[x{k}]")
        last = f"x{k}"
    parts.append("".join(f"[a{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1[aout]")
    if _resize():                                   # Settings > Resolution (captions come after: sharp)
        parts.append(f"[{last}]{_resize()}[vsize]")
        last = "vsize"
    if srt:                                         # captions burnt in (a file name: no Windows path)
        parts.append(f"[{last}]subtitles=burn_{srt}:fontsdir=fonts:force_style='{CAPTION_STYLE}'[vcap]")
        last = "vcap"
    inputs = [arg for name in names for arg in ("-i", name)]
    return [*inputs, "-filter_complex", ";".join(parts), "-map", f"[{last}]", "-map", "[aout]",
            *_x264(), "-c:a", "aac", "-ar", "44100", "-ac", "2", str(out_file)]


def _resize():
    """The ffmpeg filter that gives the video the size chosen in Settings, or "" for the
    size the frames are drawn at (1280 x 720)."""
    w, h = settings.video_size()
    return "" if (w, h) == (W, H) else f"scale={w}:{h}:flags=lanczos,setsar=1"


def _concat(clips, out_file, tmp, srt=None):
    """The clips one after the other, without transitions."""
    list_file = Path(tmp) / "list.txt"
    # names only: the clips are next to the list (Windows paths would need escaping)
    list_file.write_text("".join(f"file '{Path(c).name}'\n" for c in clips), encoding="utf-8")
    filters = [f for f in (_resize(), f"subtitles=burn_{srt}:fontsdir=fonts:force_style='{CAPTION_STYLE}'"
                           if srt else "") if f]
    captions = ["-vf", ",".join(filters)] if filters else []
    _ffmpeg(["-f", "concat", "-safe", "0", "-i", list_file.name, *captions,
             *_x264(), "-c:a", "aac", "-ar", "44100", "-ac", "2", str(out_file)], cwd=tmp)


_BLANK_SCENE = {name: ([] if "list" in str(f.annotation) else 0 if f.annotation is int else "")
                for name, f in Scene.model_fields.items()}


def _extras(board):
    extras = {"title": board.video_title, "question": board.think_question, "answer": board.think_answer}
    if board.predict_question.strip() and board.predict_answer.strip() and 1 < board.predict_before < \
            len(board.scenes):
        extras["predict"] = (board.predict_question.strip(), board.predict_answer.strip(), board.predict_before)
    return extras


def redraw_video(script_path):
    """Make a saved video again from its script (videos/name.json), in the look chosen
    now. The new video replaces the old one only when it is complete."""
    script_path = Path(script_path)
    board = _load_script(script_path)
    out_file = script_path.with_suffix(".mp4")
    temp = out_file.with_name(out_file.stem + ".redraw.mp4")
    try:
        rendered = _render(board.scenes, temp, extras=_extras(board))
        temp.replace(out_file)
        for extra in (".poster.jpg", ".srt"):            # made next to the new video: keep them
            if temp.with_suffix(extra).exists():
                temp.with_suffix(extra).replace(out_file.with_suffix(extra))
        _save_script(out_file, board, rendered)
    finally:
        for leftover in (temp, temp.with_suffix(".poster.jpg"), temp.with_suffix(".srt")):
            leftover.unlink(missing_ok=True)
    return {"saved_to": str(out_file)}


def create_video(topic: str, num_scenes: int = 5, detail: str = "", part: int = 0, length: str = "") -> dict:
    """Create a short narrated educational video (an MP4 file) about a Computer
    Networks or Cryptography topic, based on the course materials. Scenes can be
    bullet slides, the slides' figures with calculated numbers (step tables, timing
    diagrams, charts, cipher pictures, still or built step by step), flowcharts,
    message exchanges, packet headers, network layouts, the lecture's own slides or
    animations, with a spoken explanation in English. topic: for example 'TCP
    three-way handshake', 'Go-Back-N', 'the Miller-Rabin test' or 'the Playfair
    cipher'. num_scenes: from 3 to 8 (default 5). detail: "quick", "normal" or
    "detailed" when the student says how much explanation they want ("a quick video",
    "explain every step"); "full" (Full details: everything and extras, no limits, as
    long as it takes, an hour or more) when they ask for full details, everything, a full
    lesson or a long video; else "" (their setting, Detailed unless they changed it).
    When the student's settings ask for it (the default), this returns a PLAN
    (video_plan, with a draft_id) instead of a video: tell the student in one or two
    sentences what the video will show and ask "Shall I make it, or would you like
    to change something?". Then call make_video_from_plan(draft_id) when they agree,
    or change_video_plan(draft_id, request) when they want a change.
    Otherwise it makes the video at once (two to four minutes); it is saved in the
    'videos' folder and opened for the student.
    A WHOLE CHAPTER ("explain chapter 4", "the transport layer"): pass the student's
    words as the topic; the video then has one scene for each main section of the
    chapter (from its slides), between a short intro and a summary, about 5 minutes,
    and num_scenes is not used; each scene shows ONE picture topic. If more than one
    chapter fits, this answers with a question for the student instead. A chapter
    with more topics than one video holds is a series: part 1 is made first and ends
    with what part 2 covers; part: the part the student asks for (2 for "part 2"),
    else 0 (part 1).
    length: "full" when the student wants everything explained with no time limit
    ("explain it all, however long", "in full detail", "a detailed video"), "fit" when
    they want it kept short, else "" (their setting; a detailed video asked for in
    words is never cut short)."""
    asked = str(detail or "").strip().lower()
    detail = video_beats.detail_level(asked or None)
    full_scale(detail == FULL)                # Full details: no limits from here on (chapters too)
    length = length_asked(length, asked) or settings.video_length()
    import plan_router                        # every request: choose or make its lesson plan first
    try:
        routed = plan_router.route(topic, REQUEST.get() or "", part)
    except Exception as e:
        print(f"  (no lesson plan chosen: {str(e)[:120]})", flush=True)
        return {"error": "Could not plan the video right now. Please try again."}
    if "message" in routed:                   # not in the course, numbers that do not work, which chapter?
        return {"message": routed["message"]}
    if detail == FULL:
        length = "full"                       # Full details: no time limit, even for a whole chapter
    if routed["series"].get("chapter") and asked not in video_beats.DETAILS and length != "full":
        detail = CHAPTER_DETAIL               # a chapter in about 5 minutes a part: one short sentence a step
    if settings.ask_before_video():
        return plan_video(topic, num_scenes, detail, chapter=routed, length=length)
    return make_video(topic, num_scenes, on_status=STATUS.get(), detail=detail, chapter=routed, length=length)


def make_video(topic, num_scenes=5, on_status=None, detail=None, chapter=None, length="fit"):
    """create_video without a plan to approve, with on_status(message) told how far it is."""
    providers.start_record()
    _say(on_status, "Writing the script...")
    board = _new_board(topic, num_scenes, on_status, detail, chapter, length)
    if board is None:
        return {"error": "Could not write the video script right now. Please try again."}
    if isinstance(board, dict):               # no video: what the chat says instead
        return board
    return _make_from_board(topic, board, on_status)


_ASKED_SCENES = re.compile(r"\b(\d{1,2}|three|four|five|six|seven|eight)[- ]scenes?\b", re.I)
_NUMBER_NAMES = {"three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}


def _new_board(topic, num_scenes, on_status=None, detail=None, chapter=None, length="fit"):
    """A checked script (without beats yet), or None, or {"message": ...} when no video
    is made. Every request follows a lesson plan (plan_router.route: a reviewed plan, the
    student's numbers in it, a chapter's plans joined, only some scenes, or a plan
    drafted on the spot). chapter: route()'s answer, when create_video has it already.
    num_scenes is not used: the plan has its scenes."""
    import lesson_plans
    import plan_router
    full = video_beats.detail_level(detail) == FULL
    full_scale(full)
    if full:
        length = "full"                       # Full details: never cut short
    routed = chapter if isinstance(chapter, dict) and ("plan" in chapter or "message" in chapter) else \
        plan_router.route(topic, REQUEST.get() or "")
    if "message" in routed:
        return {"message": routed["message"]}
    plan = routed["plan"].model_copy(update={"notes": routed.get("note", "")})
    plan = plan.model_copy(update={"key": lesson_plans.remember(plan)})
    print(f"  (following the lesson plan of {plan.topic!r}, {len(plan.scenes)} scenes)", flush=True)
    board = lesson_plans.write_board(plan, topic, REQUEST.get() or "", detail)
    if board is None:
        return None
    series = routed.get("series") or {}
    board = board.model_copy(update={"length": length, "chapter": series.get("chapter", ""),
                                     "part": series.get("part", 0), "parts": series.get("parts", 0),
                                     "next_part": series.get("next_part", ""),
                                     "topics": series.get("topics", [])})
    return polish_plan(topic, board, plan, on_status)


def built_step_by_step(board):
    """The storyboard with its still figures and message diagrams built step by step,
    at Normal and Detailed (video_beats.built_in_video)."""
    detail = video_beats.detail_level(board.detail)
    scenes = [s.model_copy(update={"diagram_type": video_beats.built_in_video(s, detail)}) for s in board.scenes]
    return board.model_copy(update={"scenes": scenes, "detail": detail})


def _make_from_board(topic, board, on_status=None, detail=None, prepared=None):
    """Time the pictures to the words, make the MP4 and keep its script next to it.
    detail: the detail level chosen for this video (None: the plan's, else Settings).
    prepared: the same storyboard with its beats already written (prepare_draft)."""
    if detail in video_beats.DETAILS:
        board = board.model_copy(update={"detail": detail})
    if prepared is not None:
        board = prepared
        if not all(s.beats for s in board.scenes):   # a scene the background could not finish
            board = add_beats(topic, board, on_status, # (e.g. the internet dropped): asked again,
                              on_scene=lambda scene: warm_voice(scene.narration))   # only that one
    else:
        warm_cards(board)
        board = add_beats(topic, built_step_by_step(board), on_status,
                          on_scene=lambda scene: warm_voice(scene.narration))
    import lesson_plans
    plan = lesson_plans.board_plan(board, REQUEST.get() or "")
    if plan is None:
        board = with_prediction(topic, board)     # a worked example: the student guesses its result first
    else:                                     # the plan's pictures, prediction and pause question
        board = lesson_plans.follow(plan, board, REQUEST.get() or "")
    board, still_wrong = without_wrong_numbers(board, plan, REQUEST.get() or "", topic)
    if still_wrong:                           # never a video that teaches a wrong number
        return {"error": f"The video was not made: its script says {', '.join(still_wrong[:4])}, which none of its "
                         "calculations or pictures give. Please ask for the video again."}
    Path("videos").mkdir(exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9]+", "_", board.video_title).strip("_")[:40] or "video"
    out_file = Path("videos") / f"{safe}_{int(time.time())}.mp4"
    ZOOM_LOG.clear()
    try:
        rendered = _render(board.scenes, out_file, on_status, extras=_extras(board))
    except (Exception, cancel.Cancelled) as e:
        for leftover in (out_file, out_file.with_suffix(".poster.jpg"), out_file.with_suffix(".srt")):
            leftover.unlink(missing_ok=True)          # no half-made video left behind (like the redraw path)
        if isinstance(e, cancel.Cancelled):
            raise
        return {"error": f"The video could not be made: {e}"}
    _save_script(out_file, board, rendered)
    try:                                      # its checks, next to it (name.check.txt)
        import video_rules
        video_rules.write_check(out_file, board, plan, REQUEST.get() or "", topic)
    except Exception as e:
        print(f"  (video not checked: {str(e)[:100]})", flush=True)
    _open_file(out_file)
    note = lesson_plans.NO_PLAN_NOTE if plan is None else plan_note(plan)
    return {
        "saved_to": str(out_file),
        "video_title": board.video_title,
        "scenes": [s.title for s in board.scenes],
        "message": "Video created and opened for the student." + series_offer(board)
        + (f" Tell the student, word for word: \"{note}\"" if note else ""),
        **({"note": note} if note else {}),
    }


def _material_numbers(plan):
    """The numbers in the course material of a plan's topic (its slides and pages), or none."""
    import course_map
    import plan_router
    try:
        entry = course_map.by_id(plan.map_id) if plan is not None and plan.map_id else None
        return set(video_rules._numbers(" ".join(t for _, t in plan_router.material(entry)))) if entry else set()
    except Exception as e:
        print(f"  (the course material's numbers were not read: {str(e)[:80]})", flush=True)
        return set()


def _worked_out(n, sentences, given):
    """True when a number is right although no calculator gave it: worked out from numbers said with
    it or just before ("2 to the power 9 is 512"), rounded from a given one ("about 3.2" for
    3.208), part of a given address (223.1.1 of 223.1.1.4), or in the course material (given)."""
    if n in given:
        return True
    if n.count(".") > 1 or "/" in n:           # an address, a block, or the start of one
        start = ".".join(n.split("/")[0].split(".")[:3]).removesuffix(".0")
        return any(g.count(".") > 1 and g.startswith(start) for g in given)
    value = float(n)
    near = [float(x) for s in sentences for x in video_rules._numbers(s) if x != n and x.count(".") < 2 and "/" not in x]
    near += [2.0] if any(re.search(r"\bbits?\b|\bpower\b", s) for s in sentences) else []
    close = max(1e-9, 0.006 * abs(value))
    plain = [float(g) for g in given if g.count(".") < 2 and "/" not in g]
    if "." in n and any(abs(round(g, len(n.split(".")[1])) - value) < 1e-9 for g in plain):
        return True
    if any(abs(g * k - value) <= 1e-9 * max(1, value) for g in plain for k in (1000, 1e6, 0.001, 8, 0.125, 100, 0.01)):
        return True                            # the same amount in another unit
    for i, a in enumerate(near):
        for j, b in enumerate(near):
            if i == j:
                continue
            results = [a + b, a - b, a * b, a / b if b else None, a % b if b else None,
                       a ** b if 0 < a < 1e4 and 0 <= b < 65 else None]
            for r in results:
                if r is not None and any(abs(r * k + d - value) <= close for k, d in ((1, 0), (100, 0), (1, -2), (1, -1), (1, 1))):
                    return True
    return False


def without_wrong_numbers(board, plan, request="", topic=""):
    """(storyboard, [numbers still wrong]): no sentence the AI wrote says a number that nothing
    computed or shows (video_rules.unexplained_numbers: "3000 milliseconds" for 3208). Such a
    sentence is left out; one that starts a step says the step's own computed text instead; a
    Predict or "Pause and think" card with one is left out. A lesson plan's written scenes and
    cards are reviewed: never touched."""
    import lesson_plans

    said = video_rules.spoken(board)
    order = {}                                 # a sentence -> it and the two before it in its scene
    for i, (k, sentence) in enumerate(said):
        order.setdefault((k, sentence), [s for j, s in said[max(0, i - 2):i + 1] if j == k])
    given = video_rules.allowed_numbers(board, plan, request, topic) | _material_numbers(plan)

    def wrong(b):
        return [(k, sentence, n) for k, sentence, n in video_rules.unexplained_numbers(b, plan, request, topic)
                if not (k and lesson_plans.scene_written(plan, k - 1))
                and not _worked_out(n, order.get((k, sentence), [sentence]), given)]
    found = wrong(board)
    if not found:
        return board, []
    for k, sentence, n in found:
        print(f"  (wrong number {n} in scene {k}: {sentence[:80]!r})", flush=True)
    scenes = list(board.scenes)
    for k in sorted({k for k, _, _ in found if k}):
        scene, bad = scenes[k - 1], {s for j, s, _ in found if j == k}
        if scene.beats:
            steps = video_beats.scene_steps(scene, board.detail)["steps"]
            beats = []
            for b in scene.beats:
                if b.sentence not in bad:
                    beats.append(b)
                elif 0 <= b.step < len(steps):
                    text = str(steps[b.step]).removeprefix("the result: ").strip()
                    beats.append(b.model_copy(update={"sentence": text[:1].upper() + text[1:].rstrip(".") + "."}))
            scenes[k - 1] = scene.model_copy(update={"beats": beats, "narration": " ".join(b.sentence for b in beats)}) \
                if beats else scene
        else:
            kept = [s for s in video_beats.split_sentences(scene.narration) if s not in bad]
            scenes[k - 1] = scene.model_copy(update={"narration": " ".join(kept)}) if kept else scene
    update = {"scenes": scenes}
    cards = {s for k, s, _ in found if not k}
    for card, extra in (("predict", {"predict_before": 0}), ("think", {})):
        texts = [getattr(board, f"{card}_question"), getattr(board, f"{card}_answer")]
        written = plan is not None and (plan.prediction if card == "predict" else plan.pause_question) and not plan.auto
        if not written and cards & {s for t in texts for s in video_beats.split_sentences(t)}:
            update.update({f"{card}_question": "", f"{card}_answer": "", **extra})
    board = board.model_copy(update=update)
    return board, sorted({n for k, _, n in wrong(board) if k})


def plan_note(plan):
    """What the chat must say about a video's plan: NO_PLAN_NOTE when it is not
    reviewed, and the topics a chapter video leaves out (plan.notes)."""
    import lesson_plans
    said = [] if plan.reviewed else [lesson_plans.NO_PLAN_NOTE]
    extra = (plan.notes or "").replace(lesson_plans.NO_PLAN_NOTE, "").strip()
    if extra.startswith("Not in this video"):
        said.append(extra)
    return " ".join(said)


# ---------- Plans to approve first (plan step F1) ----------
def _drafts():
    folder = Path("videos") / "drafts"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _draft_file(draft_id):
    if not re.fullmatch(r"[a-f0-9]{6,32}", str(draft_id or "")):
        return None
    return _drafts() / f"{draft_id}.json"


def save_draft(topic, board, draft_id=None):
    draft_id = draft_id or hashlib.sha256(f"{topic}{time.time()}".encode()).hexdigest()[:12]
    if (new := NEW_PLANS.get()) is not None:
        new.add(draft_id)
    _draft_file(draft_id).write_text(json.dumps({"topic": topic, "board": board.model_dump()}, indent=1),
                                     encoding="utf-8")
    return draft_id


def _unknown_plan(draft_id):
    """The error a plan id that does not exist gets: it names every plan that exists with its
    id, so Gemini can call make_video_from_plan or change_video_plan with one of them — never
    a silent switch to another plan (an old review's O3), and never a dead end."""
    have = []
    for f in sorted(_drafts().glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True):
        if _draft_file(f.stem):
            loaded = load_draft(f.stem)
            if loaded:
                have.append((f.stem, loaded[0]))
    entries = [f"{topic[:60]} (id {stem})" for stem, topic in dict.fromkeys(have)]
    listed = ", ".join(entries[:8]) + (f" and {len(entries) - 8} older" if len(entries) > 8 else "")  # whole entries: an id is never cut
    return {"error": f"That video plan ({str(draft_id)[:40]}) was not found."
                     + (f" The plans that exist: {listed}. Use one of these ids with make_video_from_plan "
                        "or change_video_plan, or ask the student which one." if listed
                        else " No plans are saved yet — make a new one with create_video.")}


def load_draft(draft_id):
    """(topic, Storyboard) of a saved plan, or None."""
    path = _draft_file(draft_id)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data["topic"], Storyboard.model_validate(data["board"])
    except (AttributeError, OSError, ValueError, KeyError):
        return None


PICTURES = {"none": "bullets", "explainer": "a figure", "anim_explainer": "a figure built step by step",
            "sequence": "a message diagram", "packet_header": "a header diagram", "topology": "a network layout",
            "flowchart": "a flowchart", "anim_message_exchange": "an animation of the messages",
            "anim_packet_flow": "an animation of packets", "anim_sliding_window": "a sliding window animation",
            "anim_dijkstra": "a Dijkstra animation"}


def picture_label(scene):
    """What a scene shows, in a few words."""
    if scene.diagram_type == "course_slide":
        return f"lecture slide {scene.slide_number} ({Path(scene.slide_file).stem})"
    if scene.diagram_type in ("explainer", "anim_explainer") and scene.explainer_kind:
        return f"{PICTURES[scene.diagram_type]}: {scene.explainer_kind.replace('_', ' ')}"
    return PICTURES.get(scene.diagram_type, scene.diagram_type)


def _show_plan(plan):
    """Called with every plan made or changed (the chat shows it as a storyboard card)."""


# seconds of one spoken sentence with its pauses, and of the intro, question and end
# cards (measured: a Detailed 8-scene video had 103 sentences in 636 s)
SECONDS_PER_SENTENCE = {"quick": 4.4, "normal": 5.1, "detailed": 5.8, "full": 6.0}
CARD_SECONDS = 40


def video_minutes(board, detail=None):
    """About how many minutes the video of a plan lasts at a detail level."""
    detail = video_beats.detail_level(detail or board.detail)
    level = video_beats.DETAILS[detail]
    built = built_step_by_step(board.model_copy(update={"detail": detail}))
    sentences = 0
    for scene in built.scenes:
        info = video_beats.scene_steps(scene, detail)
        steps = len(info["steps"])
        per = {"quick": 1, "normal": 1.6, "detailed": 2.4, "full": 4.0}[detail]
        no_steps = int(level["no_steps"].split()[0]) + 1
        teach = {"quick": 1, "normal": 4, "detailed": 7, "full": 12}[detail] if info.get("lesson") else 0   # taught first
        sentences += min(level["max_beats"], round(steps * per) + 1 + teach) if steps else no_steps + teach
    return max(1, round((sentences * SECONDS_PER_SENTENCE[detail] + CARD_SECONDS) / 60))


_TOPIC_STOP = {"how", "what", "why", "the", "and", "for", "with", "about", "work", "works", "working", "video",
               "make", "explain", "explaining", "a", "an", "of", "in", "on", "to", "is", "are", "does", "do", "its",
               "it", "from", "between", "vs", "versus", "using", "use", "step", "by", "basics", "intro",
               "introduction", "overview", "short", "quick", "detailed", "lesson", "my", "me", "please"}


def not_in_course(topic, excerpts=None):
    """The topic's words that the course materials never mention (for "how 5G phones
    work": ["5g"]), when they are the important part of it; else []."""
    words = [w.strip("-.") for w in re.findall(r"[a-z0-9][a-z0-9.\-/]*", str(topic).lower())]
    words = [w for w in dict.fromkeys(words) if len(w) > 1 and w not in _TOPIC_STOP]
    if not words:
        return []
    text = (excerpts if excerpts is not None else _course_excerpts(topic)).lower()
    missing = [w for w in words if not re.search(rf"(?<![a-z0-9]){re.escape(w.rstrip('s'))}", text)]
    if any(re.search(r"\d", w) for w in missing) or len(missing) == len(words):   # "5g", or none of it
        return missing
    return []


def series_offer(board):
    """What the tutor says after part k of a chapter series: what the next part covers,
    and how to make it; else ""."""
    if not getattr(board, "next_part", ""):
        return ""
    return (f" This is part {board.part} of {board.parts} of {board.chapter.split(' (part')[0]}. Tell the student: "
            f"\"{board.next_part}\" and end your answer with the offer \"Shall I make Part {board.part + 1} now?\"; "
            f"when they agree, call create_video at once with the same topic and part={board.part + 1}.")


def plan_answer(draft_id, board, message, show=True, topic=""):
    detail = video_beats.detail_level(board.detail)
    plan = {"draft_id": draft_id, "video_title": board.video_title,
            "scenes": [{"title": s.title, "picture": picture_label(s), "bullets": s.bullets} for s in board.scenes],
            "question": board.think_question, "detail": detail, "length": board.length or "fit",
            "minutes": {d: video_minutes(board, d) for d in video_beats.DETAILS}}
    if show:
        _show_plan(plan)
    message += (f" The detail level is {video_beats.DETAILS[detail]['label']} (about {plan['minutes'][detail]} "
                "minutes)" + (", with no length limit" if board.length == "full" else "")
                + "; mention it, and that the plan card can change it.")
    message += series_offer(board).replace("Tell the student:", "Tell the student that the video ends with")
    import lesson_plans
    note = plan_note(lesson_plans.board_plan(board)) if lesson_plans.board_plan(board) else lesson_plans.NO_PLAN_NOTE
    if note:
        message += f" Tell the student, word for word: \"{note}\""
    missing = not_in_course(topic) if topic else []
    if missing:
        message += (f" The course materials do not cover {', '.join(missing)}: tell the student that this is "
                    "not in the course, so the video keeps to what the course says about it.")
    return {"video_plan": plan, "draft_id": draft_id, "message": message}


def plan_video(topic, num_scenes=5, detail=None, chapter=None, length="fit"):
    """Write and check the script of a video and keep it as a plan (videos/drafts)."""
    providers.start_record()                 # a new video: who answers it is recorded from here
    _say(STATUS.get(), "Writing the script...")
    board = _new_board(topic, num_scenes, STATUS.get(), detail, chapter, length)
    if board is None:
        return {"error": "Could not write the video script right now. Please try again."}
    if isinstance(board, dict):               # no video: what the chat says instead
        return board
    draft_id = save_draft(topic, board)
    prepare_draft(draft_id)
    return plan_answer(draft_id, board, "This is the PLAN of the video, not the video yet. Tell the student in "
                                        "one or two sentences what it will show (only what these scenes "
                                        "show; if they asked for something the plan does not have, say "
                                        "which part is missing) and ask: shall I make it, or would you "
                                        "like to change something?", topic=topic)


CHANGE_PROMPT = """This is the plan of a short educational video about "{topic}" (JSON).
The student asks for this change: {request}

Rewrite the plan with the change. Keep everything the student did not ask to change.
Keep its number of scenes, unless the change needs one more or one fewer. Follow these rules:

Use ONLY facts supported by these course excerpts:
{context}

{rules}

THE PLAN (JSON):
{plan}"""


def change_video_plan(draft_id: str, request: str, detail: str = "", length: str = "") -> dict:
    """Change the plan of a video before it is made. draft_id: from the video plan.
    request: the student's change in their words, for example 'add a scene about
    OSPF areas' or 'use an animation in scene 2'. detail: "quick", "normal" or
    "detailed" when the student only wants more or less explanation ("explain it in
    more detail", "make it shorter"), else "". length: "full" (no time limit: every
    scene explains everything) or "fit" (kept to time) when the student asks, else "".
    Returns the new plan: tell the student what changed and ask again whether to make it."""
    if not load_draft(draft_id):                                   # an id that does not exist: say so, list the plans
        return _unknown_plan(draft_id)
    loaded = load_draft(draft_id)
    if loaded is None:
        return {"error": "That video plan was not found. Make a new plan with create_video."}
    topic, board = loaded
    detail = str(detail or "").strip().lower()
    length = length_asked(length, detail)
    if detail in video_beats.DETAILS or length:
        board = board.model_copy(update={"detail": detail if detail in video_beats.DETAILS else board.detail,
                                         "length": length or board.length})
        save_draft(topic, board, draft_id)
        prepare_draft(draft_id)
        if not str(request or "").strip() or _only_detail(request):
            return plan_answer(draft_id, board, "The detail level or length was changed (the scenes are the "
                                                "same). Tell the student and ask again: shall I make it?")
    status = STATUS.get()
    _say(status, "Changing the plan...")
    draft = _ask_json(CHANGE_PROMPT.format(topic=topic, request=request, context=_course_excerpts(topic),
                                           rules=_script_rules(topic, board.detail, scene_words(board)),
                                           plan=board.model_dump_json(indent=1)),
                      StoryboardDraft, "changing the video plan")
    if not draft or not draft.scenes:
        return {**plan_answer(draft_id, board, "The plan could not be changed right now; it is unchanged.", False),
                "error": "Gemini could not change the plan right now. Please try again."}
    keep = {f: getattr(board, f) for f in ("detail", "chapter", "sections", "length", "topics", "pictures", "part",
                                           "parts", "next_part")}
    new = Storyboard.model_validate({**draft.model_dump(), **keep})
    new = new.model_copy(update={"scenes": _keep_untouched(board.scenes, new.scenes[:max(8, len(board.scenes) + 2)], request)})
    new = video_rules.safe_question(force_pictures(check_and_fix(topic, new, status)))
    save_draft(topic, new, draft_id)
    prepare_draft(draft_id)
    return plan_answer(draft_id, new, "The plan was changed. Tell the student what changed and ask again: "
                                      "shall I make it?")


_WHOLE_VIDEO = re.compile(r"\b(?:all|every|each|whole|entire|everything|throughout|overall)\b|كل", re.I)
_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8}


def _keep_untouched(old, new, request):
    """The changed scenes, with every scene the student did not mention put back exactly
    as it was (Gemini sometimes "improves" other scenes too: "remove the summary" also
    turned scene 2 into a flowchart). Not for a change of the whole video."""
    if _WHOLE_VIDEO.search(request):
        return list(new)
    low = request.lower()
    named = {int(n) for n in re.findall(r"\bscenes?\s*#?(\d+)", low)}
    named |= {v for w, v in _ORDINALS.items() if re.search(rf"\b{w}\b", low)}
    named |= {k for k in range(1, len(old) + 1) if re.search(rf"(?<!\d){k}(?:st|nd|rd|th)?\s+scene", low)}
    for k, scene in enumerate(old, start=1):
        if any(len(w) >= 4 and re.search(rf"\b{re.escape(w)}", low)
               for w in re.findall(r"[a-z0-9]+", scene.title.lower()) if w not in _TOPIC_STOP):
            named.add(k)
    by_title = {sc.title.strip().lower(): sc for k, sc in enumerate(old, start=1) if k not in named}
    return [by_title.get(sc.title.strip().lower(), sc) for sc in new]


_DETAIL_WORDS = re.compile(r"\b(detail|detailed|details|quick|quicker|short|shorter|brief|longer|"
                           r"more|less|explain|explanation|every step|step by step|level|normal)\b", re.I)


def _only_detail(request):
    """True when a change request is only about how much is explained."""
    words = re.findall(r"[A-Za-z']+", request)
    hits = len(_DETAIL_WORDS.findall(request))
    return hits > 0 and len(words) <= 12 and not re.search(r"\bscene\b|\badd\b|\bremove\b|\banimat", request, re.I)


def make_video_from_plan(draft_id: str, detail: str = "", length: str = "") -> dict:
    """Make the video of an approved plan (a few minutes; longer at Detailed). draft_id:
    from the video plan. detail: "" to keep the plan's detail level, or "quick",
    "normal" or "detailed" when the student asks for another one now. length: "full"
    (no time limit) or "fit" when the student asks now, else "". The video is
    saved in the 'videos' folder and shown to the student."""
    if not load_draft(draft_id):                                   # an id that does not exist: say so, list the plans
        return _unknown_plan(draft_id)
    if draft_id and draft_id in (NEW_PLANS.get() or ()):
        return {"error": "The student has not seen this plan yet: show it and ask whether to make it "
                         "(they press Make video, or say so in their next message)."}
    return render_draft(draft_id, STATUS.get(), str(detail or "").strip().lower() or None,
                        length_asked(length, detail) or None)


def render_draft(draft_id, on_status=None, detail=None, length=None):
    loaded = load_draft(draft_id)
    if loaded is None:
        return {"error": "That video plan was not found. Please ask for the video again."}
    topic, board = loaded
    detail = video_beats.detail_level(detail or board.detail)
    board = board.model_copy(update={"detail": detail, "length": length or board.length or "fit"})
    prepared = _ready_prepared(draft_id, board, detail, on_status)
    result = _make_from_board(topic, board, on_status, detail, prepared=prepared)
    if "saved_to" in result:
        _draft_file(draft_id).unlink(missing_ok=True)
        for leftover in _drafts().glob(f"{draft_id}.*.prepared.json"):
            leftover.unlink(missing_ok=True)
    return result


# ---------- Getting a plan ready while the student reads it ----------
# As soon as a plan is shown, its step-by-step narration is written and its voice is
# spoken in the background, so "Make video" only has to draw. A change of the plan or
# of its detail level prepares again; scenes that did not change keep what they had.

PREPARE_EARLY = True       # off in some tests
_PREP_LOCK = threading.Lock()
_PREP = {}                 # (draft_id, detail) -> (plan key, Future)
_prep_pool = ThreadPoolExecutor(max_workers=2)
_PREP_FIELDS = {"beats", "step_frames"}


def _scene_key(scene):
    return hashlib.sha256(json.dumps(scene.model_dump(exclude=_PREP_FIELDS), sort_keys=True).encode()).hexdigest()


def _plan_key(board, detail):
    data = [_scene_key(s) for s in board.scenes] + [detail, board.think_question, board.think_answer,
                                                    board.length or "fit"]
    return hashlib.sha256(json.dumps(data).encode()).hexdigest()[:24]


def _prepared_path(draft_id, detail):
    return _drafts() / f"{draft_id}.{detail}.prepared.json"


def _level(detail, board):
    """The key of a prepared plan: its detail level, and "-full" with no length limit."""
    return detail + ("-full" if board.length == "full" else "")


def _read_prepared(draft_id, detail):
    """(plan key, {scene key: prepared scene}, Storyboard) or None."""
    try:
        data = json.loads(_prepared_path(draft_id, detail).read_text(encoding="utf-8"))
        scenes = {k: Scene.model_validate(v) for k, v in data["scenes"].items()}
        return data["key"], scenes, Storyboard.model_validate(data["board"])
    except (OSError, ValueError, KeyError):
        return None


def prepare_draft(draft_id, detail=None, length=None):
    """Start getting a plan ready in the background (at most once per plan and detail
    level). Returns the Future, or None when there is nothing to prepare."""
    if not PREPARE_EARLY:
        return None
    loaded = load_draft(draft_id)
    if loaded is None:
        return None
    topic, board = loaded
    detail = video_beats.detail_level(detail or board.detail)
    board = board.model_copy(update={"length": length or board.length or "fit"})
    key = _plan_key(board, detail)
    with _PREP_LOCK:
        known = _PREP.get((draft_id, _level(detail, board)))
        if known and known[0] == key:
            return known[1]
        job = _prep_pool.submit(_prepare, draft_id, topic, board, detail, key)
        _PREP[(draft_id, _level(detail, board))] = (key, job)
    return job


def _prepare(draft_id, topic, board, detail, key):
    board = built_step_by_step(board.model_copy(update={"detail": detail}))
    old = _read_prepared(draft_id, _level(detail, board))
    originals = [_scene_key(s) for s in board.scenes]
    if old:                                          # unchanged scenes keep their beats
        board = board.model_copy(update={"scenes": [old[1].get(k, s) for k, s in zip(originals, board.scenes)]})
    warm_cards(board)
    board = add_beats(topic, board, on_scene=lambda scene: warm_voice(scene.narration))
    with _PREP_LOCK:
        current = _PREP.get((draft_id, _level(detail, board)))
    if current and current[0] != key:
        return board                                 # the plan changed meanwhile: its own job writes
    try:
        _prepared_path(draft_id, _level(detail, board)).write_text(json.dumps({
            "key": key, "board": board.model_dump(),
            "scenes": {k: s.model_dump() for k, s in zip(originals, board.scenes) if s.beats}}), encoding="utf-8")
    except OSError:
        pass
    print(f"  (plan {draft_id} ready to make at {detail} detail)", flush=True)
    return board


def _wait_for(job, seconds):
    """job.result(timeout=seconds), but Stop ends the waiting."""
    until = time.time() + seconds
    while not job.done() and time.time() < until:
        cancel.check()
        wait([job], timeout=0.5)
    return job.result(timeout=0)


def _ready_prepared(draft_id, board, detail, on_status=None):
    """The prepared storyboard of this plan and detail level (waiting for it when it is
    still being prepared), or None when there is none that fits."""
    key = _plan_key(board, detail)
    with _PREP_LOCK:
        known = _PREP.get((draft_id, _level(detail, board)))
    if known and known[0] == key:
        if not known[1].done():
            _say(on_status, "Finishing the step-by-step explanation...")
        try:
            return _wait_for(known[1], 600)
        except Exception as e:
            print(f"  (the prepared plan could not be used: {str(e)[:80]})", flush=True)
            return None
    found = _read_prepared(draft_id, _level(detail, board))
    return found[2] if found and found[0] == key else None


# ---------- Redo one scene (plan step F2) ----------
class OneScene(BaseModel):
    scene: SceneDraft


REDO_PROMPT = """This is the script of a short educational video (JSON). The student wants
scene {number} ("{title}") made again: {request}

Rewrite ONLY scene {number}. It must still fit between the scenes around it. Follow
these rules:

Use ONLY facts supported by these course excerpts:
{context}

{rules}

THE SCRIPT (JSON):
{script}"""


def find_video_script(video=""):
    """The script (videos/name.json) of a video: by file name or title, or the newest one."""
    scripts = sorted((f for f in Path("videos").glob("*.json") if not f.name.endswith(".timing.json")),
                     key=lambda f: f.stat().st_mtime, reverse=True)
    wanted = Path(str(video or "")).stem.lower()
    if wanted:
        for f in scripts:
            if f.stem.lower() == wanted:
                return f
        words = set(re.findall(r"[a-z0-9]+", wanted))
        for f in scripts:
            if words and words <= set(re.findall(r"[a-z0-9]+", f.stem.lower().replace("_", " "))):
                return f
    return scripts[0] if scripts else None


def _load_script(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    for scene in data.get("scenes", []):          # scripts from before a field existed
        for name, blank in _BLANK_SCENE.items():
            scene.setdefault(name, blank)
    return Storyboard.model_validate(data)


def redo_scene(video: str, scene_number: int, request: str) -> dict:
    """Make ONE scene of a video again, the way the student asks; the other scenes stay
    as they are (they are not made again, so this takes well under a minute or two).
    video: the video's file name or title, or "" for the newest video. scene_number:
    from 1. request: the student's words, for example 'make it simpler' or 'use an
    animation of the messages'. The new video is shown to the student."""
    status = STATUS.get()
    script = find_video_script(video)
    if script is None:
        return {"error": "There is no video to change yet. Make one first."}
    board = _load_script(script)
    number = int(scene_number)
    if not 1 <= number <= len(board.scenes):
        return {"error": f"That video has scenes 1 to {len(board.scenes)}."}
    topic = board.video_title
    _say(status, f"Writing scene {number} again...")
    answer = _ask_json(REDO_PROMPT.format(number=number, title=board.scenes[number - 1].title, request=request,
                                          context=_course_excerpts(f"{topic} {board.scenes[number - 1].title}"),
                                          rules=_script_rules(topic, board.detail, scene_words(board)),
                                          script=board.model_dump_json(indent=1)),
                       OneScene, "redoing a scene")
    if answer is None:
        return {"error": "Gemini could not rewrite the scene right now. Please try again."}
    scenes = list(board.scenes)
    scenes[number - 1] = Scene.model_validate(answer.scene.model_dump())
    one = Storyboard(video_title=topic, scenes=[scenes[number - 1]], detail=board.detail, chapter=board.chapter,
                     length=board.length)
    one = add_beats(topic, built_step_by_step(check_and_fix(topic, one, status)), status)   # only this scene
    scenes[number - 1] = one.scenes[0]
    board = board.model_copy(update={"scenes": scenes})
    base = re.sub(r"_\d{9,}$", "", script.stem)
    out_file = Path("videos") / f"{base}_{int(time.time())}.mp4"
    try:
        rendered = _render(board.scenes, out_file, status, extras=_extras(board))   # the others: from the cache
    except Exception as e:
        return {"error": f"The video could not be made: {e}"}
    _save_script(out_file, board, rendered)
    _open_file(out_file)
    return {"saved_to": str(out_file), "video_title": topic, "scenes": [s.title for s in board.scenes],
            "message": f"Scene {number} was made again; the other scenes are unchanged. The new video is shown "
                       "to the student (the old one is kept)."}


# The list we give to the AI
VIDEO_TOOLS = [create_video, change_video_plan, make_video_from_plan, redo_scene]


# Quick self-test: run `python video_tools.py`
if __name__ == "__main__":
    print(create_video("Store-and-forward packet switching and sliding windows", 5))


# the script's passes live in video_script.py (kept importable from here)
from video_script import (  # noqa: E402,F401
    polish_plan,
    keep_must_lines,
    ADD_SCENE_PROMPT,
    ELSEWHERE_FITS,
    ELSEWHERE_MOST,
    LESSON_PROMPT,
    Lesson,
    MUST_COVER_SCENES,
    PREDICT_PROMPT,
    Prediction,
    SLIDE_WINS,
    TERMS_PROMPT,
    TERM_WORDS,
    THINK_INPUTS_PROMPT,
    THINK_PROMPT,
    Term,
    Terms,
    ThinkInputs,
    ThinkQuestion,
    _GENERATED,
    _ON_SCREEN,
    computed_think,
    explain_terms,
    key_sentence,
    needs_picture,
    no_padding,
    only_on_topic,
    own_section_slides,
    prefer_slides,
    slide_match,
    with_numeric_think,
    with_prediction,
    without_repeats)
from video_rules import (  # noqa: E402,F401  (the rules live in video_rules.py)
    FULL_RULES,
    _script_rules,
    LABEL_PX_GOOD,
    LABEL_PX_LEAST,
    POINTERS_PER_SCENE,
)
