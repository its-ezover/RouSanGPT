"""Pictures that follow the voice (plan phase C).

C1, voice timing: edge-tts says when each word is spoken (tts.py). Here the words are
matched to the narration's sentences, so we know when each sentence starts and when
a given word ("here", "this", "look") is said.
"""
import re

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text):
    """The sentences of a narration, in order (never empty strings)."""
    return [s.strip() for s in _SENTENCE_END.split(text or "") if s.strip()]


MAX_SKIP = 12          # letters of the text that may be left unspoken between two words


def _norm(text):
    return re.sub(r"[^0-9a-z]+", "", text.lower())


def sentence_words(text, words):
    """For each sentence of `text`: the spoken words in it, as [(word, start_s, end_s)].
    words: what tts.synthesize gave, in speaking order. Words that cannot be found
    in the text are left out; a sentence can end up with no words."""
    sentences = split_sentences(text)
    spans, joined = [], ""
    for s in sentences:                       # where each sentence is in the joined text
        start = len(joined)
        joined += _norm(s)
        spans.append((start, len(joined)))
    found = [[] for _ in sentences]
    cursor = 0
    for word, start, end in words or []:
        w = _norm(str(word))
        if not w:
            continue
        at = joined.find(w, cursor)
        if at < 0 or at - cursor > MAX_SKIP:  # not in the text (or far ahead): skip it
            continue
        cursor = at + len(w)
        for k, (a, b) in enumerate(spans):
            if a <= at < b:
                found[k].append((str(word), float(start), float(end)))
                break
    return found


def sentence_times(text, words):
    """[(sentence, start_s, end_s)] for each sentence, or None when the timing is missing
    or does not fit (a sentence without words, or times that go backwards): the video
    then works as before."""
    sentences = split_sentences(text)
    per = sentence_words(text, words)
    if not sentences or any(not w for w in per):
        return None
    times = [(s, w[0][1], w[-1][2]) for s, w in zip(sentences, per)]
    starts = [t[1] for t in times]
    if starts != sorted(starts):
        return None
    return times


def word_time(text, words, sentence_index, word):
    """When `word` (for example "here") is first said in that sentence; None if it is not."""
    per = sentence_words(text, words)
    if not 0 <= sentence_index < len(per) or not word:
        return None
    target = _norm(word)
    for w, start, _ in per[sentence_index]:
        if _norm(w) == target:
            return start
    return None


# ---------- C2: beats (one narration sentence + one thing on screen) ----------
# The drawing code works out the steps of each scene first (message arrows, Dijkstra
# iterations, sliding-window rounds, table rows, bullets); then one Gemini call writes
# one sentence per step (video_tools.add_beats), and the steps are timed to the voice.

MOODS = ("calm", "happy", "thinking", "surprised", "nervous", "proud")
ENTRANCE = ("fade_in", "fly_in", "wipe", "grow", "typewriter", "draw")
EMPHASIS = ("pulse", "color", "box", "underline", "count_up")
EXIT = ("fade_out", "fly_out")
POINTERS = ("arrow", "laser", "circle", "spotlight", "magnifier", "callout", "check", "cross")
EFFECTS = ENTRANCE + EMPHASIS + EXIT + ("motion_path",) + POINTERS
MAX_BEATS = 8              # sentences in one scene
POINT_WORDS = ("here", "this", "these", "look", "watch", "see", "notice")


def scene_steps(scene):
    """{"steps": [text of each step], "anchors": [names that can be pointed at]}.
    Steps are only given when the scene's picture is built step by step and every step
    can be told in words; then their number matches the animation's step times."""
    kind = scene.diagram_type
    steps, anchors = [], ["title"]
    try:
        if kind == "none":
            steps = [b for b in scene.bullets[:5]]
            anchors += [f"bullet {k + 1}" for k in range(len(steps))]
        elif kind in ("sequence", "anim_message_exchange"):
            anchors += list(scene.sequence_participants)
            anchors += [f"message {k + 1}" for k in range(len(scene.sequence_messages))]
            if kind == "anim_message_exchange":
                steps = [m.strip() for m in scene.sequence_messages]
        elif kind == "anim_dijkstra":
            from animation_tools import _what_changes
            from more_tools import dijkstra_shortest_paths
            result = dijkstra_shortest_paths(scene.graph_edges, scene.graph_source)
            if "error" not in result:
                steps = _what_changes(result["steps"])
                anchors += list(result["shortest_distances"])
        elif kind == "anim_sliding_window":
            total = max(3, min(int(scene.window_total or 8), 12))
            win = max(1, min(int(scene.window_size or 3), 6, total))
            steps = [f"the ACK for packet {r} arrives, packet {r} turns green and the window slides to "
                     f"packets {r + 1} to {min(r + win, total - 1)}" if r + 1 < total else
                     f"the ACK for the last packet, {r}, arrives: every packet is acknowledged"
                     for r in range(total)]
            anchors += ["window"] + [f"packet {k}" for k in range(total)]
        elif kind == "anim_packet_flow":
            anchors += list(scene.flow_nodes)          # packets overlap: no steps to time
        elif kind == "packet_header":
            anchors += [f.rsplit(":", 1)[0].strip() for f in scene.header_fields]
        elif kind in ("topology", "flowchart"):
            anchors += _graph_nodes(scene.topology_dot) + ["picture"]
        elif kind == "course_slide":
            anchors += ["picture"]
        elif kind in ("explainer", "anim_explainer"):
            import explainers  # noqa: F401  (registers the kinds)
            import visual_kit
            visual = visual_kit.build(scene.explainer_kind, scene.explainer_inputs)
            anchors += ["picture"]
            rows = (visual.get("details") or {}).get("rows")
            if kind == "anim_explainer" and rows and len(rows) == visual["steps"]:
                steps = [", ".join(str(c) for c in row) for row in rows]
    except Exception:
        steps = []
    return {"steps": steps, "anchors": anchors}


def _graph_nodes(dot_code):
    """The node names (and plain labels) of DOT code, from Graphviz's own layout."""
    import shlex
    import subprocess

    import binaries
    dot = binaries.find_tool("dot")
    if not dot or not dot_code.strip():
        return []
    try:
        plain = subprocess.run([dot, "-Tplain"], input=dot_code, capture_output=True, text=True,
                               timeout=15, **binaries.NO_WINDOW).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    names = []
    for line in plain.splitlines():
        if line.startswith("node "):
            try:
                parts = shlex.split(line)
            except ValueError:
                continue
            names.append(parts[1])
            if len(parts) > 6 and not parts[6].startswith("<") and parts[6] != parts[1]:
                names.append(parts[6].replace("\\n", " "))
    return list(dict.fromkeys(names))


BEATS_PROMPT = """You wrote this educational video script about "{topic}". Now write the
narration again as BEATS, so that what is on screen follows the voice: every beat is
ONE spoken sentence that goes with one thing on screen.

For each scene below you get its STEPS (what appears on screen, in order, numbered
from 0, with every number already calculated) and its ANCHORS (the parts of the
picture that can be pointed at).
- Write one sentence per step, in step order, and set "step" to that step's number.
  You may add at most two sentences that show no new step ("step": -1), for example
  an opening line or a question. A scene has at most {max_beats} sentences; when a
  scene has more steps than that, let a sentence cover several steps and give the
  number of the FIRST step it covers (the numbers must go up).
- A scene without steps gets 3 to 5 sentences, all with "step": -1.
- Use the numbers of the steps exactly; never invent other numbers.
- Same voice as before: a warm teacher, short sentences, contractions, talk to the
  student. Each sentence ends with . ! or ? and has no other full stop inside.
- "mood" is one of: {moods}. Use "happy" to welcome, "thinking" for a question,
  "surprised" for something unexpected, "nervous" for a common mistake, "proud" for
  a result or the summary, otherwise "calm".
- "point_at" is one of the scene's ANCHORS when the sentence talks about that part
  ("look here, at the sequence number"), else "". At most one pointer per sentence.
- "on_word" is the word of the sentence at which the pointer appears (for example
  "here", "this", "look"), or "".
- "effect" is how the step or the pointed part is shown, or "": entrance
  {entrance}; emphasis {emphasis}; exit {exit}; "motion_path" (a packet moves to the
  pointed part); pointer styles {pointers}. Leave it "" most of the time.
- No markdown, symbols, emojis or brackets in the sentences.

THE SCENES:
{scenes}

Answer with every scene, by its number."""


def beats_prompt(topic, scenes):
    parts = []
    for i, scene in enumerate(scenes, start=1):
        info = scene_steps(scene)
        steps = "\n".join(f"    {k}: {s}" for k, s in enumerate(info["steps"])) or "    (no steps)"
        parts.append(f"Scene {i}: {scene.title} [{scene.diagram_type}]\n  Current narration: {scene.narration}\n"
                     f"  STEPS:\n{steps}\n  ANCHORS: {', '.join(info['anchors'])}")
    return BEATS_PROMPT.format(topic=topic, scenes="\n\n".join(parts), max_beats=MAX_BEATS,
                               moods=", ".join(MOODS), entrance=", ".join(ENTRANCE),
                               emphasis=", ".join(EMPHASIS), exit=", ".join(EXIT), pointers=", ".join(POINTERS))


def clean_beats(scene, beats):
    """The beats made usable, or None when they cannot be trusted (then the scene keeps
    its narration and is made as before). Unknown moods, anchors, words and effects are
    cleared instead of rejecting the beats."""
    import fact_check
    info = scene_steps(scene)
    n_steps, anchors = len(info["steps"]), {a.lower(): a for a in info["anchors"]}
    if not beats or len(beats) > MAX_BEATS + (2 if n_steps > MAX_BEATS else 0):
        return None
    out, steps_seen = [], []
    for beat in beats:
        sentence = " ".join(str(beat.sentence).split())
        if not sentence:
            return None
        if sentence[-1] not in ".!?":
            sentence += "."
        if len(split_sentences(sentence)) != 1:
            return None                              # two sentences in one beat: times would not fit
        step = int(beat.step) if 0 <= int(beat.step) < n_steps else -1
        if step >= 0:
            steps_seen.append(step)
        point = anchors.get(str(beat.point_at).strip().lower(), "")
        word = str(beat.on_word).strip() if point else ""
        if word and _norm(word) not in {_norm(w) for w in sentence.split()}:
            word = ""
        out.append(beat.model_copy(update={
            "sentence": sentence, "step": step, "point_at": point, "on_word": word,
            "mood": beat.mood if beat.mood in MOODS else "calm",
            "effect": beat.effect if beat.effect in EFFECTS else ""}))
    if steps_seen != sorted(set(steps_seen)):
        return None                                  # steps twice or going back
    if n_steps and (steps_seen[:1] != [0] or (n_steps <= MAX_BEATS and len(steps_seen) != n_steps)):
        return None                                  # a step without its sentence
    if fact_check.mistakes(" ".join(b.sentence for b in out)):
        return None
    return out


# ---------- the time-warp: animation steps start with their sentences ----------

def warp(anchors, natural, end):
    """A function real_time -> animation_time. anchors: [(real_s, anim_s)] going up in
    both, for example "step 2 (at 3.8 s in the animation) starts when its sentence
    starts (at 6.1 s of the voice)". Between two anchors the animation moves at its own
    speed and then holds until the next sentence; when a sentence is shorter than its
    step, the step plays faster. After the last anchor it plays to its end (natural)."""
    points = [(0.0, 0.0)] + [(r, a) for r, a in anchors if r > 0 or a > 0]
    points.append((max(end, points[-1][0] + (natural - points[-1][1])), natural))

    def at(t):
        for (r0, a0), (r1, a1) in zip(points, points[1:]):
            if t < r1:
                if a1 <= a0:
                    return a0
                span_real, span_anim = r1 - r0, a1 - a0
                if span_anim <= span_real:            # natural speed, then hold just before the next step
                    return min(a0 + (t - r0), a1 - 1e-3)
                return a0 + (t - r0) * span_anim / span_real
        return natural
    return at


def step_anchors(beats, times, step_times):
    """[(sentence start, step start)] of every beat that starts a step; None if they do not fit."""
    if not times or len(times) != len(beats) or not step_times:
        return None
    pairs = [(times[k][1], step_times[b.step]) for k, b in enumerate(beats)
             if 0 <= b.step < len(step_times)]
    if not pairs or any(r1 <= r0 or a1 <= a0 for (r0, a0), (r1, a1) in zip(pairs, pairs[1:])):
        return None
    return pairs
