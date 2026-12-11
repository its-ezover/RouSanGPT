"""Checks a video storyboard before the video is made (plan step A2).

check_storyboard(board) lists the problems of each scene: names in a message exchange
that are not among the participants, a Dijkstra start node that is not in the graph,
header fields that do not fit in rows of 32 bits, an unknown explainer, the same
picture twice, a narration that is too short or too long, and the known course
mistakes of fact_check.py. video_tools.py asks Gemini once to fix only those scenes;
what is still wrong after that is made safe by make_safe(): the picture becomes
bullets, and a sentence with a known mistake is left out. Nothing here needs Gemini.
"""
import re

import fact_check
import visual_kit
from more_tools import _read_edge

NARRATION_WORDS = (35, 60)

# what each picture type needs (the limits of the drawing tools)
_SEQUENCE = ("sequence", "anim_message_exchange")
_EXPLAINER = ("explainer", "anim_explainer")

# problems that come from the picture (a scene with one of these becomes bullets)
PICTURE = "picture"
WORDS = "words"
MISTAKE = "mistake"


def _messages(scene):
    """The problems of a message exchange (names must come from the participants)."""
    found = []
    names = [p.strip() for p in scene.sequence_participants if p.strip()]
    if len(names) < 2:
        return ["a message exchange needs at least 2 participants"]
    if scene.diagram_type == "anim_message_exchange" and not 2 <= len(names) <= 5:
        found.append(f"use 2 to 5 participants, not {len(names)}")
    if not 1 <= len(scene.sequence_messages) <= 8:
        found.append(f"use 1 to 8 messages, not {len(scene.sequence_messages)}")
    for msg in scene.sequence_messages:
        try:
            route, _ = msg.split(":", 1)
            sender, receiver = [s.strip() for s in route.split("->")]
        except ValueError:
            found.append(f"message '{msg}' is not written 'Sender -> Receiver: label'")
            continue
        missing = [n for n in (sender, receiver) if n not in names]
        if missing:
            found.append(f"message '{msg}' uses {', '.join(repr(n) for n in missing)}, "
                         f"which is not in sequence_participants {names}")
    return found


def _dijkstra(scene):
    nodes = set()
    for edge in scene.graph_edges:
        try:
            a, b, cost = _read_edge(edge)
        except ValueError:
            return [f"edge '{edge}' is not written 'A-B:cost'"]
        if cost < 0:
            return [f"edge '{edge}' has a negative cost"]
        nodes |= {a, b}
    if not nodes:
        return ["graph_edges is empty"]
    found = []
    if len(nodes) > 8:
        found.append(f"use at most 8 nodes, not {len(nodes)}")
    if scene.graph_source.strip() not in nodes:
        found.append(f"graph_source '{scene.graph_source}' is not in graph_edges (nodes: {sorted(nodes)})")
    return found


def _header(scene):
    """Fields must fill rows of 32 bits: none may cross from one row to the next, and a
    field longer than 32 bits starts a row and fills whole rows."""
    if not scene.header_fields:
        return ["header_fields is empty"]
    used = 0
    for field in scene.header_fields:
        try:
            label, bits = field.rsplit(":", 1)
            bits = int(bits)
            if bits <= 0:
                raise ValueError
        except ValueError:
            return [f"field '{field}' is not written 'Field name:bits'"]
        if bits > 32:
            if used or bits % 32:
                return [f"field '{field}' must start a row and fill whole rows of 32 bits"]
        elif used + bits > 32:
            return [f"field '{field}' crosses into the next 32-bit row ({used} bits are used "
                    "in this row): check the field sizes"]
        else:
            used = (used + bits) % 32
    if used:
        return [f"the last row has {used} bits, not 32: check the field sizes"]
    return []


def _explainer(scene):
    try:
        visual_kit.build(scene.explainer_kind, scene.explainer_inputs)
    except Exception as e:
        return [f"explainer '{scene.explainer_kind}' with inputs {scene.explainer_inputs} "
                f"cannot be drawn: {str(e)[:120]}"]
    return []


def picture_problems(scene):
    """What is wrong with a scene's picture ([] when it can be drawn)."""
    kind = scene.diagram_type
    if kind in _SEQUENCE:
        return _messages(scene)
    if kind == "anim_dijkstra":
        return _dijkstra(scene)
    if kind == "packet_header":
        return _header(scene)
    if kind in _EXPLAINER:
        return _explainer(scene)
    if kind in ("topology", "flowchart"):
        return [] if scene.topology_dot.strip() else ["topology_dot is empty"]
    if kind == "course_slide":
        return _course_slide(scene)
    if kind == "anim_packet_flow":
        nodes = [n for n in scene.flow_nodes if n.strip()]
        found = [] if 2 <= len(nodes) <= 6 else [f"use 2 to 6 flow_nodes, not {len(nodes)}"]
        if not 1 <= scene.flow_packets <= 6:
            found.append(f"flow_packets is 1 to 6, not {scene.flow_packets}")
        return found
    if kind == "anim_sliding_window":
        found = [] if 3 <= scene.window_total <= 12 else [f"window_total is 3 to 12, not {scene.window_total}"]
        if not 1 <= scene.window_size <= 6:
            found.append(f"window_size is 1 to 6, not {scene.window_size}")
        return found
    return []


def zoom_box(zoom):
    """A course slide's zoom box (left, top, right, bottom from 0 to 1), or None for
    the whole slide (also when the box makes no sense or is tiny)."""
    if not zoom or len(zoom) != 4:
        return None
    left, top, right, bottom = (float(v) for v in zoom)
    if 0 <= left < right <= 1 and 0 <= top < bottom <= 1 and (right - left) * (bottom - top) >= 0.04:
        return left, top, right, bottom
    return None


def _course_slide(scene):
    import slide_images
    name = scene.slide_file.strip()
    count = slide_images.slide_count(name) if name else None
    if not count:
        return [f"there is no lecture file '{name}' with slides: choose one from the list or another picture"]
    if not 1 <= scene.slide_number <= count:
        return [f"{name} has slides 1 to {count}, not {scene.slide_number}"]
    if slide_images.is_blank(name, scene.slide_number):
        return [f"slide {scene.slide_number} of {name} is empty"]
    if scene.slide_zoom and not zoom_box(scene.slide_zoom):
        return ["slide_zoom must be [] or [left, top, right, bottom] from 0 to 1, not too small"]
    return []


def _picture_key(scene):
    """Two scenes show 'the same picture' when type and kind match (explainers differ by kind)."""
    kind = scene.diagram_type
    if kind == "none":
        return None
    if kind in _EXPLAINER:
        return kind, scene.explainer_kind.strip().lower().replace(" ", "_").replace("-", "_")
    if kind == "course_slide":                 # two different slides are two pictures
        return kind, scene.slide_file.strip().lower(), scene.slide_number
    return (kind,)


def words(text):
    return len(re.findall(r"[A-Za-z0-9']+", text))


def check_storyboard(board):
    """[(scene number from 1, kind, problem)] where kind is PICTURE, WORDS or MISTAKE."""
    found, seen = [], {}
    for i, scene in enumerate(board.scenes, start=1):
        for problem in picture_problems(scene):
            found.append((i, PICTURE, problem))
        key = _picture_key(scene)
        if key in seen:
            found.append((i, PICTURE, f"the same picture ({scene.diagram_type} "
                                      f"{scene.explainer_kind}".strip() + f") as scene {seen[key]}: "
                                      "choose a different one"))
        elif key:
            seen[key] = i
        n = words(scene.narration)
        low, high = NARRATION_WORDS
        if not low <= n <= high:
            found.append((i, WORDS, f"the narration has {n} words, not {low} to {high}"))
        for sentence, fact in fact_check.mistakes(scene.narration + "\n" + "\n".join(scene.bullets)):
            found.append((i, MISTAKE, f"'{sentence}' is wrong: {fact}"))
    return found


def safe_question(board):
    """The storyboard without its "Pause and think" question when the question or its
    answer is empty, too long, or has a known mistake (the video then has no question)."""
    question, answer = board.think_question.strip(), board.think_answer.strip()
    if (question and answer and words(question) <= 25 and words(answer) <= 45
            and not fact_check.mistakes(question + "\n" + answer)):
        return board
    return board.model_copy(update={"think_question": "", "think_answer": ""})


def as_text(problems):
    """The problems as lines for Gemini, grouped by scene."""
    lines = []
    for i in sorted({i for i, _, _ in problems}):
        lines.append(f"Scene {i}:")
        lines += [f"  - {text}" for j, _, text in problems if j == i]
    return "\n".join(lines)


def _without_mistakes(text, joiner=" "):
    wrong = {sentence for sentence, _ in fact_check.mistakes(text)}
    if not wrong:
        return text
    kept = [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip() not in wrong]
    return joiner.join(kept).strip()


def make_safe(board, problems):
    """The storyboard with what is still wrong made safe (a new Storyboard; the old one is
    not changed): a scene whose picture cannot be drawn becomes bullets, and sentences
    or bullets with a known mistake are left out. A too long or too short narration
    is kept: it only makes the scene a little longer or shorter."""
    scenes = [s.model_copy(deep=True) for s in board.scenes]
    for i in sorted({i for i, kind, _ in problems if kind == PICTURE}):
        scene = scenes[i - 1]
        blank = {name: ([] if isinstance(value, list) else 0 if isinstance(value, int) else "")
                 for name, value in scene.model_dump().items()
                 if name not in ("title", "bullets", "narration", "diagram_type")}
        scenes[i - 1] = scene.model_copy(update={"diagram_type": "none", **blank})
    for i in sorted({i for i, kind, _ in problems if kind == MISTAKE}):
        scene = scenes[i - 1]
        bullets = [b for b in scene.bullets if not fact_check.mistakes(b)] or [scene.title]
        narration = _without_mistakes(scene.narration) or ". ".join(bullets) + "."
        scenes[i - 1] = scene.model_copy(update={"narration": narration, "bullets": bullets})
    return board.model_copy(update={"scenes": scenes})
