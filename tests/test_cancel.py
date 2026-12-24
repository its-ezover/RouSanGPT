"""Checks of the Stop button (cancel.py, /api/cancel): a stopped answer is not saved as an
answer, the chat is free at once, a request to LM Studio is cut, FFmpeg is ended, a stopped
video keeps its plan; and an answer that planned several videos shows every plan.

    python tests/test_cancel.py

No internet. Exit code 0 means every check passed.
"""
import atexit
import os
import shutil
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-cancel-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

from PIL import Image  # noqa: E402

import agent  # noqa: E402
import animation_tools  # noqa: E402
import binaries  # noqa: E402
import cancel  # noqa: E402
import history_store  # noqa: E402
import lmstudio  # noqa: E402
import server  # noqa: E402
import settings  # noqa: E402
import video_tools  # noqa: E402

failed = 0


def check(name, ok):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name, flush=True)
    failed += 0 if ok else 1


def stopped_after(seconds, work):
    """(how it ended, seconds it took) of work() with Stop pressed after some seconds."""
    token, out = cancel.Token(), {}

    def run():
        cancel.use(token)
        started = time.time()
        try:
            work()
            out["how"] = "finished"
        except cancel.Cancelled:
            out["how"] = "cancelled"
        except Exception as e:
            out["how"] = repr(e)
        out["took"] = time.time() - started
    t = threading.Thread(target=run, daemon=True)
    t.start()
    time.sleep(seconds)
    token.cancel()
    t.join(20)
    return out.get("how"), out.get("took", 99)


# ---------- FFmpeg ----------
how, took = stopped_after(0.5, lambda: binaries.run_ffmpeg(
    ["-re", "-f", "lavfi", "-i", "anullsrc", "-t", "30", "-f", "null", "-"], timeout=60))
check(f"ffmpeg: ended at once ({how}, {took:.1f} s)", how == "cancelled" and took < 3)
how, took = stopped_after(0.5, lambda: animation_tools.render_video(
    lambda t: (time.sleep(0.02), Image.new("RGB", (animation_tools.W, animation_tools.H)))[1], 60, Path("x.mp4")))
check(f"frames: ended at once ({how}, {took:.1f} s)", how == "cancelled" and took < 3)
binaries.run_ffmpeg(["-f", "lavfi", "-i", "anullsrc", "-t", "0.1", "-f", "null", "-"], timeout=30)
check("ffmpeg: works as before when nothing can be stopped", True)

# ---------- LM Studio: its connection is cut, so it stops writing ----------
cut = threading.Event()


class Slow(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.connection.settimeout(15)
        try:
            if self.connection.recv(1) == b"":      # the other side hung up
                cut.set()
        except OSError:
            pass


slow = ThreadingHTTPServer(("127.0.0.1", 0), Slow)
threading.Thread(target=slow.serve_forever, daemon=True).start()
settings.save({"lmstudio_url": f"http://127.0.0.1:{slow.server_port}/v1"})
how, took = stopped_after(0.5, lambda: lmstudio.chat("m", [{"role": "user", "content": "hi"}], []))
check(f"LM Studio: the request is cut and not sent again ({how}, {took:.1f} s)",
      how == "cancelled" and took < 3 and cut.wait(3))

# ---------- thread pools ----------
seen = []


def pooled():
    with video_tools.ThreadPoolExecutor(max_workers=1) as pool:
        list(pool.map(cancel.carried(lambda k: (seen.append(k), time.sleep(0.4))), range(50)))


how, took = stopped_after(0.6, pooled)
check(f"pools: the scenes not started yet are never made ({len(seen)} of 50)", how == "cancelled" and len(seen) < 5)

# ---------- a question ----------
history_store.init()
release = threading.Event()


class Session:
    def __init__(self, history=None, state=None):
        self.lock, self.history = threading.Lock(), history

    def state(self):
        return {}

    def ask(self, text, language, backend, on_status=None, level="", on_text=None, hints=True):
        if text == "stuck":                  # a request that cannot be ended in the middle
            release.wait(20)
        return {"reply": "the answer to " + text}


real_session, agent.Session = agent.Session, Session
chat = history_store.create_chat()


def ask(text):
    return server.chat(server.ChatRequest(chat_id=chat, message=text))["job_id"]


job = ask("stuck")
time.sleep(0.3)
check("question: stopped", server.cancel_job(job) == {"cancelled": True})
check("question: the page is told", server.result(job, wait=1)["status"] == "cancelled")
told = [m["text"] for m in history_store.get_messages(chat)]
check("question: it stays in the chat, marked as stopped", told == ["stuck", server.STOPPED])
started = time.time()
got = server.result(ask("next"), wait=5)
check("question: the next one does not wait for the stopped one",
      got["status"] == "done" and time.time() - started < 3)
release.set()
time.sleep(0.5)
told = [m["text"] for m in history_store.get_messages(chat)]
check("question: the stopped answer, ready later, is thrown away",
      told == ["stuck", server.STOPPED, "next", "the answer to next"])
check("question: Stop after it was done changes nothing", server.cancel_job("no-such-job") == {"cancelled": False})
late = server.new_job()
server.cancel_job(late)
server.result(late)                          # the page picked it up before its thread began
check("question: stopped before its thread began", server.start_work(late).cancelled)

# ---------- a video ----------
token_seen = threading.Event()


def render(draft_id, on_status=None, detail=None, length=None):
    while True:
        token_seen.set()
        on_status("Scene 1 of 9 ready")
        time.sleep(0.1)


real_render, real_load = video_tools.render_draft, video_tools.load_draft
video_tools.render_draft, video_tools.load_draft = render, lambda d: ("t", None)
before = len(history_store.get_messages(chat))
job = server.render_video(server.RenderRequest(chat_id=chat, draft_id="abcdef123456"))["job_id"]
token_seen.wait(5)
check("video: stopped", server.cancel_job(job)["cancelled"] and server.result(job)["status"] == "cancelled")
check("video: nothing is added to the chat (its plan card is still there)",
      len(history_store.get_messages(chat)) == before)
video_tools.render_draft, video_tools.load_draft = real_render, real_load
agent.Session = real_session

# ---------- every plan of an answer is shown ----------
parts = [{"draft_id": f"d{k}", "video_title": f"Chapter 3 (part {k} of 6)"} for k in range(2, 7)]
check("plans: 'make the other parts' shows all five", agent.newest_plans(parts) == parts)
changed = {"draft_id": "d3", "video_title": "Chapter 3, shorter"}
again = {"draft_id": "d9", "video_title": "Chapter 3 (part 2 of 6)"}
check("plans: a changed plan, or one made twice, is shown once",
      agent.newest_plans([*parts, changed, again]) == [*parts[2:], changed, again])

print("all passed" if not failed else f"{failed} failed", flush=True)
os._exit(1 if failed else 0)
