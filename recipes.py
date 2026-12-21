"""Redrawing the pictures, animations and videos in the chosen look (Settings > Look).

Each picture or animation the tutor makes gets a small recipe next to it: the tool
and its inputs (diagrams/name.recipe.json). Redrawing runs the recipes again, and
remakes the videos from the scripts kept next to them (videos/name.json), so the
chats show them in the new look (same file names). Pictures made before recipes
existed cannot be redrawn; they are counted and reported.
"""
import contextlib
import functools
import inspect
import json
import threading
import time
from pathlib import Path

SUFFIX = ".recipe.json"
FOLDERS = ("diagrams", "animations")
MEDIA = (".png", ".mp4")
state = {"running": False, "done": 0, "total": 0, "current": "", "redrawn": 0, "failed": [], "older": 0}
_lock = threading.Lock()


_names = {}                       # (folder, file) -> (thread, time): names given out whose file is not there yet
_mine = threading.local()         # .again: this thread redraws, so its files keep their names


def file_name(folder, name, suffix):
    """The name a new picture gets: `name`, or name_2, name_3... when a chat already has a picture
    with it (a second "dijkstra" once replaced the first one in every older chat). A redraw
    (Settings > Look) keeps the name: there the old picture is meant to be replaced."""
    if getattr(_mine, "again", False):
        return name
    me, now = threading.get_ident(), time.time()
    with _lock:
        for key in [k for k, (_, at) in _names.items() if now - at > 600]:
            del _names[key]
        n, free = 1, name
        while (Path(folder) / (free + suffix)).exists() or _names.get((str(folder), free + suffix), (me, 0))[0] != me:
            n += 1
            free = f"{name}_{n}"
        _names[(str(folder), free + suffix)] = (me, now)
    return free


@contextlib.contextmanager
def redrawing():
    _mine.again = True
    try:
        yield
    finally:
        _mine.again = False


class Work:
    """One answer, video or redraw while it is made. alone: nothing else was made meanwhile, so
    every new file is its own. made: its drawings, by tool and inputs."""
    alone = True

    def __init__(self):
        self.made = {}


_working = []


@contextlib.contextmanager
def working():
    work = Work()
    with _lock:
        for other in _working:
            other.alone = work.alone = False
        _working.append(work)
    before, _mine.work = getattr(_mine, "work", None), work
    try:
        yield work
    finally:
        _mine.work = before
        with _lock:
            _working.remove(work)


def recipe_path(media_path):
    p = Path(media_path)
    return p.with_name(p.stem + SUFFIX)


def remember(func):
    """Wrap a drawing tool: when it makes a file, keep its recipe next to the file."""
    signature = inspect.signature(func)

    @functools.wraps(func)
    def tool(*args, **kwargs):
        work = None if getattr(_mine, "again", False) else getattr(_mine, "work", None)
        same = (func.__name__, repr(args), repr(sorted(kwargs.items())))
        if work and same in work.made:               # the AI was asked again and draws the same: one picture is enough
            return dict(work.made[same])
        result = func(*args, **kwargs)
        if work and isinstance(result, dict) and result.get("saved_to"):
            work.made[same] = dict(result)
        try:
            saved = result.get("saved_to") if isinstance(result, dict) else None
            if saved and not Path(saved).name.startswith("video_"):
                bound = signature.bind(*args, **kwargs)
                bound.apply_defaults()
                if "name" in bound.arguments:            # (redrawn under the name it really got)
                    bound.arguments["name"] = Path(saved).stem
                recipe_path(saved).write_text(json.dumps({"tool": func.__name__, "args": bound.arguments},
                                                         ensure_ascii=False, default=str), encoding="utf-8")
        except Exception as e:                       # a recipe is a bonus: never break the tool
            print(f"  (no recipe for {func.__name__}: {e})")
        return result
    return tool


def _tools():
    import animation_tools
    import diagram_tools
    import explainers
    return {f.__name__: f for f in [explainers.draw_explainer, explainers.animate_explainer,
                                    diagram_tools.draw_topology, diagram_tools.draw_sequence_diagram,
                                    diagram_tools.draw_packet_header, animation_tools.animate_message_exchange,
                                    animation_tools.animate_packet_flow, animation_tools.animate_sliding_window,
                                    animation_tools.animate_dijkstra]}


def plan():
    """What can be redrawn: [(kind, path)], and how many older pictures cannot."""
    jobs, older = [], 0
    for folder in FOLDERS:
        for f in sorted(Path(folder).glob("*")):
            if f.suffix.lower() not in MEDIA or f.name.startswith("video_"):
                continue
            if recipe_path(f).exists():
                jobs.append(("recipe", recipe_path(f)))
            else:
                older += 1
    for script in sorted(Path("videos").glob("*.json")):
        if script.with_suffix(".mp4").exists():
            jobs.append(("video", script))
    return jobs, older


def _run(jobs, older):
    with working(), redrawing():
        _redraw(jobs)


def _redraw(jobs):
    import animation_tools
    import video_tools
    tools = _tools()
    for kind, path in jobs:
        state["current"] = str(path.with_suffix(".mp4") if kind == "video" else path).replace(SUFFIX, "")
        try:
            if kind == "video":
                result = video_tools.redraw_video(path)
            else:
                recipe = json.loads(path.read_text(encoding="utf-8"))
                with animation_tools.RENDER_LOCK:        # never while a video borrows the tools
                    result = tools[recipe["tool"]](**recipe["args"])
            if isinstance(result, dict) and result.get("error"):
                raise RuntimeError(result["error"])
            state["redrawn"] += 1
        except Exception as e:
            state["failed"].append(f"{state['current']}: {str(e)[:120]}")
        state["done"] += 1
    state["running"] = False
    state["current"] = ""


def start():
    """Start redrawing in the background. Returns the state (or None if already running)."""
    with _lock:
        if state["running"]:
            return None
        jobs, older = plan()
        state.update(running=True, done=0, total=len(jobs), current="", redrawn=0, failed=[], older=older)
        threading.Thread(target=_run, args=(jobs, older), daemon=True).start()
        return dict(state)
