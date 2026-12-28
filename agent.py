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
import calc_steps

os.chdir(app_paths.DATA_DIR)   # always work from the data folder (the repo folder in dev mode)

from types import SimpleNamespace

from google.genai import types

import chapter_lessons
import gemini_client
import gemini_models
import knowledge
import lesson_player
import marked
import native_animations
import new_slides
import own_lessons
import past_exams
import practice
import progress
import paid_ai
import providers
import quiz
import recipes
import reply_check
import settings
import slide_images
import slide_tour
import tool_choice
import topic_pack
import tutor_rules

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

if app_paths.PHONE:                       # a phone makes no video files: lessons and animations play in the app
    VIDEO_TOOLS = []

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

TUTOR_PERSONALITY = tutor_rules.PROMPT          # how the tutor writes: tutor_rules.py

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


def _doing(tool):
    """What the page shows while a tool works."""
    if tool == "search_course_materials":
        return "Looking in your course materials..."
    if tool.startswith(("draw_", "animate_")):
        return "Drawing..."
    if "video" in tool or tool == "redo_scene":
        return "Working on the video..."
    return "Writing the quiz..." if "quiz" in tool else "Calculating..."


def recorded(func):
    """Note every call that worked the moment it ran: when a model fails after its tool
    call and another one finishes the answer, the reply does not show that call."""
    signature = inspect.signature(func)

    @functools.wraps(func)
    def tool(*args, **kwargs):
        cancel.check()                       # the student pressed Stop
        tell = video_tools.STATUS.get()      # the page: "Looking in your slides..."
        if tell and _ran.get() is not None:
            tell(_doing(func.__name__))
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
def _in_chat(func):
    """An animation tool whose animation plays inside the chat (native_animations.py). In the terminal it still makes its video."""
    make = native_animations.IN_CHAT.get(func.__name__, native_animations.show_animation if func.__name__ == "show_animation" else None)
    if make is None:
        return func

    @functools.wraps(func)
    def tool(*args, **kwargs):
        films, given = getattr(_media, "films", None), inspect.signature(func).bind(*args, **kwargs)
        if films is None:
            return func(*args, **kwargs) if make is not native_animations.show_animation else {"error": "This works only in the app window. Use another drawing tool."}
        given.apply_defaults()
        made = make(**{k: v for k, v in given.arguments.items() if k != "name"})
        film = made.pop("film", None)
        if film:
            films.append(film)
            made = {**made, "marker": f"[[animation {len(films)}]]", "note": "The animation is ready and plays inside the chat. Write the marker alone on its own line, where it helps. "
                    "Then explain it in words." + (" " + made["explain"] if "explain" in made else "")}
            made.pop("explain", None)
        return made
    tool.__doc__ = native_animations.described(func.__doc__)
    return tool


_DRAWING = [drawing_check.checked(_in_chat(recipes.remember(f))) for f in DIAGRAM_TOOLS + ANIMATION_TOOLS + EXPLAINER_TOOLS] + [_in_chat(native_animations.show_animation)]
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


def _few_note(names):
    return tool_choice.FEW_NOTE.format(tools=", ".join(sorted(names)) if names else "none for this question")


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
_in_page = False          # the web page shows the answers: animations play inside them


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
    global _in_page
    _in_page = True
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


# "video streaming", "video calls"... are topics of the course, not a request
_VIDEO = (r"\bvideos?\b(?!\s+(?:stream|call|chat|conferenc|server|traffic|file|content|quality|bit|rate|player|game|"
          r"chunk|segment|encod|data|packet|app|cdn|site|service|platform|on[- ]demand|frame))")
_ASKS_VIDEO = re.compile(
    r"\b(?:make|create|generate|produce|show|play|give|want|need|record|do|watch|see|send|get|turn)\b[^.?!\n]{0,60}" + _VIDEO +
    r"|" + _VIDEO + r"\s+(?:about|on|of|for|explain\w*|that|which|please)\b|^\s*" + _VIDEO + r"\s*[:,-]?|فيديو|مقطع", re.I)


_OWN_NUMBERS = re.compile(r"\b(?:window|packets?|bits?|bytes?|mask|size|cost|loss|lost|ssthresh|cwnd|rounds?|key|with)\b[^.?!]{0,20}\d|\d+\s*(?:packets?|bytes|bits|Mbps|kbps|ms)\b", re.I)


# "teach me the whole chapter 3", "explain chapter 4 in detail" (a summary is the AI's work)
_WHOLE_CHAPTER = re.compile(r"\b(?:teach|explain|cover|study|learn|understand|lesson|play|watch|go (?:through|over)|walk (?:me )?through|take me through)\b[^.?!\n]{0,60}\bch(?:apter|ap)?\b\.?"
                            r"|\b(?:whole|entire|full|complete|all of)\b[^.?!\n]{0,30}\bchapter\b|(?:اشرح|علمني|شرح)[^.؟!\n]{0,40}(?:شابتر|تشابتر|الفصل|الوحدة)", re.I)
_WANTS_LESSON = re.compile(r"\b(?:make|create|generate|give|want|need|build|write)\b[^.?!\n]{0,30}\b(?:lesson|animation|animated)\b|(?:اعمل|سوي|بدي)[^.؟!\n]{0,20}(?:درس|أنيميشن)", re.I)
_POINTS_BACK = re.compile(r"\b(?:this|that|it)\b|هاد|هاي|هذا", re.I)
_LONG_VIDEO = re.compile(r"\b(?:detailed|long(?:er)?|full|complete|in[- ]depth|whole)\b[^.?!\n]{0,20}\bvideo", re.I)      # "a detailed video about NAT"
if app_paths.PHONE:                       # only the video maker of the computer makes those: here it is a lesson like any other
    _LONG_VIDEO = re.compile(r"(?!)")


def _no_file(text):
    """The words about a lesson, on the phone without the offer to save it as an MP4."""
    for offer, instead in ((" You can also save it as an MP4.", ""), (", or save everything as one MP4", ""), ("، وبتقدر تحفظه MP4", ""), ("، أو تحفظه كله MP4", "")):
        text = text.replace(offer, instead) if app_paths.PHONE else text
    return text


def wants_video(text):
    """Does the student ask for a video ("make a video about DNS")? Not: "does video streaming use UDP?"."""
    return _ASKS_VIDEO.search(text or "") is not None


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


_MARKS = re.compile(r"\s*\[\[\s*seen\s*:[^\]]*(?:\]\]\s*|\]?$)|[ \t]*\[\[[^\]\n]{0,24}(?:\]\]|\]?$)[ \t]*")            # [[seen: ...]], [[picture 1]], [[right]], also half written


def _joined(history):
    """A chat history in which neighbouring pieces of the tutor's own text are one piece."""
    out = []
    for c in history:
        before = out[-1] if out else None
        plain = c.role == "model" and c.parts and all(p.text is not None and not p.thought and not p.thought_signature for p in c.parts)
        if plain and before is not None and before.role == "model" and before.parts and \
                all(p.text is not None and not p.thought and not p.thought_signature for p in before.parts):
            out[-1] = types.Content(role="model", parts=[types.Part(text="".join(p.text for p in [*before.parts, *c.parts]))])
        elif c.role != "model" or c.parts:
            out.append(c)
    return out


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
    r"(?: (?:about|on|of|for|explaining|to explain|that explains|which explains)| expl\w+)"
    r" (?P<topic>.+?)(?:,? (?:please|thanks|thank you))?\W*", re.I)
_VIDEO_DETAIL = {"quick": "quick", "short": "quick", "normal": "normal", "detailed": "detailed", "full": "full",
                 "long": "full"}


_PRACTICE = re.compile(r"\b(?:quiz|test|examine) me\b|\bpractice (?:questions?|problems?|with me)\b|\b(?:give|make|create|do)\b[^.?!]{0,20}\bquiz\b"
                       r"|امتحني|اختبرني|\bكويز\b", re.I)
_AI_QUIZ = re.compile(r"\bpacket (?:capture|analysis)\b|\bwireshark\b|\bfill[- ]in\b|\bblanks?\b|\bvideo\b", re.I)


def wants_practice(text):
    """"Quiz me on NAT", "give me practice questions about CRC". Special kinds of quizzes are written by the AI (quiz.py)."""
    return bool(_PRACTICE.search(text or "")) and not _AI_QUIZ.search(text)


def how_many(text):
    """The number of questions a student asks for ("quiz me on NAT with 3 questions"), 1 to 20, or 5."""
    words = {w: n for n, w in enumerate("one two three four five six seven eight nine ten".split(), 1)}
    m = re.search(r"\b(\d{1,2}|" + "|".join(words) + r")\s+(?:\w+\s+)?questions?\b|(\d{1,2})\s*(?:أسئلة|اسئلة|سؤال)", text or "", re.I)
    if not m:
        return 5
    n = m.group(1) or m.group(2)
    return min(max(int(n) if n.isdigit() else words[n.lower()], 1), 20)


def video_request(text):
    """(topic, detail or "") when a message only asks for a video of a topic whose lesson plan is
    written (plan_router.scripted), else None: no AI is needed to understand it."""
    m = _VIDEO_REQUEST.fullmatch(text.strip())
    if not m or app_paths.PHONE:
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


# the student has chosen "Homework: full answers" next to the message box
FULL_ANSWERS_NOTE = ("Hint mode is OFF: the student has chosen full answers, also for homework and for exercises from a textbook. Answer directly, say "
                     "the result, and show and explain every step, so that the student can solve the next one alone. Do not mention hint mode, and do "
                     "not refuse because it is homework. Hints that you gave earlier in this chat do not count any more.")


# a request to teach something (a video ends with its own "Pause and think" instead)
_TEACHES = re.compile(r"\b(?:explain|teach me|describe|what(?:'s| is| are)|how (?:do|does|is|are)|difference between"
                      r"|compare)\b|اشرح|شو يعني|ما هو|ما هي|كيف|الفرق", re.I)
QUICK_CHECK_NOTE = ("If you explain a topic now, end with ONE short check question about it, on its own line after "
                    "**Check yourself:**, and make it the last thing you write (no other question or offer after it). The student must REASON with the idea on a new small "
                    "case: never ask for something your answer already says, or that can be read off the question "
                    "itself (never \"how many prefix bits does 10.0.0.0/23 have?\"). Do not give its answer.")


_MORE = re.compile(r"\b(?:explain|tell me|say) (?:it |that |this )?(?:more|further|better)\b|\bmore details?\b"
                   r"|\bin (?:more )?detail\b|\bgo deeper\b|اشرح\w* (?:اكتر|أكثر|اكثر|كمان)|وضح\w* (?:اكتر|أكثر|اكثر)"
                   r"|تفاصيل", re.I)
MORE_NOTE = tutor_rules.SHAPES["more"]
SLIDE_NOTE = ("Explain the whole slide: every part of it, and every row of its table up to the last one, with the "
              "values and the final result. Do not stop with 'and so on'.")


# the student's message may answer the check question of the last answer
GRADE_NOTE = ("Your last answer ended with this check question: \"{question}\" ({answer}) First work out the right answer yourself. If the "
              "student's message is an attempt to answer it, begin your reply with [[right]] or [[wrong]] (the app removes that mark). Right: "
              "say so in one sentence, with the reason, and offer one step further. Wrong or half right: say kindly which step went wrong, "
              "explain only that step, and give one similar small question. If the message is something else, write no mark and answer it.")
_ASKS = re.compile(r"[?؟]|^\W*(?:explain|show|draw|make|give|tell|what|why|how|when|where|who|which|can|could|please|quiz|stop|thanks?|thank you|example|"
                   r"simpler|go deeper|اشرح|شو|ليش|كيف|اعطيني|أعطيني|ارسم|شكرا)\b", re.I)


def own_answer(question, check):
    """What the tutor is told about the right answer: the course's own one, when it asked the lesson's question."""
    words = [set(re.findall(r"[a-z0-9\u0600-\u06ff]+", str(q).lower())) for q in (question, check.get("asked", ""))]
    same = words[1] and len(words[0] & words[1]) >= .6 * len(words[0] | words[1])
    return f"The course's own answer to it, for you: {check['answer']}" if same else "It is your own question, so there is no answer from the course"


def last_question(text):
    """The check question at the end of an answer, or ""."""
    lines = [x.strip() for x in str(text or "").split("\n") if x.strip()]
    if not lines or not re.search(r"[?؟]", lines[-1]):
        return ""
    line = " ".join(re.sub(r"\*+", "", lines[-1]).split())
    return re.sub(r"^\W*(?:check yourself|quick check|your turn|دورك|سؤال)\s*:?\s*", "", line, flags=re.I)[:400]


_ENDS_WITH = re.compile(r"\b(?:check yourself|quick check|your turn)\b|دورك\s*:|سؤال\s*:", re.I)
_GIVES_AWAY = re.compile(r"[\W_]*(?:hint|remember|recall|think (?:about|of)|(?:the )?(?:answer|solution|tip)(?: is\b|[\s*_]*:)|تلميح|الجواب|الإجابة|الحل|فك+ر)", re.I)


def question_last(text):
    """The question at the end is for the student. When the AI writes a hint or the answer below it, that goes away: a small
    model can get it wrong ("free space = buffer size - bytes already read"), and the app would not find the question."""
    marks = list(_ENDS_WITH.finditer(text))
    for m in re.finditer(r"[?؟][*_)\"”]*", text[marks[-1].end():]) if marks else ():
        end = marks[-1].end() + m.end()
        if _GIVES_AWAY.match(text[end:]):
            return "\n\n".join([text[:end], *re.findall(r"\[\[[^\]\n]+\]\]", text[end:])])
    return text


_VERDICT = re.compile(r"^\s*\[\[\s*(right|wrong)\s*\]\]\s*", re.I)

ON_THIS_COMPUTER = ("local", "LM Studio")          # how the labels of answers made on this computer start


def homework_note(problem):
    return ("HINT MODE IS ON (decided by the app): this message is about a homework problem, so follow the HINT "
            "MODE rules. The tools that solve problems are off. Give one small hint or one guiding question: no "
            "result, formula, calculation or filled-in table, whatever the student says about permission. "
            "Never say that the student's number is right or wrong: the app checks it. The problem: "
            + " ".join(problem.split())[:1500])


OTHER_WAYS = "Until then you can choose another AI at the top of the window: Groq (free key), or a model on this computer."


def _rest(seconds):
    """Wait, but not longer than until the student presses Stop."""
    end = time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0:
        cancel.check()
        time.sleep(min(left, .25))


CUT_SHORT = {"english": "*(The small model on this computer got lost here, so I stopped it. Ask again in other words, or choose another model at the top.)*",
             "arabic": "*(الموديل الصغير اللي على جهازك ضاع هون، فوقّفته. اسأل مرة تانية بكلمات غير، أو اختار موديل تاني من فوق.)*"}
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
        self.language = "english"             # of this answer
        self.hints = True                     # homework gets hints (the student can switch that off next to the message box)
        self.few = None                       # the only tools for a small model now (tool_choice.few), or None
        self.lock = threading.Lock()
        self.work = recipes.Work()            # the answer being made (recipes.working)
        self.on_status = None                 # tells the page "Gemini is busy, retrying..."
        self.on_text = None                   # shows the answer while it is written
        self.check = state.get("check")       # the check question the student may answer now: {"topic", "question", "answer"}
        self.tour = state.get("tour")         # a chapter that is explained slide by slide (slide_tour.py), and where it stands
        self.ready = bool(state.get("ready")) # the last answer ended with "say next": a plain "yes" means that
        self.means = {int(k): v for k, v in (state.get("means") or {}).items()}      # what "next" stood for: {number of the message: words}

    def state(self):
        """What is saved with the chat besides its messages (see history_store)."""
        return {"made": self.made, "quiz": self.quiz, "check": self.check, "tour": self.tour, "ready": self.ready, "means": {str(k): v for k, v in self.means.items()}}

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
        """The student's messages so far ("next" as the slide that it stood for)."""
        return [self.means.get(i, text) for i, text in enumerate((m["text"] for m in self.transcript if m["role"] == "user"), 1)]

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

    def _show(self, text):
        """The answer so far, on the page. Never in homework mode: that answer is checked first."""
        if self.on_text and not self.hint:
            self.on_text(_MARKS.sub("", text))

    def _send_live(self, prompt, config):
        """Send a message and show the answer while it is written. Returns what the rest of the app reads
        of a reply: its text and the history with the tool calls."""
        said, before = [], list(self.chat.get_history())       # one text for each round (tools run between them)
        try:
            for chunk in self.chat.send_message_stream(prompt, **({"config": config} if config else {})):
                cancel.check()
                content = chunk.candidates[0].content if chunk.candidates else None
                for part in (content.parts if content else None) or []:
                    if part.function_call:
                        said.append("")
                    elif part.text and not part.thought:
                        if not said:
                            said.append("")
                        said[-1] += part.text
                        self._show("\n\n".join(x.strip() for x in said if x.strip()))
        except BaseException:
            self.chat = make_chat(self.model, before)          # the next model gets the chat without this half answer
            raise
        history = _joined(self.chat.get_history())
        self.chat = make_chat(self.model, history)      # (a stream leaves one entry for each little piece)
        return SimpleNamespace(text=said[-1] if said else "", automatic_function_calling_history=history)

    def send(self, prompt):
        cancel.check()
        reply = self._send(prompt)
        cancel.check()
        return reply

    def _send(self, prompt):
        """Send with the best model that works now (see gemini_models.ask). If every model is gone, look for new ones."""
        def call(model):
            if model != self.model:                        # switch, keeping the chat so far
                self.chat = make_chat(model, self.chat.get_history())
                self.model = model
                graph_check.new_model()
            try:
                config = HINT_CONFIG if self.hint else SUBJECT_CONFIGS.get(self.subject)
                try:
                    return self._send_once(prompt, config)
                except KeyError as e:
                    # The AI called a tool that was not sent this time (one from earlier in the chat, for example). This is
                    # nothing that Google or another model could help with: the same question again, with every tool.
                    if not config or e.args[:1] and e.args[0] not in TOOL_MAP:
                        raise
                    if self.hint:                          # (the calculators are off: they would give the result away)
                        print(f"  (hint mode: the AI called {e.args[0]}: the student gets a safe hint)", flush=True)
                        return SimpleNamespace(text=homework.SAFE_HINT[self.language], automatic_function_calling_history=self.chat.get_history())
                    print(f"  (the AI called {e.args[0]}, which was not sent: asking again with all tools)", flush=True)
                    self._show("")
                    self.subject = "both"
                    return self._send_once(prompt, None)
            except Exception:
                self._show("")                         # half an answer of a model that failed
                raise

        def ask_all():
            return gemini_models.ask(call, say=self._status, stop=lambda e: gemini_client.is_bad_key(e) or gemini_client.is_offline(e), sleep=_rest)[0]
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
            if getattr(e, "code", None) == 429 and (limit := gemini_models.trouble()):
                raise RuntimeError(f"{limit} {OTHER_WAYS}") from e
            if not gemini_client.is_busy(e) and getattr(e, "code", None) is None:
                raise RuntimeError(f"The app could not use Gemini's answer ({type(e).__name__}: {str(e)[:80]}). Please send the message again.") from e
            raise RuntimeError("Gemini is busy or not answering right now. "
                               "Please try again in a minute.") from e
        self._status("")
        return reply

    def _send_once(self, prompt, config):
        """One message to the model of this chat: shown while it is written, when the page wants that."""
        if self.on_text and not self.hint and hasattr(self.chat, "send_message_stream"):
            return self._send_live(prompt, config)
        return self.chat.send_message(prompt, config=config) if config else self.chat.send_message(prompt)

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
    def _tools_now(self):
        """{name: tool} for a model that gets fewer tools than Gemini."""
        if self.few is not None:
            return {**{name: TOOL_MAP[name] for name in sorted(self.few) if name in TOOL_MAP}, "more_tools_needed": tool_choice.more_tools_needed}
        if self.subject in ("networks", "crypto"):
            return {f.__name__: f for f in subject_tools(self.subject, list(TOOL_MAP.values()))}
        return TOOL_MAP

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
        if self.hint:
            tools = {f.__name__: f for f in HINT_TOOLS}
        else:
            tools = self._tools_now()                           # fewer tools: less to read for a small computer
            if self.few is not None:
                messages.insert(1, {"role": "system", "content": _few_note(self.few)})
        names, paths = [], []
        label = f"LM Studio: {model}" if studio else f"local: {model}"
        self.gemini_stale = True                 # Gemini's memory misses this turn
        for _ in range(LOCAL_ROUNDS):
            cancel.check()
            room = {} if studio else {"num_ctx": local_ai.room(model, messages, tools.values()),
                                      "num_predict": local_ai.HINT_MOST if self.hint else local_ai.ANSWER_MOST}
            try:
                if studio:
                    response = lmstudio.chat(model, messages, list(tools.values()))
                    self.cut = response.cut
                else:
                    response = self._local_live(ollama.chat(model=model, messages=messages, tools=list(tools.values()),
                                                            keep_alive=LOCAL_KEEP_ALIVE, options=room, stream=True, **think_args))
            except ollama.ResponseError as e:
                if not think_args or "think" not in str(e).lower():
                    raise
                think_args = {}                  # this model does not take a thinking setting
                response = self._local_live(ollama.chat(model=model, messages=messages, tools=list(tools.values()),
                                                        keep_alive=LOCAL_KEEP_ALIVE, options=room, stream=True))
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

    def _local_live(self, stream):
        """Ollama's answer in pieces: shown while it comes, and returned as one message. When the model goes in circles, it is
        stopped, and the student gets what it said until then."""
        import ollama
        import local_ai
        text, calls, looked = "", [], 0
        self.cut = False
        for piece in stream:
            cancel.check()
            text += piece.message.content or ""
            calls += piece.message.tool_calls or []
            if getattr(piece, "done_reason", None) == "length":
                self.cut = True                      # (the longest answer: local_ai.ANSWER_MOST)
            if len(text) > looked + 200:
                looked = len(text)
                if (short := local_ai.in_circles(text)) is not None:
                    text, self.cut = short, True
                    print("  (the local model went in circles: stopped)", flush=True)
                    getattr(stream, "close", lambda: None)()          # (Ollama stops writing, too)
                    break
            if piece.message.content:
                self._show(text)
        return SimpleNamespace(message=ollama.Message(role="assistant", content=text, tool_calls=calls or None))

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
        else:
            tools = self._tools_now()                           # fewer tools: a smaller request
            if self.few is not None:
                messages.insert(1, {"role": "system", "content": _few_note(self.few)})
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
            self._status(f"Asking Groq ({name})...")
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

    # ---- ChatGPT and Claude: paid, only when the student picks them (see paid_ai.py) ----
    def _ask_paid(self, who, prompt):
        from ollama._utils import convert_function_to_tool
        history = [{"role": "user" if m["role"] == "user" else "assistant", "content": m["text"]} for m in self.transcript[-12:]]
        history.append({"role": "user", "content": prompt})
        system = TUTOR_PERSONALITY
        if self.hint:
            tools = {f.__name__: f for f in HINT_TOOLS}
        else:
            tools = self._tools_now()
            if self.few is not None:
                system += "\n\n" + _few_note(self.few)
        functions = []
        for f in tools.values():
            try:
                functions.append(convert_function_to_tool(f).model_dump(exclude_none=True)["function"])
            except Exception:
                pass
        names, paths = [], []

        def run(tool, arguments):
            try:
                args = json.loads(arguments or "{}")
                result = tools[tool](**args) if tool in tools else {"error": f"There is no tool called {tool}."}
            except Exception as e:
                args, result = {}, {"error": str(e)}
            names.append(tool)
            if not _find_values(result, "error"):
                self._remember([(tool, args)])
            paths.extend(_find_values(result, "saved_to"))
            return json.dumps(result, default=str)[:6000]

        self.gemini_stale = True                 # Gemini's memory misses this turn
        label = paid_ai.PAID[who]["label"]
        self._status(f"Asking {label}...")
        try:
            text = paid_ai.ask(who, system, history, functions, run)
        finally:
            self._status("")
        return text, list(dict.fromkeys(names)), paths, f"{label} · {paid_ai.model(who)}"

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
        if backend in paid_ai.PAID:              # no backup and no switching: a wrong key must be seen
            return self._ask_paid(backend, prompt)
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
    def _rewrite(self, instruction):
        """One short request without tools or history, on at most two models and without
        waiting. None when it fails."""
        cancel.check()
        models = gemini_models.ready(light=True)               # (small jobs leave the strong models alone: they have 20 requests a day)
        for model in ([m for m in models if "lite" in m] or models)[:2]:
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

    def _go_through(self, question, earlier, language):
        """A chapter, one slide at a time (slide_tour.py): the slide to explain now, or a finished answer, or None when the
        message wants something else."""
        want, waiting = slide_tour.wanted(question, self.tour, self.ready), self.ready
        which = slide_tour.starts(question, earlier) if want is None else None
        self.ready = False
        if want is None and which is None:
            return None
        if which == "":
            lists = "\n\n".join(f"**{title}**\n" + "\n".join(f"- {name}" for c, _, name in sorted(chapter_lessons.names()) if c == course) for course, title in chapter_lessons.course_map.COURSES.items())
            return self._direct(question, ("أي شابتر بتقصد؟ اكتب مثلا **اشرح شابتر 3**." if language == "arabic" else "Which chapter do you mean? Write for example **explain chapter 3**.") + "\n\n" + lists, "RouSanGPT app")
        if want == "stop":
            step = slide_tour.move(self.tour, None)
            self.tour["on"] = False
            return {**self._direct(question, slide_tour.stopped(self.tour, language), "RouSanGPT app"), "tour": slide_tour.card(self.tour, step)}
        if which:
            tour = slide_tour.begin(which)
            if tour is None:
                self.ready = waiting
                return None
            self.tour = tour
        step = slide_tour.move(self.tour, None if which or want == "resume" else want)
        if step is None:
            step = slide_tour.move(self.tour, None)
            self.tour["on"] = False
            return {**self._direct(question, slide_tour.goodbye(self.tour, {**step, "next": None}, language), "RouSanGPT app"), "tour": slide_tour.card(self.tour, step)}
        step["first"] = bool(which)
        if self.tour["file"]:
            return step
        text, pictures, ask = slide_tour.part(step)                        # the course guide needs no AI
        text = (slide_tour.hello(self.tour, step, language) + "\n\n" if which else "") + text + "\n\n" + slide_tour.goodbye(self.tour, step, language)
        answer = self._direct(question, text, "RouSanGPT course guide")
        self.means[len(self._asked())] = f"Explain {step['title']} ({slide_tour.course_map.by_id(step['topic'])['title']})."
        self.check = {"topic": step["topic"], "question": ask["question"], "answer": ask["answer"], "asked": ask["question"]} if ask else None
        self.ready = True
        progress.note(step["topic"], "read") if step["last"] else None
        return {**answer, "pictures": pictures, "tour": slide_tour.card(self.tour, step), **self._whole_as_video(step)}

    def _whole_as_video(self, step):
        """The first answer about a chapter also offers it as one long lesson."""
        found = chapter_lessons.card(self.tour["course"], self.tour["chapter"]) if step["first"] and self.tour["course"] else None
        return {"lesson": found} if found else {}

    def _exam_topics(self, question, language):
        """"What is important for the exam?": what the past exams really asked. None without past exams."""
        import course_map
        named = course_map.chapter_asked(question)
        said = course_map.named(question)
        which = named if isinstance(named, tuple) else (said[0] if said else None, None)
        own = which[0] is None and any(r["exam"] not in past_exams.KNOWN for r in past_exams.table())      # no course is named: the exams of the student come first
        top = past_exams.ranking(*which, own=own)
        if not top:
            return None
        exams, ar = [e for e in past_exams.exams_of(which[0]) if not own or e not in past_exams.KNOWN], language == "arabic"
        every, mine = len(exams), [e for e in exams if e not in past_exams.KNOWN]
        rows = "\n".join(f"| {e['title']} | {exams} | {times} |" for e, exams, times in top[:10])
        text = (f"⭐ هاد اللي سألوا عنه بـ {every} امتحانات سابقة، الأكثر تكرارا أولا:\n\n| الموضوع | امتحانات | أسئلة |\n|---|---|---|\n{rows}\n\nهاي بس الامتحانات اللي بعرفها ({'، '.join(exams)})، والامتحان الجاي ممكن يسأل عن إشي ثاني." if ar else
                f"⭐ This is what {every} past exam{'s' if every != 1 else ''} asked, the most frequent first:\n\n| Topic | Exams | Questions |\n|---|---|---|\n{rows}\n\n"
                f"I know {'only the exam that you added' if every == 1 and mine else 'only the exams that you added' if len(mine) == every else 'these exams: ' + ', '.join(exams)}. "
                "The next one can ask something else, so don't leave out the rest." + ("" if mine else " Add your own past exams under Materials, and I count them, too."))
        return self._direct(question, text, "RouSanGPT app")

    def _exam_question(self, question, kept, language, backend, on_status, level):
        """The student brings a question from an exam: it is kept, and then answered like every other one."""
        text, exam = kept
        past_exams.add_question(text, exam)
        row = next((r for r in reversed(past_exams.table()) if r["text"] == " ".join(text.split())[:2000]), None)
        about = past_exams.about(row["topic"], *(row["slides"][0][0], [row["slides"][0][1]]) if row and row["slides"] else (None, ()), language=language) if row and (row["topic"] or row["slides"]) else None
        note = "⭐ حفظت السؤال مع الامتحانات السابقة." if language == "arabic" else "⭐ I keep this with your past exams."
        if row and row["slides"]:
            note += (" موجود بـ " if language == "arabic" else " It belongs to ") + (" و " if language == "arabic" else " and ").join(f"**{f}, {'slide' if f.lower().endswith(('.pptx', '.ppt')) else 'page'} {n}**" for f, n in row["slides"][:2]) + "."
        if about:
            note += " " + about["say"].replace("⭐ ", "")
        try:
            answer = self._ask(text, language, backend, on_status, level)
        except RuntimeError as e:                               # no AI just now: the question is kept anyway
            return self._direct(question, f"{note}\n\n{e}", "RouSanGPT app")
        for m in reversed(self.transcript):
            if m["role"] == "model":
                m["text"] = note + "\n\n" + m["text"]
                break
        return {**answer, "reply": note + "\n\n" + answer["reply"]}

    def _direct_lesson(self, question, topic, language):
        """A live lesson (lesson_player.py) for "make a video about ...": it plays at once."""
        lesson = lesson_player.card(topic)
        more = {"english": " For a longer video made from your slides, ask for a **detailed** video.",
                "arabic": " وإذا بدك فيديو أطول من السلايدات، اطلب **detailed** video."} if lesson["short"] and not app_paths.PHONE else {}
        text = {"english": "🎬 Here is the lesson about **{t}** (about {m} min). Press **Play the lesson**: it starts right away and "
                           "stops once to ask you something. You can also save it as an MP4.",
                "arabic": "🎬 هاي شرح **{t}** (حوالي {m} دقائق). اكبس **Play the lesson**: ببلش عطول وبوقف مرة يسألك سؤال. "
                          "الصوت بالإنجليزي، وبتقدر تحفظه MP4."}
        said = _no_file(text.get(language, text["english"]).format(t=lesson["title"], m=lesson["minutes"])) + more.get(language, more.get("english", ""))
        answer = self._direct(question, said, "RouSanGPT app")
        return {**answer, "lesson": lesson}

    def _direct_chapter(self, question, which, language):
        """A whole chapter as one long lesson (chapter_lessons.py): "make a video about chapter 3"."""
        if not which:
            chapters = sorted(chapter_lessons.names())
            text = {"english": "Which chapter do you mean? Write for example **a video about chapter 3**.", "arabic": "أي شابتر بتقصد؟ اكتب مثلا **a video about chapter 3**."}
            lists = "\n\n".join(f"**{title}**\n" + (f"- The whole lab, or one of its {sum(c == course for c, _, _ in chapters)} chapters" if course in chapter_lessons.course_map.LABS else
                                                          "\n".join(f"- {name}" for c, _, name in chapters if c == course)) for course, title in chapter_lessons.course_map.COURSES.items())
            return self._direct(question, text.get(language, text["english"]) + "\n\n" + lists, "RouSanGPT app")
        lesson, topics = chapter_lessons.card(*which), [t["title"] for t in chapter_lessons.course_guide.topics() if chapter_lessons.course_map.inside(t, *which)]
        text = {"english": "🎬 Here is the whole chapter as one lesson: **{t}** (about {m} min). It goes through all {n} topics in detail, and asks you something after each one.\n\n"
                           "Press **Play the chapter**. You can stop whenever you like: next time it goes on from there. You can also jump to a topic, or save everything as one MP4.",
                "arabic": "🎬 هاي الشابتر كامل كدرس واحد: **{t}** (حوالي {m} دقيقة). بمر على كل المواضيع ({n}) بالتفصيل، وبسألك سؤال بعد كل موضوع.\n\n"
                          "اكبس **Play the chapter**. بتقدر توقف بأي وقت وبكمل من نفس المكان، أو تنط لموضوع معين، أو تحفظه كله MP4. الصوت بالإنجليزي."}
        said = _no_file(text.get(language, text["english"]).format(t=lesson["title"], m=lesson["minutes"], n=len(topics)))
        if lesson["lab"]:
            said = said.replace("the whole chapter", "the whole lab").replace("Play the chapter", "Play the lab").replace("هاي الشابتر كامل", "هاي اللاب كامل")
        said += "\n\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(topics, 1))
        return {**self._direct(question, said, "RouSanGPT app"), "lesson": lesson}

    def _homework(self, earlier, text):
        """homework.status, when the student wants hints for homework."""
        return homework.status(earlier, text) if self.hints else (False, "", [])

    def _off_note(self):
        return HINT_OFF_NOTE if self.hints else FULL_ANSWERS_NOTE

    def _about_marked(self, mark, question, language, backend, level):
        """The answer about words that the student has marked in an earlier answer, or in the course guide (marked.py). It stays
        with these words. A homework problem still gets only a hint, and an open check question stays open."""
        earlier, private = self._asked(), backend in ("local", "lmstudio", "groq")
        at, around = marked.place(mark, self.transcript)
        before = next((m["text"] for m in reversed(self.transcript[:at or 0]) if m["role"] == "user"), "") if at is not None else ""
        hint, problem, _ = self._homework(earlier, marked.meaning(mark))
        most = 1 if private else 2
        lesson = topic_pack.for_question(mark.source or mark.words, (), False, most) or topic_pack.for_question(before or marked.meaning(mark), earlier[-1:], False, most)
        found = [] if lesson else find_material(f"{mark.words} {mark.wish if mark.kind == 'question' else ''}")[:3]
        context = "\n\n".join([lesson.text] if lesson else [f"[{kind}: {m['source']} - {m['location']}]\n{d}" for kind, d, m in found if kind != "HOMEWORK QUESTIONS"])
        note = f"{marked.note(mark, around)} {tutor_rules.LEVELS.get(level, '')} {LANGUAGE_NOTES[language]}"
        if hint:
            note = homework_note(problem) + " " + note
        _media.paths, _media.plans, _media.films = [], [], [] if _in_page else None
        _ran.set([])
        tool_choice.start()
        self.subject = tool_choice.subject([mark.words, mark.wish, before])
        try:
            text, names, paths, model_used = self._answer(
                f"Course material excerpts:\n{context or '(none)'}\n\nThe student marked: \"{mark.words}\"\nStudent message: {mark.wish}\n\n({note})", backend, [])
            self._remember(_ran.get())
            names = list(dict.fromkeys([*(n for n in names if n != "more_tools_needed"), *(name for name, _ in _ran.get())]))
        finally:
            _ran.set(None)
            made, _media.paths = _media.paths or [], None
            _media.plans = None
            films, _media.films = _media.films or [], None
        files, online, answer = list(dict.fromkeys(str(Path(p)) for p in [*made, *paths])), not model_used.startswith(ON_THIS_COMPUTER), text
        if verdict := _VERDICT.match(text):
            text = text[verdict.end():]
        text = self._check_language(text, language, online, mark.wish)
        if not names:
            text = reply_check.without_tool_claims(text)
        text = reply_check.clean(self._check_facts(text, language, online))
        text, pictures = topic_pack.place(text, lesson, "")
        text, pictures = topic_pack.place_films(text, pictures, films, None)
        self.gemini_stale = self.gemini_stale or text != answer
        self.means[len(self._asked()) + 1] = marked.meaning(mark)
        self.transcript += [{"role": "user", "text": question}, {"role": "model", "text": text}]
        now = slide_tour.move(self.tour, None) if self.tour and self.tour["on"] else None
        return {"reply": text, **({"tour": {**slide_tour.card(self.tour, now), "show": False}} if now else {}), "tools": names,
                "sources": [{"kind": k, "source": s, "location": loc} for k, s, loc in dict.fromkeys((k, m["source"], m["location"]) for k, d, m in found)],
                "media": media_from_paths(files), "plans": [], "lesson": None, "pictures": pictures, "graded": "", "make": "",
                "topic": {"id": lesson.topic, "title": lesson.title, "practice": lesson.topic in practice.topics()} if lesson else None, "model": model_used}

    def _own_lesson(self, question, earlier, language, backend):
        """Plan B: a lesson about something the guide does not have, made on request (own_lessons.py). None when the
        request is not for that. A LessonError goes on to the written answer."""
        if _LONG_VIDEO.search(question):                       # the video maker's work
            return None
        about = own_lessons.subject(question)
        if not about and _POINTS_BACK.search(question) and earlier and not topic_pack.find(earlier[-1]):      # "a video about this"
            about = own_lessons.subject(earlier[-1])
        if not about or topic_pack.find(about):
            return None
        material = "\n\n".join(d for kind, d, _ in find_material(about)[:3] if kind != "HOMEWORK QUESTIONS")
        lesson = own_lessons.make(about, self._status, backend, material)
        self._status("")
        text = {"english": "🎬 The course guide has no lesson about **{t}**, so I made one for you (about {m} min). Press **Play the lesson**.\n\n"
                           "The AI wrote it, and nobody has checked it. So compare it with your book. You find it again in the course guide, under **Your own lessons**.",
                "arabic": "🎬 ما في درس جاهز عن **{t}**، فعملتلك واحد (حوالي {m} دقائق). اكبس **Play the lesson**.\n\n"
                          "_الـ AI كتبه وما حدا راجعه، فقارنه بالكتاب._ بتلاقيه مرة ثانية بدليل المادة تحت **Your own lessons**. الصوت بالإنجليزي."}
        answer = self._direct(question, text.get(language, text["english"]).format(t=lesson["title"], m=lesson["minutes"]), "RouSanGPT app + AI")
        return {**answer, "lesson": lesson, "made_lesson": True}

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

    def _live_topic(self, question):
        """The topic of a live lesson that a request names, or None. "A detailed video" is the video maker's work,
        when the topic has no long lesson."""
        entry = topic_pack.find(question)
        lesson = entry and (lesson_player.written if _LONG_VIDEO.search(question) else lesson_player.load)(entry["id"])
        return entry["id"] if lesson else None

    def _slide_now(self, step):
        """The slide of the tour as a found piece: its text, and where its picture is."""
        place = "page" if self.tour["file"].lower().endswith(".pdf") else "slide"
        return "REQUESTED SLIDE", step["text"] or "(No text is stored for this slide: it is a picture. Use the attached picture; without one, say that you cannot see it.)", {"source": self.tour["file"], "location": f"{place} {step['n']}"}

    def _direct_practice(self, question, entry, language):
        """"Quiz me on NAT": the course's own questions (practice.py). They are exact, know the typical
        mistakes and need no AI."""
        text = {"english": "📝 Here {are} about **{t}**. Press **Start**. If something is wrong, I tell you which mistake it was, and "
                           "you get the same idea again with new numbers.",
                "arabic": "📝 هاي {n} أسئلة عن **{t}**. اكبس **Start**. إذا غلطت بحكيلك شو الغلط بالزبط، وبرجعلك نفس الفكرة بأرقام جديدة."}
        n = how_many(question)
        answer = self._direct(question, text.get(language, text["english"]).format(t=entry["title"], n=n, are=f"are {n} questions" if n > 1 else "is a question"),
                              "RouSanGPT app")
        return {**answer, "practice": {"topic": entry["id"], "title": entry["title"], "count": n}}

    def _answers_check(self, question, turn):
        """The check question that this message may answer, or None."""
        if not self.check or turn.kind == "slide" or len(question) > 400 or _ASKS.search(question):
            return None
        return self.check

    def ask(self, question, language="auto", backend="auto", on_status=None, level="normal", on_text=None, hints=True):
        """The answer to a message (see _ask), as one piece of work: when another chat's video or a
        redraw ends meanwhile, its files are not taken for this answer's.
        level: "new", "normal" or "exam" (tutor_rules.LEVELS). on_text(text): the answer so far, again and again.
        hints: homework gets hints, not solutions."""
        self.on_text, self.hints = on_text, hints
        try:
            with recipes.working() as self.work:
                return self._ask(question, language, backend, on_status, level)
        finally:
            self.on_text = None

    def _ask(self, question, language, backend, on_status, level="normal"):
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
        self.language = language
        if re.fullmatch(r"\s*/plans?\s*", question, re.I):     # which topics have a reviewed lesson plan
            import lesson_plans
            return self._direct(question, lesson_plans.plans_text())
        if mark := marked.split(question):                       # words that he has marked, and a question about them
            return self._about_marked(mark, question, language, backend, level)
        quiz.use_state(self.quiz, question)
        recent = [m["text"] for m in self.transcript if m["role"] == "model"][-2:]
        private = backend in ("local", "lmstudio")      # chosen: nothing the student writes goes online
        direct = quiz.handle(self.quiz, question, recent, language, judge=None if private else self._rewrite)
        if direct:
            return self._direct(question, direct)
        turns = followups.link(earlier, question, self._hints(), last_slide)
        hint, problem, attempts = self._homework(earlier, question)
        if not hint and (kept := past_exams.from_message(question)) and kept[0] != question:
            return self._exam_question(question, kept, language, backend, on_status, level)
        if not hint and past_exams.asks_what(question) and (direct := self._exam_topics(question, language)):
            return direct
        step = self._go_through(question, earlier, language) if not hint else None
        if step and "reply" in step:
            return step
        if step:                                               # one slide of the chapter: the AI explains it
            turns = [*turns[:-1], followups.Turn(kind="slide", slides=(self.tour["chapter"], [step["n"]]))]
        if not hint and not step and (direct := slide_problem(turns[-1], language)):
            return self._direct(question, direct)
        if not hint and not step and (wants_video(question) or _WHOLE_CHAPTER.search(question)) and (which := chapter_lessons.asked(question, earlier)) is not None:
            return self._direct_chapter(question, which, language)
        if not hint and wants_video(question) and not _OWN_NUMBERS.search(question) and (topic := self._live_topic(question)):
            return self._direct_lesson(question, topic, language)
        if not hint and (wants_video(question) or _WANTS_LESSON.search(question)) and not _OWN_NUMBERS.search(question):
            try:
                if made := self._own_lesson(question, earlier, language, backend):
                    return made
            except own_lessons.NotOurSubject:
                text = {"english": "I only make lessons about networks and security. Try for example **a video about QUIC**, **Tor** or **Bluetooth**.",
                        "arabic": "بعمل دروس بس عن الشبكات والأمن. جرّب مثلا **a video about QUIC** أو **Tor** أو **Bluetooth**."}
                return self._direct(question, text.get(language, text["english"]), "RouSanGPT app")
            except own_lessons.LessonError as e:
                self._status("")
                print(f"  (own lesson: {e} The student gets the written answer.)", flush=True)
                answer = self._ask(f"Explain {own_lessons.subject(question) or 'this'}", language, backend, on_status, level)
                why = {"english": f"{e} So here is the written explanation.", "arabic": "ما زبط الدرس هالمرة، فهاي الشرح مكتوب."}
                return {**answer, "reply": why.get(language, why["english"]) + "\n\n" + answer["reply"]}
        if not hint and wants_practice(question) and (entry := topic_pack.find(question)) and entry["id"] in practice.topics():
            return self._direct_practice(question, entry, language)
        if not hint and language == "english" and (wanted := video_request(question)) and \
                (direct := self._direct_video(question, *wanted)):
            return direct
        if hint != self.hint:
            self.hint, self.gemini_stale = hint, True    # Gemini's memory can hold results of the tools
        if hint and not private and (checked := self._check_attempt(question, problem, attempts)):
            return self._direct(question, homework.ATTEMPT_REPLY[language][checked[1]].format(value=checked[0]),
                                "Gemini (two solutions compared by the app)")
        quiz_before = self.quiz["questions"]
        if step:
            turn, all_arabic = turns[-1], False
            found = [self._slide_now(step)]
        else:
            turn, asked, query = plan = plan_search(question, earlier, turns)
            all_arabic = knowledge.needs_english(query) and knowledge.count() > 0 and not asked
            found = [] if all_arabic else find_material(question, plan=plan)
            now = slide_tour.move(self.tour, None) if self.tour and self.tour["on"] else None
            if now and self.tour["file"] and (turn.kind in ("vague", "linked") or turn.slides and turn.slides[1] == [now["n"]]):      # a question about the slide of the tour
                found, all_arabic = [self._slide_now(now), *(f for f in found if f[0] != "REQUESTED SLIDE")], False
        # the course's own lesson about this topic comes first, then fewer pieces of the search
        shape, waiting = "slide" if step else tutor_rules.kind(question), quiz.waiting(self.quiz)
        checking = None if hint or waiting or step else self._answers_check(question, turn)
        linked = [earlier[n - 1] for n in turn.linked if n <= len(earlier)] if turn.kind != "new" else []
        lesson = slide_tour.lesson(self.tour, step) if step else None
        if not hint and not waiting and not step:
            about = linked if turn.kind in ("vague", "linked", "return") or shape not in ("other", "yes") else ()
            small = backend in ("local", "lmstudio", "groq")          # their memory is short
            lesson = topic_pack.for_question(question, about, shape == "compare", topic_pack.MOST // 2 if small else topic_pack.MOST)
        if lesson and not step:
            all_arabic, room = False, {"LECTURE SLIDES": 3, "HOMEWORK QUESTIONS": 1, "BOOK/OTHER": 1}
            kept = []
            for piece in found:
                if room.setdefault(piece[0], 99) > 0:
                    room[piece[0]] -= 1
                    kept.append(piece)
            found = kept
        slides = [m for kind, _, m in found if kind == "REQUESTED SLIDE"]
        context = "\n\n".join(
            f"[{kind}: {m['source']} - {m['location']}]\n{d}" for kind, d, m in found
        )
        note = LANGUAGE_NOTES[language]
        exam = past_exams.about(lesson.topic if lesson else None, self.tour["file"], step["same"], language) if step else None
        if step:
            place = "page" if self.tour["file"].lower().endswith(".pdf") else "slide"
            seen = "The slides before it were: " + "; ".join(f"{s['n']} {s['title']}" for s in step["before"]) + ". Do not explain them again." if step["before"] else ""
            asked_there = slide_tour.SAYS_EXAM.format(questions="\n".join(f"   - {i['where']}: {i['text'][:500]}" for i in exam["items"][:3])) if exam and exam["here"] else ""
            note = slide_tour.NOTE.format(place=f"{place} {step['n']} of {self.tour['title']}", title=step["title"], where=f"{place} {step['n']}", example="from this slide, or slide 11", exam=asked_there, before=seen) + " " + \
                self._off_note() + " " + tutor_rules.LEVELS.get(level, "") + " " + note
        elif hint:
            note = homework_note(problem) + " " + note
        elif not waiting:
            note = self._off_note() + " " + note
            if (_TEACHES.search(question) or shape in tutor_rules.TEACHING) and not wants_video(question) and not checking:
                note = QUICK_CHECK_NOTE + " " + note            # (an open quiz: its answers come first)
            if tutor_rules.LEVELS.get(level):
                note = tutor_rules.LEVELS[level] + " " + note
        else:
            note = quiz.HELP_NOTE + " " + note
        if step:
            pass
        elif checking:
            note = GRADE_NOTE.format(question=checking["question"], answer=own_answer(checking["question"], checking)) + " " + note
        elif not hint and earlier and _MORE.search(question):
            note = MORE_NOTE + " " + note
        elif not hint and turn.kind == "slide":
            if re.search(r"explain|summar|اشرح|وضح", question, re.I):
                note = SLIDE_NOTE + " " + note
        elif not hint and not waiting and not wants_video(question) and (shape != "more" or earlier):
            note = f"{tutor_rules.shape(shape)} {note}".strip()
        if slides:
            note = tutor_rules.SLIDE_PICTURE + " " + note
        if step:
            pass
        elif turn.kind in ("vague", "linked", "return") and turn.parent:
            note = f"{followups.link_note(earlier, turns)} {FOLLOW_UP_NOTE} {note}"
        elif earlier:
            note = ONGOING_NOTE + " " + note
        if all_arabic:
            # the materials are in English: Arabic words find nothing, so the tutor
            # searches with English keywords itself (it found 6 of 8 good pieces in tests)
            context = ("(Not searched yet: the message is in Arabic and the course materials are in "
                       "English. Before answering, call search_course_materials with English technical "
                       "keywords for the topic.)")
        elif not found and not lesson:
            context = ("(No course material matched this question"
                       + (", because no course files have been added yet" if not knowledge.count() else
                          ". If the question uses other words for the topic, try search_course_materials "
                          "with English technical keywords")
                       + ". Otherwise answer from your general knowledge of networks and security "
                       "and say briefly that this answer is not based on the course materials.)")
        graphs = graph_check.describe([(m["source"], int(m["location"].split()[-1])) for m in
                                       {(m["source"], m["location"]): m for m in slides}.values()])
        if graphs:
            context = graphs + "\n\n" + context
        if lesson:
            context = lesson.text + ("\n\n" + context if context else "")
        worked_out = [] if hint or waiting or step else tool_choice.calculated(question)     # exact, before the AI is asked
        if worked_out:
            context = tool_choice.as_text(worked_out) + "\n\n" + context
        chat_map = followups.chat_map(earlier, question, turns)
        chat_map = "\n\n" + chat_map if chat_map else ""
        prompt = (f"Course material excerpts:\n{context}{chat_map}{self._chat_facts(turn.linked)}\n\n"
                  f"Student message: {question}\n\n({note}{' ' + tool_choice.STEPS_NOTE if worked_out else ''})")

        graph_check.expect([(self.tour["file"], step["n"])] if step else self._slides_to_check(turn, turns, earlier, question, slides))
        last_answer = next((m["text"] for m in reversed(self.transcript) if m["role"] == "model"), "")
        drawing_check.expect(step["title"] if step else question, "" if step else last_answer, [earlier[n - 1] for n in turn.linked if n <= len(earlier)])
        _media.paths = []                  # start collecting the files the tools make
        _media.plans = []                  # and the video plans (plan step F1)
        _media.films = [] if _in_page else None      # and the animations that play inside the answer
        _ran.set([])
        tool_choice.start()
        self.subject = tool_choice.subject([step["title"] + " " + step["text"][:300] if step else question, *linked, *(t for t, _ in self._linked_tools(turn.linked))])
        must = set() if hint or step else tool_choice.needed(question, " ".join(linked))
        shows_itself = bool(must & tool_choice.MAKES_PICTURES)
        if must & {name for name, _, _ in worked_out} and not shows_itself:
            must = set()                         # the calculator has already run
        self.few = None if hint or step or waiting else tool_choice.few(question, shape, worked_out, must)

        def again(request):
            # Gemini's chat still has the question; the local model only sees what is sent now
            stateless = model_used.startswith((*ON_THIS_COMPUTER, "Groq", "ChatGPT", "Claude"))     # they keep no chat of their own
            return self._answer(f"{prompt}\n\n{request}" if stateless else request, backend)
        worked_steps = ""
        try:
            self.cut = False
            text, names, paths, model_used = self._answer(prompt, backend, slides)
            if tool_choice.asked() and self.subject != "both":
                print("  (the question needs other tools: asking again with all of them)", flush=True)
                self.subject, self.few = "both", None
                text, more, more_paths, model_used = again(
                    "(The app: all tools are available now. Answer the student's last message completely, "
                    "and do not mention this note.)")
                names, paths = names + more, paths + more_paths
            if not must and not hint and not _ran.get() and reply_check.fake_call(text):
                must, self.few = {"draw_sequence_diagram", "draw_topology", "draw_explainer", "animate_explainer"}, None
            if must and not must & {name for name, _ in _ran.get()} and not must & set(names) \
                    and (reply_check.false_claim(text) or not tool_choice.declined(text)):
                print("  (no tool was called: asking once more)", flush=True)
                if not (model_used.startswith(ON_THIS_COMPUTER) and self.subject != "both"
                        and must & {f.__name__ for f in subject_tools(self.subject, list(TOOL_MAP.values()))}):
                    self.subject = "both"        # (a local model keeps its smaller request: all tools need twice the memory)
                text, more, more_paths, model_used = again(tool_choice.retry_text(must))
                names, paths = names + more, paths + more_paths
            if step:                                 # is everything from the slide in it?
                shows, self.on_text = self.on_text, None       # (the page keeps the explanation while the rest is written)
                try:
                    text = slide_tour.nothing_lost(text, step, None if model_used.startswith(ON_THIS_COMPUTER) else lambda request: again(request)[0], language)
                finally:
                    self.on_text = shows
            if self.cut and not hint:                # (a hint is checked and written again anyway)
                text = text.rstrip() + "\n\n" + CUT_SHORT[language]
            names = list(dict.fromkeys([name for name, _, _ in worked_out] + [n for n in names if n != "more_tools_needed"]))
            self._remember(_ran.get())
            names = list(dict.fromkeys([*names, *(name for name, _ in _ran.get())]))
            if not hint and not step and not waiting and not shows_itself:     # the exact steps, also when the AI has called the calculator itself
                known = calc_steps.read(question)
                known += [(name, name.replace("_", " "), inputs) for name, inputs in _ran.get()
                          if name not in {n for n, _, _ in known} and calc_steps.from_question(inputs, question)]
                worked_steps = calc_steps.blocks(known, language)
        finally:
            _ran.set(None)
            made_files, _media.paths = _media.paths, None
            plans, _media.plans = _media.plans or [], None
            films, _media.films = _media.films or [], None

        all_files = list(made_files) + paths + (new_media_files(started) if self.work.alone else []) + \
            paths_in_text(text)
        unique_files = list(dict.fromkeys(str(Path(p)) for p in all_files))
        if unique_files:
            print("  (files for the chat:", unique_files, ")", flush=True)

        online, answer = not model_used.startswith(ON_THIS_COMPUTER), text   # (a local answer is never sent out)
        verdict, graded, pictures = None, "", []
        if self.quiz["questions"] is not quiz_before and self.quiz["questions"]:
            text = quiz.question_text(self.quiz, 1, language, start=True)    # the AI can change the options
        else:
            if hint:
                text = self._check_hint(text, question, problem, attempts, language, online)
            if verdict := _VERDICT.match(text):              # the answer to a check question
                text = text[verdict.end():]
            text = self._check_language(text, language, online, question)
            if not unique_files and not plans and not films and not (lesson and "[[picture" in text) and \
                    reply_check.false_claim(text):             # (before clean: it removes fake calls)
                text = reply_check.without_claims(text, language)
            if not names and not _ran.get():
                text = reply_check.without_tool_claims(text)
            text = self._check_facts(text, language, online)
            if turn.kind == "slide" and turn.slides and turn.slides[1]:
                text = reply_check.right_slide(text, turn.slides[1])
            text = reply_check.clean(text)
            if not hint:
                text = question_last(text)
            text, pictures = topic_pack.place(text, lesson, "" if unique_files or plans or films or checking
                                               else "draw" if not hint and tool_choice.plain_drawing(question) else shape)
            text, pictures = topic_pack.place_films(text, pictures, films, lesson.best if step and lesson and not unique_files else None)
            text = calc_steps.under(text, worked_steps)
            if checking and verdict:
                graded = verdict[1].lower()
                if checking["topic"]:
                    progress.note(checking["topic"], graded)
            if language == "arabic" and (plans or any(Path(f).suffix.lower() in VIDEO_TYPES for f in unique_files)) \
                    and VIDEO_IN_ENGLISH not in text:
                text = text.rstrip() + "\n\n" + VIDEO_IN_ENGLISH   # the videos speak only English for now
        asked_now = last_question(text) if (step or lesson and lesson.check) and not hint else ""
        if step:                                 # what the app adds: the past exams, and "say next"
            self.tour["shown"] += [[p["topic"], p["index"]] for p in pictures if "topic" in p]
            self.means[len(self._asked()) + 1] = f"Explain chapter {self.tour['chapter']} slide {step['n']} ({step['title']})." if self.tour["chapter"] else f"Explain {step['title']}."
            at = text.rfind("**Your turn") if exam else -1         # the exams stand under "For the exam", before the question
            text = f"{text[:at]}{exam['say']}\n\n{text[at:]}" if at > 0 else f"{text}\n\n{exam['say']}" if exam else text
            text = "\n\n".join(x for x in (slide_tour.hello(self.tour, step, language) if step["first"] else "", text, slide_tour.goodbye(self.tour, step, language)) if x)
            self.ready = True
        elif self.tour and self.tour["on"] and graded == "right" and (now := slide_tour.move(self.tour, None)):
            text, self.ready = f"{text}\n\n{slide_tour.goodbye(self.tour, now, language)}", True
        if text != answer:
            self.gemini_stale = True             # Gemini must remember what the student saw

        self.transcript.append({"role": "user", "text": question})
        self.transcript.append({"role": "model", "text": text})
        teaches = bool(lesson) and shape in (*tutor_rules.TEACHING, "confused", "simpler")
        self.check = {"topic": lesson.topic if lesson else "", "question": asked_now, "answer": lesson.check.get("answer", "") if lesson else "", "asked": lesson.check.get("question", "") if lesson else ""} if asked_now else None
        if teaches:
            progress.note(lesson.topic, "read")

        sources = [
            {"kind": k, "source": s, "location": loc}
            for k, s, loc in dict.fromkeys(
                (k, m["source"], m["location"]) for k, d, m in found)
        ]
        now = slide_tour.move(self.tour, None) if self.tour and self.tour["on"] else None
        return {
            "reply": text,
            **({"tour": {**slide_tour.card(self.tour, now), "show": bool(step)}} if now else {}),
            **({"exam": True} if step and exam else {}),            # past exams asked about this slide (stickers.py)
            "tools": names,
            "sources": sources,
            "media": media_from_paths(unique_files),
            "plans": newest_plans(plans),        # a storyboard card for each
            "lesson": lesson_player.card(own) if step and self.tour["file"] and (own := new_slides.made_for(self.tour["file"], step["same"])) else lesson_player.card(lesson.topic) if lesson and teaches and not plans else self._whole_as_video(step).get("lesson") if step else None,
            "pictures": pictures,                # [[picture 1]] in the text: animations and figures of the lesson
            "topic": {"id": lesson.topic, "title": lesson.title, "practice": lesson.topic in practice.topics()}
            if lesson and (teaches or checking) else None,
            "graded": graded,                    # "right" or "wrong" when the message answered a check question
            "make": own_lessons.subject(question) if not lesson and not now and shape in tutor_rules.TEACHING and not hint and not plans else "",      # a lesson could be made about it
            "model": model_used,
        }