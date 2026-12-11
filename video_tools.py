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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from google.genai import types
from PIL import Image, ImageChops, ImageDraw, ImageFont
from pydantic import BaseModel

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
import settings
import slide_images
import tts
import video_beats
import video_cards
import video_fx
import video_check
import visual_kit
from quiz import _course_excerpts   # finds course material (slides and books only)

client = gemini_client.LazyClient(timeout_ms=90000)   # uses the key from Settings or .env
VOICES = ["en-US-AvaMultilingualNeural", "en-US-AriaNeural"]   # tried in this order
VOICE_RATE = "-5%"     # a little slower, like a teacher; try "-10%" for slower
W, H = 1280, 720

# Where progress messages go while a video is made ("Scene 2 of 5 ready"). The chat sets
# it for the tools Gemini calls (agent.py), so the page shows how far the video is.
STATUS = contextvars.ContextVar("video_status", default=None)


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


class StoryboardDraft(BaseModel):
    video_title: str
    scenes: list[SceneDraft]
    think_question: str                # plan E2: "Pause and think" at the end
    think_answer: str


class Storyboard(BaseModel):
    video_title: str
    scenes: list[Scene]
    think_question: str = ""           # "" (and in scripts from before): no question card
    think_answer: str = ""


def course_slides(topic, limit=6):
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


def _slides_text(slides):
    if not slides:
        return '- "course_slide": not available for this topic (never use it).'
    listed = "\n".join(f'    slide_file "{name}", slide_number {n}: {words}' for name, n, words in slides)
    return f"""- "course_slide": a real slide of the student's own lecture, shown in the video.
  Students recognise their slides, so when one of the slides below is a figure or
  a table about a scene, show it in that scene (at most one per video, never the
  first or the last scene) and let the narration walk through it. slide_file and
  slide_number must be one of these:
{listed}
  slide_zoom is [] for the whole slide, or [left, top, right, bottom] as fractions
  of the slide from 0 to 1 to show one part, for example [0.5, 0.2, 1, 0.9]."""


def _script_rules(topic):
    """The rules of a video script (also used when the student changes a plan)."""
    slides = _slides_text(course_slides(topic))
    return f"""Rules:
- The first scene is a friendly introduction, the last scene is a short summary.
- Each scene has: a title (at most 6 words), 2 to 4 bullet points (at most 8 words
  each), and a narration of 35 to 60 words.
- Write the narration the way a warm, enthusiastic teacher talks to a class, not
  the way a textbook is written:
  * short sentences, mostly under 15 words
  * use contractions (it's, we'll, that's) and talk to the student ("you", "let's")
  * add a simple everyday comparison where it helps
  * once in a while ask a question and then answer it
  * vary how sentences start; never start two sentences the same way
  * use commas and full stops to create natural pauses
- Do not just read the bullets aloud; explain them.
- No markdown, no symbols, no emojis, no bullet characters, no brackets.
- Spell out an acronym the first time it appears, for example "Transmission
  Control Protocol, or TCP".
- think_question: one short question (at most 15 words) about the video's main idea,
  that the student can answer after watching it; it is asked at the end, followed
  by a 3-2-1 countdown. think_answer: its answer, in one or two short sentences (at
  most 30 words), with the same rules as the narration.

Pictures: in the scenes where a picture explains better than bullets (about half
of the scenes, never the first or the last), choose a diagram_type. Prefer an
ANIMATION when movement is the point (use at most two animations per video). Use a
DIFFERENT picture in each scene: never the same type and kind twice in one video.
For a scene with a picture, the narration must refer to it ("look at...", "watch
how..."), and any numbers in the narration must be the ones of that picture's inputs.
Fill ONLY the fields of the type you choose; leave all other fields empty
([] or "" or 0).
- "explainer" (still picture) or "anim_explainer" (built step by step): the figures
  of the lecture slides, with every number calculated for you. explainer_kind is
  one of the kinds below; explainer_inputs are its inputs as text, or [] for the
  slides' own example. This is the BEST choice whenever a kind matches the topic,
  and the ONLY choice for calculations, algorithms with numbers and ciphers: never
  draw a calculation or a cipher as a "sequence" of messages.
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


def write_storyboard(topic, num_scenes):
    context = _course_excerpts(topic)
    prompt = f"""You write short educational video scripts for university students of
Computer Networks and of Cryptography and Network Security.
Topic: {topic}
Number of scenes: {num_scenes}

Use ONLY facts supported by these course excerpts:
{context}

{_script_rules(topic)}"""
    draft = _ask_json(prompt, StoryboardDraft, "video script")
    return Storyboard.model_validate(draft.model_dump()) if draft and draft.scenes else None


def _ask_json(prompt, schema, what):
    """Gemini's answer as a schema object, trying the models in order. None if all fail."""
    for model in gemini_models.order():
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
            return schema.model_validate_json(response.text)
        except Exception as e:
            gemini_models.failed(model, e)
            print(f"  ({what}: {model} failed: {str(e)[:70]})")
            time.sleep(2)
    return None


class FixedScenes(BaseModel):
    scenes: list[SceneDraft]


FIX_PROMPT = """You wrote this video script about "{topic}", but some scenes have problems.
Rewrite ONLY the scenes listed below, following the same rules as before (35 to 60
words of warm, spoken narration; the narration refers to the picture; fill only the
fields of the chosen diagram_type). Fix every problem listed; if a picture cannot be
fixed, choose another diagram_type that is not used by any other scene, or "none".

Use ONLY facts supported by these course excerpts:
{context}

THE WHOLE SCRIPT (JSON):
{script}

PROBLEMS:
{problems}

Answer with the fixed scenes only, in the order of the scene numbers: {numbers}."""


class SceneBeats(BaseModel):
    number: int
    beats: list[Beat]


class BeatsAnswer(BaseModel):
    scenes: list[SceneBeats]


def add_beats(topic, board, on_status=None):
    """Plan step C2: one Gemini call writes every scene's narration again as beats, one
    sentence per step of its picture. A scene whose beats do not fit keeps its narration
    (and is made as before)."""
    _say(on_status, "Timing the pictures to the words...")
    try:
        answer = _ask_json(video_beats.beats_prompt(topic, board.scenes), BeatsAnswer, "video beats")
    except Exception as e:
        print(f"  (video beats failed: {str(e)[:70]})")
        answer = None
    if not answer:
        return board
    by_number = {sb.number: sb.beats for sb in answer.scenes}
    scenes, kept = [], 0
    for i, scene in enumerate(board.scenes, start=1):
        beats = video_beats.clean_beats(scene, by_number.get(i))
        if beats:
            kept += 1
            scene = scene.model_copy(update={"beats": beats,
                                             "narration": " ".join(b.sentence for b in beats)})
        scenes.append(scene)
    print(f"  (beats used in {kept} of {len(scenes)} scenes)", flush=True)
    return board.model_copy(update={"scenes": scenes})


def check_and_fix(topic, board, on_status=None):
    """Plan step A2: check the storyboard; ask Gemini once to fix the scenes with
    problems; whatever is still wrong is made safe (the picture becomes bullets, a
    known mistake is left out). Never fails: returns a storyboard that can be made."""
    problems = video_check.check_storyboard(board)
    if not problems:
        return board
    numbers = sorted({i for i, _, _ in problems})
    print("  (script problems:\n" + video_check.as_text(problems) + ")", flush=True)
    _say(on_status, "Checking the script...")
    try:
        fixed = _ask_json(FIX_PROMPT.format(
            topic=topic, context=_course_excerpts(topic), script=board.model_dump_json(indent=1),
            problems=video_check.as_text(problems), numbers=", ".join(map(str, numbers))),
            FixedScenes, "fixing the video script")
    except Exception as e:
        print(f"  (fixing the video script failed: {str(e)[:70]})")
        fixed = None
    if fixed and len(fixed.scenes) == len(numbers):
        scenes = list(board.scenes)
        for i, scene in zip(numbers, fixed.scenes):
            scenes[i - 1] = Scene.model_validate(scene.model_dump())
        board = board.model_copy(update={"scenes": scenes})
        problems = video_check.check_storyboard(board)
    if problems:
        print("  (still wrong, made safe:\n" + video_check.as_text(problems) + ")", flush=True)
        board = video_check.make_safe(board, problems)
    return board


# ---------- 2. The voice ----------

def text_to_speech(text, out_path):
    """Speak the text into an MP3. Returns when each word is said: [(word, start_s, end_s)]."""
    words = []
    tts.synthesize(text, out_path, VOICES, rate=VOICE_RATE, words=words)
    return words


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
            result = diagram_tools.draw_sequence_diagram(
                scene.title, scene.sequence_participants, scene.sequence_messages, name)
        elif scene.diagram_type == "packet_header" and scene.header_fields:
            result = diagram_tools.draw_packet_header(scene.title, scene.header_fields, name)
        elif scene.diagram_type in ("topology", "flowchart") and scene.topology_dot.strip():
            result = diagram_tools.draw_topology(scene.topology_dot, name)
        elif scene.diagram_type == "explainer" and scene.explainer_kind.strip():
            result = explainers.draw_explainer(scene.explainer_kind, scene.explainer_inputs, name)
        elif scene.diagram_type == "course_slide":
            result = course_slide_png(scene, name)
        else:
            return None
        if "error" in result:
            print(f"    (diagram skipped: {result['error'][:80]})")
            return None
        if anchors is not None:
            anchors.update(result.get("anchors") or {})
        return result.get("saved_to")
    except Exception as e:
        print(f"    (diagram skipped: {str(e)[:80]})")
        return None
    finally:
        diagram_tools._open_image = original


def course_slide_png(scene, name):
    """The lecture slide of a "course_slide" scene, or only a part of it, saved as a
    PNG (plan step E1). If it cannot be drawn the scene shows its bullets."""
    png = slide_images.slide_png(scene.slide_file, scene.slide_number,
                                 on_convert=lambda: _say(STATUS.get(), "Getting a lecture slide ready..."))
    if not png:
        return {"error": f"no picture of {scene.slide_file}, slide {scene.slide_number}"}
    img = Image.open(io.BytesIO(png)).convert("RGB")
    zoom = video_check.zoom_box(scene.slide_zoom)
    if zoom:
        w, h = img.size
        img = img.crop((int(zoom[0] * w), int(zoom[1] * h), int(zoom[2] * w), int(zoom[3] * h)))
    out = Path("diagrams") / f"{name}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return {"saved_to": str(out)}


def make_scene_animation(scene):
    """For an animated scene, returns (drawing_function, natural_length_in_seconds,
    step_times or None).
    Returns None if the scene is not animated or the animation could not be built."""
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


def _draw_slide_classic(title, bullets, number, total, out_path, diagram_png=None, shown=None):
    dots_look = "classic"
    layout = {}
    img = Image.new("RGB", (W, H), "#0f172a")
    d = ImageDraw.Draw(img)
    regular = animation_tools.font_path()
    f_small = ImageFont.truetype(regular, 22)

    d.rectangle([0, 0, W, 12], fill="#38bdf8")
    y = 60 if diagram_png else 70
    top = y
    lines = textwrap.wrap(title, width=34 if diagram_png else 30)[:2]
    for line in lines:
        rich.draw(d, (80, y), line, 46 if diagram_png else 54, "white", True, "la")   # math as math
        y += 58 if diagram_png else 66
    layout["title"] = (70, top - 6, _title_right(lines, animation_tools.font(46 if diagram_png else 54, True)), y)

    if diagram_png:
        # a big white card with the diagram inside
        d.rounded_rectangle([80, 190, _right(), 190 + _room()], radius=18, fill="white")
        pic = Image.open(diagram_png).convert("RGB")
        scale = min((_right() - 110) / pic.width, (_room() - 30) / pic.height, 1.5)
        pic = pic.resize((max(1, int(pic.width * scale)), max(1, int(pic.height * scale))),
                         Image.Resampling.LANCZOS)
        at = (80 + (_right() - 80 - pic.width) // 2, 190 + (_room() - pic.height) // 2)
        img.paste(pic, at)
        layout["picture"] = (at[0], at[1], at[0] + pic.width, at[1] + pic.height)
        layout["picture_scale"] = scale
    else:
        y += 30
        recap = video_cards.is_recap(number, total, bullets, diagram_png)
        for k, bullet in enumerate(bullets[:5]):
            top = y
            visible = shown is None or (k < shown if isinstance(shown, int) else k in shown)
            if recap:                            # plan E2: a checklist, ticked as it is said
                video_cards.check_box(d, 92, y + 21, visible, "classic")
            elif visible:
                d.ellipse([80, y + 14, 94, y + 28], fill="#38bdf8")
            right = 1210
            for line in textwrap.wrap(bullet, width=46)[:2]:
                if visible or recap:
                    rich.draw(d, (115, y + 21), line, 36, "#e2e8f0", False, "lm")
                right = 125 + d.textlength(line, font=animation_tools.font(36)) if recap else right
                y += 48
            layout[f"bullet {k + 1}"] = (70, top + 2, min(1210, int(right)), y + 2)
            y += 18

    d.text((80, H - 50), "RouSanGPT", font=f_small, fill="#94a3b8")
    # progress dots (plan E2), at the top when the mascot stands in the bottom-right corner
    video_cards.progress_dots(d, number, total, W - 80, 52 if mascot.enabled() else H - 38, dots_look)
    if out_path:
        img.save(out_path)
    return img, layout


def _title_right(lines, font):
    """Where the title's text ends (its box for pointers: a ring around the title, not
    around the whole top of the slide), never past the progress dots."""
    width = max((font.getlength(line) for line in lines), default=200)
    return int(min(_right() - 60, 80 + width + 14))


def _room():
    """How tall the picture area is (from y = 190): it ends above two lines of captions."""
    return 425 if settings.captions() else 465


def _right():
    """The right edge of a slide's card: room for the mascot in the corner when it is on."""
    return 1060 if mascot.enabled() else 1200


def draw_slide(title, bullets, number, total, out_path, diagram_png=None, shown=None):
    """A slide in the look chosen in Settings (Minimal, Classic, Frutiger Aero, Cybercore or Y2K).
    shown: how many bullets are shown, or the set of their numbers from 0 (None: all). Saved to out_path when it is given.
    Returns (picture, layout): layout has the box of the title, of each bullet
    ("bullet 1"...) and of the picture, in pixels."""
    look = settings.look()
    if look == "classic":
        return _draw_slide_classic(title, bullets, number, total, out_path, diagram_png, shown)
    return _draw_slide_styled(title, bullets, number, total, out_path, diagram_png, look, shown)


def _draw_slide_styled(title, bullets, number, total, out_path, diagram_png=None, look="aero", shown=None):
    """A slide in the Minimal, Aero, Cybercore or Y2K look: the look's background, a panel
    behind the bullets (or a card around the picture), its bullets and title effect."""
    dots_look = look
    img = looks.background(look, False).copy()
    if diagram_png:
        img = looks.panel(img, [80, 190, _right(), 190 + _room()], look, card=True)
    elif bullets:
        img = looks.panel(img, [60, 215, _right() + 20, 640], look)
    d = ImageDraw.Draw(img)
    regular = animation_tools.font_path()
    f_small = ImageFont.truetype(regular, 22)

    looks.title(d, "", look, False)                     # the look's top bar
    layout = {}
    y = 60 if diagram_png else 70
    top = y
    size = (42 if diagram_png else 50) if look == "cybercore" else (46 if diagram_png else 54)
    lines = textwrap.wrap(title, width=34 if diagram_png else 30)[:2]
    title_font = animation_tools.mono_font if look == "cybercore" else animation_tools.font
    for line in lines:                                                      # never upper case (math)
        looks.title_text(d, (80, y), line, size, look, False, title_font)
        y += 58 if diagram_png else 66
    layout["title"] = (70, top - 6, _title_right(lines, title_font(size, True)), y)

    if diagram_png:
        pic = Image.open(diagram_png).convert("RGB")
        scale = min((_right() - 110) / pic.width, (_room() - 30) / pic.height, 1.5)
        pic = pic.resize((max(1, int(pic.width * scale)), max(1, int(pic.height * scale))),
                         Image.Resampling.LANCZOS)
        at = (80 + (_right() - 80 - pic.width) // 2, 190 + (_room() - pic.height) // 2)
        img.paste(pic, at)
        layout["picture"] = (at[0], at[1], at[0] + pic.width, at[1] + pic.height)
        layout["picture_scale"] = scale
    else:
        y = max(y + 30, 245)
        recap = video_cards.is_recap(number, total, bullets, diagram_png)
        for k, bullet in enumerate(bullets[:5]):
            top = y
            visible = shown is None or (k < shown if isinstance(shown, int) else k in shown)
            if recap:                            # plan E2: a checklist, ticked as it is said
                video_cards.check_box(d, 106, y + 21, visible, look)
            elif visible:
                looks.bullet(d, 106, y + 21, look)
            right = 1210
            for line in textwrap.wrap(bullet, width=46)[:2]:
                if visible or recap:
                    rich.draw(d, (135, y + 21), line, 36, looks.slide_text_color(look), anchor="lm")
                right = 145 + d.textlength(line, font=animation_tools.font(36)) if recap else right
                y += 48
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
            words = json.loads(timing_file.read_text(encoding="utf-8")).get("words") or []
            timed = scene_frames(scene, i, total, animation, diagram_png, times, seconds,
                                 words=words, diagram_anchors=diagram_anchors, pointer_source=source)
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
                 diagram_anchors=None, pointer_source=None):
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
        pairs = video_beats.step_anchors(beats, times, step_times)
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

        def base(t):
            return frame_fn(at(t)), 1.0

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
    slide_zoom = not animation and not light

    def zoom_at(t):
        return 1 + ZOOM * min(1.0, t / max(duration, 0.1)) if slide_zoom else 1.0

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
                source = pointer_source(t, box) if pointer_source else None
                img = video_fx.pointer(img, style, box, since, alpha, source, label=name, light=light)
        return img
    return frame, duration, pointing


def _zoom_box(box, z):
    """A box of the slide after the slow zoom z (around the middle of the frame)."""
    if box is None:
        return None
    if z == 1.0:
        return box
    cx, cy = W / 2, H / 2
    x1, y1, x2, y2 = box
    return (cx + (x1 - cx) * z, cy + (y1 - cy) * z, cx + (x2 - cx) * z, cy + (y2 - cy) * z)


def _overlay_items(scene, times, words, duration):
    """What is drawn over the picture, and when: emphasis, pointers and motion paths
    (plans C3 and C4), from the beats."""
    items, previous = [], None
    beats = scene.beats
    for k, beat in enumerate(beats):
        start, said = times[k][1], times[k][2]
        nxt = times[k + 1][1] if k + 1 < len(beats) else duration
        target = beat.point_at
        if not target and 0 <= beat.step and scene.diagram_type == "none":
            target = f"bullet {beat.step + 1}"
        if not target:
            continue
        if beat.effect in video_beats.EMPHASIS and beat.effect != "count_up":
            items.append({"kind": "emphasis", "effect": beat.effect, "target": target, "start": start,
                          "end": max(nxt - 0.1, start + video_fx.EFFECT)})
        if beat.effect == "motion_path":
            items.append({"kind": "motion", "effect": "", "target": target, "from": previous or "",
                          "start": start, "end": start + 1.0})
        if beat.point_at:
            when = video_beats.word_time(scene.narration, words, k, beat.on_word) if beat.on_word else None
            when = start if when is None else when
            items.append({"kind": "pointer", "effect": beat.effect, "target": target, "start": when,
                          "end": max(said + 0.3, when + 1.0)})
            previous = target
    return items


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
    boxes = {name: box for name, box in layout.items() if name != "picture_scale"}
    recap = video_cards.is_recap(i, total, scene.bullets, diagram_png)
    for k in range(0 if recap else len(bullets)):  # each bullet's own box: the pixels it adds
        tight = ImageChops.difference(picture(set(range(len(bullets))) - {k}), first).getbbox()
        if tight:
            boxes[f"bullet {k + 1}"] = (tight[0] - 6, tight[1] - 4, tight[2] + 6, tight[3] + 4)
    if diagram_png and "picture" in layout:
        x0, y0 = layout["picture"][:2]
        sc = layout["picture_scale"]
        for name, (a, b, c, d) in (diagram_anchors or {}).items():
            boxes.setdefault(name, (x0 + a * sc, y0 + b * sc, x0 + c * sc, y0 + d * sc))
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
CACHE_VERSION = 8          # raise it when scenes are drawn differently: old clips are not used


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
    """Delete the kept clips that were not used for `days` days."""
    old = time.time() - days * 86400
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
                animation = make_scene_animation(scene)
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
        front = []
        if extras:
            front, back = _extra_clips(extras, len(scenes), tmp, on_status)
            clips = [c for c, _ in front] + clips + [c for c, _ in back]
            captions = [cap for _, cap in front] + captions + [cap for _, cap in back]
        _say(on_status, "Joining the scenes...")
        starts = join_clips(clips, out_file, tmp, captions if settings.captions() else None) or []
        scene_starts = [round(t, 2) for t in starts[len(front):len(front) + len(scenes)]]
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
    """The script next to the video, with where each scene starts (for the scene buttons)."""
    data = board.model_dump()
    data["scene_starts"] = (rendered or {}).get("scene_starts") or []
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


def _question_clip(question, answer, look, tmp, on_status=None):
    """The "Pause and think" card with its voice: the question, a 3-2-1 countdown, the
    answer. Kept in the scene cache like a scene."""
    key = hashlib.sha256(json.dumps(["think", CACHE_VERSION, question, answer, look, VOICES, VOICE_RATE,
                                     settings.video_quality(), mascot.enabled()]).encode()).hexdigest()[:24]
    clip = tmp / "question.mp4"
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
        asked, told = tmp / "q.mp3", tmp / "a.mp3"
        text_to_speech("Pause and think. " + question, asked)
        text_to_speech("Here's the answer. " + answer, told)
        question_end = _audio_seconds(asked) + 0.3
        answer_start = question_end + video_cards.COUNTDOWN
        answer_len = _audio_seconds(told)
        duration = answer_start + answer_len + 0.8
        voice = tmp / "think.m4a"
        _ffmpeg(["-i", str(asked), "-i", str(told), "-filter_complex",
                 f"[0:a]aresample=44100,aformat=channel_layouts=mono,apad=whole_dur={answer_start:.3f}[q];"
                 f"[1:a]aresample=44100,aformat=channel_layouts=mono,apad=pad_dur=0.8[a];"
                 "[q][a]concat=n=2:v=0:a=1[o]", "-map", "[o]", "-c:a", "aac", str(voice)])
        silent = tmp / "question_v.mp4"
        overlay = _card_overlay("m_question", duration, voice,
                                lambda t: "thinking" if t < answer_start else "happy", tmp)
        animation_tools.render_video(video_cards.think_frames(question, answer, question_end, look), duration,
                                     silent, overlay)
        _with_voice(silent, voice, clip)
        timing = [question_end, answer_start, answer_start + answer_len + 0.3]
        clip.with_suffix(".timing.json").write_text(json.dumps({"card": timing}), encoding="utf-8")
        _keep_clip(key, clip)
    question_end, answer_start, answer_end = timing
    return clip, [("Pause and think. " + question, 0.0, question_end),
                  ("Here's the answer. " + answer, answer_start, answer_end)]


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
    sentences = video_beats.split_sentences(scene.narration)
    if times and len(times) == len(sentences):
        out = []
        for k, (text, start, end) in enumerate(times):
            nxt = times[k + 1][1] if k + 1 < len(times) else end + 0.6
            out.append((text, start, max(end + 0.2, min(nxt, end + 1.0))))
        return out
    seconds = max(1.0, binaries.media_seconds(clip, default=1.0) - PAUSE)
    counts = [max(1, video_check.words(s)) for s in sentences]
    out, t = [], 0.0
    for text, n in zip(sentences, counts):
        span = seconds * n / sum(counts)
        out.append((text, t, t + span))
        t += span
    return out


def _srt_time(seconds):
    ms = int(round(max(0.0, seconds) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def _for_libass(text):
    """Caption text as libass shows it as written: it reads {...} as style codes and \\n,
    \\N, \\h as line breaks and spaces (a word joiner after a backslash stops that)."""
    return text.replace("\\", "\\\u2060").replace("{", "\\{").replace("}", "\\}")


def _write_srt(captions, starts, tmp, name="captions.srt"):
    """The captions of every clip, shifted to where each clip starts in the video: `name`
    as written (kept next to the video) and `name` with burn_ in front, for ffmpeg."""
    lines, burn, n = [], [], 0
    for clip_captions, offset in zip(captions, starts):
        for text, start, end in clip_captions or []:
            n += 1
            when = f"{_srt_time(offset + start)} --> {_srt_time(offset + end)}"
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
    if srt:                                         # captions burnt in (a file name: no Windows path)
        parts.append(f"[{last}]subtitles=burn_{srt}:fontsdir=fonts:force_style='{CAPTION_STYLE}'[vcap]")
        last = "vcap"
    inputs = [arg for name in names for arg in ("-i", name)]
    return [*inputs, "-filter_complex", ";".join(parts), "-map", f"[{last}]", "-map", "[aout]",
            *_x264(), "-c:a", "aac", "-ar", "44100", "-ac", "2", str(out_file)]


def _concat(clips, out_file, tmp, srt=None):
    """The clips one after the other, without transitions."""
    list_file = Path(tmp) / "list.txt"
    # names only: the clips are next to the list (Windows paths would need escaping)
    list_file.write_text("".join(f"file '{Path(c).name}'\n" for c in clips), encoding="utf-8")
    captions = ["-vf", f"subtitles=burn_{srt}:fontsdir=fonts:force_style='{CAPTION_STYLE}'"] if srt else []
    _ffmpeg(["-f", "concat", "-safe", "0", "-i", list_file.name, *captions,
             *_x264(), "-c:a", "aac", "-ar", "44100", "-ac", "2", str(out_file)], cwd=tmp)


_BLANK_SCENE = {name: ([] if "list" in str(f.annotation) else 0 if f.annotation is int else "")
                for name, f in Scene.model_fields.items()}


def _extras(board):
    return {"title": board.video_title, "question": board.think_question, "answer": board.think_answer}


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


def create_video(topic: str, num_scenes: int = 5) -> dict:
    """Create a short narrated educational video (an MP4 file) about a Computer
    Networks or Cryptography topic, based on the course materials. Scenes can be
    bullet slides, the slides' figures with calculated numbers (step tables, timing
    diagrams, charts, cipher pictures, still or built step by step), flowcharts,
    message exchanges, packet headers, network layouts, the lecture's own slides or
    animations, with a spoken explanation in English. topic: for example 'TCP
    three-way handshake', 'Go-Back-N', 'the Miller-Rabin test' or 'the Playfair
    cipher'. num_scenes: from 3 to 8 (default 5).
    When the student's settings ask for it (the default), this returns a PLAN
    (video_plan, with a draft_id) instead of a video: tell the student in one or two
    sentences what the video will show and ask "Shall I make it, or would you like
    to change something?". Then call make_video_from_plan(draft_id) when they agree,
    or change_video_plan(draft_id, request) when they want a change.
    Otherwise it makes the video at once (two to four minutes); it is saved in the
    'videos' folder and opened for the student."""
    if settings.ask_before_video():
        return plan_video(topic, num_scenes)
    return make_video(topic, num_scenes, on_status=STATUS.get())


def make_video(topic, num_scenes=5, on_status=None):
    """create_video without a plan to approve, with on_status(message) told how far it is."""
    board = _new_board(topic, num_scenes, on_status)
    if board is None:
        return {"error": "Could not write the video script right now. Please try again."}
    return _make_from_board(topic, board, on_status)


def _new_board(topic, num_scenes, on_status=None):
    """A checked script (without beats yet), or None."""
    num_scenes = max(3, min(int(num_scenes), 8))
    _say(on_status, "Writing the script...")
    board = write_storyboard(topic, num_scenes)
    if board is None:
        return None
    board = board.model_copy(update={"scenes": board.scenes[:num_scenes]})
    board = check_and_fix(topic, board, on_status)
    return video_check.safe_question(board)


def _make_from_board(topic, board, on_status=None):
    """Time the pictures to the words, make the MP4 and keep its script next to it."""
    board = add_beats(topic, board, on_status)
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
        "message": "Video created and opened for the student.",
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
    _draft_file(draft_id).write_text(json.dumps({"topic": topic, "board": board.model_dump()}, indent=1),
                                     encoding="utf-8")
    return draft_id


def latest_draft():
    """The id of the newest plan, or None."""
    drafts = sorted(_drafts().glob("*.json"), key=lambda f: f.stat().st_mtime)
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


def plan_answer(draft_id, board, message, show=True):
    plan = {"draft_id": draft_id, "video_title": board.video_title,
            "scenes": [{"title": s.title, "picture": picture_label(s), "bullets": s.bullets} for s in board.scenes],
            "question": board.think_question}
    if show:
        _show_plan(plan)
    return {"video_plan": {"draft_id": draft_id, "video_title": board.video_title,
                           "scenes": [{"title": s.title, "picture": picture_label(s), "bullets": s.bullets}
                                      for s in board.scenes],
                           "question": board.think_question},
            "draft_id": draft_id, "message": message}


def plan_video(topic, num_scenes=5):
    """Write and check the script of a video and keep it as a plan (videos/drafts)."""
    board = _new_board(topic, num_scenes, STATUS.get())
    if board is None:
        return {"error": "Could not write the video script right now. Please try again."}
    draft_id = save_draft(topic, board)
    return plan_answer(draft_id, board, "This is the PLAN of the video, not the video yet. Tell the student in "
                                        "one or two sentences what it will show and ask: shall I make it, or "
                                        "would you like to change something?")


CHANGE_PROMPT = """This is the plan of a short educational video about "{topic}" (JSON).
The student asks for this change: {request}

Rewrite the plan with the change. Keep everything the student did not ask to change.
The video has 3 to 8 scenes. Follow these rules:

Use ONLY facts supported by these course excerpts:
{context}

{rules}

THE PLAN (JSON):
{plan}"""


def change_video_plan(draft_id: str, request: str) -> dict:
    """Change the plan of a video before it is made. draft_id: from the video plan.
    request: the student's change in their words, for example 'add a scene about
    OSPF areas' or 'use an animation in scene 2'. Returns the new plan: tell the
    student what changed and ask again whether to make it."""
    draft_id = draft_id if load_draft(draft_id) else latest_draft()   # an id Gemini forgot: the newest plan
    loaded = load_draft(draft_id)
    if loaded is None:
        return {"error": "That video plan was not found. Make a new plan with create_video."}
    topic, board = loaded
    status = STATUS.get()
    _say(status, "Changing the plan...")
    draft = _ask_json(CHANGE_PROMPT.format(topic=topic, request=request, context=_course_excerpts(topic),
                                           rules=_script_rules(topic), plan=board.model_dump_json(indent=1)),
                      StoryboardDraft, "changing the video plan")
    if not draft or not draft.scenes:
        return {**plan_answer(draft_id, board, "The plan could not be changed right now; it is unchanged.", False),
                "error": "Gemini could not change the plan right now. Please try again."}
    new = Storyboard.model_validate(draft.model_dump())
    new = new.model_copy(update={"scenes": new.scenes[:8]})
    new = video_check.safe_question(check_and_fix(topic, new, status))
    save_draft(topic, new, draft_id)
    return plan_answer(draft_id, new, "The plan was changed. Tell the student what changed and ask again: "
                                      "shall I make it?")


def make_video_from_plan(draft_id: str) -> dict:
    """Make the video of an approved plan (two to four minutes). draft_id: from the
    video plan. The video is saved in the 'videos' folder and shown to the student."""
    draft_id = draft_id if load_draft(draft_id) else latest_draft()   # an id Gemini forgot: the newest plan
    return render_draft(draft_id, STATUS.get())


def render_draft(draft_id, on_status=None):
    loaded = load_draft(draft_id)
    if loaded is None:
        return {"error": "That video plan was not found. Please ask for the video again."}
    topic, board = loaded
    result = _make_from_board(topic, board, on_status)
    if "saved_to" in result:
        _draft_file(draft_id).unlink(missing_ok=True)
    return result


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
                                          rules=_script_rules(topic), script=board.model_dump_json(indent=1)),
                       OneScene, "redoing a scene")
    if answer is None:
        return {"error": "Gemini could not rewrite the scene right now. Please try again."}
    scenes = list(board.scenes)
    scenes[number - 1] = Scene.model_validate(answer.scene.model_dump())
    one = Storyboard(video_title=topic, scenes=[scenes[number - 1]])
    one = add_beats(topic, check_and_fix(topic, one, status), status)     # only this scene is checked and timed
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