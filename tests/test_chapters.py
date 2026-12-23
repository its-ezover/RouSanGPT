"""Whole chapters as one lesson: which chapter a request means, the pieces, the voice that is put together from
several recordings, and how the page joins them (web/player/chapter.js, with node).

    python tests/test_chapters.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp(prefix="rousangpt-chapters-")
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

import binaries  # noqa: E402
import chapter_lessons  # noqa: E402
import course_guide  # noqa: E402
import course_map  # noqa: E402
import lesson_player  # noqa: E402
import lesson_video  # noqa: E402
import server  # noqa: E402

failed = 0


def check(name, ok, got=None):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or got is None else f"\n        got: {got}"), flush=True)
    failed += not ok


# ---------- which chapter does the student mean? ----------
N, C, S, NL, IL, SL = "networks", "crypto", "security", "netlab", "infolab", "seclab"
for text, before, wanted in [
        ("make a video about chapter 3", (), (N, 3)), ("Make a video with the whole chapter 9 of cryptography", (), (C, 9)), ("explain the whole chapter about the transport layer", (), (N, 3)),
        ("video of chapter 12", (), (C, 12)), ("a video of ch. 5 in crypto", (), (C, 5)), ("\u0627\u0639\u0645\u0644 \u0641\u064a\u062f\u064a\u0648 \u0639\u0646 \u0634\u0627\u0628\u062a\u0631 3", (), (N, 3)),
        ("make a video about the whole chapter", (), ""), ("make a video about the whole chapter", ("What is NAT?",), (N, 4)), ("make a video about chapter 14", (), ""), ("make a video about chapter 10", (), (S, 10)), ("make a video about chapter 1 of network security", (), (S, 1)), ("explain the whole chapter about kerberos", (), (S, 16)),
        ("a video about the NAT part of chapter 4", (), None), ("make a video about chapter 3 slide 51", (), None), ("make a video about NAT", (), None), ("make a video about question 5 of chapter 3", (), None),
        ("make a video about the whole network security lab", (), (SL, 0)), ("make a video about the whole information security lab", (), (IL, 0)), ("make a video about the whole networks lab", (), (NL, 0)), ("a video with everything hands-on about wireshark", (), (NL, 4)),
        ("make a video about chapter 2 of the network security lab", (), (SL, 2)), ("video of chapter 4 of the computer networks lab", (), (NL, 4)), ("video about chapter 2 of NES 455", (), (IL, 2)), ("\u0641\u064a\u062f\u064a\u0648 \u0639\u0646 \u0644\u0627\u0628 \u0627\u0644\u0646\u062a\u0648\u0631\u0643 \u0643\u0627\u0645\u0644", (), (NL, 0)),
        ("make a video about all the crypto tools", (), (C, 40)), ("make a video about the practical part", (), "")]:
    got = chapter_lessons.asked(text, before)
    check(f"asked: {text[:60]!r}{' after ' + repr(before[0]) if before else ''} -> {wanted!r}", got == wanted, got)

# ---------- the pieces ----------
chapters = [(c["course"], h["chapter"], h) for c in course_guide.overview()["courses"] for h in c["chapters"]]
check("every chapter has an opening of its own", all((c, n) in chapter_lessons.OPENINGS for c, n, _ in chapters), [(c, n) for c, n, _ in chapters if (c, n) not in chapter_lessons.OPENINGS])
chapters += [(lab, 0, {"topics": [t for c, _, h in chapters if c == lab for t in h["topics"]], "lesson": next(c["whole"] for c in course_guide.overview()["courses"] if c["course"] == lab)}) for lab in sorted(course_map.LABS)]     # a whole lab
made = {(c, n): chapter_lessons.chapter(c, n) for c, n, _ in chapters}
check("a chapter has all its topics, in the order of the course", all([i["topic"] for i in made[c, n]["items"]] == [t["id"] for t in h["topics"]] for c, n, h in chapters))
waiting = lesson_player.waiting()


def heard(x):
    return x and (x["voice"] or x["topic"] in waiting)


check("every piece of every chapter has its voice", all(heard(x) for m in made.values() for x in (m["first"], m["last"], *(i["lesson"] for i in m["items"]))),
      [k for k, m in made.items() if not all(heard(x) for x in (m["first"], m["last"], *(i["lesson"] for i in m["items"])))])
silent = [i["topic"] for m in made.values() for i in m["items"] if i["topic"] in chapter_lessons.written() and not i["more"]]
check("the details of every topic have their voice, too", not silent, silent[:5])
check("a practical part is not called a chapter with a number", "Chapter" not in made[C, course_map.HANDS_ON]["title"] and "Chapter" not in json.dumps(made[C, course_map.HANDS_ON]["first"]["scenes"]))
check("a whole lab has the name of the lab, and a course has no chapter 0", made[NL, 0]["title"] == "Computer Networks Lab" and chapter_lessons.chapter(N, 0) is None and chapter_lessons.card(SL, 0)["lab"])
check("there is no chapter 99", chapter_lessons.chapter(N, 99) is None and chapter_lessons.card(N, 99) is None and chapter_lessons.full("no_such_topic") is None)
check("the card knows how long a chapter takes", all(chapter_lessons.card(c, n)["minutes"] == h["lesson"] for c, n, h in chapters))

# ---------- the server ----------
app = TestClient(server.app, base_url="http://127.0.0.1:8765")
check("/api/chapter-lesson gives the pieces", app.get("/api/chapter-lesson/networks-3").json()["title"] == made[N, 3]["title"] and app.get("/api/chapter-lesson/networks-99").status_code == 404)
check("/api/full-lesson gives one topic with everything", app.get("/api/full-lesson/nat").json()["items"][0]["topic"] == "nat" and app.get("/api/full-lesson/no_such_topic").status_code == 404)

# ---------- the page puts them together ----------
node = shutil.which("node")
if node:
    program = """const fs = require("fs"), together = new Function(fs.readFileSync(process.argv[1], "utf8") + "; return together;")(), all = JSON.parse(fs.readFileSync(0, "utf8"));
      console.log(JSON.stringify(all.map(function (d) { const l = together(d); return { topics: l.topics, scenes: l.scenes.length, of: l.scenes.map(function (s) { return s.topic; }), voice: l.voice && { seconds: l.voice.seconds, parts: l.voice.parts, at: l.voice.scenes.map(function (s) { return s.at; }) }, long: l.long }; })));"""
    data = [d for d in [*made.values(), chapter_lessons.full("nat")] if not any(x and x["topic"] in waiting for x in (d.get("first"), d.get("last"), *(p for i in d["items"] for p in (i["lesson"], i["more"]))))]
    if not data:
        print("(all chapters wait for their voice: how the page joins the recordings was not checked)")
    run = subprocess.run([node, "-e", program, str(ROOT / "web" / "player" / "chapter.js")], input=json.dumps(data), capture_output=True, text=True, encoding="utf-8")
    joined = json.loads(run.stdout) if run.returncode == 0 else []
    check("chapter.js puts every chapter together", len(joined) == len(data), run.stderr[-400:])
    bad = []
    for d, j in zip(data, joined):
        pieces = [d.get("first"), *(x for i in d["items"] for x in (i["lesson"], i["more"])), d.get("last")]
        pieces = [p for p in pieces if p]
        parts, at = j["voice"]["parts"], j["voice"]["at"]
        if (j["scenes"] != sum(len(p["scenes"]) for p in pieces) or abs(j["voice"]["seconds"] - sum(p["voice"]["seconds"] for p in pieces)) > .5 or parts[0]["from"] != 0
                or any(abs(a["to"] - b["from"]) > .001 for a, b in zip(parts, parts[1:])) or at != sorted(at) or [t["topic"] for t in j["topics"]] != [i["topic"] for i in d["items"]]
                or any(lesson_player.voice_file(p["file"]) is None for p in parts)):
            bad.append(d["id"])
    check("no scene is missing, and the voice has no gap", (joined or not data) and not bad, bad)
    if joined and binaries.find_tool("ffmpeg"):
        parts = joined[-1]["voice"]["parts"]
        with tempfile.TemporaryDirectory() as folder, wave.open(str(lesson_video.joined(parts, Path(folder)))) as sound:
            long = sound.getnframes() / sound.getframerate()
        check("one sound file for the MP4, exactly as long as the lesson", abs(long - joined[-1]["voice"]["seconds"]) < .01, (long, joined[-1]["voice"]["seconds"]))
else:
    print("(node is not installed: how the page joins the pieces was not checked)")

print(f"\n{failed} failed" if failed else "\nall passed")
sys.exit(1 if failed else 0)
