"""Silent animations for the course guide: no voice, one step after the other, with captions.

    of(topic, index)      the film of a section, or None

Two sources: the message exchanges of the course (video_tools.SEQUENCES: DHCP, DNS, TLS, ...),
turned into scenes of the timeline stage, and lesson_plans/films/*.txt, written by hand in a short
text format. The page draws them (MiniFilm in web/guide/guide.js) with the stages of the live lessons.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

import courses

FILMS = Path(__file__).resolve().parent / "lesson_plans" / "films"

# a word in the name of a computer -> its icon
ICONS = (("browser", "browser"), ("router", "router"), ("switch", "switch"), ("cache", "database"), ("mail server", "server"), ("server", "server"),
         ("dns", "server"), ("agent", "laptop"), ("client", "laptop"), ("host", "laptop"), ("laptop", "laptop"), ("phone", "phone"), ("peer", "laptop"),
         ("controller", "server"), ("google", "server"), ("cdn", "server"), ("netflix", "server"), ("alice", "person"), ("bob", "person"), ("trudy", "person"),
         ("sender", "laptop"), ("receiver", "server"), ("manager", "laptop"), ("device", "router"))


def _icon(name):
    low = name.lower()
    return next((icon for word, icon in ICONS if word in low), "host")


def _clean(text):
    text = text.strip()
    return text[:1].upper() + text[1:] + ("" if text.endswith((".", "?", "!")) else ".")


def _short(label, parties, hops):
    """A label that fits on its arrow. The caption has all the words."""
    room = {2: 42, 3: 30, 4: 23}.get(parties, 18) * (hops if parties > 2 else 1)
    label = re.sub(r"\s*\([^)]*\)", "", label).strip()
    if len(label) <= room:
        return label
    for cut in (": ", "? ", ", "):                              # "ARP request: who has ...?" -> "ARP request"
        if cut in label and 4 <= len(label.split(cut)[0]) <= room:
            return label.split(cut)[0] + ("?" if cut == "? " else "")
    pieces = re.findall(r"[^ .]+[ .]*", label)                  # cut between words, or inside a long name: "gaia..."
    while len(pieces) > 1 and len("".join(pieces).rstrip(" .")) > room - 3:
        pieces.pop()
    return re.sub(r"\s+(?:the|a|an|is|of|with|for|to|from)$", "", "".join(pieces)[: room - 3].rstrip(" ,.:")) + "..."


def exchange(name):
    """A message exchange of the course as a film for the timeline stage."""
    import video_tools
    if name not in video_tools.SEQUENCES:
        return None
    _, title, parties, messages, _about = video_tools.SEQUENCES[name]
    place, beats, last = {p: i for i, p in enumerate(parties)}, [], None
    for m in messages:
        found = re.match(r"^(.*?) -> (.*?): (.*)$", m, re.S)
        if not found or found[1] not in place or found[2] not in place:
            return None                                    # a drawing with other rules: the still picture stays
        a, b, text = found[1], found[2], re.sub(r"\s+", " ", found[3]).strip()
        paren = re.match(r"^(.*?)\s*\((.*)\)$", text)
        label, more = (paren[1], paren[2]) if paren and paren[1] else (text, "")
        way = "right" if place[b] > place[a] else "left"
        beats.append({"say": f"{a} → {b}: {_clean(label)}" + (f" {_clean(more)}" if more else ""),
                      "do": [["light", place[a]], *([["gap", 1]] if last not in (None, a) else []), ["send", _short(label, len(parties), abs(place[b] - place[a])), {"from": place[a], "to": place[b], "kind": "" if way == "right" else "ack"}]], "pause": .9})
        last = b                                               # (who speaks next without having been asked begins later: "gap")
    return {"title": "", "scenes": [{"title": title, "stage": "timeline", "setup": {"hosts": [[_icon(p), p] for p in parties], "slope": 70, "gap": 40}, "beats": beats, "tail": 1.6}]}


_PIECE = re.compile(r'"[^"]*"|\{.*?\}(?=\s|$)|\[.*?\](?=\s|$)|\S+')


def _value(piece):
    """One word of an action: "text in quotes", a number, {options}, [a list] or a plain word."""
    if piece[0] in '"{[' or re.fullmatch(r"-?\d+(\.\d+)?|-?\.\d+", piece):
        return json.loads(re.sub(r"(?<![\d])\.(\d)", r"0.\1", piece) if '"' not in piece or piece[0] == "{" and ":." in piece else piece)
    return piece


def _many(pieces):
    """"m1..m4" stands for m1 m2 m3 m4."""
    out = []
    for p in pieces:
        span = re.fullmatch(r"([a-z]+)(\d+)\.\.(?:[a-z]+)?(\d+)", p) if isinstance(p, str) else None
        out += [f"{span[1]}{i}" for i in range(int(span[2]), int(span[3]) + 1)] if span else [p]
    return out


def _grid(first, rows, extra):
    """grid m x y dx dy w h | M O N | A R C: boxes m1, m2, ... row by row ("_" leaves a place free)."""
    name, x, y, dx, dy, w, h = first
    cells = [(r, c, text) for r, row in enumerate(rows) for c, text in enumerate(row.split())]
    return [{"id": f"{name}{i}", "x": round(x + dx * c, 4), "y": round(y + dy * r, 4), "w": w, "h": h, "text": text.replace("~", " "), "sub": "", **extra}
            for i, (r, c, text) in enumerate(cells, 1) if text != "_"]


def _table(kind, inputs, options):
    """table gcd | 710 | 310 {"names": ["a", "b", ...], "only": [1, 2], "first": 4}: the columns and rows of a worked
    example, from the app's own calculators (visual_kit.py). only: these columns; first: so many rows; names: column names."""
    import explainers  # noqa: F401  (registers the kinds)
    import visual_kit
    found = visual_kit.build(kind, inputs)["details"]
    keep = [k - 1 for k in options.get("only") or range(1, len(found["columns"]) + 1)]
    neat = lambda v: re.sub(r" \* ", " · ", str(v)).replace("inf", "∞").replace(" = ", " ≡ " if kind == "modular_power" else " = ").replace(" + 0)", ")")
    rows = [[neat(row[k]) for k in keep] for row in found["rows"][:options.get("first") or 99]]
    return {"columns": options.get("names") or [found["columns"][k] for k in keep], "rows": rows}


def parse(text):
    """{topic: {section: film}} from the text format of lesson_plans/films/*.txt (explained in the first file)."""
    out, scene, film = {}, None, None
    for n, line in enumerate(text.splitlines(), 1):
        head = re.match(r"^# ([a-z0-9_]+)/(\d+) (\w+) \| (.+)$", line)
        live = re.match(r"^# ([a-z0-9_]+)/(\d+) live (\d+)(?:-(\d+))?$", line)      # scenes of the topic's live lesson
        again = re.match(r"^## (\w+) \| (.+)$", line)
        try:
            if live:
                scene = film = None
                out.setdefault(live[1], {})[live[2]] = {"live": [live[1], int(live[3]), int(live[4] or live[3])]}
            elif head:
                scene = {"title": head[4].strip(), "stage": head[3], "setup": {}, "beats": [], "tail": 2.4}
                film = {"title": "", "scenes": [scene]}
                out.setdefault(head[1], {})[head[2]] = film
            elif again and film:
                scene = {"title": again[2].strip(), "stage": again[1], "setup": {}, "beats": [], "tail": 2.4}
                film["scenes"].append(scene)
            elif scene is None or not line.strip() or line.startswith("//"):
                continue
            elif line.startswith("> "):
                if scene["stage"] == "network":
                    scene["setup"].setdefault("area", [150, 250, 1560, 555])        # room for two lines of caption below
                scene["beats"].append({"say": line[2:].strip(), "do": [], "pause": .8})
            elif scene["beats"]:
                scene["beats"][-1]["do"].append(_many([_value(p) for p in _PIECE.findall(line.strip())]))
            else:
                word, _, rest = line.strip().partition(" ")
                extra = re.search(r"\s(\{.*\})$", rest) if word in ("node", "box", "grid", "table") else None        # options at the end of the line
                rest, extra = (rest[:extra.start()], json.loads(extra[1])) if extra else (rest, {})
                first, *more = [p.strip() for p in rest.split("|")]
                p, setup = [_value(x) for x in _PIECE.findall(first)] if word not in ("cells", "columns", "table") else [], scene["setup"]
                if word == "node":
                    setup.setdefault("nodes", []).append({"id": p[0], "icon": p[1], "x": p[2], "y": p[3], "label": more[0] if more else "", **extra})
                elif word == "link":
                    setup.setdefault("links", []).append([str(p[0]), str(p[1]), more[0] if more else str(p[2]) if len(p) > 2 else ""])      # link a b | words, or link a b "words"
                elif word == "box":
                    setup.setdefault("boxes", []).append({"id": p[0], "x": p[1], "y": p[2], "w": p[3], "h": p[4], "text": more[0], "sub": more[1] if len(more) > 1 else "", **extra})
                elif word == "grid":
                    setup.setdefault("boxes", []).extend(_grid(p, more, extra))
                elif word == "host":
                    setup.setdefault("hosts", []).append([first, more[0]])
                elif word == "row":
                    setup.setdefault("header", {"bits": 32, "rows": []})["rows"].append([[f.rsplit(":", 1)[0].strip(), float(f.rsplit(":", 1)[1])] for f in [first, *more] if f])
                elif word == "table":
                    setup.update(_table(first, more, extra))
                elif word == "columns":
                    setup["columns"] = [first, *more]
                elif word == "cells":
                    setup.setdefault("rows", []).append([first, *more])
                elif word == "set":
                    setup.update(json.loads(rest))
                elif word == "header":
                    setup.setdefault("header", {"bits": 32, "rows": []}).update(json.loads(rest))
                else:
                    raise ValueError(f"what is {word!r}?")
        except (ValueError, IndexError, KeyError) as e:
            raise ValueError(f"line {n}: {line[:80]!r}: {e}") from None
    return out


@lru_cache(maxsize=1)
def written():
    """All hand-written films: {topic: {section: film}}."""
    out = {}
    for path in sorted(FILMS.glob("*.txt")):
        for topic, films in parse(path.read_text(encoding="utf-8")).items():
            out.setdefault(topic, {}).update(films)
    for path in courses.files("animations.txt"):                # (a mistake in an added course must not stop the app)
        try:
            for topic, films in parse(path.read_text(encoding="utf-8-sig")).items():
                out[topic] = {**films, **out.get(topic, {})}
        except ValueError as e:
            print(f"  (no animations for the course {path.parent.name}: {e})", flush=True)
    return out


def of(topic, index, scene=None):
    film = written().get(topic, {}).get(str(index))
    if film and "live" in film:
        import lesson_player
        name, first, last = film["live"]
        lesson = lesson_player.written(name)
        if lesson:
            scenes = [{**s, "tail": 1.6, "beats": [{k: v for k, v in b.items() if k != "question"} for b in s["beats"]]} for s in lesson["scenes"][first:last + 1]]
            return {"title": "", "scenes": scenes}
    elif film:
        return film
    if scene is not None and scene.picture.startswith("anim_message_exchange:"):
        return exchange(scene.picture.split(":", 1)[1])
    return None
