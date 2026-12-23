"""Build the web version of the course guide: a folder of files that any browser opens, without the app.

    python site/build.py [output folder, default: site/out]

It has the guide with all topics, their animations, the lessons with their voice, practice and the labs. It
has no tutor, no slides and none of the student's files. Put the folder on any web space (GitHub Pages is
free), or open its index.html. What belongs to a chapter is one file, and so are about five minutes of voice:
a phone loads little at a time, and the folder has fewer than 256 files (some web spaces allow no more).
"""
import base64
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp(prefix="rousangpt-site-")       # never the student's own data
sys.path.insert(0, str(ROOT))

import binaries  # noqa: E402
import chapter_lessons  # noqa: E402
import course_guide  # noqa: E402
import course_map  # noqa: E402
import lesson_player  # noqa: E402
import practice  # noqa: E402

FUNCTIONS = ("esc", "el", "mathText", "mathScripts", "md", "lessonPicture")           # shared with the app's page
PIECE = 0.1                               # seconds: every recording fills whole pieces, so that its place in the file is exact
IDEAS_AND_NUMBERS = {1: 10, 2: 8}         # how many number questions of each kind and level
HERE = Path(__file__).resolve().parent


def write_part(out, name, data):
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace("\u2028", " ").replace("\u2029", " ")
    file = re.sub(r"^(?:guide|practice|lessons|more)-(?=.+-\d+$)", "", name)          # (site.js, part(), has the same rule)
    with (out / "data" / f"{file}.js").open("a", encoding="utf-8") as f:
        f.write(f"PART[{json.dumps(name)}]={text};\n")


def page_files(out):
    """index.html with the app's own styles and functions, and the scripts it shares with the app."""
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    style = re.search(r"<style>\n(.*?)</style>", page, re.S)[1].replace("/static/", "")
    code = "\n".join(re.findall(r"^const (?:MATH|SUP|SUB|GREEK|lessonFiles)[^\n]*", page, re.M))
    for name in FUNCTIONS:
        code += "\n" + re.search(rf"^function {name}\(.*?^}}\n", page, re.S | re.M)[0]
    scripts = re.findall(r'<script src="/static/((?:player|guide)/[^"]+)"></script>', page)
    html = (HERE / "template.html").read_text(encoding="utf-8")
    html = html.replace("/* APP STYLE */", style).replace("/* APP FUNCTIONS */", code)
    html = html.replace("<!-- SCRIPTS -->", "\n".join(f'<script src="{Path(s).name}"></script>' for s in scripts))
    (out / "index.html").write_text(html, encoding="utf-8")
    for s in scripts:
        shutil.copyfile(ROOT / "web" / s, out / Path(s).name)
    for s in ("player/player.css", "guide/guide.css", "guide/first-capture.pcap", "logo-mark.png"):
        shutil.copyfile(ROOT / "web" / s, out / Path(s).name)
    shutil.copyfile(HERE / "site.js", out / "site.js")
    (out / "fonts").mkdir()
    shutil.copyfile(ROOT / "web" / "fonts" / "Inter.woff2", out / "fonts" / "Inter.woff2")


def guide_files(out):
    """The pages of the guide and the questions, one file for each chapter."""
    from PIL import Image
    everything = course_guide.overview()
    for course in everything["courses"]:
        for chapter in course["chapters"]:
            pages, questions = {}, {}
            for t in chapter["topics"]:
                topic = t["id"]
                page = course_guide.page(topic)
                for s in page["sections"]:
                    s["slide"] = None                                 # the lecture slides are not ours to publish
                    if s["picture"] is not None and not s["film"]:
                        drawn = course_guide.picture(topic, s["picture"])
                        s["picture"] = None
                        if drawn:
                            small = io.BytesIO()
                            Image.open(drawn).convert("RGB").save(small, "WEBP", quality=84, method=6)
                            s["picture"] = "data:image/webp;base64," + base64.b64encode(small.getvalue()).decode()
                pages[topic] = page
                questions[topic] = questions_of(topic)
            name = f"{course['course']}-{chapter['chapter']}"
            write_part(out, f"guide-{name}", pages)
            write_part(out, f"practice-{name}", questions)
    lessons = [lesson_player.card(topic) for topic in lesson_player.ids()]
    write_part(out, "index", {"courses": everything["courses"], "lessons": lessons})


def questions_of(topic):
    """Every idea question once, and some number questions of every kind and level."""
    out, seen = [], set()
    for name, kind, _ in practice.makers(topic):
        for level, most in ((1, 1),) if kind == "idea" else IDEAS_AND_NUMBERS.items():
            for seed in range(1 if kind == "idea" else most * 3):
                q = practice.question(topic, seed, level, name)
                key = q and f"{q['question']}{q['table']}{q['picture']}"
                if not q or (key, level) in seen or sum(x["name"] == name and x["level"] == level for x in out) >= most:
                    continue
                seen.add((key, level))
                out.append({k: v for k, v in q.items() if k != "seed" and v not in (None, "")} | {"level": level, "key": f"{topic}/{len(out)}", "steps": q["steps"]})
    return out


def lesson_files(out):
    """The lessons: with their chapter, and one file for each long lesson, because the first page shows a picture
    of it. The voice as MP3, which every phone can play: about five minutes in one file, and every lesson says
    where in the file it begins ("shift")."""
    (out / "voice").mkdir()
    chapters, more, long, sounds = {}, {}, set(lesson_player.ids()), []      # sounds: [(target, [recording, ...], seconds)]

    def with_sound(name, chapter):
        lesson = lesson_player.ready(name)
        if lesson and lesson["voice"]:
            voice = lesson["voice"]
            if not sounds or sounds[-1]["chapter"] != chapter or sounds[-1]["seconds"] > 270:
                sounds.append({"chapter": chapter, "target": out / "voice" / f"{len(sounds) + 1}.mp3", "files": [], "seconds": 0})
            now = sounds[-1]
            pieces = math.ceil(voice["seconds"] / PIECE) + 1                      # (one more, as a short silence)
            now["files"].append((lesson_player.voice_file(voice["file"]), pieces))
            voice["file"], voice["shift"] = now["target"].name, now["seconds"]
            now["seconds"] = round(now["seconds"] + PIECE * pieces, 3)
        return lesson

    for t in course_guide.topics():
        name = f"{t['course']}-{t['chapter']}"
        if name not in more:
            more[name] = {"first": with_sound(f"{chapter_lessons.FIRST}{t['course']}_{t['chapter']}", name), "more": {}}
        lesson = with_sound(t["id"], name)
        if t["id"] in long:
            write_part(out, f"lesson-{t['id']}", lesson)
        else:
            chapters.setdefault(name, {})[t["id"]] = lesson
        rest = with_sound(t["id"] + chapter_lessons.ENDING, name)
        if rest:
            more[name]["more"][t["id"]] = rest
    for name, lessons in chapters.items():
        write_part(out, f"lessons-{name}", lessons)
    for lab in sorted(course_map.LABS):
        more[f"{lab}-0"] = {"first": with_sound(f"{chapter_lessons.FIRST}{lab}_0", "end"), "more": {}}
    for name, pieces in more.items():
        write_part(out, f"more-{name}", pieces)
    write_part(out, "more-end", with_sound(chapter_lessons.LAST, "end"))
    with ThreadPoolExecutor(os.cpu_count()) as crew:
        list(crew.map(as_mp3, sounds))


def as_mp3(sound):
    """Some recordings, one after the other, in one MP3. Each one is filled up with silence to its whole pieces of PIECE seconds."""
    rate, plain = 24000, bytearray()
    for path, pieces in sound["files"]:
        said = subprocess.run([binaries.require_tool("ffmpeg"), "-loglevel", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(rate), "-"], capture_output=True, check=True).stdout
        size = pieces * round(PIECE * rate) * 2
        plain += said[:size] + bytes(max(0, size - len(said)))
    subprocess.run([binaries.require_tool("ffmpeg"), "-y", "-loglevel", "error", "-f", "s16le", "-ac", "1", "-ar", str(rate), "-i", "-", "-c:a", "libmp3lame", "-b:a", "40k", str(sound["target"])],
                   input=bytes(plain), check=True)


def main(out):
    if out.exists():
        shutil.rmtree(out)
    (out / "data").mkdir(parents=True)
    page_files(out)
    guide_files(out)
    lesson_files(out)
    files = [f for f in out.rglob("*") if f.is_file()]
    print(f"{len(files)} files, {sum(f.stat().st_size for f in files) / 1e6:.1f} MB: open {out / 'index.html'}")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "out")
