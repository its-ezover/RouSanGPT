"""The fixed test set of videos: the same 5 topics every time, checked the same way, so a
change can be judged by whether any topic got worse.

    python tests/video_regression.py --storyboard-only     write the 5 storyboards and check them (no rendering)
    python tests/video_regression.py --one DNS --quality light
                                                            render one topic (its storyboard from the last
                                                            --storyboard-only run, when there is one)
    python tests/video_regression.py                        write and render all 5, one after the other
    python tests/video_regression.py --requests             the 5 kinds of request: the student's numbers, a
                                                            chapter, a narrow question, an unplanned topic,
                                                            a topic outside the course (storyboards only)

Other options: --new-storyboard (write the storyboard again before rendering),
--data DIR (the app's data folder; default: the installed app's).

The AI: the Gemini models that are not blocked, best first, then Groq when it is set up
(the app's own order, video_tools._ask_json). A topic that no model can write is marked
"skipped: no model" and the run goes on. The draft lesson plans are used for this run
only (ROUSANGPT_DRAFT_PLANS=1 in this process); they stay drafts.

The table (topic, the model that wrote the storyboard, whether that was a fallback,
length, problems) is printed and saved in tests/results/<date>_<time>_<mode>.txt and
.json, next to the storyboards; the videos are in the data folder's
videos/regression/<date>_<time>/, each with its name.check.txt.
"""
import argparse
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "tests" / "results"
INSTALLED_DATA = Path.home() / ".local" / "share" / "RouSanGPT" / "data"

# (name, the topic as the chat passes it, the student's request)
TOPICS = [
    ("Web caching", "web caching", "explain web caching"),
    ("IP subnetting", "IP subnetting", "explain IP subnetting"),
    ("DNS", "DNS", "explain DNS"),
    ("TCP 3-way handshake", "TCP 3-way handshake", "explain the TCP 3-way handshake"),
    ("RSA", "RSA", "RSA with p=5, q=11, e=3, m=9"),
]
WORDS_A_SECOND = 2.5          # the narrator's pace, for a storyboard's estimated length


def _said(board):
    return " ".join(s.narration for s in board.scenes) if board is not None and not isinstance(board, dict) else ""


def _expect_numbers(board, answer):
    text = _said(board)
    missing = [x for x in ("10.0.5.64", "10.0.5.127", "62 usable hosts") if x not in text]
    return "" if not missing else f"does not say {', '.join(missing)}"


def _expect_chapter(board, answer):
    if board is None or isinstance(board, dict):
        return "no storyboard"
    if not board.chapter.startswith("Computer Networks chapter 4"):
        return f"not a chapter 4 video ({board.chapter!r})"
    plan = lesson_plans.board_plan(board)
    if plan is None or "#" not in board.lesson_plan:
        return "not built from the topic plans"
    return ""


def _expect_narrow(board, answer):
    if board is None or isinstance(board, dict):
        return "no storyboard"
    titles = [s.title for s in board.scenes]
    if len(titles) != 3 or titles[1] != "Conditional GET":
        return f"scenes {titles}"
    return ""


def _expect_auto(board, answer):
    draft = lesson_plans.AUTO_DIR / "cookies.json"
    if not draft.exists() or not json.loads(draft.read_text()).get("auto"):
        return f"no auto draft saved in {draft}"
    if board is None or isinstance(board, dict):
        return "no storyboard"
    import course_map
    if next((t["status"] for t in course_map.refresh() if t["id"] == "cookies"), "") != "auto":
        return "not marked auto in the course map"
    if lesson_plans.NO_PLAN_NOTE not in answer:
        return "the chat is not told to check the video"
    return ""


def _expect_outside(board, answer):
    if not isinstance(board, dict) or "not in the course material" not in board.get("message", ""):
        return "a video was planned"
    return ""


# Part 4: one request of each kind (storyboard-only): (name, topic, request, expectation)
REQUESTS = [
    ("User numbers: subnet 10.0.5.77/26", "IP subnetting", "make a video: subnet 10.0.5.77/26", _expect_numbers),
    ("Chapter: networks chapter 4", "networks chapter 4", "explain networks chapter 4", _expect_chapter),
    ("Narrow: conditional GET", "conditional GET", "explain the conditional GET", _expect_narrow),
    ("Unplanned: cookies", "cookies", "explain cookies", _expect_auto),
    ("Out of course: quantum entanglement", "quantum entanglement", "explain quantum entanglement", _expect_outside),
]


def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def parse():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--storyboard-only", action="store_true", help="write and check the storyboards, no rendering")
    p.add_argument("--one", metavar="TOPIC", help="only this topic (its name or part of it)")
    p.add_argument("--quality", choices=["light", "normal"], help="video quality for this run (default: Settings)")
    p.add_argument("--new-storyboard", action="store_true", help="write the storyboard again before rendering")
    p.add_argument("--requests", action="store_true", help="the 5 kinds of request (user numbers, chapter, narrow, "
                                                          "unplanned, out of course), storyboards only")
    p.add_argument("--data", default=os.environ.get("ROUSANGPT_DATA_DIR") or str(INSTALLED_DATA))
    return p.parse_args()


ARGS = parse()
os.environ["ROUSANGPT_DATA_DIR"] = str(Path(ARGS.data).expanduser())
os.environ["ROUSANGPT_DRAFT_PLANS"] = "1"          # this run only: the plans stay drafts
Path(os.environ["ROUSANGPT_DATA_DIR"]).mkdir(parents=True, exist_ok=True)  # a fresh machine has no data folder yet (CI)
sys.path.insert(0, str(ROOT))
os.chdir(os.environ["ROUSANGPT_DATA_DIR"])          # like the app (agent.py)

import gemini_models  # noqa: E402
import lesson_plans  # noqa: E402
import providers  # noqa: E402
import settings  # noqa: E402
import video_beats  # noqa: E402
import video_rules  # noqa: E402
import video_tools  # noqa: E402

# No AI models without a key (Gemini or Groq): say so and pass, like test_web_page.py's Node check —
# CI runs this step keyless and stays green; the real run happens wherever keys are set.
if not settings.api_key() and not providers.groq_key():
    print("skipped: no API key set (GEMINI_API_KEY or GROQ_API_KEY) — live-AI regression needs a model")
    sys.exit(0)

if ARGS.quality:                                    # this process only: Settings are not changed
    _get = settings.get
    settings.get = lambda key: ARGS.quality if key == "video_quality" else _get(key)
video_tools._open_file = lambda path: None          # no video player opens during the run

BEST = gemini_models.order()[0] if gemini_models.order() else ""


def pick(name):
    found = [t for t in TOPICS if name.lower() in t[0].lower() or name.lower() == slug(t[0])]
    if not found:
        sys.exit(f"no topic like {name!r}: {', '.join(t[0] for t in TOPICS)}")
    return found[:1]


def models_used():
    """(the model that wrote it, fallback?) from what the app recorded."""
    used = providers.recorded()
    if not used:
        return "", False
    return used[0], not used[0].endswith(f"· {BEST}")    # (the first answer is the storyboard's)


def last_storyboard(name):
    """The storyboard of the last --storyboard-only run for this topic, or None."""
    for folder in sorted((RESULTS / "storyboards").glob("*"), reverse=True):
        f = folder / f"{slug(name)}.json"
        if f.exists():
            data = json.loads(f.read_text(encoding="utf-8"))
            return video_tools.Storyboard.model_validate(data["board"]), data.get("model", ""), \
                data.get("fallback", False), f
    return None


def check_board(board, topic, request):
    """[(scene, rule, problem)]: the storyboard checks and the finished video's text checks."""
    plan = lesson_plans.board_plan(board, request)
    found = [(k, kind, p) for k, kind, p in video_rules.check_storyboard(board, request, topic)]
    found += video_rules.check_video(board, plan, request, topic)
    seen, out = set(), []
    for row in found:                               # (a problem both find once)
        key = (row[0], row[2][:60])
        if key not in seen:
            seen.add(key)
            out.append(row)
    return out, plan


def estimate_seconds(board):
    words = sum(len(s.narration.split()) for s in board.scenes)
    return words / WORDS_A_SECOND


def write_one(name, topic, request):
    """(board or None, model, fallback, error)."""
    providers.start_record()
    token = video_tools.REQUEST.set(request)
    try:
        board = video_tools._new_board(topic, 5)
    except Exception as e:
        board, error = None, f"failed: {str(e)[:80]}"
    else:
        error = ""
    finally:
        video_tools.REQUEST.reset(token)
    model, fallback = models_used()
    if isinstance(board, dict):                       # no video: the chat's answer
        return board, model or "-", fallback, ""
    if board is not None and not model and lesson_plans.written(lesson_plans.board_plan(board, request)):
        model = "written plan (no AI)"
    if board is None and not error:
        error = "skipped: no model" if not model else "failed: no storyboard"
    return board, model, fallback, error


def request_cases(stamp):
    """The kinds of request, each checked against what it must give (storyboard only)."""
    import plan_router  # noqa: F401
    folder = RESULTS / "storyboards" / stamp
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, topic, request, expect in REQUESTS:
        print(f"\n=== {name}", flush=True)
        started = time.time()
        every = lesson_plans._files
        if "cookies" in topic:                        # an auto plan is drafted now, every run: as if its own
            (lesson_plans.AUTO_DIR / "cookies.json").unlink(missing_ok=True)      # draft were not there (never deleted)
            lesson_plans._files = lambda drafts=False: [f for f in every(drafts) if f.stem != "cookies" or
                                                        f.parent == lesson_plans.AUTO_DIR]
        board, model, fallback, error = write_one(name, topic, request)
        answer = ""
        if board is not None and not isinstance(board, dict):
            plan = lesson_plans.board_plan(board, request)
            answer = video_tools.plan_note(plan) if plan else lesson_plans.NO_PLAN_NOTE
        wrong = expect(board, answer)
        lesson_plans._files = every
        row = {"topic": name, "model": model or "-", "fallback": fallback, "plan": "", "length": "",
               "problems": [], "status": ("ok" if not wrong else f"FAILED: {wrong}") if not error or
               isinstance(board, dict) else error, "seconds_taken": round(time.time() - started)}
        if isinstance(board, dict):
            row.update(plan="(no video)", length="-", answer=board.get("message", ""))
        elif board is not None:
            found, plan = check_board(board, topic, request)
            row.update(plan=(plan.topic if plan else "none"), length=f"~{estimate_seconds(board):.0f} s (est.)",
                       problems=[list(p) for p in found], scenes=len(board.scenes), answer=answer)
            (folder / f"{slug(name)}.json").write_text(json.dumps(
                {"topic": topic, "request": request, "model": model, "board": board.model_dump()}, indent=1),
                encoding="utf-8")
            (folder / f"{slug(name)}.check.txt").write_text(video_rules.check_text(found, board, plan),
                                                            encoding="utf-8")
        rows.append(row)
        print(f"  -> {row['status']}, {len(row['problems'])} problems", flush=True)
    return rows


def storyboards(topics, stamp):
    folder = RESULTS / "storyboards" / stamp
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, topic, request in topics:
        print(f"\n=== {name}: writing the storyboard", flush=True)
        started = time.time()
        board, model, fallback, error = write_one(name, topic, request)
        row = {"topic": name, "model": model or "-", "fallback": fallback, "plan": "",
               "length": "", "problems": [], "status": error or "ok", "seconds_taken": round(time.time() - started)}
        if board is not None:
            found, plan = check_board(board, topic, request)
            row.update(plan=plan.topic if plan else "none", length=f"~{estimate_seconds(board):.0f} s (est.)",
                       problems=[list(p) for p in found], scenes=len(board.scenes))
            (folder / f"{slug(name)}.json").write_text(json.dumps(
                {"topic": topic, "request": request, "model": model, "fallback": fallback,
                 "board": board.model_dump()}, indent=1), encoding="utf-8")
            (folder / f"{slug(name)}.check.txt").write_text(video_rules.check_text(found, board, plan),
                                                            encoding="utf-8")
        rows.append(row)
        print(f"  -> {row['status']}, {len(row['problems'])} problems, model {row['model']}", flush=True)
    return rows


def render(topics, stamp):
    out_dir = Path("videos") / "regression" / stamp
    rows = []
    for name, topic, request in topics:
        print(f"\n=== {name}: rendering (quality {settings.video_quality()})", flush=True)
        started = time.time()
        saved = None if ARGS.new_storyboard else last_storyboard(name)
        if saved:
            board, model, fallback, source = saved
            print(f"  (the storyboard of {source.parent.name}, written by {model})", flush=True)
            providers.start_record()
            error = ""
        else:
            board, model, fallback, error = write_one(name, topic, request)
        row = {"topic": name, "model": model or "-", "fallback": fallback, "plan": "", "length": "",
               "problems": [], "status": error or "ok", "video": ""}
        if board is not None:
            token = video_tools.REQUEST.set(request)
            try:
                result = video_tools._make_from_board(topic, board)
            except Exception as e:
                result = {"error": f"{type(e).__name__}: {str(e)[:100]}"}
            finally:
                video_tools.REQUEST.reset(token)
            if "error" in result:
                row["status"] = f"failed: {result['error'][:90]}"
            else:
                video = Path(result["saved_to"])
                out_dir.mkdir(parents=True, exist_ok=True)
                for f in video.parent.glob(video.stem + ".*"):       # the mp4, its script, captions, check
                    shutil.move(str(f), out_dir / f.name)
                video = out_dir / video.name
                check = video.with_suffix(".check.txt")
                problems = []
                for line in check.read_text(encoding="utf-8").splitlines() if check.exists() else []:
                    m = re.match(r"\[(?:scene (\d+)|video)\] ([^:]+): (.*)", line)
                    if m:
                        problems.append([int(m.group(1) or 0), m.group(2), m.group(3)])
                seconds = video_rules.video_seconds(video)
                plan = lesson_plans.board_plan(board, request)
                row.update(plan=plan.topic if plan else "none", problems=problems,
                           length=f"{seconds:.0f} s" if seconds else "?", video=str(video.resolve()))
                later = [u for u in providers.recorded() if u not in model]
                if later:
                    row["beats_model"] = ", ".join(later)
        row["seconds_taken"] = round(time.time() - started)
        rows.append(row)
        print(f"  -> {row['status']}, {len(row['problems'])} problems, {row['length']}", flush=True)
    return rows


def table(rows, mode):
    head = ["topic", "storyboard model", "fallback", "plan", "length", "problems", "status"]
    lines = []
    for r in rows:
        kinds = {}
        for _, rule, _ in r["problems"]:
            kinds[rule] = kinds.get(rule, 0) + 1
        summary = f"{len(r['problems'])}" + (f" ({', '.join(f'{k} {n}' for k, n in sorted(kinds.items()))})"
                                             if kinds else "")
        lines.append([r["topic"], r["model"].replace("Gemini · ", ""), "yes" if r["fallback"] else "no",
                      r["plan"] or "-", r["length"] or "-", summary, r["status"]])
    widths = [max(len(str(x)) for x in col) for col in zip(head, *lines)]
    out = [f"RouSanGPT video regression, {mode}, {datetime.now():%Y-%m-%d %H:%M}",
           f"best model: {BEST or '-'}; Groq: {'on' if providers.groq_on() else 'off'}; "
           f"quality: {settings.video_quality()}; detail: {video_beats.detail_level(None)}", ""]
    out.append("  ".join(h.ljust(w) for h, w in zip(head, widths)))
    out.append("  ".join("-" * w for w in widths))
    out += ["  ".join(str(x).ljust(w) for x, w in zip(line, widths)) for line in lines]
    for r in rows:
        if r.get("answer"):
            out.append(f"\n{r['topic']}, the chat says: {r['answer']}")
        if r.get("video"):
            out.append(f"\n{r['topic']}: {r['video']}")
        if r["problems"]:
            out.append(f"\n{r['topic']}, problems:")
            out += [f"  [{'scene ' + str(k) if k else 'video'}] {rule}: {p}" for k, rule, p in r["problems"]]
    return "\n".join(out) + "\n"


def compare(rows, mode):
    """Lines saying which topics got worse or better than the last run of this mode."""
    old = sorted(RESULTS.glob(f"*_{mode}.json"))
    if not old:
        return ""
    before = {r["topic"]: r for r in json.loads(old[-1].read_text(encoding="utf-8"))["rows"]}
    notes = []
    for r in rows:
        b = before.get(r["topic"])
        if not b or b["status"] != "ok" or r["status"] != "ok":
            continue
        d = len(r["problems"]) - len(b["problems"])
        if d:
            notes.append(f"  {r['topic']}: {'WORSE' if d > 0 else 'better'} ({len(b['problems'])} -> "
                         f"{len(r['problems'])} problems)")
    return f"\ncompared with {old[-1].name}:\n" + ("\n".join(notes) or "  no topic changed") + "\n"


def main():
    topics = pick(ARGS.one) if ARGS.one else TOPICS
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    mode = "requests" if ARGS.requests else "storyboards" if ARGS.storyboard_only else "videos"
    rows = request_cases(stamp) if ARGS.requests else \
        storyboards(topics, stamp) if ARGS.storyboard_only else render(topics, stamp)
    text = table(rows, mode)
    text += compare(rows, mode) if not ARGS.one else ""
    RESULTS.mkdir(parents=True, exist_ok=True)
    name = f"{stamp}_{slug(ARGS.one) + '_' if ARGS.one else ''}{mode}"
    (RESULTS / f"{name}.txt").write_text(text, encoding="utf-8")
    (RESULTS / f"{name}.json").write_text(json.dumps({"mode": mode, "when": stamp, "rows": rows}, indent=1),
                                          encoding="utf-8")
    print("\n" + text)
    print(f"saved: {RESULTS / (name + '.txt')}")
    return 1 if any(r["status"] != "ok" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
