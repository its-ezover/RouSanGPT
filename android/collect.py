"""Puts the files of the PC app where the Android build takes them from.

    python3 collect.py              (build_apk.sh and GitHub do it before every build)

There is no second copy of the app to look after: the phone app is made of the same files as the PC app. This script
finds the Python files that server.py needs, and copies them with the page, the lessons and the notes into
app/src/main/python, and the recorded voices into app/src/main/assets/voice. Both folders are made new every time, and
git ignores them. The folder phone/ comes on top: what only the phone needs.
"""
import argparse
import ast
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent
START = "server"                                      # everything that this file imports, and what those files import
FILES = ["course_map.json", "key_facts.json", "assets/slide_prints.json"]
FOLDERS = ["web", "lesson_plans", "courses", "study_notes"]
VOICES = "lesson_plans/live/voice"
LEFT_OUT = {".md": ["lesson_plans"], ".ogg": ["lesson_plans"]}          # texts for authors; the voices go to the assets


def modules():
    """The Python files of the app that the server needs, also those that it imports later."""
    have, need, todo = {p.stem for p in APP.glob("*.py")}, set(), [START]
    while todo:
        name = todo.pop()
        if name in need:
            continue
        need.add(name)
        for node in ast.walk(ast.parse((APP / f"{name}.py").read_text(encoding="utf-8"))):
            some = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            todo += [m for m in (s.split(".")[0] for s in some) if m in have]
    return sorted(need)


def collect(python, voices):
    """Fill the two folders. Returns (Python files, other files, voices)."""
    for folder in (python, voices):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
    names = modules()
    for name in names:
        shutil.copy2(APP / f"{name}.py", python / f"{name}.py")
    others = [APP / f for f in FILES]
    for folder in FOLDERS:
        others += [p for p in sorted((APP / folder).rglob("*")) if p.is_file() and folder not in LEFT_OUT.get(p.suffix, ())
                   and not any(part.startswith((".", "__pycache__")) for part in p.relative_to(APP).parts)]
    if (HERE / "course_materials.db").is_file():          # your own slides and books (build_materials.py): only for an app that stays with you
        shutil.copy2(HERE / "course_materials.db", python)
        print("  With your own course materials: don't give this app to others.")
    for path in others:
        target = python / path.relative_to(APP)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    shutil.copytree(HERE / "phone", python, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    spoken = sorted((APP / VOICES).glob("*.ogg"))
    for path in spoken:
        shutil.copy2(path, voices)
    return len(names), len(others), len(spoken)


def main():
    parser = argparse.ArgumentParser(description="Collect the app's files for the Android build")
    parser.add_argument("--to", type=Path, default=HERE / "app/src/main", help="the folder that gets python/ and assets/voice/")
    to = parser.parse_args().to
    code, others, spoken = collect(to / "python", to / "assets/voice")
    size = sum(p.stat().st_size for p in to.rglob("*") if p.is_file() and ("python" in p.parts or "voice" in p.parts)) / 1e6
    print(f"  Collected {code} Python files, {others} other files and {spoken} recorded lessons ({size:.0f} MB).")
    if spoken < 100:
        sys.exit("  The recordings are missing. Is this the whole project?")


if __name__ == "__main__":
    main()
