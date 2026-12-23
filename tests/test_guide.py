"""The course guide, the animations, the live lessons, practice and progress, without a browser and without AI.

    python tests/test_guide.py          (tests/check_pictures.py looks at the pictures themselves)
"""
import contextlib
import io
import json
import os
import random
import re
import sys
import tempfile
from pathlib import Path

os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp(prefix="rousan-guide-")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import course_guide  # noqa: E402
import course_map  # noqa: E402
import guide_films  # noqa: E402
import lesson_player  # noqa: E402
import plan_router  # noqa: E402
import practice  # noqa: E402
import progress  # noqa: E402

failed = []


def check(what, ok, got=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or got == "" else f"\n        got: {str(got)[:600]}"), flush=True)
    if not ok:
        failed.append(what)


# ---------- the guide ----------
with contextlib.redirect_stdout(io.StringIO()):
    overview = course_guide.overview()
    pages = {t["id"]: course_guide.page(t["id"]) for t in course_guide.topics()}
hidden = [t["id"] for t in course_map.topics() if plan_router.exercise(t)]
check("guide: the three courses and the three labs, all chapters in order", [c["course"] for c in overview["courses"]] == ["networks", "netlab", "crypto", "security", "infolab", "seclab"]
      and all([x["chapter"] for x in c["chapters"]] == sorted(x["chapter"] for x in c["chapters"]) for c in overview["courses"]))
check(f"guide: {len(pages)} topics can be read", len(pages) >= 130 and all(p and p["sections"] and all(s["text"] for s in p["sections"]) for p in pages.values()))
check("guide: the course's own exercises stay hidden", len(hidden) == 8 and not set(hidden) & set(pages) and all(course_guide.page(t) is None for t in hidden), hidden)
check("guide: every topic says what to remember and asks a question", not [t for t, p in pages.items() if not p["remember"] or not p["question"]],
      [t for t, p in pages.items() if not p["remember"] or not p["question"]])
caches = [course_guide._plan, lesson_player._short, lesson_player._seconds]          # one place too few, and everything is read again and again: 6 seconds to open the guide
check("guide: every topic has its place in the caches", all((c := f.cache_info()).maxsize is None or c.maxsize > 2 * c.currsize for f in caches), [f.cache_info() for f in caches])
check("guide: before and next lead through a whole course", all((p["next"] is None or pages[p["next"]["id"]]["before"]["id"] == t) for t, p in pages.items()))
blob = " ".join(x for p in pages.values() for s in p["sections"] for x in s["text"])
left = re.findall(r".{20}\b[A-Za-z] minus 1\b.{10}", blob)         # (what is part of something longer stays in words)
check("guide: spoken maths is written with signs", len(left) < 12 and "− 1" in blob and not re.search(r"\bc of [a-z], [a-z]\b", blob), left)
check("guide: signs are only used where they are right", course_guide.readable("n minus 1 is 5") == "n − 1 is 5" and "minus" in course_guide.readable("N times 1 minus p"))
check("guide: no empty words of the plan format", not re.search(r"\{\w+\}|\bNone\b(?! of)|\bnan\b", blob), re.findall(r".{20}(?:\{\w+\}|\bNone\b(?! of)).{10}", blob)[:4])

# ---------- the animations ----------
films = guide_films.written()
wrong = [f"{t}/{k}" for t, x in films.items() for k in x if t not in pages or int(k) >= len(course_guide._plan(t).scenes)
         or course_guide._plan(t).scenes[int(k)] is course_guide._summary(course_guide._plan(t))]
check(f"films: {sum(map(len, films.values()))} written animations, each at a section that exists", sum(map(len, films.values())) >= 250 and not wrong, wrong)
check("films: every topic of the guide has an animation or a figure", not [t for t, p in pages.items() if not any(s["film"] or s["picture"] is not None for s in p["sections"])],
      [t for t, p in pages.items() if not any(s["film"] or s["picture"] is not None for s in p["sections"])])
import video_tools  # noqa: E402
check("films: every message exchange of the course becomes one", all(guide_films.exchange(n) for n in video_tools.SEQUENCES) and guide_films.exchange("nothing") is None)
long = [f"{t}/{k}: {b['say']}" for t, x in films.items() for k, f in x.items() if "scenes" in f for s in f["scenes"] for b in s["beats"] if sum(any(c.isalnum() for c in w) for w in b["say"].split()) > 45]
check("films: captions are short", not long, long[:3])
try:
    guide_films.parse("# nat/1 network | X\nnode a laptop 0 0 | A\nnod b laptop 0 0 | B\n")
    said = ""
except ValueError as e:
    said = str(e)
check("films: a mistake in the text format names its line", "line 3" in said, said)
grid = guide_films.parse('# nat/1 board | X\ngrid m .1 .2 .1 .3 90 80 | a b | _ d {"kind":"good"}\n> Hello.\nlight m1..m2 m4\n')["nat"]["1"]["scenes"][0]
check("films: a grid is a table of boxes, and m1..m2 stands for all between", [b["id"] for b in grid["setup"]["boxes"]] == ["m1", "m2", "m4"]
      and grid["setup"]["boxes"][2]["y"] == .5 and grid["setup"]["boxes"][0]["kind"] == "good" and grid["beats"][0]["do"] == [["light", "m1", "m2", "m4"]], grid)

# ---------- the worked examples: the tables that are written by hand say what the calculators say ----------
def table(topic, section):
    return films[topic][str(section)]["scenes"][0]["setup"]["rows"]


def number(text):
    return float(re.sub(r"[^\d.]", "", text))


import ipaddress  # noqa: E402
from math import comb  # noqa: E402

import visual_kit  # noqa: E402
crc = [r[1] for r in table("error_detection", 3)]
value = [int(x.replace("_", "0"), 2) for x in crc]
check("worked: CRC, every line is the XOR of the two above it", all(value[k] == value[k - 1] ^ value[k - 2] for k in (2, 4, 6, 8)) and f"R = {crc[8][-3:]}" in visual_kit.build("crc", ["101110", "1001"])["result"], crc)
check("worked: RSA, the numbers that were tried for d", all(int(r[1]) == 3 * int(r[0]) and int(r[2]) == 3 * int(r[0]) % 40 for r in table("rsa", 2)) and table("rsa", 2)[-1][2] == "1")
check("worked: Miller-Rabin", [int(r[2]) for r in table("miller_rabin", 2)] == [pow(671, 27 * 2 ** k, 1729) for k in range(3)])
net = ipaddress.ip_interface("200.23.16.42/23")
want = [net.ip, net.netmask, net.network.network_address, net.network.broadcast_address]
check("worked: one subnet, all its numbers", [(r[1], r[2]) for r in table("ip_subnetting", 5)] == [(" ".join(f"{b:08b}" for b in a.packed[2:]), str(a)) for a in want])
times = visual_kit.build("http_response_time", ["100", "10", "0", "5"])["result"]
check("worked: the four ways of HTTP", [r[2] for r in table("persistent_http", 9)] == re.findall(r"\d+ ms", times), times)
F, server, down, up = 15000, 30, 2, 1
check("worked: files for 10, 100 and 1000 people", all(round(number(r[1])) == max(n * F / server, F / down) and round(number(r[2])) == round(max(F / server, F / down, n * F / (server + n * up)))
      for r in table("p2p_file_distribution", 3) for n in [number(r[0])]), table("p2p_file_distribution", 3))
chart = films["circuit_switching"]["2"]["scenes"][0]["setup"]["chart"]["values"]
check("worked: 35 users on a link for 10", all(abs(v - 100 * comb(35, k) * .1 ** k * .9 ** (35 - k)) < .06 for k, v in enumerate(chart)), chart)

# ---------- the live lessons ----------
engine = (ROOT / "web" / "player" / "engine.js").read_text(encoding="utf-8")
quiet = re.search(r"const LEAD = ([\d.]+), TAIL = ([\d.]+);", engine)
check("lessons: the recorder and the player leave the same quiet moments", (float(quiet[1]), float(quiet[2])) == (lesson_player.LEAD, lesson_player.TAIL), quiet)
ids, lessons = lesson_player.ids(), {t: lesson_player.ready(t) for t in lesson_player.every()}
check("lessons: at least the three long ones", {"go_back_n", "encapsulation", "tcp_congestion_control"} <= set(ids), ids)
check(f"lessons: all {len(pages)} topics of the guide have one", set(lessons) == set(pages) and all(lessons.values()), [t for t in pages if not lessons.get(t)])
wrong = {t: found[:3] for t, lesson in lessons.items() if (found := lesson_player.problems(lesson))}
check("lessons: nothing for an author to repair", not wrong, list(wrong.items())[:4])
wrong = []
for t, lesson in lessons.items():
    voice = lesson["voice"]
    if not voice and t in lesson_player.waiting():         # its words are new, and somebody knows it
        continue
    if not voice or len(voice["scenes"]) != len(lesson["scenes"]) or not lesson_player.voice_file(voice["file"]):
        wrong.append(t)
        continue
    starts = [s["at"] for s in voice["scenes"]] + [voice["seconds"]]
    if starts[0] != 0 or any(b - a < s["seconds"] for a, b, s in zip(starts, starts[1:], voice["scenes"])):
        wrong.append(f"{t}: times")
check("lessons: each has its voice, one recording that belongs to these words", not wrong, wrong[:6])
names = {*lesson_player.every(), *lesson_player.every_more()}
old = sorted({f.name.split(".")[0] for f in lesson_player.VOICE.iterdir()} - names - {"to_record"})
check("lessons: no recording is left over from a lesson that is gone", not old, old)
missing = [(t, b["say"], " ".join(w[0] for w in v["words"])) for t, lesson in lessons.items() if lesson["voice"] for s, vs in zip(lesson["scenes"], lesson["voice"]["scenes"])
           for b, v in zip(s["beats"], vs["beats"]) if b.get("say") and " ".join(w[0] for w in v["words"]) != " ".join(b["say"].split())]
check("lessons: the captions have every word, also those the voice shortens", not missing, missing[:2])
short = {t: x for t, x in lessons.items() if x.get("short")}
odd = [t for t, x in short.items() if x["scenes"][0]["stage"] != "hello" or x["scenes"][-1]["title"] != "Remember" or sum(bool(b.get("question")) for s in x["scenes"] for b in s["beats"]) != 1]
check(f"lessons: the {len(short)} short ones begin with a hello, ask one question, and end with what to remember", len(short) >= 120 and not odd, odd)
stiff = [(t, b["say"]) for t, x in lessons.items() for s in x["scenes"] for b in s["beats"]
         if "\u2192" in b.get("say", "") or (m := re.match(r"[A-Z][\w' .-]{1,30} to [A-Z][\w' .-]{1,30}: ", b.get("say", ""))) and ". " not in m[0] and " from " not in m[0]]
check("lessons: the voice tells a story, it doesn't read out arrows", not stiff, stiff[:3])
odd = [(t, b["say"]) for t, x in short.items() for s in x["scenes"] for b in s["beats"] if not re.search(r"[.?!:,]$", b.get("say", "."))]
check("lessons: every sentence ends like one", not odd, odd[:3])
import needs  # noqa: E402

drawn = set(re.findall(r'kind === "([a-z]+)"', (ROOT / "web" / "player" / "engine.js").read_text(encoding="utf-8")))
drawn |= set(re.findall(r"^  ([a-z]+)\(i\) \{", (ROOT / "web" / "player" / "engine.js").read_text(encoding="utf-8"), re.M))        # MORE_ICONS
used = {(n.get("icon"), t) for t, x in lessons.items() for sc in x["scenes"] for n in sc.get("setup", {}).get("nodes", [])} | {(h[0], t) for t, x in lessons.items() for sc in x["scenes"] for h in sc.get("setup", {}).get("hosts", [])}
check("lessons: every device has a picture, not only an empty box", all(i in drawn or i in ("none", "", None) for i, _ in used), sorted((str(i), t) for i, t in used if i not in drawn)[:5])
import own_lessons  # noqa: E402

check("lessons of the AI: it may only ask for devices that can be drawn", set(own_lessons.ICONS) <= drawn, set(own_lessons.ICONS) - drawn)
known = {t["id"] for t in course_guide.topics()}
lost = [(t, n) for t, first in needs.FIRST.items() for n in (t, *first) if n not in known]
check("read this first: every link leads to a topic, and never in a circle", not lost and all(t not in needs.first(n) for t, first in needs.FIRST.items() for n in first), lost)
card = lesson_player.card("aes_subbytes")
check("lessons: the list of the guide knows how long they are", lesson_player.minutes().get("aes_subbytes") == card["minutes"] and
      all(t["lesson"] for c in course_guide.overview()["courses"] for h in c["chapters"] for t in h["topics"]), card)
check("captions: 'is not' said as \"isn't\" is still shown as 'is not'", lesson_player.caption_words("It is not here - yes.", [("It", 0, 1), ("is", 1, 2), ("here", 2, 3), ("yes.", 3, 4)])
      == [["It", 0, 1], ["is not", 1, 2], ["here -", 2, 3], ["yes.", 3, 4]])

# ---------- practice ----------
bank = practice.bank()
check("practice: every topic of the guide has questions", not [t for t in pages if t not in practice.topics()], [t for t in pages if t not in practice.topics()])
odd = []
for topic, items in bank.items():
    for q in items:
        options = [q["right"][0], *(w[0] for w in q["wrong"])]
        if len(q["wrong"]) < 2 or len(set(o.lower() for o in options)) != len(options) or not all(w[1] for w in q["wrong"]) or not q["right"][1]:
            odd.append((topic, q["q"]))
check(f"practice: {sum(map(len, bank.values()))} written questions, each wrong answer with its reason", not odd, odd[:3])
practice._load()
bad = {}
for topic, makers in practice.MAKERS.items():
    for make in makers:
        for hard in (False, True):
            for seed in range(25):
                try:
                    q = make(random.Random(f"{topic}{seed}{hard}"), hard)
                except practice.Again:
                    continue
                except Exception as e:  # noqa: BLE001
                    bad[make.__name__] = f"{type(e).__name__}: {e}"
                    continue
                texts = [q["right"]["text"], *(w["text"] for w in q["wrong"])]
                words = q["question"] + " ".join([*q["steps"], *texts, *(w["why"] for w in q["wrong"])])
                if len({t.lower() for t in texts}) != len(texts) or not all(w["why"] for w in q["wrong"]) or not q["hint"] or re.search(r"None|\bnan\b|\binf\b|\.0{3,}", words):
                    bad[make.__name__] = words[:200]
check(f"practice: {sum(map(len, practice.MAKERS.values()))} kinds of number questions, 50 of each without a fault", not bad, list(bad.items())[:3])
one = course_guide.practice_round("ip_subnetting", 5)
check("practice: a round about one topic", one["title"] and len(one["questions"]) == 5 and all(q["topic"] == "ip_subnetting" for q in one["questions"]))
chapter = course_guide.practice_round("networks-3", 6)
check("practice: a round about a chapter", len(chapter["questions"]) == 6 and all(course_map.by_id(q["topic"])["chapter"] == 3 for q in chapter["questions"]), chapter["title"])
exam = course_guide.practice_round("exam-networks", 12)
check("practice: an exam round takes every chapter, with the harder numbers", len(exam["questions"]) == 12 and exam["level"] == 2
      and {course_map.by_id(q["topic"])["chapter"] for q in exam["questions"]} == {1, 2, 3, 4, 5, 6}, [q["topic"] for q in exam["questions"]])
check("practice: an exam round for cryptography", {course_map.by_id(q["topic"])["course"] for q in course_guide.practice_round("exam-crypto", 12)["questions"]} == {"crypto"})
some = course_guide.practice_round("exam-crypto-6.7", 12)
check("practice: only the chapters that the student chose", {course_map.by_id(q["topic"])["chapter"] for q in some["questions"]} == {6, 7} and len(some["questions"]) == 12 and some["level"] == 2, [q["topic"] for q in some["questions"]])
check("practice: the tools of a course, when they are chosen, and a chapter that isn't there", course_guide.practice_round("exam-crypto-40", 5) and course_guide.practice_round("exam-crypto-77", 5) is None and course_guide.practice_round("exam-netlab-2", 5, 1)["level"] == 1)
check("practice: unknown names are refused", all(course_guide.practice_round(x) is None for x in ("exam-history", "networks-99", "ch1_hw_delay", "nothing")))
q = practice.question("nat", 7)
check("practice: the same seed gives the same question", q == practice.question("nat", 7))

# ---------- docs/lessons.md: its examples work ----------
doc = (ROOT / "docs" / "lessons.md").read_text(encoding="utf-8")
blocks = re.findall(r"```(\w+)\n(.*?)```", doc, re.S)
film = next(b for kind, b in blocks if kind == "text" and "node pc" in b)
check("docs: the example of an animation can be read", list(guide_films.parse(film)["nat"]) == ["2"]
      and len(guide_films.parse(film)["nat"]["2"]["scenes"][0]["beats"]) == 2)
film = guide_films.parse(next(b for kind, b in blocks if kind == "text" and "table gcd" in b))["divisibility_gcd"]["3"]["scenes"][0]
check("docs: the example of a worked table too", film["setup"]["rows"][0] == ["710", "310", "2", "90"] and film["setup"]["columns"][3] == "left over" and len(film["beats"]) == 2, film)
lesson = json.loads(next(b for kind, b in blocks if kind == "json" and '"scenes"' in b).replace("[ ... ]", "[]"))
click = json.loads(next(b for kind, b in blocks if kind == "json" and '"choices"' in b))
lesson["scenes"][0]["beats"].append(click)
check("docs: the example of a lesson is one", lesson_player.problems(lesson) == [], lesson_player.problems(lesson))
stages = (ROOT / "web" / "player").rglob("*.js")
known = {m for f in stages for m in re.findall(r"^  on_([a-z]+)\(", f.read_text(encoding="utf-8"), re.M)}
named = {m for row in re.findall(r"^\| `(?:network|timeline|packet|wire|bus|board|table)` \|.*?\| (`.*) \|$", doc, re.M) for m in re.findall(r"`([a-z]+)", row)}
check(f"docs: every action it names exists ({len(named)})", named and named <= known, named - known)

# ---------- the web version: its page can be put together from the app's page ----------
import importlib.util  # noqa: E402
data_dir = os.environ.get("ROUSANGPT_DATA_DIR")
spec = importlib.util.spec_from_file_location("site_build", ROOT / "site" / "build.py")
site_build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(site_build)
if data_dir:
    os.environ["ROUSANGPT_DATA_DIR"] = data_dir
out = Path(tempfile.mkdtemp(prefix="rousangpt-site-test-"))
(out / "data").mkdir()
site_build.page_files(out)
html = (out / "index.html").read_text(encoding="utf-8")
check("site: the page has the app's functions and all scripts", all(f"function {f}(" in html for f in site_build.FUNCTIONS) and "/static/" not in html
      and all((out / f).is_file() for f in re.findall(r'<script src="([^"]+)"', html)), re.findall(r'<script src="([^"]+)"', html))

# ---------- progress ----------
day, now = 86400, 1_800_000_000
check("progress: a new topic", progress.status("dns") == "new" and "dns" not in progress.review())
progress.note("dns", "read", now)
check("progress: read is seen, not known", progress.status("dns") == "seen")
progress.note("dns", "wrong", now)
check("progress: a wrong answer puts it on the list", progress.status("dns") == "again" and "dns" in progress.review())
for k in range(5):
    progress.note("dns", "right", now + 60 * k)
check("progress: five right answers in five minutes are one box, not five", progress.everything()["dns"]["box"] == 1, progress.everything()["dns"])
at = now
for _ in range(4):
    at = progress.everything()["dns"]["due"] + 60
    progress.note("dns", "right", at)
check("progress: every time it was still known, it waits longer (1, 3, 7, 16, 35 days)", progress.everything()["dns"]["box"] == 5
      and progress.everything()["dns"]["due"] - at == 35 * day, progress.everything()["dns"])
try:
    progress.note("dns", "drop table")
    check("progress: unknown events are refused", False)
except ValueError:
    check("progress: unknown events are refused", True)

print(f"\n{len(failed)} failed" if failed else "\nall good")
sys.exit(1 if failed else 0)
