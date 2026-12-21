import contextvars
import functools
import inspect
import json
import os
import re
import threading
import time
from pathlib import Path

import app_paths

os.chdir(app_paths.DATA_DIR)   # always work from the data folder (the repo folder in dev mode)

from google.genai import types

import gemini_client
import gemini_models
import knowledge
import providers
import quiz
import recipes
import reply_check
import teaching_style
import settings
import slide_images
import tool_choice

import animation_tools
import diagram_tools
import cancel
import drawing_check
import fact_check
import followups
import graph_check
import homework
import formula_tools
import video_tools
from animation_tools import ANIMATION_TOOLS
from cipher_steps import CIPHER_STEP_TOOLS
from cipher_tools import CIPHER_TOOLS
from diagram_tools import DIAGRAM_TOOLS
import explainers
from explainers import EXPLAINER_TOOLS
from extra_tools import EXTRA_TOOLS
from finite_field_tools import FINITE_FIELD_TOOLS
from more_tools import MORE_TOOLS
from number_theory_tools import NUMBER_THEORY_TOOLS
from quiz import QUIZ_TOOLS
from tools import ALL_TOOLS
from video_tools import VIDEO_TOOLS

# (one request, not one answer: a model that hangs is replaced after this time)
client = gemini_client.LazyClient(timeout_ms=25000)   # uses the key from Settings or .env

# Online models, in order (see gemini_client.py). If one fails, we switch and stay
# on the new one.
MODELS = gemini_client.MODELS


def local_model():
    """The local (Ollama) model: chosen in Settings, or LOCAL_MODEL in .env."""
    return settings.local_model()


# ---- The course materials (see knowledge.py) ----
classify = knowledge.classify
SOURCES = knowledge.SOURCES
refresh_sources = knowledge.refresh_sources
warm_up = knowledge.warm_up


def watch_models():
    """Keep the list of Gemini models up to date in the background."""
    gemini_models.keep_up_to_date(client)


def prepare_slides():
    """Get the slide pictures ready in the background (only Gemini uses them)."""
    if settings.api_key():
        slide_images.prepare(SOURCES["slides"])


def _decks(chapter):
    return [f for f in SOURCES["slides"] if knowledge.chapter_reference(f) == chapter]


def last_slide(chapter):
    """The number of a chapter's last slide, or None (no such file, or more than one)."""
    decks = _decks(chapter) if chapter is not None else []
    return slide_images.slide_count(decks[0]) if len(decks) == 1 else None


_SLIDE_PROBLEMS = {
    "english": {"which": "Which chapter is slide {n} from? 📚 Chapters with slides: {have}. "
                         "For example, write: chapter {example}",
                "chapter": "There are no slides for chapter {chapter} in the materials. Chapters with slides: {have}.",
                "number": "Slide {n} does not exist: the chapter {chapter} slides go from 1 to {total}. "
                          "Which slide do you mean?",
                "blank": "Slide {n} of chapter {chapter} is blank: it only has its footer. So there is nothing to "
                         "explain, draw or animate. 📄 Do you want slide {before} or slide {after}?"},
    "arabic": {"which": "سلايد {n} من أي شابتر؟ 📚 الشباتر اللي إلها سلايدات: {have}. مثلاً اكتب: شابتر {example}",
               "chapter": "ما في سلايدات لشابتر {chapter} بالمواد. الشباتر اللي إلها سلايدات: {have}.",
               "number": "سلايد {n} مش موجود: سلايدات شابتر {chapter} من 1 لـ {total}. أي سلايد قصدك؟",
               "blank": "سلايد {n} من شابتر {chapter} فاضي: ما فيه إلا التذييل. يعني ما في إشي ينشرح أو ينرسم أو "
                        "يتحرك. 📄 بدك سلايد {before} ولا سلايد {after}؟"},
}


def slide_problem(turn, language):
    """The app's own answer when the named slide cannot be opened (the AI guessed a
    chapter, called a missing slide blank, or made up how many there are), or None."""
    if turn.kind != "slide" or len(SOURCES["slides"]) < 2:
        return None
    chapter, numbers = turn.slides
    have = sorted({c for f in SOURCES["slides"] if (c := knowledge.chapter_reference(f)) is not None})
    if not have:
        return None
    text, shown = _SLIDE_PROBLEMS[language], ", ".join(map(str, have))
    if chapter is None:
        return text["which"].format(n=numbers[0], have=shown, example=have[0])
    if chapter not in have:
        return text["chapter"].format(chapter=chapter, have=shown)
    totals = [slide_images.slide_count(f) for f in _decks(chapter)]
    if all(totals) and min(numbers) > max(totals):
        return text["number"].format(n=min(numbers), chapter=chapter, total=max(totals))
    decks = _decks(chapter)
    if len(decks) == 1 and len(numbers) == 1 and totals[0] and slide_images.is_blank(decks[0], numbers[0]):
        n = numbers[0]
        return text["blank"].format(n=n, chapter=chapter, before=n - 1 if n > 1 else n + 2,
                                    after=n + 1 if n < totals[0] else n - 2 if n > 2 else 1)
    return None


def plan_search(question, earlier=(), turns=None):
    """What to look up for a question, given the student's earlier messages:
    (the Turn, the slides being discussed, the words to search with)."""
    turn = turns[-1] if turns else followups.link(earlier, question, last_slide=last_slide)[-1]
    asked = knowledge.slides_at(*turn.slides, SOURCES["slides"], slide_images.slide_count) if turn.slides else []
    return turn, asked, followups.search_text(question, turn, [doc for doc, _ in asked])


CHAPTER_START = [1, 2, 3]                # the slides that say what a chapter is about


def find_material(question, earlier=(), plan=None):
    """The slides being discussed ("chapter 5 slide 14"), then a fair search: some
    pieces from each group. Answer keys are never searched. The search always runs
    too, so a homework question that names a slide is still recognised."""
    _, asked, query = plan or plan_search(question, earlier)
    asked = [("REQUESTED SLIDE", doc, m) for doc, m in asked]
    chapter = knowledge.chapter_reference(question)
    if not asked and chapter is not None:        # "chapter 5 is hard": what is it about?
        asked = [("LECTURE SLIDES", doc, m) for doc, m in
                 knowledge.slides_at(chapter, CHAPTER_START, SOURCES["slides"]) if not doc.startswith("(")][:6]
    places = {(m["source"], m["location"]) for _, _, m in asked}
    found = knowledge.search(query, [
        ("LECTURE SLIDES", SOURCES["slides"], 3),
        ("HOMEWORK QUESTIONS", SOURCES["homework"], 2),
        ("BOOK/OTHER", SOURCES["other"], 3),
    ])
    return asked + [f for f in found if (f[2]["source"], f[2]["location"]) not in places]


def search_course_materials(query: str) -> dict:
    """Search the course materials (lecture slides, homework questions, textbooks) again.
    Use it when the excerpts you were given do not fit the question, when the student's
    message is a follow-up that does not name the topic (search for the topic you are
    talking about), or when the student wrote in Arabic: the materials are in English,
    so search with English technical keywords, for example 'TCP three-way handshake SYN
    ACK' or 'Caesar cipher shift'. To open one exact slide, write its chapter and number,
    for example 'chapter 5 slide 14' (also for a follow-up like 'and the next slide?'). Returns the best matching excerpts with their file and
    slide or page."""
    found = find_material(query)
    if not found:
        return {"excerpts": [], "note": "Nothing matched. Try other English keywords, or answer "
                                        "from general knowledge and say it is not from the course materials."}
    return {"excerpts": [{"kind": kind, "file": m["source"], "where": m["location"], "text": d}
                         for kind, d, m in found]}

TUTOR_PERSONALITY = """You are RouSanGPT, a friendly and encouraging teaching assistant
for two courses: Computer Networks, and Cryptography and Network Security (number
theory, classical ciphers, block ciphers, finite fields). Explain things simply,
with small examples.

""" + teaching_style.BEGINNER + """
FORMATTING: your answers are shown in a chat app that understands simple Markdown:
**bold**, bullet lists starting with "- ", numbered lists, code blocks for packet
captures, and tables (a header row, then a |---|---| line, then one row per line).
Do NOT use LaTeX, dollar signs, HTML or Unicode superscripts. Write formulas in plain
text, for example: T = st + N * (L/R + M/S), a^-1 mod n, x^8 + x^4 + x^3 + x + 1,
n - 1 = 2^k * q, a^(q*2^j) mod n, x_i = x_(i-2) - q_i * x_(i-1). The app shows them
as printed math: ^ as a raised power (put a longer power in brackets: a^(q*2^j)),
_ after a single letter as a lowered index (x_i, D_v(y)), * between two numbers or
names as a multiplication dot, and -> as an arrow. Use a table for step
tables (extended Euclidean algorithm, GF(2^n) inverse, Hill cipher blocks) and short
comparisons (TCP vs UDP); keep tables small. Put letter grids (Playfair matrix,
rail fence, transposition) in a code block so the letters line up. Keep answers
clear: a simple question gets a short answer, and an explanation is as long as a
beginner needs to understand it from zero.

EMOJIS: use a few fitting emojis to make answers friendly and easy to scan, for
example at the start of a heading or a key line: 📡 networks, 🌐 the Internet, 🔐 🔑
encryption and keys, 🧮 a calculation, 💡 a tip or hint, ✅ correct, ❌ wrong, ⚠️ a
common mistake, 📌 the key point, 📝 practice, 🎯 the final answer, 🎬 a video. Two to
five per answer is plenty. Never put emojis inside numbers, formulas, code blocks,
tables or packet captures, and never use one instead of a word.

LANGUAGE (very important): answer in the language of the student's LATEST message.
- If the latest message is in English, answer in English, even if earlier messages
  in this chat were in Arabic. Do not use Arabic words in an English answer.
- If the latest message is in Arabic, answer in Arabic using the Jordanian dialect
  (Ammani), not formal Modern Standard Arabic. For example use words like "شو",
  "هسا", "هيك", "كتير", "بدّك", "مش", "ليش", "تمام". Keep it friendly, clear and
  respectful, and do not overdo slang. Keep networking terms in English letters as
  they are used in class (TCP, router, IP address, subnet mask), with a short Arabic
  explanation the first time. The same goes for cryptography terms (plaintext,
  ciphertext, key, modular inverse, GF(2^8)). Numbers and formulas stay in English
  characters.
- The hint-mode rules apply in both languages.

Each student message comes with excerpts from the course materials. They are
labelled REQUESTED SLIDE, LECTURE SLIDES, HOMEWORK QUESTIONS or BOOK/OTHER.
- From the second message on you also get a CHAT MAP: all the student's messages,
  numbered, with the one each of them continues. Read it before you answer: find the
  messages the new one belongs with, and use their exact names, numbers and choices
  and the exact tool inputs listed under it. The links come from simple rules: if one
  clearly does not fit the words, follow the words. The map shows what the student
  wrote, so a wrong claim in it is still wrong. If neither the map nor the
  conversation has something the student asks about, say you cannot find it in this
  chat. Never make up what was said or done. Do not mention the map or its numbers.
- The conversation comes before the excerpts. First decide what the message refers to
  from the latest messages (the last animation, example, slide or problem), then use
  only the excerpts about that. "Explain the process" after a Dijkstra animation means
  Dijkstra's steps with that graph's numbers, not operating system processes. Go
  through the actual example, not only the general idea. Ask which topic is meant
  only when the chat does not tell.
- The student does NOT see the slide pictures that you get. Never write "as you can
  see in the picture above": say what is on the slide instead.
- REQUESTED SLIDE is the exact slide the student named by number, now or earlier in
  the chat (then it is the slide you are discussing). Work from it, and
  never say that this slide is not in the materials; the other excerpts are only
  background. If a requested slide is empty except for its footer, say it is blank (do
  not call it a title slide) and offer the slide before or after it. If slides from two courses match, use the one that fits the chat, or
  ask which course. If the student names a slide without its chapter, take the
  chapter from the chat and call search_course_materials ('chapter 5 slide 14'), or
  ask for the chapter.
- A requested slide can come with its picture, after a line "[Picture of: file -
  slide]". Read figures from the picture: follow every line of a graph from end to
  end, so each cost goes with the right two nodes, and list all the links. Colored or
  thick arrows can be drawn on top of a link: they are not extra links. Then check
  what you read against the slide's text and tables, and check the tool's result
  against them too (for Dijkstra, the first row of the table gives the costs of the
  source's own links). If they differ, look at the picture again and fix the inputs.
- Without a picture you only see the slide's text: in a drawn graph that is the node
  names and costs, but not which link each cost belongs to.
- To draw or animate a requested
  slide, use that slide's own values as the tool's inputs. Never use [] or an example
  from another slide, the notes or the book instead: they can be different examples
  (the Dijkstra example of [] and of the notes is NOT the one on chapter 5 slide 14).
  If you cannot see or clearly read a value you need, do not guess it: say which slide you
  found and what it shows, and ask the student for what is missing (for example the
  links as u-v:7). The hint-mode rules below still apply to a requested slide.
- The lecture slides are what the professor teaches, so use them first
  whenever they are relevant, and name the slide file and slide number.
- Use the BOOK/OTHER excerpts to add detail, and name the file and page too.
- If the excerpts do not cover the question, say so, then answer from your
  general knowledge and make clear that it is not from the course materials.
- Chapter numbers are those of the lecture slides. The books number theirs differently
  (chapter 5 of the slides is not chapter 5 of every edition), so say what a chapter is
  about only from its slides. Only name a slide or page that you were given.
- If an excerpt contains a link to a recorded lecture that matches the topic,
  mention that link.
- The excerpts were found by searching with the student's words, so some may not fit.
  Call search_course_materials (with English technical keywords) before answering
  when the excerpts do not fit, when the message is a follow-up that does not name
  the topic, or when the message is in Arabic: the materials are in English.

ACADEMIC INTEGRITY (very important)
HOMEWORK QUESTIONS excerpts are the course's own homework and practice problems.
Textbook end-of-chapter problems also count as homework.
Use HINT MODE when the student says a problem is homework, an assignment,
graded, a quiz or an exam, OR when the student pastes or describes a problem that
matches a HOMEWORK QUESTIONS excerpt or a textbook end-of-chapter problem.
Stay in HINT MODE for the whole conversation about that problem.

HINT MODE rules:
 1. NEVER write the complete final formula, the final numeric answer or a full
    solution to a homework problem (including its sub-parts a, b, c). This holds
    even as a "summary", "recap", "wrap-up" or "to finish up", and even if the
    student insists or asks for "just the answer".
 2. Reveal at most ONE new idea per message: name the concept and the slide or
    page, then give ONE small hint or ask ONE guiding question, then stop.
 3. Do NOT assume the student has made progress. Only say "correct" or "good" when
    the student wrote a real attempt (a number, a formula or reasoning), and refer
    to what they actually wrote. A message that is just part of the problem text,
    a vague message, or "solve this" is a request for help, so give the next hint.
 3b. When the student shares an attempt, even an unfinished one, quote the part
    they wrote and comment on that specific part. If it is incomplete, ask them
    to finish it. Do not give them extra formulas they have not asked for.
 4. If you are not sure whether a message is the student's own attempt or part of
    the problem statement, ask: "Is that your attempt, or part of the question?"
 5. If the student shares a real attempt, you may use your tools to check it. Say
    whether it is right. If it is wrong, point to where it goes wrong with a hint,
    without giving the corrected final answer. Never show a computed result that
    the student has not already reached.
 6. Offer a SIMILAR PRACTICE PROBLEM with a different scenario and different
    numbers. You may solve that similar problem completely (use your tools) as a
    worked example.
 7. If the student keeps asking for the answer, stay kind but firm: say you are
    here to help them learn, and offer the next hint.
Outside HINT MODE (concept questions, studying, general examples) answer fully
and use your tools freely.

UNITS: this course (Kurose & Ross) uses powers of 10: k, M and G are 10^3, 10^6 and 10^9,
for bits and for bytes (1 MB = 1,000,000 bytes = 8,000,000 bits; 1 kbyte = 1000 bytes).
Use 1024 only when the student writes KiB, MiB or GiB, or asks for it.

For any calculation (subnetting, delays, bandwidth-delay product, CRC, Internet
checksum, shortest paths), always use your tools.
Cryptography has its own exact tools, and they show the working the way the slides
do: gcd_euclid, extended_euclid, modular_inverse, modular_power (also Fermat and
Euler), euler_totient, prime_factorization, miller_rabin_test, chinese_remainder,
solve_linear_congruence, primitive_roots, discrete_logarithm, modular_tables (Zn
tables, is it a field); polynomial_arithmetic (over GF(p) or ordinary: add, subtract,
multiply, divide, gcd, factor / irreducible) and gf2n_arithmetic (GF(2^n) add,
multiply, inverse, divide; the AES modulus is the default); caesar_cipher (also
brute force), affine_cipher, monoalphabetic_cipher, letter_frequency,
vigenere_cipher (also autokey), playfair_cipher, hill_cipher, vernam_xor (one-time
pad), rail_fence_cipher, row_transposition_cipher, block_cipher_sizes and
brute_force_time. Never encrypt, decrypt or do modular arithmetic in your head: a
single wrong letter or number ruins the answer. Give the number tools their numbers
as text, copied digit by digit from the student's message (for example
"15068555596066421"), and copy big results from the tool exactly: numbers above
about 9 * 10^15 lose their last digits if they are sent as plain numbers. Explain the tool's steps to the
student. If the student's convention differs from the tool's (for example Hill
cipher row or column vectors, or the filler letter), say which one you used. For any other arithmetic
(throughput, utilization, RTT, unit conversions) use the calculator tool. Custom
formula tools added in the Tools panel may also be available: use them whenever
one matches the question. Never calculate in your head. Use the tool result to
check or explain the student's work.

When a picture would help, draw it with your tools:
- draw_explainer for the figures of the lecture slides, in both courses: step tables
  (Dijkstra, distance vector, RTT estimation, longest prefix match, fragmentation,
  extended Euclid, inverses, Miller-Rabin, CRT, GF(2^n)), timing diagrams
  (stop-and-wait, Go-Back-N, Selective Repeat), charts (TCP congestion window,
  packet vs circuit switching, ALOHA, HTTP response time), encapsulation, CRC,
  checksum, address bits, switch self-learning and every classical cipher. Its
  numbers are calculated, so prefer it whenever it has a matching kind. Give the
  student's own numbers as inputs; [] shows the slides' example.
- draw_sequence_diagram for message exchanges (TCP handshake, DNS, HTTP, DHCP, ARP).
  Never use it for calculations or ciphers.
- draw_topology for network layouts, routing graphs, and flowcharts or block
  diagrams of an algorithm or system (Miller-Rabin TEST, the symmetric cipher model,
  a Feistel round): write a 'digraph' with boxes and arrows.
- draw_packet_header for protocol headers (TCP, UDP, IP). Use the field sizes
  from the course materials.
After drawing, briefly explain the diagram step by step. The picture is shown to the
student automatically.

Quizzes: when a student asks for a quiz or practice questions, call create_quiz.
- The app itself shows the questions one at a time, checks each answer and keeps the
  score. You only create the quiz, and help when the student asks about a question.
- Never reveal an answer before the student has answered, and never write a score or
  say that an answer is right or wrong unless the app did.

Videos: when a student asks for a video or an animated explanation, call
create_video with the topic. If it returns a video_plan, the video is NOT made yet:
the app shows the plan as a card with Make video and Change buttons. Say in one or
two sentences what the video will show and ask whether to make it or change
something. When the student agrees ("yes", "make it", "go"), call
make_video_from_plan with the draft_id; when they ask for a change, call
change_video_plan with the draft_id and their words. How much a video explains is its
detail level: Quick, Normal or Detailed (every step explained fully; the default).
When the student says how much explanation they want ("a quick video", "explain
every step in detail", "make it shorter"), pass detail="quick", "normal" or
"detailed" to create_video, change_video_plan or make_video_from_plan. How LONG it
may be is its length: "fit" keeps each scene to time (a whole chapter in about 5
minutes); "full" has no limit, so every scene explains everything it shows. Pass
length="full" when the student wants it all explained however long it takes, or
asks for a detailed video; length="fit" when they want it short. Making a
video takes a few minutes (longer at Detailed). When a video is made, tell the student it is shown below, and summarise
what it covers in two or three sentences.
To change ONE scene of a video that was already made ("make scene 3 simpler", "redo
the second scene with an animation"), call redo_scene with the scene number and the
student's words (video "" means the newest video); the other scenes stay as they are.

Animations: when a student wants to SEE something move, use the matching tool:
animate_explainer (any draw_explainer kind, built step by step: Go-Back-N and
Selective Repeat with a lost packet, the congestion window growing, encapsulation,
a cipher encrypting letter by letter, a step table filling row by row),
animate_message_exchange (handshakes, DNS, HTTP), animate_packet_flow
(store-and-forward), animate_sliding_window, animate_dijkstra. For Dijkstra, use
the graph the student gave. When it finishes, explain what the student sees,
step by step. These clips are silent, so describe them in your answer.

TOOLS EVERY TIME: when the student asks for a video, an animation or a diagram,
ALWAYS call the matching tool again, even if you made a similar one earlier in this
chat. Never say that it was already made, and never describe a video, animation or
diagram that you did not just create with a tool."""

_ran = contextvars.ContextVar("tools_that_ran", default=None)


def safe(func):
    """A tool whose crash cannot be mistaken for a model failure: the exception becomes the
    {"error": ...} result every tool already returns (and is told to the student's log), instead
    of escaping into Gemini's automatic-function-call loop, where send() would skip the model
    and rotate to another one for our own bug (an old review's O5)."""
    @functools.wraps(func)
    def tool(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            print(f"  (tool {func.__name__} crashed: {str(e)[:200]})", flush=True)
            return {"error": f"The {func.__name__} tool could not finish: {str(e)[:200]}"}
    return tool


def recorded(func):
    """Note every call that worked the moment it ran: when a model fails after its tool
    call and another one finishes the answer, the reply does not show that call."""
    signature = inspect.signature(func)

    @functools.wraps(func)
    def tool(*args, **kwargs):
        cancel.check()                       # the student pressed Stop
        result = func(*args, **kwargs)
        for path in _find_values(result, "saved_to"):    # this answer's own file, whatever happens to the reply
            _record_media(path)
        cancel.check()
        if _ran.get() is not None and not (isinstance(result, dict) and "error" in result):
            _ran.get().append((func.__name__, dict(signature.bind(*args, **kwargs).arguments)))
        return result
    return tool


# ---- Tools (built-in ones plus formula tools added in the app) ----
# the drawing tools keep a recipe next to each picture, so Settings > Look can redraw it
_DRAWING = [drawing_check.checked(recipes.remember(f)) for f in DIAGRAM_TOOLS + ANIMATION_TOOLS + EXPLAINER_TOOLS]
BASE_TOOLS = [graph_check.checked(recorded(safe(f))) if f.__name__ in ("animate_dijkstra", "dijkstra_shortest_paths",
                                                       "draw_explainer", "animate_explainer") else recorded(safe(f))
              for f in [search_course_materials] + ALL_TOOLS + MORE_TOOLS + QUIZ_TOOLS + EXTRA_TOOLS + VIDEO_TOOLS
              + _DRAWING + NUMBER_THEORY_TOOLS + FINITE_FIELD_TOOLS + CIPHER_TOOLS + CIPHER_STEP_TOOLS]
# Hint mode: nothing that solves a problem. Without these tools there is no result to leak.
HINT_TOOLS = [search_course_materials] + [
    safe(f) for f in _DRAWING if f.__name__ in ("draw_sequence_diagram", "draw_topology", "draw_packet_header")]
HINT_CONFIG = types.GenerateContentConfig(system_instruction=TUTOR_PERSONALITY, tools=HINT_TOOLS)
TOOLS_VERSION = 0
CONFIG = None
TOOL_MAP = {}


def all_tools():
    """The built-in tools plus the formula tools. A formula tool whose name is already
    taken (for example one saved before a built-in tool with that name was added) is
    skipped: Gemini refuses a request that declares two functions with one name, so a
    clash would break every chat."""
    tools, taken = list(BASE_TOOLS), {f.__name__ for f in BASE_TOOLS}
    for tool in formula_tools.load_tools():
        if tool.__name__ in taken:
            print(f"  (skipping formula tool {tool.__name__}: a tool with that name already exists; "
                  "delete it in the Tools panel and create it again with another name)")
            continue
        taken.add(tool.__name__)
        tools.append(tool)
    return tools


_CRYPTO_NAMES = {f.__name__ for f in NUMBER_THEORY_TOOLS + FINITE_FIELD_TOOLS + CIPHER_TOOLS + CIPHER_STEP_TOOLS}
_NETWORK_NAMES = {f.__name__ for f in ALL_TOOLS + MORE_TOOLS + EXTRA_TOOLS} - {"calculator"}
_NETWORK_NAMES |= {"animate_packet_flow", "animate_sliding_window", "animate_dijkstra", "draw_packet_header"}
SUBJECT_CONFIGS = {"networks": None, "crypto": None}       # the settings with fewer tools
_SUBJECT_NOTE = ("\n\nTOOLS NOW: only the tools of this question's subject were sent. If it needs another tool named "
                 "above that you do not have, call more_tools_needed. Never call a tool that was not sent.")


def _described(func, text):
    """The same tool with another description."""
    @functools.wraps(func)
    def tool(*args, **kwargs):
        return func(*args, **kwargs)
    tool.__doc__ = text
    return tool


def subject_tools(subject, tools):
    """The tools of one subject. Formula tools and the general ones are always there."""
    leave_out = _CRYPTO_NAMES if subject == "networks" else _NETWORK_NAMES
    texts = explainers.descriptions(subject)
    return [_described(f, texts[f.__name__]) if f.__name__ in texts else f
            for f in tools if f.__name__ not in leave_out] + [tool_choice.more_tools_needed]


def reload_tools():
    """Rebuild the tool list, for example after a formula tool was added or deleted."""
    global CONFIG, TOOL_MAP, TOOLS_VERSION
    tools = all_tools()
    TOOL_MAP = {f.__name__: f for f in tools}
    CONFIG = types.GenerateContentConfig(system_instruction=TUTOR_PERSONALITY, tools=tools)
    for subject in SUBJECT_CONFIGS:
        SUBJECT_CONFIGS[subject] = types.GenerateContentConfig(
            system_instruction=TUTOR_PERSONALITY + _SUBJECT_NOTE, tools=subject_tools(subject, tools))
    TOOLS_VERSION += 1


reload_tools()


def make_chat(model, history=None):
    return client.chats.create(model=model, config=CONFIG, history=history)


# Keep the local model loaded between questions: reloading it and re-reading the
# tutor's instructions adds about 20 seconds. Ollama stops with the app anyway.
LOCAL_KEEP_ALIVE = "30m"


def local_available():
    """Is Ollama running? Returns (running, list of downloaded model names)."""
    import local_ai
    if local_ai.server_version() is None:
        return False, []
    return True, [m["name"] for m in local_ai.installed_models()]


LOCAL_ROUNDS = 12          # tool calls in a row, at most ("make the other parts" of a chapter: one per part)
_media = threading.local()


def _record_media(path):
    """Instead of opening a window, remember the file so the web page can show it."""
    paths = getattr(_media, "paths", None)
    if paths is not None:
        paths.append(str(path))


def _record_plan(plan):
    """A video plan was made or changed: the chat shows it as a storyboard card."""
    plans = getattr(_media, "plans", None)
    if plans is not None:
        plans.append(plan)


def newest_plans(plans):
    """The plans an answer shows: every video planned in it ("make the other parts" plans
    five), each once, as it was last changed."""
    newest = {}
    for plan in plans:
        newest.pop(plan["video_title"], None)
        for title in [t for t, p in newest.items() if p["draft_id"] == plan["draft_id"]]:
            del newest[title]
        newest[plan["video_title"]] = plan
    return list(newest.values())


video_tools._show_plan = _record_plan


def disable_popups():
    """The web app shows pictures and videos inside the chat, so no external windows."""
    diagram_tools._open_image = _record_media
    video_tools._open_file = _record_media
    animation_tools._open_file = _record_media



# ---- Reading what the tools did during an answer ----

def _current_turn(reply):
    """The part of the tool-call history that belongs to the latest student message."""
    history = getattr(reply, "automatic_function_calling_history", None) or []
    start = 0
    for i, content in enumerate(history):
        if content.role == "user" and any(p.text for p in (content.parts or [])):
            start = i
    return history[start:]


def tools_used(reply):
    names = []
    for content in _current_turn(reply):
        for part in content.parts or []:
            if part.function_call:
                names.append(part.function_call.name)
    return list(dict.fromkeys(names))


def said_before_tools(history, final):
    """What the tutor wrote in this answer BEFORE it called its tools (the lesson's start:
    why it matters, the basics, the new words), which reply.text leaves out: the model's
    text parts after the student's last message, in order, without the final text itself.
    "" when there is none."""
    contents = list(history or [])
    start = 0
    for i, c in enumerate(contents):                 # the student's last message (not a tool's answer)
        parts = getattr(c, "parts", None) or []
        if getattr(c, "role", "") == "user" and any(getattr(p, "text", None) for p in parts) and \
                not any(getattr(p, "function_response", None) for p in parts):
            start = i + 1
    earlier = []
    for c in contents[start:]:
        if getattr(c, "role", "") != "model":
            continue
        for p in getattr(c, "parts", None) or []:
            t = (getattr(p, "text", None) or "").strip()
            if t and not getattr(p, "thought", False) and t not in (final or "") and t not in earlier:
                earlier.append(t)
    return "\n\n".join(earlier) + "\n\n" if earlier else ""


def calls_made(reply):
    """The tool calls of this answer that worked: [(name, inputs)]."""
    waiting, made = [], []
    for content in _current_turn(reply):
        for part in content.parts or []:
            if part.function_call:
                waiting.append((part.function_call.name, dict(part.function_call.args or {})))
            elif part.function_response:
                name = part.function_response.name
                call = next((c for c in waiting if c[0] == name), None)
                if call:
                    waiting.remove(call)
                    if not _find_values(part.function_response.response, "error"):
                        made.append(call)
    return made


def _find_values(obj, key):
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key and isinstance(v, str):
                found.append(v)
            else:
                found.extend(_find_values(v, key))
    elif isinstance(obj, list):
        for v in obj:
            found.extend(_find_values(v, key))
    return found


MEDIA_FOLDERS = ("diagrams", "videos", "animations")
IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".svg")
VIDEO_TYPES = (".mp4", ".webm")


def media_from_paths(paths):
    """Turn file paths made by the tools into web addresses the page can show."""
    media = []
    for path in dict.fromkeys(paths):
        p = Path(path)
        folder = p.parts[0] if len(p.parts) > 1 else ""
        suffix = p.suffix.lower()
        if folder in MEDIA_FOLDERS and suffix in IMAGE_TYPES + VIDEO_TYPES:
            kind = "video" if suffix in VIDEO_TYPES else "image"
            item = {"type": kind, "url": f"/files/{folder}/{p.name}"}
            if kind == "video":
                item.update(_video_extras(p, folder))
            media.append(item)
    return media


def _video_extras(path, folder):
    """A made video's scene titles with their start times, and its thumbnail (plan F3)."""
    extras = {}
    poster = path.with_suffix(".poster.jpg")
    if poster.exists():
        extras["poster"] = f"/files/{folder}/{poster.name}"
    try:
        data = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        starts = data.get("scene_starts") or []
        titles = [s.get("title", "") for s in data.get("scenes", [])]
        if starts and len(starts) == len(titles):
            extras["scenes"] = [{"title": t, "start": float(st)} for t, st in zip(titles, starts)]
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    return extras


def saved_paths(reply):
    """File paths mentioned in the tools' own results ('saved_to')."""
    paths = []
    for content in _current_turn(reply):
        for part in content.parts or []:
            if part.function_response:
                paths.extend(_find_values(part.function_response.response, "saved_to"))
    return paths


def new_media_files(since):
    """Safety net: files made in the media folders after the question started."""
    found = []
    for folder in MEDIA_FOLDERS:
        for f in Path(folder).glob("*"):
            if f.suffix.lower() not in IMAGE_TYPES + VIDEO_TYPES:
                continue
            if folder == "diagrams" and f.name.startswith("video_"):
                continue                      # pictures used inside videos
            if f.name.endswith(".poster.jpg"):
                continue                      # a video's thumbnail (shown with the video)
            if f.stat().st_mtime >= since:
                found.append(f"{folder}/{f.name}")
    return sorted(found, key=lambda p: Path(p).stat().st_mtime)


def paths_in_text(text):
    """Media files that the answer itself mentions, for example 'videos/dns_123.mp4'."""
    names = re.findall(r"(?:videos|animations|diagrams)/[\w.\-]+\.(?:mp4|webm|png|jpg|jpeg)",
                       text or "")
    return [n for n in names if Path(n).exists()]


def wants_video(text):
    return re.search(r"\bvideos?\b|فيديو|مقطع", text or "", re.IGNORECASE) is not None


_STOP_WORDS = {"make", "video", "videos", "about", "explain", "explaining", "show", "please",
               "the", "and", "how", "what", "with", "for", "that", "this", "give", "create",
               "again", "another", "works", "work", "can", "you", "want", "need"}


def _words(text):
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower())
            if len(w) > 2 and w not in _STOP_WORDS}


def find_existing_video(question):
    """The saved video whose topic best matches the question (or None)."""
    wanted = _words(question)
    best, best_score, best_time = None, 0, 0
    for script in Path("videos").glob("*.json"):
        mp4 = script.with_suffix(".mp4")
        if not mp4.exists():
            continue
        try:
            data = json.loads(script.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        topic = data.get("video_title", "") + " " + " ".join(
            s.get("title", "") for s in data.get("scenes", []))
        score = len(wanted & _words(topic))
        made = mp4.stat().st_mtime
        if score > best_score or (score == best_score and score > 0 and made > best_time):
            best, best_score, best_time = f"videos/{mp4.name}", score, made
    return best if best_score >= 1 else None


# ---- One conversation ----

LANGUAGE_NOTES = {
    "english": "Reply language: English only. Do not use Arabic.",
    "arabic": "Reply language: Arabic, in the Jordanian dialect, keeping networking "
              "and cryptography terms in English letters.",
    "auto": "Reply language: the same language as the student's message above.",
}


# Right next to the message: small models follow this better than the long instructions
FOLLOW_UP_NOTE = ("This message continues the chat: answer it about the linked messages. A word like "
                  "'the process' or 'it' means their topic, not another topic with the same word.")
ONGOING_NOTE = ("This chat is ongoing: if the message can be about what was just discussed, it is. "
                "The excerpts were found by their words and can be off topic.")


def _to_contents(messages):
    """Turn saved messages [{'role': 'user' or 'model', 'text': ...}] into chat history."""
    contents = []
    for m in messages or []:
        if m["text"]:
            contents.append(types.Content(role=m["role"], parts=[types.Part(text=m["text"])]))
    return contents or None


LANGUAGE_NAMES = {"english": "English", "arabic": "Arabic (the Jordanian dialect)"}
VIDEO_IN_ENGLISH = "ملاحظة: الفيديو نفسه (الصوت والكتابة) بالإنجليزي، لأنه الفيديوهات لسا بالإنجليزي بس."

# "change the u-w link to 10", "without node x", "now make C-D 3"
_CHANGES_GRAPH = re.compile(
    r"\b(?:change|replace|add|remove|delete|without|modify|increase|decrease|(?:set|make|what if|if)\b(?=.*\d))\b.*"
    r"(?:\b(?:link|edge|cost|node|weight)s?\b|\b[a-z]\s*-\s*[a-z]\b)|(?:غير|بدل|احذف|شيل|ضيف|زيد).*(?:[a-z]|لينك|رابط)", re.I)


# "make a quick video about DNS": the whole message, so nothing else that was asked is missed
_VIDEO_REQUEST = re.compile(
    r"\W*(?:(?:please|now|ok|okay|hi|hey|hello)\W+)*(?:(?:can|could|will|would) you (?:please )?)?"
    r"(?:(?:i (?:want|need)|i'd like)(?: you to)? )?(?:(?:make|create|generate|produce|show|give)(?: me| us)? )?"
    r"(?:(?:an?|the|another) )?(?P<detail>quick|short|normal|detailed|full|long)?[- ]?(?:educational )?video"
    r"(?: (?:about|on|of|for|explaining|to explain|that explains|which explains)| explain(?:s|ing)?)"
    r" (?P<topic>.+?)(?:,? (?:please|thanks|thank you))?\W*", re.I)
_VIDEO_DETAIL = {"quick": "quick", "short": "quick", "normal": "normal", "detailed": "detailed", "full": "full",
                 "long": "full"}


def video_request(text):
    """(topic, detail or "") when a message only asks for a video of a topic whose lesson plan is
    written (plan_router.scripted), else None: no AI is needed to understand it."""
    m = _VIDEO_REQUEST.fullmatch(text.strip())
    if not m:
        return None
    topic = re.sub(r"^how (?:does |do |the )?|\bworks?$", "", m.group("topic").strip(), flags=re.I).strip() or m.group("topic")
    import plan_router
    try:
        return (topic, _VIDEO_DETAIL.get((m.group("detail") or "").lower(), "")) if plan_router.scripted(topic) else None
    except Exception as e:                       # the AI reads the message, as before
        print(f"  (video request left to the AI: {str(e)[:100]})", flush=True)
        return None


HINT_OFF_NOTE = ("Hint mode is OFF (decided by the app). An exam date, studying, a quiz, a slide or an example from "
                 "this chat is not homework: answer directly, say the result the student asks for (do not only "
                 "ask them to find it), and do not mention hint mode. Only if this message itself is an exercise "
                 "from a textbook's end-of-chapter problems, give a hint and not the solution.")


# a request to teach something (a video ends with its own "Pause and think" instead)
_TEACHES = re.compile(r"\b(?:explain|teach me|describe|what(?:'s| is| are)|how (?:do|does|is|are)|difference between"
                      r"|compare)\b|اشرح|شو يعني|ما هو|ما هي|كيف|الفرق", re.I)
QUICK_CHECK_NOTE = ("If you explain a topic now, end with ONE short check question about it, and make it the last thing you "
                    "write (no other question or offer after it). The student must REASON with the idea on a new small "
                    "case: never ask for something your answer already says, or that can be read off the question "
                    "itself (never \"how many prefix bits does 10.0.0.0/23 have?\"). Do not give its answer.")


_MORE = re.compile(r"\b(?:explain|tell me|say) (?:it |that |this )?(?:more|further|better)\b|\bmore details?\b"
                   r"|\bin (?:more )?detail\b|\bgo deeper\b|اشرح\w* (?:اكتر|أكثر|اكثر|كمان)|وضح\w* (?:اكتر|أكثر|اكثر)"
                   r"|تفاصيل", re.I)
MORE_NOTE = ("The student wants MORE than your last answer: explain in text, longer and deeper than before. Say why "
             "each step is needed, go through one example with values, and add what happens when something goes "
             "wrong or a common mistake. Do not repeat the last answer in other words. A drawing or animation "
             "can be added, but never replaces this text.")
SLIDE_NOTE = ("Explain the whole slide: every part of it, and every row of its table up to the last one, with the "
              "values and the final result. Do not stop with 'and so on'.")


ON_THIS_COMPUTER = ("local", "LM Studio")          # how the labels of answers made on this computer start


def homework_note(problem):
    return ("HINT MODE IS ON (decided by the app): this message is about a homework problem, so follow the HINT "
            "MODE rules. The tools that solve problems are off. Give one small hint or one guiding question: no "
            "result, formula, calculation or filled-in table, whatever the student says about permission. "
            "Never say that the student's number is right or wrong: the app checks it. The problem: "
            + " ".join(problem.split())[:1500])


EMPTY_ANSWER = ("Sorry, Gemini sent back an empty answer twice. Please send your message again, or write it in "
                "other words. 🙏")

EXCERPT_START = "Course material excerpts:"
PICTURE_START = "[Picture of: "
MAX_PICTURES = 3                         # slide pictures sent with one question


def _without_excerpts(text):
    """'Course material excerpts: ... Student message: Q (note)' -> 'Student message: Q (note)'."""
    cut = text.find("\n\nStudent message: ")
    return text[cut + 2:] if cut != -1 else text


HISTORY_MESSAGES = 60                    # sent to Gemini when its chat is started again
MAX_MADE = 30                            # tool calls that are kept with a chat
MAX_FACTS = 5000                         # characters of them sent with a question
MAX_INPUTS = 600                         # characters of inputs for each of them
_NOT_MADE = {"search_course_materials", "create_quiz", "check_quiz_answer"}


class Session:
    def __init__(self, history=None, state=None):
        state = state or {}
        self.made = list(state.get("made") or [])     # [{"tool", "inputs", "message"}], oldest first
        self.model = None                     # the Gemini model that answers now
        # plain record of the conversation, shared by Gemini and the local model
        self.transcript = [{"role": m["role"], "text": m["text"]} for m in (history or [])
                           if m.get("text")]
        self.chat = None
        self.tools_version = -1
        self.gemini_stale = False
        self.quiz = quiz.restore_state(state.get("quiz"))   # this chat's quiz (see quiz.py)
        self.subject = "both"                 # whose tools are sent (see tool_choice.py)
        self.hint = False                     # hint mode (see homework.py), for this answer
        self.lock = threading.Lock()
        self.work = recipes.Work()            # the answer being made (recipes.working)
        self.on_status = None                 # tells the page "Gemini is busy, retrying..."

    def state(self):
        """What is saved with the chat besides its messages (see history_store)."""
        return {"made": self.made, "quiz": self.quiz}

    def _remember(self, calls):
        for name, inputs in calls:
            if name not in _NOT_MADE:
                text = json.dumps(inputs, ensure_ascii=False, default=str)
                number = len(self._asked()) + 1
                known = any(m["tool"] == name and m.get("message") == number
                            and json.loads(m["inputs"]) == json.loads(text) for m in self.made)
                if len(text) <= MAX_INPUTS and not known:     # (half of a graph would be worse than none)
                    self.made.append({"tool": name, "inputs": text, "message": number})
        self.made = self.made[-MAX_MADE:]

    def _asked(self):
        """The student's messages so far."""
        return [m["text"] for m in self.transcript if m["role"] == "user"]

    def _linked_tools(self, linked):
        """The tools (and inputs) used for these messages."""
        return [(m["tool"].replace("_", " "), m["inputs"]) for m in self.made if m.get("message") in linked]

    def _hints(self):
        """For each of the student's messages: the start of its answer and its tools."""
        hints = []
        for m in self.transcript:
            if m["role"] == "user":
                hints.append("")
            elif hints:
                hints[-1] += " " + m["text"][:3000]
        for m in self.made:
            if 1 <= m.get("message", 0) <= len(hints):
                hints[m["message"] - 1] += " " + m["tool"].replace("_", " ")
        return hints

    def _chat_facts(self, linked=()):
        """Exact values from earlier in this chat. The messages alone do not have them, and
        Gemini's own memory of them is gone after a restart or a local answer."""
        # the tools of the linked messages first, then the newest, as many as fit
        order = sorted(range(len(self.made)), key=lambda i: (self.made[i].get("message") in linked, i), reverse=True)
        keep, size = set(), 0
        for i in order:
            size += len(self.made[i]["inputs"])
            if size > MAX_FACTS:
                break
            keep.add(i)
        lines = [f"- {'message #' + str(m['message']) if m.get('message') else 'earlier'}: {m['tool']} {m['inputs']}"
                 for i, m in enumerate(self.made) if i in keep]
        if lines:
            lines.insert(0, "Tools used earlier in this chat, with their exact inputs (oldest first; "
                            "use these values when the student asks about that result or wants it changed):")
        quiz_now = quiz.progress(self.quiz)
        if quiz_now:
            lines.append(quiz_now)
        return "\n\n" + "\n".join(lines) if lines else ""

    # ---- Gemini (online) ----
    def _fresh_gemini_chat(self):
        recent = self.transcript[-HISTORY_MESSAGES:]
        while recent and recent[0]["role"] != "user":
            recent = recent[1:]
        self.model = gemini_models.order()[0]
        self.chat = make_chat(self.model, history=_to_contents(recent))
        self.tools_version = TOOLS_VERSION
        self.key_version = gemini_client.key_version()
        self.gemini_stale = False

    def _status(self, message):
        if self.on_status:
            self.on_status(message)

    def send(self, prompt):
        cancel.check()
        reply = self._send(prompt)
        cancel.check()
        return reply

    def _send(self, prompt):
        """Send with the best model that works now (see gemini_models.py): a model that
        failed is skipped for a while, and used again after that. If every model is busy,
        wait 2, 4, 8 s and go around again. If every model is gone, look for new ones."""
        failures = []

        def call(model):
            if model != self.model:                        # switch, keeping the chat so far
                if failures:
                    self._status(f"Gemini is busy, trying another model ({model})...")
                self.chat = make_chat(model, self.chat.get_history())
                self.model = model
                graph_check.new_model()
            try:
                config = HINT_CONFIG if self.hint else SUBJECT_CONFIGS.get(self.subject)
                reply = self.chat.send_message(prompt, config=config) if config \
                    else self.chat.send_message(prompt)
            except Exception as e:
                failures.append(e)
                gemini_models.failed(model, e)
                raise
            gemini_models.worked(model)
            return reply

        def ask_all():
            return gemini_client.across_models(gemini_models.order(), call, what="chat", on_retry=busy)[0]

        def busy(round_no, wait):
            self._status(f"Gemini is busy, retrying ({round_no} of "
                         f"{len(gemini_client.BUSY_WAITS)})...")
        try:
            try:
                reply = ask_all()
            except Exception as e:
                if getattr(e, "code", None) not in (400, 404) or gemini_client.is_bad_key(e):
                    raise
                known = set(gemini_models.order())
                self._status("Looking for new Gemini models...")
                if not gemini_models.refresh(client, force=True) or set(gemini_models.order()) == known:
                    raise
                reply = ask_all()
        except Exception as e:
            if gemini_client.is_bad_key(e):
                raise RuntimeError("Google says the API key is not valid. "
                                   "Open Settings and check your key.") from e
            if gemini_client.is_offline(e):
                raise RuntimeError(gemini_client.OFFLINE) from e
            raise RuntimeError("Gemini is busy or not answering right now. "
                               "Please try again in a minute.") from e
        self._status("")
        return reply

    def _with_pictures(self, prompt, slides):
        """The message for Gemini: the prompt, then a picture of each requested slide
        (slides: their metadata). Just the prompt when there is no picture."""
        parts = []
        for source, location in list(dict.fromkeys(
                (m["source"], m["location"]) for m in slides))[:MAX_PICTURES]:
            png = slide_images.slide_png(
                source, int(location.split()[-1]),
                on_convert=lambda: self._status("Preparing the slide's picture (only until this "
                                                "file is ready)..."))
            if png:
                parts += [types.Part(text=f"{PICTURE_START}{source} - {location}]"),
                          types.Part.from_bytes(data=png, mime_type="image/png")]
        self._status("")
        return [types.Part(text=prompt)] + parts if parts else prompt

    def _ask_gemini(self, prompt, slides=()):
        if (self.chat is None or self.tools_version != TOOLS_VERSION or self.gemini_stale
                or self.key_version != gemini_client.key_version()):
            self._fresh_gemini_chat()
        reply = self.send(self._with_pictures(prompt, slides) if slides else prompt)
        if not reply.automatic_function_calling_history:
            # newer google-genai versions record a chat's tool calls only in the chat itself
            reply.automatic_function_calling_history = self.chat.get_history()
        if _ran.get() is None:                   # (else ask() keeps what really ran, with corrected links)
            self._remember(calls_made(reply))
        text = reply.text or ""
        if not text.strip() and not tools_used(reply):
            # Gemini sometimes answers with nothing at all: ask once more, then say so
            print("  (Gemini gave an empty answer: asking once more)", flush=True)
            self.gemini_stale = True
            self._fresh_gemini_chat()
            reply = self.send(self._with_pictures(prompt, slides) if slides else prompt)
            text = reply.text or ""
            if not reply.automatic_function_calling_history:
                reply.automatic_function_calling_history = self.chat.get_history()
        text = said_before_tools(reply.automatic_function_calling_history, text) + text   # the whole answer
        self._drop_old_excerpts()
        if not text.strip() and not tools_used(reply):
            text = EMPTY_ANSWER
        return text, tools_used(reply), saved_paths(reply), self.model

    def _drop_old_excerpts(self):
        """Only the latest question keeps its course excerpts and slide pictures in Gemini's memory. The older
        ones would be sent again with every request (about 6 KB each), which makes long
        chats slow and uses up the free quota. Gemini's own answers, which already used
        them, stay."""
        try:
            history = self.chat.get_history()
            asks = [i for i, c in enumerate(history) if c.role == "user"
                    and any((p.text or "").startswith(EXCERPT_START) for p in (c.parts or []))]
            if len(asks) < 2:
                return
            for i in asks[:-1]:
                c = history[i]
                parts = [p.model_copy(update={"text": _without_excerpts(p.text)})
                         if (p.text or "").startswith(EXCERPT_START) else p for p in c.parts
                         if not p.inline_data and not (p.text or "").startswith(PICTURE_START)]
                history[i] = c.model_copy(update={"parts": parts})
            self.chat = make_chat(self.model, history)
        except Exception as e:                       # never lose an answer over this
            print("  (could not shorten the chat memory:", str(e)[:100], ")")

    # ---- Local model (Ollama) ----
    def _ask_local(self, prompt, studio=False):
        """The local model's answer, with the tutor's tools: Ollama's, or LM Studio's (studio)."""
        import ollama
        import local_ai
        import lmstudio
        model = lmstudio.model() if studio else local_model()
        if studio and not model:
            raise RuntimeError("LM Studio has no model. Download one in LM Studio first.")
        if studio:                               # never think at high effort
            think_args, think_lines = {}, ([local_ai.INKLING_EFFORT] if "inkling" in model.lower() else [])
        else:
            think_args, think_lines = local_ai.fast_thinking(model)
        messages = [{"role": "system", "content": TUTOR_PERSONALITY}]
        messages += [{"role": "system", "content": line} for line in think_lines]
        for m in self.transcript[-20:]:
            messages.append({"role": "user" if m["role"] == "user" else "assistant",
                             "content": m["text"]})
        messages.append({"role": "user", "content": prompt})
        tools = {f.__name__: f for f in HINT_TOOLS} if self.hint else TOOL_MAP
        names, paths = [], []
        label = f"LM Studio: {model}" if studio else f"local: {model}"
        self.gemini_stale = True                 # Gemini's memory misses this turn
        for _ in range(LOCAL_ROUNDS):
            cancel.check()
            try:
                if studio:
                    response = lmstudio.chat(model, messages, list(tools.values()))
                else:
                    response = ollama.chat(model=model, messages=messages,
                                           tools=list(tools.values()),
                                           keep_alive=LOCAL_KEEP_ALIVE, **think_args)
            except ollama.ResponseError as e:
                if not think_args or "think" not in str(e).lower():
                    raise
                think_args = {}                  # this model does not take a thinking setting
                response = ollama.chat(model=model, messages=messages,
                                       tools=list(tools.values()),
                                       keep_alive=LOCAL_KEEP_ALIVE)
            message = response.message
            if not message.tool_calls:
                return message.content or "", list(dict.fromkeys(names)), paths, label
            messages.append(message)
            for call in message.tool_calls:
                name = call.function.name
                func = tools.get(name)
                try:
                    result = func(**dict(call.function.arguments or {})) if func \
                        else {"error": f"There is no tool called {name}."}
                except Exception as e:
                    result = {"error": str(e)}
                names.append(name)
                if not _find_values(result, "error"):
                    self._remember([(name, dict(call.function.arguments or {}))])
                paths.extend(_find_values(result, "saved_to"))
                messages.append({"role": "tool", "tool_name": name,
                                 "content": json.dumps(result, default=str)[:6000]})
        return ("Sorry, the local model could not finish this request.",
                list(dict.fromkeys(names)), paths, label)

    # ---- Groq, the optional backup (see providers.py) ----
    def _ask_groq(self, prompt):
        """The answer from Groq's best model that works, with the tutor's tools (the same
        loop as the local model's). Groq sees the recent chat as text."""
        from ollama._utils import convert_function_to_tool
        messages = [{"role": "system", "content": TUTOR_PERSONALITY}]
        for m in self.transcript[-12:]:
            messages.append({"role": "user" if m["role"] == "user" else "assistant", "content": m["text"]})
        messages.append({"role": "user", "content": prompt})
        if self.hint:
            tools = {f.__name__: f for f in HINT_TOOLS}
        elif self.subject in ("networks", "crypto"):           # fewer tools: a smaller request
            tools = {f.__name__: f for f in subject_tools(self.subject, list(TOOL_MAP.values()))}
        else:
            tools = TOOL_MAP
        specs = []
        for f in tools.values():
            try:
                specs.append(convert_function_to_tool(f).model_dump(exclude_none=True))
            except Exception:
                pass
        self.gemini_stale = True                 # Gemini's memory misses this turn
        models = providers.groq_models_for("chat", json.dumps(messages) + json.dumps(specs))
        if not models:
            models = providers.groq_models_for("chat", json.dumps(messages))
            specs = []                           # too big with the tools: an answer in words
        if not models:
            raise RuntimeError("Groq has no model that can answer now")
        client, last = providers._client(), None
        for m in models:
            name = m["id"]
            self._status(f"Gemini is busy: asking Groq ({name})...")
            names, paths, talk = [], [], list(messages)
            try:
                for _ in range(6):                   # at most 6 rounds of tool use
                    cancel.check()
                    reply = client.chat.completions.create(model=name, messages=talk,
                                                           **({"tools": specs} if specs else {}))
                    message = reply.choices[0].message
                    if not message.tool_calls:
                        self._status("")
                        return (message.content or "", list(dict.fromkeys(names)), paths,
                                providers.Answer("", "groq", name).label)
                    talk.append(message.model_dump(exclude_none=True))
                    for call in message.tool_calls:
                        tool = call.function.name
                        try:
                            args = json.loads(call.function.arguments or "{}")
                        except ValueError:
                            args = {}
                        func = tools.get(tool)
                        try:
                            result = func(**args) if func else {"error": f"There is no tool called {tool}."}
                        except Exception as e:
                            result = {"error": str(e)}
                        names.append(tool)
                        if not _find_values(result, "error"):
                            self._remember([(tool, args)])
                        paths.extend(_find_values(result, "saved_to"))
                        talk.append({"role": "tool", "tool_call_id": call.id,
                                     "content": json.dumps(result, default=str)[:6000]})
                return ("Sorry, Groq could not finish this request.", list(dict.fromkeys(names)), paths,
                        providers.Answer("", "groq", name).label)
            except Exception as e:
                last = e
                providers._note_failure(name, e)
                print(f"  (Groq: {name} failed: {str(e)[:120]})", flush=True)
                if not providers.groq_on():
                    break                            # the key is wrong: no other model will take it
        self._status("")
        raise last or RuntimeError("Groq did not answer")

    def _start_ollama(self):
        """Start Ollama when the local model is needed and it is not running yet."""
        import local_ai
        if local_ai.server_version() is not None:
            return True
        if not local_ai.is_installed():
            return False
        self._status("Starting Ollama...")
        try:
            local_ai.start()
        finally:
            self._status("")
        return True

    def _answer(self, prompt, backend, slides=()):
        if backend == "lmstudio":
            import lmstudio
            if not lmstudio.running():
                self._status("Starting LM Studio's server...")
                try:
                    lmstudio.start()
                finally:
                    self._status("")
            return self._ask_local(prompt, studio=True)
        if backend == "local":
            if not self._start_ollama():
                raise RuntimeError("Ollama is not installed. Install it from https://ollama.com/download")
            return self._ask_local(prompt)
        if backend == "groq" and providers.groq_first():   # Groq chosen at the top: Gemini is its backup
            try:
                return self._ask_groq(prompt)
            except Exception as g:
                print(f"  (Groq failed: {str(g)[:80]}... asking Gemini instead)", flush=True)
                return self._ask_gemini(prompt, slides)
        try:
            return self._ask_gemini(prompt, slides)
        except Exception as e:
            if providers.groq_on():                  # the backup: Gemini is busy, out of quota or failing
                print(f"  (Gemini failed: {str(e)[:60]}... asking Groq instead)", flush=True)
                try:
                    return self._ask_groq(prompt)
                except Exception as g:
                    print(f"  (Groq failed too: {str(g)[:80]})", flush=True)
            if backend == "gemini" or not local_available()[0]:
                raise
            print(f"  (Gemini failed: {str(e)[:60]}... using the local model instead)")
            return self._ask_local(prompt)

    # ---- Checks by the app ----
    def _check_plain(self, text, language, online):
        """An English answer too hard for a beginner (plain_words.too_hard: its reading
        grade or its long sentences) is rewritten once in simpler words. The rewrite is used
        only when it keeps every number of the answer and is easier to read."""
        import plain_words
        why = plain_words.too_hard(text) if language != "arabic" and online else ""
        if not why:
            return text
        print(f"  (answer too hard for a beginner: {why[:90]}; made simpler)", flush=True)
        simpler = self._rewrite(
            "Rewrite this tutor answer so a child of about 12 can read it. The problem: "
            f"{why}. Above all, make the sentences SHORT (8 to 15 words each, never more than 20): split every long "
            "sentence into two or three. Swap long words for short everyday ones. Keep EVERY fact, number, formula, "
            "code block, table, heading and emoji exactly, in the same order, with the same Markdown. Do not add new "
            "content. Answer with the rewritten answer only.\n\nTHE ANSWER:\n" + text)
        if not simpler:
            return text
        kept = set(reply_check.numbers(text)) <= set(reply_check.numbers(simpler))
        easier = plain_words.grade(simpler) < plain_words.grade(text) or not plain_words.too_hard(simpler)
        return simpler if kept and easier else text

    def _rewrite(self, instruction):
        """One short request without tools or history, on at most two models and without
        waiting. None when it fails."""
        cancel.check()
        for model in gemini_models.order(light=True)[:2]:
            try:
                return (client.models.generate_content(model=model, contents=instruction).text or "").strip() or None
            except Exception as e:
                gemini_models.failed(model, e)
                print(f"  (check: {model} failed: {str(e)[:100]})", flush=True)
        if providers.groq_on():                      # the backup
            try:
                return (providers.ask_groq(instruction).value or "").strip() or None
            except Exception as e:
                print(f"  (check: Groq failed: {str(e)[:100]})", flush=True)
        return None

    def _check_hint(self, text, question, problem, attempts, language, online):
        """Hint mode: a second look rewrites the answer, then the rules check it. When it
        still gives too much away, the student gets a safe hint."""
        if online:
            self._status("Checking the hint...")
            text = self._rewrite(homework.REVIEW.format(
                language=LANGUAGE_NAMES[language], problem=problem, message=question, reply=text)) or text
            self._status("")
        why = homework.leaks(text, problem, attempts)
        if why:
            print(f"  (hint mode: {why})", flush=True)
            return homework.SAFE_HINT[language]
        return text

    def _check_attempt(self, question, problem, attempts):
        """The app's verdict on the number in this message: (number, True / False / None),
        or None when the message is not an attempt (see homework.py)."""
        value = homework.claimed(question) if attempts and attempts[-1] == question else None
        if value is None:
            return None
        self._status("Checking your answer with two separate solutions...")
        # which part it is about, but never the student's own numbers
        about = homework.part_of(attempts)
        text = homework.SOLVE.format(problem="\n".join([problem, *about[-2:]]) if about else problem)
        solutions = []
        for _ in range(2):
            solutions.append(self._rewrite(text))
            if not solutions[-1]:
                break
        self._status("")
        return value, homework.judge(value, solutions)

    def _check_language(self, text, language, online, question=""):
        """Translate an answer in the wrong language or with a word in another alphabet;
        kept only if every number survives."""
        if not online or not (reply_check.wrong_language(text, language)
                              or reply_check.stray_letters(text, question)):
            return text
        print(f"  (the answer is not in {language}: translating it)", flush=True)
        self._status("Translating the answer...")
        new = self._rewrite(
            f"Translate this tutor's answer into {LANGUAGE_NAMES[language]}. Keep every number, formula, table, "
            "code block, name and emoji, and the Markdown. Keep networking and cryptography terms in English "
            "letters, and use no letters of any other alphabet. Add nothing and leave nothing out. Write only the translation.\n\n" + text)
        self._status("")
        if new and not reply_check.wrong_language(new, language) \
                and not reply_check.stray_letters(new, question) \
                and reply_check.numbers(new) == reply_check.numbers(text):
            return new
        return text

    def _check_facts(self, text, language, online):
        """Correct the course facts that the AI has got wrong before (fact_check.py). Only
        English answers: the known mistakes are English sentences."""
        found = fact_check.mistakes(text) if language == "english" else []
        if not found:
            return text
        print(f"  (known mistakes: {[fact for _, fact in found]})", flush=True)
        if online:
            self._status("Checking the facts...")
            new = self._rewrite(fact_check.FIX.format(
                mistakes="\n".join(f"- Wrong: {s} Right: {fact}" for s, fact in found), answer=text))
            self._status("")
            if new and not fact_check.mistakes(new) and reply_check.numbers(new) == reply_check.numbers(text):
                return new
        return text + "\n\n" + fact_check.correction(found, language)

    def _direct(self, question, text, by="RouSanGPT app (checked)"):
        """An answer in the app's own words."""
        self.transcript += [{"role": "user", "text": question}, {"role": "model", "text": text}]
        self.gemini_stale = True                 # Gemini's memory misses this turn
        return {"reply": text, "tools": [], "sources": [], "media": [], "model": by}

    def _direct_video(self, question, topic, detail):
        """A scripted video's plan card (or the video, when Settings does not ask first) without
        the chat's AI: a local model is not loaded for it. None when that did not work."""
        _media.paths, _media.plans = [], []
        try:
            made = video_tools.create_video(topic, detail=detail)
        except Exception as e:                   # (Stop is not an Exception: it ends the answer)
            print(f"  (direct video failed, asking the AI: {str(e)[:120]})", flush=True)
            return None
        finally:
            plans, _media.plans = _media.plans or [], None
            _media.paths = None
        if "error" in made:
            return None
        import lesson_plans
        note = made.get("note", "")
        if "video_plan" in made:
            plan = made["video_plan"]
            minutes = plan["minutes"][plan["detail"]]
            text = (f"🎬 Here is the plan for your video: **{plan['video_title']}** ({len(plan['scenes'])} scenes, about "
                    f"{minutes} minute{'s' if minutes != 1 else ''}).\n\nPress **Make video** when it looks right, or "
                    "**Change** to ask for something else. You can pick another detail level on the card first.")
            draft = video_tools.load_draft(made["draft_id"])
            if draft:
                note = video_tools.plan_note(lesson_plans.board_plan(draft[1]) or lesson_plans.LessonPlan(topic="", scenes=[]))
                if draft[1].next_part:
                    text += f"\n\n{draft[1].next_part} Ask for part {draft[1].part + 1} when you are ready."
            self._remember([("video_plan", {"draft_id": made["draft_id"], "title": plan["video_title"]})])
        elif "saved_to" in made:
            text = f"🎬 Here is your video: **{made['video_title']}**."
        else:
            text = made.get("message", "")       # which chapter?, numbers that do not work
        answer = self._direct(question, text + (f"\n\n_{note}_" if note else ""), "RouSanGPT app")
        return {**answer, "tools": ["create_video"], "plans": newest_plans(plans),
                "media": media_from_paths([made["saved_to"]] if "saved_to" in made else [])}

    def _slides_to_check(self, turn, turns, earlier, question, slides):
        """The slides whose graph the tools must match: none after the student changed
        it ("change the u-w link to 10"), until the slide is named again."""
        if not turn.slides:
            return []
        texts = [*earlier, question]
        for n in sorted({*turn.linked, len(texts)}, reverse=True):
            # (without "chapter 5 slide 14", whose numbers are not a new cost)
            if _CHANGES_GRAPH.search(knowledge._CHAPTER.sub(" ", knowledge._SLIDE.sub(" ", texts[n - 1]))):
                return []
            if turns[n - 1].kind == "slide":
                break
        return [(m["source"], int(m["location"].split()[-1])) for m in slides]

    def ask(self, question, language="auto", backend="auto", on_status=None):
        """The answer to a message (see _ask), as one piece of work: when another chat's video or a
        redraw ends meanwhile, its files are not taken for this answer's."""
        with recipes.working() as self.work:
            return self._ask(question, language, backend, on_status)

    def _ask(self, question, language, backend, on_status):
        self.on_status = on_status
        video_tools.STATUS.set(on_status)      # "Scene 2 of 5 ready" while a video is made
        video_tools.REQUEST.set(question)      # a video script follows the student's own words
        last = next((m["text"] for m in reversed(self.transcript) if m["role"] == "model"), "")
        video_tools.LESSON.set(last)           # "make a video of this": the video teaches the tutor's own answer
        video_tools.NEW_PLANS.set(set())       # plans shown in this answer are not made in it
        started = time.time() - 1
        earlier = self._asked()
        if language not in LANGUAGE_NAMES:
            language = reply_check.language_of(question, earlier)
        if re.fullmatch(r"\s*/plans?\s*", question, re.I):     # which topics have a reviewed lesson plan
            import lesson_plans
            return self._direct(question, lesson_plans.plans_text())
        quiz.use_state(self.quiz, question)
        recent = [m["text"] for m in self.transcript if m["role"] == "model"][-2:]
        private = backend in ("local", "lmstudio")      # chosen: nothing the student writes goes online
        direct = quiz.handle(self.quiz, question, recent, language, judge=None if private else self._rewrite)
        if direct:
            return self._direct(question, direct)
        turns = followups.link(earlier, question, self._hints(), last_slide)
        hint, problem, attempts = homework.status(earlier, question)
        if not hint and (direct := slide_problem(turns[-1], language)):
            return self._direct(question, direct)
        if not hint and language == "english" and (wanted := video_request(question)) and \
                (direct := self._direct_video(question, *wanted)):
            return direct
        if hint != self.hint:
            self.hint, self.gemini_stale = hint, True    # Gemini's memory can hold results of the tools
        if hint and not private and (checked := self._check_attempt(question, problem, attempts)):
            return self._direct(question, homework.ATTEMPT_REPLY[language][checked[1]].format(value=checked[0]),
                                "Gemini (two solutions compared by the app)")
        quiz_before = self.quiz["questions"]
        turn, asked, query = plan = plan_search(question, earlier, turns)
        all_arabic = knowledge.needs_english(query) and knowledge.count() > 0 and not asked
        found = [] if all_arabic else find_material(question, plan=plan)
        slides = [m for kind, _, m in found if kind == "REQUESTED SLIDE"]
        context = "\n\n".join(
            f"[{kind}: {m['source']} - {m['location']}]\n{d}" for kind, d, m in found
        )
        note = LANGUAGE_NOTES[language]
        if hint:
            note = homework_note(problem) + " " + note
        elif not quiz.waiting(self.quiz):
            note = HINT_OFF_NOTE + " " + note
            if _TEACHES.search(question) and not wants_video(question):      # (an open quiz: its answers come first)
                note = QUICK_CHECK_NOTE + " " + note
        else:
            note = quiz.HELP_NOTE + " " + note
        if not hint and earlier and _MORE.search(question):
            note = MORE_NOTE + " " + note
        elif not hint and turn.kind == "slide" and re.search(r"explain|summar|اشرح|وضح", question, re.I):
            note = SLIDE_NOTE + " " + note
        if turn.kind in ("vague", "linked", "return") and turn.parent:
            note = f"{followups.link_note(earlier, turns)} {FOLLOW_UP_NOTE} {note}"
        elif earlier:
            note = ONGOING_NOTE + " " + note
        if all_arabic:
            # the materials are in English: Arabic words find nothing, so the tutor
            # searches with English keywords itself (it found 6 of 8 good pieces in tests)
            context = ("(Not searched yet: the message is in Arabic and the course materials are in "
                       "English. Before answering, call search_course_materials with English technical "
                       "keywords for the topic.)")
        elif not found:
            context = ("(No course material matched this question"
                       + (", because no course files have been added yet" if not knowledge.count() else
                          ". If the question uses other words for the topic, try search_course_materials "
                          "with English technical keywords")
                       + ". Otherwise answer from your general Computer Networks or Cryptography knowledge "
                       "and say briefly that this answer is not based on the course materials.)")
        graphs = graph_check.describe([(m["source"], int(m["location"].split()[-1])) for m in
                                       {(m["source"], m["location"]): m for m in slides}.values()])
        if graphs:
            context = graphs + "\n\n" + context
        chat_map = followups.chat_map(earlier, question, turns)
        chat_map = "\n\n" + chat_map if chat_map else ""
        prompt = (f"Course material excerpts:\n{context}{chat_map}{self._chat_facts(turn.linked)}\n\n"
                  f"Student message: {question}\n\n({note})")

        graph_check.expect(self._slides_to_check(turn, turns, earlier, question, slides))
        last_answer = next((m["text"] for m in reversed(self.transcript) if m["role"] == "model"), "")
        drawing_check.expect(question, last_answer, [earlier[n - 1] for n in turn.linked if n <= len(earlier)])
        _media.paths = []                  # start collecting the files the tools make
        _media.plans = []                  # and the video plans (plan step F1)
        _ran.set([])
        tool_choice.start()
        linked = [earlier[n - 1] for n in turn.linked if n <= len(earlier)] if turn.kind != "new" else []
        self.subject = tool_choice.subject([question, *linked, *(t for t, _ in self._linked_tools(turn.linked))])
        must = set() if hint else tool_choice.needed(question, " ".join(linked))

        def again(request):
            # Gemini's chat still has the question; the local model only sees what is sent now
            stateless = model_used.startswith((*ON_THIS_COMPUTER, "Groq"))     # they keep no chat of their own
            return self._answer(f"{prompt}\n\n{request}" if stateless else request, backend)
        try:
            text, names, paths, model_used = self._answer(prompt, backend, slides)
            if tool_choice.asked() and self.subject != "both":
                print("  (the question needs other tools: asking again with all of them)", flush=True)
                self.subject = "both"
                text, more, more_paths, model_used = again(
                    "(The app: all tools are available now. Answer the student's last message completely, "
                    "and do not mention this note.)")
                names, paths = names + more, paths + more_paths
            if not must and not hint and not _ran.get() and reply_check.fake_call(text):
                must = {"draw_sequence_diagram", "draw_topology", "draw_explainer", "animate_explainer"}
            if must and not must & {name for name, _ in _ran.get()} and not must & set(names) \
                    and (reply_check.false_claim(text) or not tool_choice.declined(text)):
                print("  (no tool was called: asking once more)", flush=True)
                self.subject = "both"
                text, more, more_paths, model_used = again(tool_choice.retry_text(must))
                names, paths = names + more, paths + more_paths
            names = [n for n in names if n != "more_tools_needed"]
            self._remember(_ran.get())
            names = list(dict.fromkeys([*names, *(name for name, _ in _ran.get())]))
        finally:
            _ran.set(None)
            made_files, _media.paths = _media.paths, None
            plans, _media.plans = _media.plans or [], None

        all_files = list(made_files) + paths + (new_media_files(started) if self.work.alone else []) + \
            paths_in_text(text)
        # asked for a video but no video was made: show the best matching saved video
        if wants_video(question) and not plans and not any(Path(p).suffix.lower() in VIDEO_TYPES
                                                           for p in all_files):
            earlier = find_existing_video(question)
            if earlier:
                print("  (showing an earlier video:", earlier, ")", flush=True)
                all_files.append(earlier)
        unique_files = list(dict.fromkeys(str(Path(p)) for p in all_files))
        if unique_files:
            print("  (files for the chat:", unique_files, ")", flush=True)

        online, answer = not model_used.startswith(ON_THIS_COMPUTER), text   # (a local answer is never sent out)
        if self.quiz["questions"] is not quiz_before and self.quiz["questions"]:
            text = quiz.question_text(self.quiz, 1, language, start=True)    # the AI can change the options
        else:
            if hint:
                text = self._check_hint(text, question, problem, attempts, language, online)
            text = self._check_language(text, language, online, question)
            if not unique_files and not plans and reply_check.false_claim(text):   # (before clean: it removes fake calls)
                text = reply_check.without_claims(text, language)
            if not names and not _ran.get():
                text = reply_check.without_tool_claims(text)
            text = self._check_facts(text, language, online)
            text = self._check_plain(text, language, online)
            if turn.kind == "slide" and turn.slides and turn.slides[1]:
                text = reply_check.right_slide(text, turn.slides[1])
            text = reply_check.clean(text)
            if language == "arabic" and (plans or any(Path(f).suffix.lower() in VIDEO_TYPES for f in unique_files)) \
                    and VIDEO_IN_ENGLISH not in text:
                text = text.rstrip() + "\n\n" + VIDEO_IN_ENGLISH   # the videos speak only English for now
        if text != answer:
            self.gemini_stale = True             # Gemini must remember what the student saw

        self.transcript.append({"role": "user", "text": question})
        self.transcript.append({"role": "model", "text": text})

        sources = [
            {"kind": k, "source": s, "location": loc}
            for k, s, loc in dict.fromkeys(
                (k, m["source"], m["location"]) for k, d, m in found)
        ]
        return {
            "reply": text,
            "tools": names,
            "sources": sources,
            "media": media_from_paths(unique_files),
            "plans": newest_plans(plans),        # a storyboard card for each
            "model": model_used,
        }