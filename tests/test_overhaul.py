"""Checks of the overhaul (docs/overhaul-plan.md), without the internet: what a student sees.

    python tests/test_overhaul.py
"""
import contextlib
import io
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ROUSANGPT_DATA_DIR", tempfile.mkdtemp(prefix="rousangpt_test_"))
sys.path.insert(0, str(ROOT))
failed = 0


def check(what, ok, got=""):
    global failed
    failed += not ok
    print(("PASS  " if ok else "FAIL  ") + what + ("" if ok else f"\n      {str(got)[:600]}"), flush=True)


# ---------- phase 0 ----------
import agent  # noqa: E402
import video_tools  # noqa: E402

for text in ("make a video about DNS", "can you show me a video on NAT?", "Video about CRC please", "I want a video of the handshake",
             "video: subnetting", "اعمل فيديو عن DNS", "turn this into a video", "give me another video"):
    check(f"asks for a video: {text}", agent.wants_video(text))
for text in ("does video streaming use UDP or TCP?", "how do video calls work", "show me how video streaming works",
             "what is DASH video streaming", "why is video traffic so big?", "explain web caching"):
    check(f"does not ask for a video: {text}", not agent.wants_video(text))
check("no old video is shown for a question", not hasattr(agent, "find_existing_video"))

video_tools.REQUEST.set("make a video about DHCP")
board = video_tools._new_board("DHCP", 5, detail="detailed")
draft = video_tools.save_draft("DHCP", board)
video_tools.prepare_draft = lambda *a, **k: None


def same_plan(prompt, schema, what, fast=False):
    if schema is video_tools.StoryboardDraft:
        return video_tools.StoryboardDraft.model_validate({**board.model_dump(), "scenes": [s.model_dump() for s in board.scenes]})
    return None


video_tools._ask_json = same_plan
with contextlib.redirect_stdout(io.StringIO()):
    changed = video_tools.change_video_plan(draft, "make the title of scene 2 shorter")
check("Change keeps every scene of a long plan", len(changed["video_plan"]["scenes"]) == len(board.scenes) > 8,
      (len(board.scenes), changed))

print("\nproblems:", failed or "none")
if __name__ == "__main__":
    sys.exit(1 if failed else 0)
