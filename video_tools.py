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
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Literal

from google.genai import types
from PIL import Image, ImageChops, ImageDraw, ImageFont
from pydantic import BaseModel, ConfigDict

import animation_tools
import binaries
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
import course_facts
import slide_images
import slide_lines
import tts
import video_beats
import video_cards
import video_fx
import video_check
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


def course_slides(topic, limit=8):
    """[(file, slide number, its first words)]: lecture slides about the topic that can
    be shown in a video (plan step E1)."""
    try:
        found = knowledge.search(topic, [("slides", knowledge.SOURCES.get("slides", []), limit)])
    except Exception as e:
        print(f"  (no lecture slides for the video: {str(e)[:80]})")
        return []
    slides = []
    for _, text, meta in found:
        match = re.fullmatch(r"(?:slide|page) (\d+)", str(meta.get("location", "")))
        name = str(meta.get("source", ""))
        if match and Path(name).suffix.lower() in (".pptx", ".pdf") and not knowledge.is_toc(text) \
                and not re.search(r"\bNEXT\b|\d\.\d\s+\w+\s+\d\.\d", text[:60]):   # no contents slides
            slides.append((name, int(match.group(1)), " ".join(text.split())[:90]))
    return slides


def _slide_words(name, number, words, most=260):
    """What a listed slide says: its own text lines when they are known (so the slide
    with the scene's numbers is chosen), else its first words."""
    try:
        found = slide_lines.lines(name, number, read_pictures=False)
    except Exception:
        found = []
    text = " | ".join(line["text"] for line in found) if found else words
    return text[:most] + (" ..." if len(text) > most else "")


def _slides_text(slides):
    if not slides:
        return '- "course_slide": not available for this topic (never use it).'
    listed = "\n".join(f'    slide_file "{name}", slide_number {n}: {_slide_words(name, n, words)}'
                        for name, n, words in slides)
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


def _script_rules(topic, detail=None, words=None):
    """The rules of a video script (also used when the student changes a plan).
    words: (fewest, most) words of a scene's narration, when not the detail level's."""
    slides = _slides_text(course_slides(topic))
    low, high = words or video_beats.DETAILS[video_beats.detail_level(detail)]["words"]
    size = f"{low} to {high} words" if high else f"at least {low} words, and as long as it needs to explain everything"
    import teaching_style
    return f"""{teaching_style.BEGINNER}
Rules:
- THE VIEWER MAY BE A CHILD of about 12 who knows nothing about computers or networks:
  every sentence must make sense to them. Everyday words, at most about 20 words a
  sentence, one idea each, and an everyday comparison for every new idea (an IP address
  is like a home address; a router is like a post office that passes letters on).
- THE VIEWER KNOWS NOTHING about this subject. Teach like a patient teacher who could
  turn a complete beginner into an engineer:
  * never use a term, symbol or letter before saying what it means in everyday words
    (say what "GF", "mod", "gcd", "window" mean the first time they appear)
  * always say WHY: the problem this solves and why anyone needs it, then HOW it works
  * build up in order: the idea first, then the terms, then the method, then an example
    with numbers, then what the result means
  * say a formula in words, with what each letter stands for
  * after a calculation, say what the answer MEANS ("so the inverse of 550 is 355,
    because 550 times 355 leaves remainder 1")
- The first scene is a short introduction: ONE opening question that says WHY the topic
  matters (the real problem it solves), then ONE sentence for each of its 2 or 3 bullets
  that explains that bullet in everyday words (a "What is X" scene explains every term
  its bullets use: "a proxy is a server to your browser and a client to the origin
  server"). Its bullets say something real, never "Overview" or "Let's begin". That
  opening question is the only one of the video: no other scene opens with a question
  like it ("Have you ever wondered..."), and no scene repeats another scene's sentences.
- FOUNDATIONS FIRST (never assume the student knows the basics): the scene right after
  the introduction teaches, from zero, everything this topic builds on, before any
  mechanics. For example, before subnetting: what an IP address is (a 32-bit number
  written as 4 octets of 8 bits, each 0 to 255), how binary works (place values 128,
  64, 32, 16, 8, 4, 2, 1, with one number converted: 200 = 128 + 64 + 8 = 11001000),
  and what a host, an interface and a network are. Every later scene may use only what
  was taught before it.
- PACE FOR A BEGINNER: one small step per sentence. Binary is worked one octet at a
  time, saying which place values add up; a calculation is said one operation at a
  time with its numbers; after a result, say what it means before moving on.
- The last scene is a short summary: ONE sentence for each bullet, then ONE closing
  sentence (about 20 to 25 seconds); never a sentence said before.
- No filler: every sentence teaches something. Never "this is the backbone of the
  internet", "it plays a crucial role", "let's dive in", "isn't that amazing".
- Each scene teaches its OWN topic: never two scenes about the same thing.
- Every bullet is TAUGHT in the narration, in at least 2 sentences (what it is and
  how it works, with an example): a bullet said only in passing is a broken promise.
  Show only the bullets the narration really teaches.
- A picture with named parts (a header's fields) is explained WHOLE: one short
  sentence for every part it shows, none left out (such a scene may be longer).
- Each scene has: a title (at most 6 words), 2 to 4 bullet points (at most 8 words
  each, each a complete phrase that reads well alone: never drop the words that make
  it make sense), and a narration of {size}.
- Write numbers in digits (1970, 0.37), never in words.
- Facts students often get wrong (say them exactly so): queueing delay grows large as the
  traffic intensity La/R APPROACHES 1 (not only above 1; above 1 it grows without limit);
  sequence numbers are added in rdt2.1 (rdt2.0 has none); GF(2^8) has 256 elements and
  each fits in 8 bits; in Euclid's algorithm the smaller number goes into the bigger one
  ("550 goes into 1759 3 times", never the reverse). In the web caching example a faster
  access link DOES cut the delay (from minutes to about 2 seconds), it is only expensive.
  Never write two sentences that contradict each other.
- Every number the narration says must be one the scene's picture or slide shows, or
  one of the FACTS below (the same value, or it rounded: 97.4% as 97 percent): never
  work out a new number yourself.{course_facts.facts_text(topic)}
- Explain, do not just mention: say what is on screen and what is being done, step
  by step, with the numbers, so a student who has never seen it can follow. A
  bullet point is a claim to explain (what it means, why it is true), not a line to
  read aloud.
- Every picture must show what its scene is about: the scene's title and narration
  describe the picture's own example (never a figure of another topic as decoration).
- Write the narration the way a warm, enthusiastic teacher talks to a class, not
  the way a textbook is written:
  * short sentences, mostly under 15 words
  * use contractions (it's, we'll, that's) and talk to the student ("you", "let's")
  * add a simple everyday comparison where it helps
  * once in a while ask a question and then answer it
  * vary how sentences start; never start two sentences the same way
  * use commas and full stops to create natural pauses
- Do not just read the bullets aloud; explain them.
- Never tell the student how to read the picture ("each arrow is one message", "the
  parties are the columns", "time goes down", "read it from top to bottom"): use the
  time to explain what each step does and why.
- No markdown, no symbols, no emojis, no bullet characters, no brackets.
- Spell out an acronym the first time it appears, for example "Transmission
  Control Protocol, or TCP".
- Say each idea once (twice at most in the whole video, the summary not counted), and
  never end with grand filler ("you now understand how IP organizes communication across
  the entire globe"): end on the last real fact or what the result means.
- A sentence about a figure ("3 routers connect 6 subnets") belongs to the scene that
  shows that figure.
- predict_question: when a scene works out a result with numbers (a worked example),
  one short question (at most 15 words) that asks the student to GUESS that result
  first ("Will the cache be faster or slower than the 154 Mbps link?"); it is asked just
  before that scene, with a countdown, and that scene's picture or slide is shown next to
  it: it may ask about that picture, never about one from another scene; a scene
  without a picture gets a question that makes sense on its own (with the numbers it
  needs). predict_answer: the result in one short sentence
  with its numbers. predict_before: that scene's number (from 1). Without a worked
  example: "", "" and 0.
- think_question: one short question (at most 15 words) about the video's main idea,
  that the student can answer after watching it; it is asked at the end (the video
  shows a countdown itself: never write one). think_answer: its answer, in one or two
  short sentences (at most 30 words), with the same rules as the narration.

Pictures: in every scene whose subject can be drawn (a device and its parts, a
header, a table, a calculation, a protocol run), choose a diagram_type; bullets alone
only for ideas that have nothing to draw (never the first or the last scene). Prefer an
ANIMATION when movement is the point (use at most two animations per video). Use a
DIFFERENT picture in each scene: never the same type and kind twice in one video.
For a scene with a picture, the narration must refer to it ("look at...", "watch
how..."), and any numbers in the narration must be the ones of that picture's inputs.
Call the picture what it is (the figure, the diagram, the table, the chart); the
student never hears the word "explainer".
Every number the student or the scene gives goes into the picture's inputs: never leave
explainer_inputs [] when the scene has its own numbers (the slides' example would be
drawn instead). GF(2^n) values are hexadecimal: write {{57}} as "0x57" (never "57").
The picture must fit the scene's subject:
- an inverse in GF(2^8) or AES: gf2n_inverse (never an integer inverse modulo 256)
- a multiplication in GF(2^8): gf2n_multiply with the given a and b
- polynomial arithmetic: gf2n_multiply (or polynomial addition with XOR), never the
  integer gcd table
- RSA encryption: modular_power with [m, e, n]; RSA decryption: modular_power with
  [c, d, n] and the exact d (for example 27, binary 11011); never gcd for either. Never
  shorten the exponent; if you ever do, say so in the narration.
- ARP: an anim_message_exchange: the host broadcasts an ARP request to
  FF-FF-FF-FF-FF-FF ("who has this IP address?") and the owner answers with a unicast
  ARP reply; never the IP address picture.
- a flowchart's narration explains the algorithm's own steps and decisions, never what
  the shapes mean ("diamonds show a decision", "the oval ends the flow").
Fill ONLY the fields of the type you choose; leave all other fields empty
([] or "" or 0).
- "explainer" (still picture) or "anim_explainer" (built step by step): the figures
  of the lecture slides, with every number calculated for you. explainer_kind is
  one of the kinds below; explainer_inputs are its inputs as text, or [] for the
  slides' own example. This is the BEST choice whenever a kind matches the topic,
  and the ONLY choice for calculations, algorithms with numbers and ciphers: never
  draw a calculation or a cipher as a "sequence" of messages. Choose inputs that fit
  the scene: [] shows the slides' own example, which may be about something else (a
  scene about the prime field GF(p) needs a prime modulus, not the default 26).
{visual_kit.kinds_text()}
- "flowchart": the steps of an algorithm or the parts of a system as boxes and
  arrows (for example the Miller-Rabin TEST, the symmetric cipher model, a Feistel
  round). topology_dot is complete Graphviz DOT code: a digraph with at most 9 nodes,
  for example: digraph {{ rankdir=TB; node [shape=box]; A [label="n - 1 = 2^k q"]; B
  [label="a^q mod n = 1?" shape=diamond]; A -> B; }}
- "sequence" (still picture) or "anim_message_exchange" (arrows appear one by one):
  ONLY a real message exchange between parties, such as a handshake, DNS lookup or
  HTTP request.
  sequence_participants lists the parties from left to right, for example
  ["Client", "Server"]. sequence_messages lists at most 8 steps in time order, each
  written exactly as 'Sender -> Receiver: short label', for example
  'Client -> Server: SYN (seq=x)'. Names must come from sequence_participants.
- "packet_header": a protocol header (TCP, UDP or IP). header_fields lists the
  fields in order, each written as 'Field name:bits', for example 'Source port:16'.
  Use the real field sizes.
- "topology": a network layout. topology_dot is complete Graphviz DOT code with at
  most 8 nodes, for example: graph {{ rankdir=LR; PC1 -- Switch; Switch -- Router; }}
- "anim_packet_flow": packets travelling through routers with store-and-forward.
  flow_nodes lists the devices from source to destination, for example
  ["Source", "Router 1", "Router 2", "Destination"] (2 to 6). flow_packets is 1 to 6.
- "anim_sliding_window": a sliding window protocol. window_total is 3 to 12 and
  window_size is 1 to 6.
- "anim_dijkstra": Dijkstra's shortest path algorithm. graph_edges lists the links,
  each written as 'A-B:cost' (at most 8 nodes), and graph_source is the start node.
{slides}
- "none": no picture (bullets are shown)."""


def _student_request(topic):
    """The student's own words for the script, when they say more than the topic."""
    request = (REQUEST.get() or "").strip()[:3000]
    if len(request.split()) < 12 or request.lower() == topic.lower():
        return ""
    return f"""
THE STUDENT'S OWN REQUEST. Follow every specific it asks for: the scenes and their
order, the numbers and examples it gives (they may be used even when the excerpts do
not have them), the pictures it names, and the mistakes or ideas to show. Choose for
each one the picture type that shows it best, and put the numbers in the picture's
fields (for example the messages of a message exchange, the packets and window of a
sliding window, the nodes and links of a network layout):
{request}
"""


FULL_RULES = """
FULL DETAILS (the student chose it: everything, with no limits of any kind, even if the video
lasts an hour or more):
- Cover EVERY sub-topic, definition, formula, rule and example of the course excerpts
  about this topic, each in its own scene, in a sensible teaching order.
- Then the extras: at least TWO worked examples with numbers (the course's own and a
  new one), common mistakes and misconceptions, where it is used in real networks,
  how it compares with the alternatives, and its history when the course gives it.
- Never shorten, group or skip anything to save time: as many scenes as it needs.
"""


def _full_excerpts(topic):
    """More of the course for a Full-details video: up to 12 slides and 8 other pieces."""
    found = knowledge.search(topic, [("slides", knowledge.SOURCES["slides"], 12),
                                     ("other", knowledge.SOURCES["other"], 8)])
    return "\n\n".join(f"[{meta['source']} - {meta['location']}]\n{doc}" for _, doc, meta in found)


LESSON_PROMPT = """You are RouSanGPT, the tutor. Explain "{topic}" as one complete lesson, in plain
text (no Markdown tables, no emojis), following the teaching style below, in this order:
1. why it matters: the everyday problem it solves;
2. the foundations: everything it builds on, from zero;
3. every term, explained in plain words with an everyday comparison;
4. how it works, step by step;
5. a worked example with the course's own numbers, every operation written out;
6. common mistakes;
7. in short: the main points.
Use ONLY facts supported by these course excerpts:
{context}

{style}"""


class Lesson(BaseModel):
    lesson: str


def tutor_lesson(topic, context):
    """The tutor's explanation a video is made from: the one it just gave in the chat
    (LESSON) when it is about this topic, else a full lesson written now in the tutor's own
    teaching style (teaching_style.BEGINNER). "" when there is none."""
    import teaching_style
    said = LESSON.get() or ""
    if len(said) > 400 and set(video_beats._idea_words(topic)) & set(video_beats._idea_words(said)):
        print("  (the video is made from the tutor's explanation in the chat)", flush=True)
        return said
    got = _ask_json(LESSON_PROMPT.format(topic=topic, context=context, style=teaching_style.BEGINNER), Lesson,
                    "the tutor's lesson")
    return got.lesson.strip() if got and got.lesson.strip() else ""


def write_storyboard(topic, num_scenes, detail=None, length="fit"):
    full = video_beats.detail_level(detail) == FULL
    context = _full_excerpts(topic) if full else _course_excerpts(topic)
    lesson = tutor_lesson(topic, context)
    taught = (f"""
THE TUTOR'S LESSON (the video teaches THIS explanation: its order, its plain-word
explanations, its everyday comparisons and its numbers; each scene takes the next part of
it, and nothing a beginner needs from it is left out):
{lesson}
""" if lesson else "")
    scenes = "as many as it takes to cover everything (at least 10, no upper limit)" if full else num_scenes
    prompt = f"""You write short educational video scripts for university students of
Computer Networks and of Cryptography and Network Security.
Topic: {topic}
Number of scenes: {scenes}
{FULL_RULES if full else ""}{taught}{_student_request(topic)}
Use ONLY facts supported by these course excerpts:
{context}

{_script_rules(topic, detail, _words(detail, None, length))}"""
    draft = _ask_json(prompt, StoryboardDraft, "video script")
    if not draft or not draft.scenes:
        return None
    return Storyboard.model_validate({**draft.model_dump(), "detail": video_beats.detail_level(detail),
                                      "length": length})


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


def _course_of(chapter):
    name = chapter["course"].lower()
    return "crypto" if re.search(r"crypt|secur", name) else "networks" if re.search(r"network", name) else name


def find_chapter(topic, request=""):
    """What a whole-chapter request is about: (chapter, None); or (None, a question for
    the student) when two chapters fit; or (None, None) when the topic is not a whole
    chapter (then it is an ordinary topic video). chapter: from knowledge.chapters()."""
    number = knowledge.chapter_reference(topic) or knowledge.chapter_reference(request or "")
    words = set(_content_words(topic))
    named_course = {c for c in ("networks", "crypto") if words & set(knowledge._COURSES[c])} | \
        {"crypto" for w in words if w.startswith("crypt")}

    def fit(c):
        """How many of the topic's words the chapter's title has, or -1 when the topic says
        more than the title (a topic inside the chapter, not all of it)."""
        title = set(_content_words(c["title"]))
        if words - title - _COURSE_WORDS:
            return -1
        hits = len(words & title)
        return hits if number is not None or hits * 2 >= len(title) else -1
    found = knowledge.chapters(number) if number is not None else (knowledge.chapters() if words else [])
    if number is None and not words - _COURSE_WORDS:
        found = []                                       # only "networks": not a chapter
    scored = [(fit(c), c) for c in found]
    best = max((f for f, _ in scored), default=-1)
    found = [c for f, c in scored if f == best and f >= 0]
    if named_course:
        found = [c for c in found if _course_of(c) in named_course] or found
    if not found:
        return None, None
    if len(found) == 1:
        return found[0], None
    listed = " and ".join(f"{c['course']} chapter {c['chapter']} ({c['title']})" for c in found)
    return None, (f"More than one chapter fits: {listed}. Ask the student which one they mean, then call "
                  f"create_video again with it in the topic, for example '{found[0]['course']} chapter "
                  f"{found[0]['chapter']}'.")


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


def chapter_plan(topic, part=0):
    """A whole-chapter video: {"chapter", "sections", "part", "parts", "every", "next"};
    or {"message": ...} for the student (which chapter?); or None (not a whole chapter).
    Each section is ONE picture topic (picture_topics); a chapter with more than fit in
    one video becomes a series: part 1 has the main topic of each section, the next
    parts the rest ("every": the topics of all parts; "next": those of the next part)."""
    request = REQUEST.get() or ""
    chapter, question = find_chapter(topic, request)
    if question:
        return {"message": question}
    if not chapter:
        return None
    if not part:                                  # "part 2", "the second part" in the student's words
        asked = _PART_ASKED.search(f"{topic} {request}")
        if asked:
            part = int(asked.group(1)) if asked.group(1) else \
                {"second": 2, "next": 2, "third": 3, "fourth": 4}[asked.group(2).lower()]
    series = chapter_series(chapter)
    parts = len(series)
    part = max(1, min(int(part or 1), parts))
    return {"chapter": chapter, "sections": series[part - 1], "part": part if parts > 1 else 0, "parts": parts,
            "every": [t for run in series for t in run], "next": series[part] if part < parts else []}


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
    found += [f"explainer:{kind}" for kind, words in video_check.DRAWS.items() if re.search(words, text, re.I)]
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
                    *video_check.ARP_EXCHANGE, "host A broadcasts an ARP request to FF-FF-FF-FF-FF-FF (who has "
                    "this IP address?) and host B answers with a unicast ARP reply (its MAC address)")
SEQUENCES["dns"] = (r"dns name resolution|iterated|recursive quer", "DNS: resolving a name step by step",
                    ["Host", "Local DNS", "Root DNS", "TLD DNS", "Authoritative DNS"],
                    ["Host -> Local DNS: where is gaia.cs.umass.edu?",
                     "Local DNS -> Root DNS: where is gaia.cs.umass.edu?",
                     "Root DNS -> Local DNS: ask the .edu TLD server",
                     "Local DNS -> TLD DNS: where is gaia.cs.umass.edu?",
                     "TLD DNS -> Local DNS: ask dns.umass.edu",
                     "Local DNS -> Authoritative DNS: where is gaia.cs.umass.edu?",
                     "Authoritative DNS -> Local DNS: 128.119.245.12",
                     "Local DNS -> Host: 128.119.245.12"],
                    "an iterated DNS query: the host asks its local DNS server, which asks the root, the TLD and "
                    "the authoritative server in turn")
SEQUENCES["handshake"] = (r"3.way handshake|three.way handshake|connection management",
                          "TCP connection setup: the 3-way handshake", ["Client", "Server"],
                          ["Client -> Server: SYN (seq = x)", "Server -> Client: SYNACK (seq = y, ACK = x + 1)",
                           "Client -> Server: ACK (ACK = y + 1), may carry data"],
                          "the client and the server exchange SYN, SYNACK and ACK to open a TCP connection")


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


def picture_about(picture):
    """The picture a chapter scene must have, told to Gemini."""
    kind, _, name = str(picture).partition(":")
    if kind == "explainer":
        try:
            import visual_kit
            about = visual_kit.KINDS.get(name, {}).get("about", "")
        except Exception:
            about = ""
        return (f"diagram_type explainer, explainer_kind {name}, explainer_inputs "
                f"{json.dumps(CHAPTER_INPUTS.get(name, []))} ({about})")
    if kind == "packet_header":
        return f"diagram_type packet_header: the {name} header with its standard fields"
    if kind == "sequence" and name in SEQUENCES:
        _, _, parties, _, about = SEQUENCES[name]
        return f"diagram_type sequence, sequence_participants {parties}: {about}"
    return "no picture: bullets"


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


def section_line(topic):
    """A chapter topic as the storyboard keeps it: "title: heading; heading" (the shown ones)."""
    return f'{topic["title"]}: {"; ".join(topic.get("shown") or topic["headings"])}'


def short_name(topic):
    """A topic's name in a list: "NAT: network address translation" -> "NAT",
    "How does a host get an IP address: DHCP" -> "DHCP", "IPv6 datagram format" -> "the
    IPv6 datagram format"."""
    title = re.sub(r"\s*\([^)]*\)", "", topic["title"]).strip()
    head, _, tail = title.partition(": ")
    if tail:
        title = head if re.fullmatch(r"[A-Z0-9]{2,6}|\w+ \w+", head) else tail if \
            re.fullmatch(r"[A-Z0-9]{2,6}", tail) else head
    title = re.sub(r"^how (?:does|do|is|are) .*$", "", title, flags=re.I) or topic["title"]
    if re.search(r"\b(?:format|header|structure)$", title, re.I):
        title = "the " + title
    return title if re.match(r"[A-Z]{2}|[A-Z][a-z]*[A-Z]", title) or title.startswith("the ") else \
        title[0].lower() + title[1:]


def next_part_text(plan):
    """The summary's last sentence in a series: "Part 2 covers: ..."; else ""."""
    if not plan.get("next"):
        return ""
    names = [short_name(t) for t in plan["next"]]
    joined = any(" and " in n for n in names)        # "fabrics, and buffer management and scheduling": clear
    listed = ", ".join(names[:-1]) + (", and " if joined else " and ") + names[-1] if len(names) > 1 else names[0]
    return f"Part {plan['part'] + 1} covers: {listed}."


def part_title(plan, given=""):
    """A series part's intro title: "Part 3: Switching fabrics and scheduling". Gemini's,
    when it starts with the right "Part N:" and is short; else made from the part's topics."""
    head = f"Part {plan['part']}:"
    given = " ".join(str(given or "").split())
    rest = given[len(head):].strip(" :-")
    if given.lower().startswith(head.lower()) and len(rest) >= 3 and len(given) <= 60:
        return f"{head} {rest[:1].upper()}{rest[1:]}"
    def shorter(name):                        # "buffer management and packet scheduling" -> "packet scheduling"
        name = re.sub(r"^(?:the|introduction to the|introduction to)\s+", "", name, flags=re.I)
        first, _, last = name.partition(" and ")
        return (last if len(last.split()) >= 2 else first) if last else name
    names = [shorter(short_name(s)) for s in plan.get("sections") or []]
    kept = []
    for name in names:
        if kept and len(", ".join(kept + [name])) > 46:
            break
        kept.append(name)
    if not kept:
        return f"Part {plan['part']}"
    listed = ", ".join(kept[:-1]) + " and " + kept[-1] if len(kept) > 1 else kept[0]
    if len(kept) < len(names):
        listed = ", ".join(kept) + " and more"
    return f"{head} {listed[:1].upper()}{listed[1:]}"


def force_pictures(board):
    """A chapter storyboard with the picture each topic needs (a scene drawn with another
    picture talks about another topic): the planned picture replaces it."""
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
            update = {"diagram_type": "packet_header", "header_fields": list(video_check.STANDARD_HEADERS[name])}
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


def write_chapter_storyboard(topic, plan, detail=None, length="fit"):
    """The script of a whole-chapter video: an intro, one scene per main section, a summary."""
    chapter, sections = plan["chapter"], plan["sections"]
    n = len(sections) + 2
    part = f" (part {plan['part']} of {plan['parts']})" if plan.get("part") else ""
    name = f"{chapter['course']} chapter {chapter['chapter']}: {chapter['title']}{part}"
    lines = [f'Scene 1: a short introduction to {name}: AT MOST 2 sentences (what the chapter is about and '
             'why it matters). Its bullets name the main sections below.'
             + (f' Its title is "Part {plan["part"]}: " and this part\'s topics in at most 6 words '
                f'(for example "Part 3: Switching fabrics and scheduling").' if plan.get("part") else "")]
    excerpts = []
    for k, sec in enumerate(sections, start=2):
        shown = sec.get("shown") or sec["headings"]
        picture = sec.get("picture", "")
        lines.append(f'Scene {k}: "{sec["title"]}". Covers: {"; ".join(shown)}. '
                     + (f"Picture (exactly this one): {picture_about(picture)}. Every sentence and bullet is "
                        "about what this picture shows." if picture else
                        "No planned picture: when its subject can be drawn, draw it (a flowchart of its steps, a "
                        "sequence of the messages it exchanges, or a topology of the network it describes); "
                        "bullets only for an idea with nothing to draw."))
        excerpts.append(f'[Scene {k}: {sec["title"]}]\n' + knowledge.section_text(chapter["file"], sec["headings"]))
    later = next_part_text(plan)
    lines.append(f"Scene {n}: a summary of this video: at most 5 bullets, one for each topic scene above (not the "
                 "introduction) with its key fact (when there are 6 scenes, two close ones share a bullet)."
                 + (f' Its narration ends with: "{later}"' if later else ""))
    low, high = _words(detail, True, length)
    pace = (f"{low} to {high} words (about 30 to 45 seconds): say the\nsection's main idea and how it works, with one "
            "example, and nothing else" if high else
            f"at least {low} words, with no upper limit: teach the section\nWHOLE, every idea and every part of its "
            "picture, with examples")
    prompt = f"""You write short educational video scripts for university students of
Computer Networks and of Cryptography and Network Security.
This video goes through a WHOLE CHAPTER: {name}.
It has exactly {n} scenes, in this order:
{chr(10).join(lines)}
Every scene covers ONLY its own topic, the one its picture shows: never another scene's
topic{(" (and never what part " + str(plan["part"] + 1) + " covers)") if later else ""}. Each
middle scene's narration is {pace}. No filler.
Each middle scene has {"2 or 3" if high else "2 to 4"} bullets, and its narration teaches every one of them (at
least 2 sentences each); a section's heading that it cannot teach is left out of its bullets.
A header scene (packet_header) explains EVERY field it shows, one short sentence each:
it may say up to {video_beats.PART_WORDS} words a field more.
{_student_request(topic)}
Use ONLY facts supported by these course excerpts of each section:
{chr(10).join(excerpts)}

{_script_rules(topic, detail, words=(low, high))}"""
    for attempt in range(2):
        draft = _ask_json(prompt + ("" if not attempt else f"\n\nYour last answer did not have exactly {n} "
                                                           f"scenes. Write exactly {n} scenes, in the order given."),
                          StoryboardDraft, "chapter video script")
        if draft and len(draft.scenes) == n:
            break
    if not draft or not draft.scenes:
        return None
    if plan.get("part"):                             # every part opens with its own title, never the chapter's
        draft.scenes[0].title = part_title(plan, draft.scenes[0].title)
    return Storyboard.model_validate({**draft.model_dump(), "scenes": [s.model_dump() for s in draft.scenes[:n]],
                                      "detail": video_beats.detail_level(detail), "chapter": name, "length": length,
                                      "sections": [section_line(s) for s in sections],
                                      "topics": [section_line(s) for s in plan.get("every") or sections],
                                      "pictures": [s.get("picture", "") for s in sections],
                                      "part": plan.get("part") or 0, "parts": plan.get("parts") or 0,
                                      "next_part": later})


def _words(detail, chapter, length):
    """(fewest, most) words of a scene's narration, or None (its detail level's). most is
    None when the video has no length limit."""
    if length == "full":
        return video_beats.DETAILS[video_beats.detail_level(detail)]["words"][0], None
    return CHAPTER_WORDS if chapter else None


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


PART_WORDS = 440       # spoken words of a chapter video's middle scenes together: about 5 minutes in all
SCENE_MOST_WORDS = 180   # any video that keeps to a length ("fit"): a scene says at most this, about 75 seconds
VIDEO_MOST_WORDS = 700   # and the whole video at most this, about 6 minutes with its cards
SHORT_SCENE_WORDS = 60   # the intro (a question, a sentence a bullet) and the summary: about 25 seconds


def part_budget(scenes, detail, most, section_of):
    """{scene index: the words it may say} for the middle scenes of a chapter video, so that
    together they fit PART_WORDS (about 5 minutes with the intro, summary and question).
    Each scene gets its share of what its picture and topics need, and never less than a
    short sentence for every step or part and bullet: steps are kept, sentences shortened."""
    needs, floors = {}, {}
    for k in range(1, len(scenes) - 1):
        scene = scenes[k]
        need = max(video_beats.room_for(scene, most), 25 * len(video_beats.section_headings(section_of(k) or "")))
        try:
            steps = len(video_beats.scene_steps(scene, detail)["steps"])
        except Exception:
            steps = 0
        units = max(steps, len(video_beats.shown_parts(scene)))
        needs[k] = need
        floors[k] = 15 + 7 * units + 8 * len(scene.bullets)
    total = sum(needs.values())
    if not total or total <= PART_WORDS:
        return {k: video_beats.Budget(v) for k, v in needs.items()}
    fixed = {}                                # scenes held at their floor: the others share what is left
    for _ in range(len(needs)):
        free = {k: v for k, v in needs.items() if k not in fixed}
        left = PART_WORDS - sum(fixed.values())
        share = {k: round(v * max(0, left) / max(1, sum(free.values()))) for k, v in free.items()}
        low = {k: floors[k] for k, v in share.items() if v < floors[k]}
        if not low:
            break
        fixed.update(low)
    return {k: video_beats.Budget(min(needs[k], fixed.get(k) or max(floors[k], share.get(k, 0)))) for k in needs}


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
    todo = [k for k, sc in enumerate(scenes) if not sc.beats]
    done = 0
    sections = list(getattr(board, "sections", []) or [])          # a chapter: scene k teaches section k - 1
    every = list(getattr(board, "topics", []) or [])               # and the other topics are not its own

    def section_of(k):
        return sections[k - 1] if 0 < k <= len(sections) else ""

    def others_of(k):
        return [t for t in every if t != section_of(k)] if section_of(k) else []

    def finished(k, beats):
        nonlocal done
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
        if beats:                             # a term explained where it is first used stays explained
            beats = video_beats.keep_terms(beats, [g.split("\t")[1:] for g in board.glossary
                                                   if g.split("\t")[0] == str(k)])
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
        if beats:
            done += 1
            info = video_beats.scene_steps(scenes[k], detail)
            frames = info["frames"] or []
            fast = info.get("fast") or []
            said = " ".join(b.sentence for b in beats)
            bullets = list(scenes[k].bullets)
            if 0 < k < len(scenes) - 1 and scenes[k].diagram_type != "none":   # (there bullets are steps)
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

            most = (scene_words(board) or (0, None))[1]              # a chapter video: about 40 s a scene
            middle = {k for k in todo if 0 < k < len(scenes) - 1}    # not the intro or the summary
            whole = getattr(board, "length", "") == "full"
            fitted = part_budget(scenes, detail, most, section_of) if most else {}
            if not most and not whole:            # an ordinary video: about 75 s a scene, 6 minutes in all;
                ends = [k for k in (0, len(scenes) - 1) if role(k)]     # the intro and summary are short, so
                middle_share = (VIDEO_MOST_WORDS - SHORT_SCENE_WORDS * len(ends)) // max(1, len(scenes) - len(ends))
                most = video_beats.Budget(min(SCENE_MOST_WORDS, middle_share))   # the middle gets what they leave
                fitted = {k: video_beats.Budget(SHORT_SCENE_WORDS) for k in ends}
            jobs = {pool.submit(_scene_beats, topic, scenes[k], detail, known[k], fitted.get(k, most), k in middle,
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
        sentence = video_beats.unlined(video_check.plain_words(" ".join(answer.sentence.split())))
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
    board = _check_and_fix(topic, video_check.use_standard_headers(board), on_status)
    scenes = [s.model_copy(update={"narration": video_check.plain_words(s.narration),
                                   "bullets": [video_check.plain_words(b) for b in s.bullets]})
              for s in board.scenes]
    board = board.model_copy(update={"scenes": scenes})
    return given if board.model_dump() == given.model_dump() else board   # nothing to change: the same one


def _check_and_fix(topic, board, on_status=None):
    request = REQUEST.get() or ""
    problems = video_check.check_storyboard(board, request)
    if not problems:
        return board
    numbers = sorted({i for i, _, _ in problems})
    print("  (script problems:\n" + video_check.as_text(problems) + ")", flush=True)
    _say(on_status, "Checking the script...")
    try:
        about = " ".join(board.scenes[i - 1].title for i in numbers) if board.chapter else topic
        fixed = _ask_json(FIX_PROMPT.format(
            topic=topic, context=_course_excerpts(about), script=board.model_dump_json(indent=1),
            rules=_script_rules(topic, board.detail, scene_words(board)),
            problems=video_check.as_text(problems), numbers=", ".join(map(str, numbers))),
            FixedScenes, "fixing the video script")
    except Exception as e:
        print(f"  (fixing the video script failed: {str(e)[:70]})")
        fixed = None
    if fixed and len(fixed.scenes) == len(numbers):
        scenes = list(board.scenes)
        for i, scene in zip(numbers, fixed.scenes):
            scenes[i - 1] = Scene.model_validate(scene.model_dump())
        board = video_check.use_standard_headers(board.model_copy(update={"scenes": scenes}))
        problems = video_check.check_storyboard(board, request)
    if problems:
        print("  (still wrong, made safe:\n" + video_check.as_text(problems) + ")", flush=True)
        board = video_check.make_safe(board, problems, request)
    return board


# ---------- 2. The voice ----------

_VOICE_LOCK = threading.Lock()
_VOICE_BUSY = {}           # key -> Event, while that text is being spoken


def _voice_dir():
    folder = Path("videos") / ".voice"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _voice_key(text):
    return hashlib.sha256(json.dumps([text, VOICES, VOICE_RATE]).encode("utf-8")).hexdigest()[:32]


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


LABEL_PX_GOOD = 18         # a drawn picture's labels are at least this tall at 720p when they can be
LABEL_PX_LEAST = 14        # a picture whose labels would be smaller is not used
CARD_USE_LEAST = 0.4       # nor one that fills less than this much of the card's height
GRAPHVIZ_PX = 96 / 72      # pixels a point at Graphviz's 96 dpi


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
    zoom = video_check.zoom_box(scene.slide_zoom) or (0.0, 0.0, 1.0, 1.0)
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
    lines = textwrap.wrap(title, width=34 if small else 30)[:2]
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
        size, line_h, wrapped = bullet_layout(bullets, y, X_TEXT)     # they always end above the captions
        for k, (bullet, lines) in enumerate(zip(bullets, wrapped)):
            top = y
            visible = shown is None or (k < shown if isinstance(shown, int) else k in shown)
            if recap:                            # plan E2: a checklist, ticked as it is said
                video_cards.check_box(d, 92, y + 21, visible, "classic")
            elif visible:
                d.ellipse([80, y + 14, 94, y + 28], fill="#38bdf8")
            right = 0
            for line in lines:
                if visible or recap:
                    rich.draw(d, (115, y + 21), line, size, "#e2e8f0", False, "lm")
                right = max(right, 125 + d.textlength(line, font=animation_tools.font(size)))   # the widest line
                y += line_h
            layout[f"bullet {k + 1}"] = (70, top + 2, min(1210, int(right)), y + 2)
            y += 18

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


BULLET_SIZES = (36, 33, 30, 28, 26, 24, 22, 20)


def bullet_layout(bullets, y_start, x_text=135):
    """(text size, line height, [lines of each bullet]) of a slide's bullets: as big as 36 px,
    smaller when they would reach the caption strip, measured in pixels. A bullet takes at
    most 2 lines; when even the smallest size does not fit, the last bullets are left out
    (fewer bullets, never one over the captions)."""
    width = _right() - x_text - 10
    bullets = list(bullets[:5])
    while bullets:
        for size in BULLET_SIZES:
            line_h = int(size * 1.33)
            wrapped = [_wrap_px(b, size, width) for b in bullets]
            if any(len(lines) > 2 for lines in wrapped) and size != BULLET_SIZES[-1]:
                continue
            wrapped = [lines[:2] for lines in wrapped]
            height = sum(len(lines) * line_h + 18 for lines in wrapped)
            if y_start + height <= bottom():
                return size, line_h, wrapped
        bullets = bullets[:-1]
    return BULLET_SIZES[-1], int(BULLET_SIZES[-1] * 1.33), []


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
    top = 60 + 58 * len(textwrap.wrap(title, width=34)[:2]) + 14
    return top, _room() + 190 - top


CAPTION_STRIP = 110        # px at the bottom of every scene kept for the captions


def bottom():
    """Where a scene's pictures, cards and bullets must end: above the caption strip."""
    return H - CAPTION_STRIP if settings.captions() else H - 55


def _room():
    """How tall the picture area is (from y = 190): it ends above the caption strip."""
    return bottom() - 10 - 190


def _right():
    """The right edge of a slide's card: a margin before the mascot in the corner when it is on."""
    if not mascot.enabled():
        return 1200
    return min(1060, mascot.place()[0] + mascot._offset()[0] - 20)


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
    lines = textwrap.wrap(title, width=34 if small else 30)[:2]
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
        size, line_h, wrapped = bullet_layout(bullets, y, X_TEXT)     # they always end above the captions
        for k, (bullet, lines) in enumerate(zip(bullets, wrapped)):
            top = y
            visible = shown is None or (k < shown if isinstance(shown, int) else k in shown)
            if recap:                            # plan E2: a checklist, ticked as it is said
                video_cards.check_box(d, 106, y + 21, visible, look)
            elif visible:
                looks.bullet(d, 106, y + 21, look)
            right = 0
            for line in lines:
                if visible or recap:
                    rich.draw(d, (135, y + 21), line, size, looks.slide_text_color(look), anchor="lm")
                right = max(right, 145 + d.textlength(line, font=animation_tools.font(size)))   # the widest line
                y += line_h
            layout[f"bullet {k + 1}"] = (80, top + 2, min(1210, int(right)), y + 2)
            y += 18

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


def _ffmpeg(args, cwd=None):
    binaries.run_ffmpeg(args, cwd=cwd)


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
        animation_tools.render_video(lambda t: frame_fn(t * speed), duration, silent, overlay)
        _with_voice(silent, mp3, clip)
    else:
        png = tmp / f"s{i}.png"
        draw_slide(scene.title, scene.bullets, i, total, png, diagram_png)
        still_clip(png, mp3, clip, overlay=overlay)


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
        zoom = video_check.zoom_box(scene.slide_zoom) or (0.0, 0.0, 1.0, 1.0)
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

POINTERS_PER_SCENE = 2     # arrows (and circles) in one scene, at most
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
        strength = 0 if _POINTING.search(beat.sentence) else 1 if _POINTING_SOFT.search(beat.sentence) else None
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
    pictures = {}

    def picture(visible, texts=None):
        key = (frozenset(visible), texts)
        if key not in pictures:
            shown_bullets = list(texts) if texts else scene.bullets
            pictures[key] = draw_slide(scene.title, shown_bullets, i, total, None, diagram_png,
                                       shown=set(visible))[0]
        return pictures[key]
    first, layout = draw_slide(scene.title, scene.bullets, i, total, None, diagram_png)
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
    strip = ["-framerate", str(overlay[3]), "-i", str(overlay[0])] if overlay else []
    over = f";[v0][2:v]overlay={overlay[1]}:{overlay[2]}:eof_action=repeat,format=yuv420p[v]" if overlay else ""
    if settings.light_videos():
        _ffmpeg(["-loop", "1", "-framerate", "30", "-i", str(png), "-i", str(mp3), *strip,
                 "-filter_complex", f"[0:v]format=yuv420p[{'v0' if overlay else 'v'}]{over};"
                                    f"[1:a]apad=pad_dur={pause}[a]",
                 "-map", "[v]", "-map", "[a]", *_x264(), "-tune", "stillimage", *audio])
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
CACHE_VERSION = 23         # raise it when scenes are drawn differently: old clips are not used


def _cache_dir():
    return Path("videos") / ".cache"


def scene_key(scene, number, total):
    """Everything that changes how a scene clip looks or sounds, as one short hash."""
    data = {"version": CACHE_VERSION, "scene": scene.model_dump(), "number": number, "total": total,
            "look": settings.look(), "voices": VOICES, "rate": VOICE_RATE,
            "quality": settings.video_quality(), "mascot": mascot.enabled(), "captions": settings.captions()}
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
    """Delete the kept clips, voices and plans that were not used for `days` days."""
    old = time.time() - days * 86400
    try:
        for f in _drafts().glob("*.json"):           # plans never made, and their prepared parts
            if f.stat().st_mtime < old:
                f.unlink(missing_ok=True)
    except OSError:
        pass
    try:
        for f in _voice_dir().iterdir():
            if f.is_file() and f.stat().st_mtime < old:
                f.unlink(missing_ok=True)
    except OSError:
        pass
    try:
        for f in _cache_dir().iterdir():
            if f.name.endswith(".timing.json"):     # goes with its clip
                if not (_cache_dir() / f.name.replace(".timing.json", ".mp4")).exists():
                    f.unlink(missing_ok=True)
            elif f.is_file() and f.stat().st_mtime < old:
                f.unlink(missing_ok=True)
                if f.suffix == ".mp4":
                    f.with_suffix(".timing.json").unlink(missing_ok=True)
    except OSError:
        pass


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
            clips = list(pool.map(clip_of, plans))

        captions = [scene_captions(scene, Path(c)) for scene, c in zip(scenes, clips)]
        place = list(range(len(scenes)))          # where each scene's clip is in the joined list
        predict = (extras or {}).get("predict")
        if predict:                               # "Predict": before the scene whose result it asks about
            question, answer, before = predict
            try:
                _say(on_status, "Making the prediction question...", quiet=True)
                picture = scene_picture(scenes[before - 1], clips[before - 1], tmp)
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


def scene_picture(scene, clip, tmp):
    """The picture of a scene as it looks at its end (every step built, the camera back
    out), cut to the scene's picture card, for the Predict card that comes before it; None
    for a scene without a picture or when the frame cannot be read."""
    if scene.diagram_type == "none":
        return None
    still = Path(tmp) / f"picture_{Path(clip).stem}.png"
    try:
        length = _audio_seconds(clip)
        _ffmpeg(["-ss", f"{max(0.0, length - FADE - 0.9):.2f}", "-i", str(clip), "-frames:v", "1", str(still)])
        frame = Image.open(still).convert("RGB").resize((W, H))
    except Exception as e:
        print(f"  (the prediction card has no picture: {str(e)[:80]})", flush=True)
        return None
    left, top, right, bottom = slide_card(scene.title)
    return frame.crop((int(left), int(top), int(right), int(bottom)))


PREDICT = ("Predict", "Make a prediction. ", "Let's see. ")      # the card's heading, what is said before
THINK = ("Pause and think", "Pause and think. ", "Here's the answer. ")   # the question, and before the answer


def _question_clip(question, answer, look, tmp, on_status=None, kind=THINK, picture=None):
    """The "Pause and think" card with its voice: the question, a 3-2-1 countdown, the
    answer. Kept in the scene cache like a scene. The countdown is only drawn: one
    written into the text ("3, 2, 1.") is never shown or said. picture: the figure a
    Predict question is about (a PIL image), on the card while the student guesses."""
    question, answer = video_check.no_countdown(question), video_check.no_countdown(answer)
    heading, ask, tell = kind
    seen = hashlib.sha256(picture.tobytes()).hexdigest()[:16] if picture is not None else ""
    key = hashlib.sha256(json.dumps(["think", CACHE_VERSION, heading, question, answer, look, VOICES, VOICE_RATE,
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
    counts = [max(1, video_check.words(s)) for s in sentences]
    out, t = [], 0.0
    for text, n in zip(sentences, counts):
        span = seconds * n / sum(counts)
        out.append((text, t, t + span))
        t += span
    return out


def clean_caption(text):
    """A caption never starts with a step's number ("0 729 divided by 55...")."""
    return video_beats._NUMBERED.sub("", str(text)).strip()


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


def caption_pieces(text, start, end, lines=2):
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


class Prediction(BaseModel):
    question: str
    answer: str


PREDICT_PROMPT = """Scene {number} of a short video about "{topic}" works out a result:
{narration}
Write a question (at most 15 words) that asks the student to GUESS this result before
the scene shows it (two choices are best: faster or slower, bigger or smaller), and its
answer in one short sentence with the scene's own numbers. No countdown. The scene's
picture is shown next to the question: it may ask about that picture; put the numbers it
needs in the question."""


# a question that points at something on the screen: the Predict card comes before the scene's picture
_ON_SCREEN = re.compile(r"\b(?:diagrams?|pictures?|figures?|slides?|images?|tables?|graphs?|charts?|drawings?|"
                        r"illustrations?|screen|shown|pictured|depicted|displayed|"
                        r"(?:this|these|the above|the below) (?:network|topology|setup|layout|example|subnets?|"
                        r"routers?|hosts?|links?))\b", re.I)


def needs_picture(question):
    """True when a Predict question can only be answered by looking at the scene's picture
    ("How many subnets are in this network diagram?"): it is asked before the picture."""
    return bool(_ON_SCREEN.search(str(question or "")))


def with_prediction(topic, board):
    """The storyboard with its "Predict" question set when it works out a result: the
    topic's own (key_facts.json), else the script's, else one asked from Gemini. Never
    the first or the last scene."""
    import course_facts
    known = course_facts.prediction(f"{topic} {board.video_title}", board.scenes)
    if known:
        question, answer, k = known
        return board.model_copy(update={"predict_question": question, "predict_answer": answer,
                                        "predict_before": k + 1})
    none = {"predict_question": "", "predict_answer": "", "predict_before": 0}
    if board.predict_question.strip() and 1 < board.predict_before < len(board.scenes):
        if not needs_picture(board.predict_question) or board.scenes[board.predict_before - 1].diagram_type != "none":
            return board                      # its picture is on the Predict card (scene_picture)
        print(f"  (prediction asks about a picture not shown yet, asked again: {board.predict_question!r})", flush=True)
        board = board.model_copy(update=none)
    worked = [k for k in range(1, len(board.scenes) - 1) if video_beats.worked_example(board.scenes[k])]
    if not worked:
        return board.model_copy(update=none)
    k = worked[0]
    got = _ask_json(PREDICT_PROMPT.format(number=k + 1, topic=topic, narration=board.scenes[k].narration),
                    Prediction, "prediction question", fast=True)
    if not got or not got.question.strip():
        return board
    if needs_picture(got.question) and board.scenes[k].diagram_type == "none":
        print(f"  (prediction left out: it asks about a picture not shown yet: {got.question!r})", flush=True)
        return board.model_copy(update=none)
    return board.model_copy(update={"predict_question": video_check.no_countdown(got.question),
                                    "predict_answer": video_check.no_countdown(got.answer), "predict_before": k + 1})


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
    try:
        chapter = chapter_plan(topic, part)
    except Exception as e:                    # never stops an ordinary video
        print(f"  (chapter outline failed: {str(e)[:80]})", flush=True)
        chapter = None
    if chapter and "message" in chapter:
        return chapter
    if detail == FULL:
        length = "full"                       # Full details: no time limit, even for a whole chapter
    if chapter and asked not in video_beats.DETAILS and length != "full":
        detail = CHAPTER_DETAIL               # a chapter in about 5 minutes: one short sentence a step
    if settings.ask_before_video():
        return plan_video(topic, num_scenes, detail, chapter=chapter, length=length)
    return make_video(topic, num_scenes, on_status=STATUS.get(), detail=detail, chapter=chapter, length=length)


def make_video(topic, num_scenes=5, on_status=None, detail=None, chapter=None, length="fit"):
    """create_video without a plan to approve, with on_status(message) told how far it is."""
    providers.start_record()
    board = _new_board(topic, num_scenes, on_status, detail, chapter, length)
    if board is None:
        return {"error": "Could not write the video script right now. Please try again."}
    return _make_from_board(topic, board, on_status)


_ASKED_SCENES = re.compile(r"\b(\d{1,2}|three|four|five|six|seven|eight)[- ]scenes?\b", re.I)
_NUMBER_NAMES = {"three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}


def asked_scenes(request):
    """The number of scenes the student's own words ask for ("an 8-scene video", "7
    scenes"), or 0: it wins over the number the chat passed (or forgot to pass)."""
    m = _ASKED_SCENES.search(str(request or ""))
    if not m:
        return 0
    word = m.group(1).lower()
    return int(word) if word.isdigit() else _NUMBER_NAMES[word]


def _new_board(topic, num_scenes, on_status=None, detail=None, chapter=None, length="fit"):
    """A checked script (without beats yet), or None. chapter: a whole-chapter video
    (chapter_plan), with one scene per main section between an intro and a summary."""
    full = video_beats.detail_level(detail) == FULL
    full_scale(full)
    if full:
        length = "full"                       # Full details: never cut short
    most = FULL_SCENES if full else 8
    num_scenes = max(3, min(asked_scenes(REQUEST.get() or "") or (most if full else int(num_scenes)), most))
    _say(on_status, "Writing the script...")
    if chapter:
        num_scenes = len(chapter["sections"]) + 2
        board = write_chapter_storyboard(topic, chapter, detail, length)
    else:
        board = write_storyboard(topic, num_scenes, detail, length)
    if board is None:
        return None
    board = force_pictures(board.model_copy(update={"scenes": board.scenes[:num_scenes]}))
    board = same_course_pictures(topic, board)             # a CRC video never shows a cryptography figure
    board = force_pictures(check_and_fix(topic, board, on_status))
    if not chapter:
        board = prefer_slides(topic, board)                # the student's own slide over a new drawing
        board = with_must_cover(topic, board, on_status)   # every sub-topic the topic needs has its scene (kept as made)
    board = to_their_pictures(board)                       # a sentence about a figure, said where it is shown
    board = without_repeats(board)                         # never the same idea twice in a scene
    board = explain_terms(topic, board, on_status)         # no term used before it is explained (any subject)
    return with_numeric_think(topic, video_check.safe_question(board))


TERMS_PROMPT = """A complete beginner, who knows nothing about computers or networks, watches
this video about "{topic}" (its plan, JSON, below). Go through the scenes IN ORDER and
list EVERY technical term, acronym, symbol or notation (for example "prefix", "/24",
"broadcast", "router", "XOR", "modulo", "octet") that a scene's narration USES before the
video has explained it in everyday words: not in that scene before it, and not in an
earlier scene. For each one give: the scene number (from 1), the term exactly as it is
written in that narration, and ONE short sentence (at most 18 words) that explains it in
everyday words, to be said right after the sentence that first uses it. Use only facts
from the plan and the course. Never list everyday words, and never a term already
explained where it is first used or before.

THE PLAN (JSON):
{plan}"""


class Term(BaseModel):
    scene: int
    term: str
    explanation: str


class Terms(BaseModel):
    terms: list[Term]


TERM_WORDS = 22            # words of one term's explanation at most


def explain_terms(topic, board, on_status=None):
    """The storyboard with every term a beginner would not know explained where it is
    first used: the AI lists the terms used before they are explained (and a one-sentence
    explanation of each); the code puts each explanation right after the first sentence
    that uses the term (only when the term is really there, once per video, never with a
    known mistake) and keeps them in board.glossary, so the beats keep them too."""
    if len(board.scenes) < 2:
        return board
    _say(on_status, "Checking that every term is explained...")
    got = _ask_json(TERMS_PROMPT.format(topic=topic, plan=board.model_dump_json(
        indent=1, include={"video_title": True, "scenes": {"__all__": {"title", "bullets", "narration"}}})),
        Terms, "terms to explain")
    if not got or not got.terms:
        return board
    import fact_check
    said = [video_beats.split_sentences(s.narration) for s in board.scenes]
    glossary, done = list(board.glossary), set()
    for t in got.terms:
        k, term, why = t.scene - 1, t.term.strip(), " ".join(t.explanation.split())
        if not (0 <= k < len(said)) or not term or term.lower() in done or not why:
            continue
        if len(why.split()) > TERM_WORDS or fact_check.mistakes(why):
            continue
        why = why[0].upper() + why[1:] + ("" if why[-1] in ".!?" else ".")
        where = re.compile(rf"(?<![\w/]){re.escape(term)}(?![\w])", re.I)
        first = next((j for j, x in enumerate(said[k]) if where.search(x)), None)
        if first is None or any(video_beats.same_idea(why, x) for x in said[k]):
            continue
        said[k].insert(first + 1, why)
        done.add(term.lower())
        glossary.append(f"{k}\t{term}\t{why}")
        print(f"  (term explained in scene {k + 1}: {term!r})", flush=True)
    if not done:
        return board
    return board.model_copy(update={"glossary": glossary, "scenes": [
        s.model_copy(update={"narration": " ".join(x)}) for s, x in zip(board.scenes, said)]})


THINK_PROMPT = """A short educational video about "{topic}" works out these results:
{worked}
Write a "Pause and think" question for its end (at most 20 words) that asks the student
to WORK OUT one number like those, with different numbers than the video's own, and its
answer (at most 40 words) with the working ("2^6 - 2 = 62 hosts, because..."). Use only
rules the video teaches. Digits, not words, for numbers."""


class ThinkQuestion(BaseModel):
    question: str
    answer: str


class ThinkInputs(BaseModel):
    question: str
    inputs: list[str]


THINK_INPUTS_PROMPT = """A short educational video about "{topic}" works out this calculation: {about}
The course's own example gives: {example}
Write a "Pause and think" question for its end (at most 20 words) that asks the student to
work out the result for NEW inputs (different from the video's, small enough to do by
hand), with every input written in the question, and give those inputs in this exact
format: {inputs}. Digits, not words, for numbers. Do NOT give the answer: the app works it
out."""


def computed_think(topic, kind):
    """(question, answer) of a "Pause and think" for any topic with a calculation: the AI
    picks new inputs for the topic's explainer and writes the question; the ANSWER is the
    explainer's own result, worked out by code. None when it cannot be worked out."""
    entry = visual_kit.KINDS.get(kind) or {}
    if not entry or "no inputs" in entry.get("inputs", ""):
        return None
    try:
        example = str(visual_kit.build(kind, []).get("result") or "")
    except Exception:
        example = ""
    prompt = THINK_INPUTS_PROMPT.format(topic=topic, about=entry["about"], example=example, inputs=entry["inputs"])
    default = re.search(r"default (\[[^\]]*\])", entry["inputs"])
    if default:
        prompt += f"\nNever use the course's own inputs {default.group(1)}."
    for attempt in range(3):                  # again when its inputs are the course's, fail, or are not in the question
        got = _ask_json(prompt, ThinkInputs, "numeric question", fast=True)
        if not got or not got.inputs:
            return None
        unsaid = [x for x in got.inputs if len(x) <= 40 and re.sub(r"\s+", "", x).lower()
                  not in re.sub(r"\s+", "", got.question).lower()]
        if unsaid or not re.search(r"\d", got.question):   # the student cannot answer without them
            prompt += f"\n\nWrite every input in the question itself; {unsaid or got.inputs} are missing from it."
            continue
        try:
            result = str(visual_kit.build(kind, got.inputs).get("result") or "").strip()
        except Exception as e:
            print(f"  (numeric question: its inputs cannot be worked out: {str(e)[:80]})", flush=True)
            prompt += f"\n\nThe inputs {got.inputs} cannot be worked out ({str(e)[:120]}): give valid ones."
            continue
        if result == example:
            prompt += f"\n\nThe inputs {got.inputs} are the course's own example: choose DIFFERENT inputs."
            continue
        if not result or len(result.split()) > 40:
            return None
        return got.question.strip(), result[0].upper() + result[1:] + ("" if result.endswith(".") else ".")
    return None


def with_numeric_think(topic, board):
    """A topic with calculations ends on a "Pause and think" question that asks for a
    NUMBER: the topic's own, worked out by code (course_facts.think_question), else one
    asked from Gemini when the script's has no number (kept only when both the question
    and its answer have numbers)."""
    import course_facts
    about = f"{topic} {REQUEST.get() or ''}"
    seed = int(hashlib.sha256(board.video_title.encode()).hexdigest(), 16) % 1000
    said = " ".join([board.predict_question, board.predict_answer] + [s.narration for s in board.scenes])
    known = None
    for k in range(10):                        # not a prefix the video (or its Predict question) already uses
        known = course_facts.think_question(about, seed + k)
        if not known or not any(p in said for p in re.findall(r"/\d+", known[0])):
            break
    if known:
        return board.model_copy(update={"think_question": known[0], "think_answer": known[1]})
    kind = course_facts.worked_kind(about)
    if not kind:
        return board
    computed = computed_think(topic, kind)     # any subject: the answer worked out by the topic's explainer
    if computed:
        return video_check.safe_question(board.model_copy(update={"think_question": computed[0],
                                                                  "think_answer": computed[1]}))
    if re.search(r"\d", board.think_question):
        return board
    worked = "\n".join(f"- {s.title}: {s.narration[:400]}" for s in board.scenes[1:-1]
                       if re.search(r"\d", s.narration))
    got = _ask_json(THINK_PROMPT.format(topic=topic, worked=worked or "(its scenes)"), ThinkQuestion,
                    "numeric question", fast=True) if worked else None
    if got and re.search(r"\d", got.question) and re.search(r"\d", got.answer):
        return video_check.safe_question(board.model_copy(update={"think_question": got.question.strip(),
                                                                  "think_answer": got.answer.strip()}))
    return board


ADD_SCENE_PROMPT = """This is the plan of a short educational video about "{topic}" (JSON).
It leaves out a part the topic must cover: {about}.
Write ONE new scene that teaches it (it goes {where}), following these
rules. Teach it IN DEPTH, like a patient teacher with a beginner: what each term means,
every step of the calculation with its numbers, WHY each step is done, and what the
result means. Say every number and address in full (never "this block"). Use ONLY facts
supported by these course excerpts:
{context}
{picture}
{rules}

THE PLAN (JSON):
{plan}"""


MUST_COVER_SCENES = 12    # scenes a video may grow to so that every must-cover sub-topic has its scene


def _readable(pattern):
    """A must-cover pattern as words for the AI ("\\b32 bits|\\b32-bit" -> "32 bits or 32-bit")."""
    words = re.sub(r"\\b|\(\?:|\)|\\s\*|\\s\+|\\s\?|\?|\\", "", pattern).replace("|", " or ")
    return re.sub(r"\s+", " ", words).strip()


FOUNDATIONS_PROMPT = """A beginner (who knows nothing about networks or security) will watch
this video about "{topic}". Its plan (JSON) is below.
List the 3 to 6 basic ideas the topic BUILDS ON that a beginner must know first (for
subnetting: what an IP address is, that it is 32 bits in 4 octets, how binary place values
work, what a host and an interface are), each as a short phrase, with ONE key word that a
scene teaching it would surely say ("octet", "place value", "interface").

THE PLAN (JSON):
{plan}"""


class Basic(BaseModel):
    concept: str
    key_word: str


class Foundations(BaseModel):
    concepts: list[Basic]


def foundations_needed(topic, board):
    """For a topic without its own foundations in key_facts.json (any subject): a
    must-cover sub-topic for the basics it builds on, taught first (place "start"), when the
    plan's first scenes do not teach them already: the AI names the basics and a key word
    for each, and the code checks that word is in the opening scenes; else None."""
    import course_facts
    entry = course_facts.key_facts(f"{topic} {REQUEST.get() or ''}") or {}
    if any(m.get("place") == "start" for m in entry.get("must_cover") or []) or len(board.scenes) < 3:
        return None
    got = _ask_json(FOUNDATIONS_PROMPT.format(topic=topic, plan=board.model_dump_json(indent=1)), Foundations,
                    "foundations", fast=True)
    if not got or not got.concepts:
        return None
    opening = " ".join(" ".join([s.title, *s.bullets, s.narration]) for s in board.scenes[:3]).lower()
    concepts = [c.concept.strip() for c in got.concepts[:6] if c.concept.strip() and
                (not c.key_word.strip() or c.key_word.strip().lower() not in opening)]   # checked here, in code
    if not concepts:
        return None
    print(f"  (foundations to teach first: {'; '.join(concepts)})", flush=True)
    return {"name": "foundations: " + ", ".join(concepts[:3]), "place": "start",
            "about": "the FOUNDATIONS, for a complete beginner, before any mechanics: " + "; ".join(concepts)
                     + ". Teach each in everyday words, with a small example",
            "search": f"{topic} introduction basics", "said": []}


def slide_about(scene, need):
    """True when a scene's lecture slide is about the must-cover sub-topic: the slide's own
    text shows at least half of what the sub-topic must say (its "said" patterns, at least
    2): slide 64 shows 200.23.16.0/20 and "Why 3 bits??" for the ISP example, a DHCP or an
    introduction slide shows none of it."""
    patterns = need.get("said") or []
    if len(patterns) < 2:
        return False
    try:
        text = " ".join(line["text"] for line in slide_lines.lines(scene.slide_file, scene.slide_number,
                                                                   read_pictures=True))
    except Exception:
        return False
    text = re.sub(r"\s*/\s*", "/", text)
    shown = sum(1 for p in patterns if re.search(p, text, re.I))
    return shown >= 2 and shown >= len(patterns) / 2


def _with_picture(scene, picture):
    """The scene drawn with a must-cover's explainer ({"kind", "inputs"})."""
    return scene.model_copy(update={"diagram_type": "explainer", "explainer_kind": picture["kind"],
                                    "explainer_inputs": list(picture.get("inputs") or [])})


def with_must_cover(topic, board, on_status=None):
    """The storyboard with a scene for each must-cover sub-topic it leaves out
    (key_facts.json; and a worked example for a topic with calculations that works out
    nothing, course_facts.missing_topics): asked from Gemini (once more if its scene still
    leaves it out), put just before the summary, then checked like the others. A
    sub-topic with a picture (an explainer) gets it: a scene that already teaches it with
    a new drawing or bullets is drawn with it instead, else the new scene is."""
    import course_facts
    about_topic = f"{topic} {REQUEST.get() or ''}"
    missing = course_facts.missing_topics(about_topic, board.scenes, video_beats.worked_example)
    basics = foundations_needed(topic, board)            # any subject: the basics it builds on, taught first
    if basics:
        missing.insert(0, basics)
    if not missing:
        return board
    scenes, pictured, made = list(board.scenes), {}, {}
    for need in missing:
        picture = need.get("picture")
        if picture:                           # taught already, but without its picture: drawn with it
            k = next((k for k in range(1, len(scenes) - 1) if scenes[k].diagram_type in _GENERATED
                      and need.get("said") and course_facts.said(need, " ".join(
                          [scenes[k].title, *scenes[k].bullets, scenes[k].narration]))), None)
            if k is not None:
                scenes[k] = _with_picture(scenes[k], picture)
                pictured[scenes[k].title] = picture
                print(f"  (scene {k + 1} drawn with {picture['kind']}: {need['name']})", flush=True)
                continue
        # a scene already shows a slide about it: that scene teaches it (never the same slide twice)
        same = None if picture or need.get("place") == "start" else next((k for k in range(1, len(scenes) - 1)
                                          if scenes[k].diagram_type == "course_slide" and id(scenes[k]) not in made
                                          and slide_about(scenes[k], need)), None)
        if same is None and len(scenes) >= (FULL_SCENES if video_beats.detail_level(board.detail) == FULL
                                            else MUST_COVER_SCENES):
            print(f"  (no room for a scene about {need['name']})", flush=True)
            continue
        _say(on_status, f"Adding a scene: {need['name']}...")
        search = need.get("search") or need["name"]
        slides = [] if picture else course_slides(search, 4)
        rules = _script_rules(topic, board.detail, scene_words(board)) + ("\n" + _slides_text(slides) if slides else "")
        drawn = (f"\nITS PICTURE (set by the app): the explainer \"{picture['kind']}\" with inputs "
                 f"{json.dumps(picture.get('inputs') or [])} (empty: the course's own example). Set diagram_type "
                 "\"explainer\" with that kind and inputs, and teach what it shows, step by step, with its numbers.\n"
                 if picture else "")
        missing_said = ""
        for attempt in range(2):
            got = _ask_json(ADD_SCENE_PROMPT.format(
                topic=topic, about=need["about"], context=_course_excerpts(search), picture=drawn,
                where=(f"IN PLACE OF scene {same + 1}, with the same slide (slide_file "
                       f"\"{scenes[same].slide_file}\", slide_number {scenes[same].slide_number}): teach it on that "
                       "slide" if same is not None else
                       "right after the introduction: the FOUNDATIONS, taught from zero to a complete beginner, "
                       "before any other scene" if need.get("place") == "start" else "just before the summary"),
                rules=rules, plan=board.model_copy(update={"scenes": scenes}).model_dump_json(indent=1))
                + (f"\n\nYour last scene did not teach it: teach exactly that part, with all its numbers. It still "
                   f"did not say: {missing_said}. Say each of these, in words a beginner follows." if attempt
                   else ""),
                OneScene, "adding a scene")
            new = Scene.model_validate(got.scene.model_dump()) if got else None
            if new is not None and picture:
                new = _with_picture(new, picture)
            elif new is not None and new.diagram_type == "course_slide" and not slide_about(new, need):
                print(f"  (slide {new.slide_number} is not about {need['name']}: bullets instead)", flush=True)
                new = new.model_copy(update={"diagram_type": "none", "slide_file": "", "slide_number": 0,
                                             "slide_zoom": []})
            if new is not None and same is not None:                 # on the slide that scene already shows
                new = new.model_copy(update={"diagram_type": "course_slide", "slide_file": scenes[same].slide_file,
                                             "slide_number": scenes[same].slide_number,
                                             "slide_zoom": list(scenes[same].slide_zoom)})
            if new is not None:
                text = " ".join([new.title, *new.bullets, new.narration])
                missing_said = "; ".join(_readable(p) for p in need.get("said") or [] if not re.search(p, text, re.I))
            if new is not None and course_facts.said(need, " ".join([new.title, *new.bullets, new.narration])):
                if same is not None:
                    scenes[same] = new                      # (made[id(new)] below: never rewritten again)
                else:
                    scenes.insert(1 if need.get("place") == "start" else len(scenes) - 1, new)   # foundations first
                made[id(new)] = need
                if picture:
                    pictured[new.title] = picture
                print(f"  (scene {'rewritten' if same is not None else 'added'}: {need['name']})", flush=True)
                break
        else:
            print(f"  (no scene could be added for {need['name']})", flush=True)
    if scenes == list(board.scenes):
        return board
    at = {k: pictured[s.title] for k, s in enumerate(scenes) if s.title in pictured}   # by place: titles may change
    kept = {k: (s, made[id(s)]) for k, s in enumerate(scenes) if id(s) in made}
    board = force_pictures(check_and_fix(topic, board.model_copy(update={"scenes": scenes}), on_status))
    if kept and len(board.scenes) == len(scenes):   # a fix that lost what a required scene teaches: as it was made
        board = board.model_copy(update={"scenes": [
            kept[k][0] if k in kept and not course_facts.said(kept[k][1], " ".join([s.title, *s.bullets, s.narration]))
            else s for k, s in enumerate(board.scenes)]})
    if at and len(board.scenes) == len(scenes):   # the check never takes a must-cover's picture away
        def as_made(k, s):
            want = at.get(k)
            if want and not (course_facts.shows(s, want) and
                             list(s.explainer_inputs) == list(want.get("inputs") or s.explainer_inputs)):
                return _with_picture(s, want)
            return s
        board = board.model_copy(update={"scenes": [as_made(k, s) for k, s in enumerate(board.scenes)]})
    return board


_GENERATED = ("topology", "flowchart", "none")         # drawings a real slide can replace


def slide_match(scene, name, number):
    """How well a lecture slide shows what a scene says: the scene's numbers the slide
    shows (each worth 2; small counts are not counted) and the words they share."""
    try:
        lines = slide_lines.lines(name, number, read_pictures=False)
    except Exception:
        lines = []
    text = " ".join(line["text"] for line in lines)
    if not text:
        return 0.0
    said = " ".join([scene.title, *scene.bullets, scene.narration])
    heading = " ".join(line["text"] for line in lines[:2])          # the slide's title: about the same thing?
    if not set(video_beats._idea_words(heading)) & set(video_beats._idea_words(" ".join([scene.title, *scene.bullets]))):
        return 0.0
    shown = slide_lines.numbers_in(text)
    numbers = {m for m in re.findall(r"(?<![\d.])(?:\d*\.\d+|\d+)", said) if float(m) > slide_lines.SMALL}
    supported = sum(1 for m in numbers if not slide_lines.unsupported(m, shown))
    words = set(video_beats._stems(said)) & set(video_beats._stems(text))
    return 2.0 * supported + 0.5 * len(words) if supported >= 2 else 0.0


SLIDE_WINS = 7.0           # a slide that shows at least this much of a scene replaces its new drawing


def prefer_slides(topic, board):
    """Real slides win over new drawings: a middle scene drawn as a network, a flowchart
    or bullets becomes the lecture slide that shows its numbers and words (each slide
    once). Its narration stays: the camera zooms in on the lines it explains."""
    slides = course_slides(topic, 10)
    if not slides or len(board.scenes) < 3:
        return board
    scenes = list(board.scenes)
    used = {(s.slide_file, s.slide_number) for s in scenes if s.diagram_type == "course_slide"}
    for k in range(1, len(scenes) - 1):
        scene = scenes[k]
        if scene.diagram_type not in _GENERATED:
            continue
        best = max(((slide_match(scene, name, n), name, n) for name, n, _ in slides if (name, n) not in used),
                   default=(0.0, "", 0))
        if best[0] < SLIDE_WINS:
            continue
        print(f"  (scene {k + 1}: lecture slide {best[2]} instead of a new {scene.diagram_type} "
              f"(match {best[0]:.1f}))", flush=True)
        blank = {name: ([] if isinstance(v, list) else 0 if isinstance(v, int) else "")
                 for name, v in scene.model_dump().items()
                 if name not in ("title", "bullets", "narration", "beats", "step_frames", "fast_frames", "fast_steps")}
        scenes[k] = scene.model_copy(update={**blank, "diagram_type": "course_slide", "slide_file": best[1],
                                             "slide_number": best[2], "slide_zoom": []})
        used.add((best[1], best[2]))
    return board.model_copy(update={"scenes": scenes})


def same_course_pictures(topic, board):
    """The storyboard without an explainer from the other course than the topic's (a
    cryptography figure, "GF(2^n) multiplication", in a CRC video): that scene shows its
    bullets. The course is the one of the explainer that works out the topic
    (course_facts.worked_kind); a topic without one is left as it is."""
    import course_facts
    kind = course_facts.worked_kind(f"{topic} {REQUEST.get() or ''}")
    course = (visual_kit.KINDS.get(kind) or {}).get("course") if kind else None
    if not course:
        return board
    scenes = []
    for k, s in enumerate(board.scenes):
        other = (visual_kit.KINDS.get(s.explainer_kind) or {}).get("course")
        if s.diagram_type in ("explainer", "anim_explainer") and other and other != course:
            print(f"  (scene {k + 1}: {s.explainer_kind} is a {other} figure, not {course}: bullets instead)", flush=True)
            s = s.model_copy(update={"diagram_type": "none", "explainer_kind": "", "explainer_inputs": []})
        scenes.append(s)
    return board.model_copy(update={"scenes": scenes})


def to_their_pictures(board):
    """Each sentence about a figure said in the scene that shows it (video_beats.misplaced):
    moved there, before its closing "So ..." sentence, unless that scene says it already. A
    scene left with no sentence keeps its own."""
    moves = video_beats.misplaced(board.scenes)
    if not moves:
        return board
    said = [video_beats.split_sentences(s.narration) for s in board.scenes]
    for sentence, k, j in moves:
        if len(said[k]) <= 1 or sentence not in said[k]:
            continue
        said[k].remove(sentence)
        if not any(video_beats.same_idea(sentence, x) for x in said[j]):
            at = len(said[j]) - 1 if said[j] and re.match(r"\s*So\b", said[j][-1]) else len(said[j])
            said[j].insert(at, sentence)
        print(f"  (said with its picture: {sentence[:60]!r} moved from scene {k + 1} to {j + 1})", flush=True)
    return board.model_copy(update={"scenes": [s.model_copy(update={"narration": " ".join(x)})
                                               for s, x in zip(board.scenes, said)]})


def without_repeats(board):
    """Each scene's narration without a sentence that says again what an earlier sentence
    of the same scene said (video_beats.same_idea), an idea the video already said
    IDEA_MOST times (the summary not counted), or closing filler (video_beats.GRAND_FILLER)."""
    scenes, earlier = [], []
    last = len(board.scenes) - 1
    for k, scene in enumerate(board.scenes):
        said = video_beats.split_sentences(scene.narration)
        kept = [x for x in video_beats.once_each(said) if not video_beats.GRAND_FILLER.search(x)
                and (k == last or not video_beats.said_too_often(x, earlier))] or said
        scenes.append(scene.model_copy(update={"narration": " ".join(kept)}) if len(kept) < len(said) else scene)
        earlier += kept
    return board.model_copy(update={"scenes": scenes})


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
    board = with_prediction(topic, board)     # a worked example: the student guesses its result first
    Path("videos").mkdir(exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9]+", "_", board.video_title).strip("_")[:40] or "video"
    out_file = Path("videos") / f"{safe}_{int(time.time())}.mp4"
    try:
        rendered = _render(board.scenes, out_file, on_status, extras=_extras(board))
    except Exception as e:
        return {"error": f"The video could not be made: {e}"}
    _save_script(out_file, board, rendered)
    _open_file(out_file)
    return {
        "saved_to": str(out_file),
        "video_title": board.video_title,
        "scenes": [s.title for s in board.scenes],
        "message": "Video created and opened for the student." + series_offer(board),
    }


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


def latest_draft():
    """The id of the newest plan, or None."""
    drafts = sorted((f for f in _drafts().glob("*.json") if _draft_file(f.stem)),   # not the .prepared files
                    key=lambda f: f.stat().st_mtime)
    return drafts[-1].stem if drafts else None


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
    missing = not_in_course(topic) if topic else []
    if missing:
        message += (f" The course materials do not cover {', '.join(missing)}: tell the student that this is "
                    "not in the course, so the video keeps to what the course says about it.")
    return {"video_plan": plan, "draft_id": draft_id, "message": message}


def plan_video(topic, num_scenes=5, detail=None, chapter=None, length="fit"):
    """Write and check the script of a video and keep it as a plan (videos/drafts)."""
    providers.start_record()                 # a new video: who answers it is recorded from here
    board = _new_board(topic, num_scenes, STATUS.get(), detail, chapter, length)
    if board is None:
        return {"error": "Could not write the video script right now. Please try again."}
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
The video has 3 to 8 scenes. Follow these rules:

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
    draft_id = draft_id if load_draft(draft_id) else latest_draft()   # an id Gemini forgot: the newest plan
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
    new = new.model_copy(update={"scenes": _keep_untouched(board.scenes, new.scenes[:8], request)})
    new = video_check.safe_question(force_pictures(check_and_fix(topic, new, status)))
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
    draft_id = draft_id if load_draft(draft_id) else latest_draft()   # an id Gemini forgot: the newest plan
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
            return known[1].result(timeout=600)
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