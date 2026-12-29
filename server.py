import re
import shutil
import subprocess
import tempfile
import threading
import time
import traceback
import uuid
import webbrowser
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import agent
import binaries
import cancel
import chapter_lessons
import course_guide
import course_map
import formula_tools
import gemini_client
import gemini_models
import history_store
import ingest_lib
import recipes
import knowledge
import lesson_player
import lesson_sound
import lesson_video
import local_ai
import natural_voice
import own_lessons
import new_slides
import past_exams
import progress
import paid_ai
import providers
import settings
import stickers
import slide_images
import spoken
import tts
import video_tools
import your_slides
from app_paths import CODE_DIR, DATA_DIR, INSTALLED, PHONE

agent.disable_popups()          # the web page shows pictures and videos itself
history_store.init()

BASE = CODE_DIR                 # the program files (web page, logo)
app = FastAPI(title="RouSanGPT")

LOCAL_NAMES = ("127.0.0.1", "localhost", "[::1]")


@app.middleware("http")
async def only_this_computer(request: Request, call_next):
    """Answer only the app's own page. Without this, any web site open in the browser
    could send requests to the app (upload files, quit it), and a site that points
    its own name at 127.0.0.1 ("DNS rebinding") could even read the chats."""
    host = request.headers.get("host", "")
    if host.rsplit(":", 1)[0].lower() not in LOCAL_NAMES:
        return JSONResponse({"detail": "Only this computer can use RouSanGPT."}, status_code=403)
    origin = request.headers.get("origin")
    if origin is not None and origin.lower() not in (f"http://{host}".lower(), f"https://{host}".lower()):
        return JSONResponse({"detail": "Requests from other web sites are not allowed."}, status_code=403)
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith(("/static/", "/files/")):
        # always check for a newer copy: an updated app never shows an old page, and a
        # picture or video redrawn in another look (same name) shows the new one
        response.headers["Cache-Control"] = "no-cache"
    return response


sessions = {}                   # chat id -> the tutor's memory of that chat
sessions_lock = threading.Lock()
jobs = {}                       # job id -> what is happening with it
jobs_lock = threading.Lock()    # like sessions_lock: jobs are read and written from many threads
JOB_KEEP = 3600                 # results nobody picked up are forgotten after an hour
STALE_WORKING = 6 * JOB_KEEP    # a "working" job older than this died with its thread; forgotten, not kept forever

# Voices for "Listen" (tried in this order)
VOICES_AR = ["ar-JO-SanaNeural", "ar-SA-ZariyahNeural", "ar-EG-SalmaNeural"]
VOICES_EN = ["en-US-AvaMultilingualNeural", "en-US-AriaNeural"]


def get_session(chat_id):
    with sessions_lock:
        if chat_id not in sessions:
            sessions[chat_id] = agent.Session(history=history_store.history_for_model(chat_id),
                                              state=history_store.load_state(chat_id))
        return sessions[chat_id]


def new_job(message=""):
    """Start tracking a background job. Returns its id."""
    now = time.time()
    with jobs_lock:
        for old_id, old in list(jobs.items()):           # forget results nobody picked up
            if old["status"] != "working":
                if now - old.get("finished", now) > JOB_KEEP:
                    jobs.pop(old_id, None)
            elif now - old.get("started", now) > STALE_WORKING:   # its thread died mid-work
                print(f"  (job {old_id[:8]} forgotten: 'working' for over {STALE_WORKING // 3600} hours)", flush=True)
                jobs.pop(old_id, None)
        job_id = uuid.uuid4().hex
        jobs[job_id] = {"status": "working", "started": now, "message": message,
                        "event": threading.Event(), "cancel": cancel.Token()}
    return job_id


def start_work(job_id):
    """Called first in a job's thread: the Stop button can end what it does."""
    with jobs_lock:
        job = jobs.get(job_id)
    token = job["cancel"] if job else cancel.Token()
    if job is None:                           # stopped, and picked up by the page, before it began
        token.cancel()
    cancel.use(token)
    return token


def keep_result(job_id):
    """Called just before a job's result is saved in the chat: from here on it is too late
    to stop it. Raises Cancelled when it was stopped already."""
    with jobs_lock:
        cancel.check()
        if job_id in jobs:
            jobs[job_id]["saving"] = True


def finish_job(job_id, status, **fields):
    """status: "done" (with result=...) or "error" (with error=...)."""
    with jobs_lock:
        job = jobs.get(job_id)
        if job is None:                        # forgotten as stale while its thread still worked
            print(f"  (job {job_id[:8]} already forgotten; its result has nowhere to go)", flush=True)
            return
        if job["status"] == "cancelled":         # stopped: what came of it is not used
            return
        job.update(status=status, finished=time.time(), **fields)
        job["event"].set()                               # wakes up a waiting /api/result


class RenderRequest(BaseModel):
    chat_id: str
    draft_id: str
    detail: str | None = None          # quick, normal or detailed (the plan card's choice)
    length: str | None = None          # fit or full (no length limit): the plan card's choice


class ChatRequest(BaseModel):
    chat_id: str
    message: str
    language: str = "auto"
    backend: str = "auto"          # "auto", "gemini", "groq", "local" (Ollama) or "lmstudio"
    level: str = "normal"          # "new", "normal" or "exam" (tutor_rules.LEVELS)
    hints: bool = True             # homework gets hints; False: full answers
    course: str = ""               # chosen in the + menu: a course title, or "" (the tutor finds out)
    want: str = ""                 # "", "explain", "video", "diagram" or "quiz"


class FormulaToolRequest(BaseModel):
    name: str = ""
    description: str = ""
    params: list[dict] = []
    formula: str = ""
    unit: str = ""
    replace: bool = False          # True when editing a saved tool


class DraftRequest(BaseModel):
    idea: str


class ToolTestRequest(BaseModel):
    formula: str
    values: dict = {}


class RenameRequest(BaseModel):
    title: str


class SpeakRequest(BaseModel):
    text: str
    piece: int = 0                # which piece of a long answer (see /api/speak)


class KeyRequest(BaseModel):
    key: str


class SettingsRequest(BaseModel):
    default_language: str | None = None
    default_backend: str | None = None
    local_model: str | None = None
    lmstudio_model: str | None = None
    look: str | None = None
    new_models: str | None = None
    video_quality: str | None = None
    video_resolution: str | None = None
    video_detail: str | None = None
    video_length: str | None = None
    captions: bool | None = None
    stickers: str | None = None
    chat_packo: bool | None = None
    voice: str | None = None
    voice_name: str | None = None
    mascot: bool | None = None
    ask_before_video: bool | None = None


class ModelRequest(BaseModel):
    model: str


class GroqRequest(BaseModel):
    enabled: bool | None = None
    key: str | None = None
    model: str | None = None


class UrlRequest(BaseModel):
    url: str


@app.get("/")
def home():
    if PHONE:                                    # the page leaves out what only a computer can do (web/phone.js)
        page = (BASE / "web" / "index.html").read_text(encoding="utf-8")
        return Response(page.replace("<html ", '<html data-phone="1" ', 1), media_type="text/html; charset=utf-8")
    return FileResponse(BASE / "web" / "index.html")


@app.get("/api/status")
def status():
    running, models = agent.local_available()
    wanted = agent.local_model()
    s = settings.load()
    return {"ok": True, "app": "RouSanGPT", "app_mode": lifecycle.app_mode,
            "slides": len(agent.SOURCES["slides"]),
            "knowledge_files": sum(len(v) for k, v in agent.SOURCES.items() if k != "answers"),
            "has_key": bool(settings.api_key()),
            "default_language": s["default_language"], "default_backend": s["default_backend"],
            "look": s["look"], "stickers": s["stickers"], "chat_packo": s["chat_packo"] is not False,
            "local_running": running, "local_ready": running and local_ai.has_model(models, wanted),
            "local_installed": running or local_ai.is_installed(),
            "local_model": wanted,
            "groq_ready": bool(providers.groq_key()) and providers.status().get("state") != "invalid",
            **{who + "_ready": bool(paid_ai.key(who)) for who in paid_ai.PAID},
            **_lmstudio_brief()}


_studio = {"state": {"lmstudio_ready": False, "lmstudio_model": "", "lmstudio_installed": False}, "at": 0.0,
           "busy": False, "models": []}
STUDIO_EVERY = 10          # seconds between two looks at LM Studio


def _look_at_studio():
    import lmstudio
    try:
        found = _studio["models"] = lmstudio.models(timeout=1.5)
        _studio["state"] = {"lmstudio_ready": bool(found), "lmstudio_model": lmstudio.model(found) if found else "",
                            "lmstudio_installed": bool(found) or lmstudio.lms() is not None}
    finally:
        _studio["at"], _studio["busy"] = time.time(), False


def _lmstudio_brief():
    """LM Studio's state as last seen, at once: /api/status never waits for it (on Windows a
    refused local connection takes seconds). It is looked at again in the background, at
    most every STUDIO_EVERY seconds."""
    if PHONE:                                    # no LM Studio on a phone: nothing to look for
        return {**_studio["state"], "lmstudio_known": True}
    if not _studio["busy"] and time.time() - _studio["at"] > STUDIO_EVERY:
        _studio["busy"] = True
        threading.Thread(target=_look_at_studio, daemon=True, name="lmstudio-status").start()
    state = {**_studio["state"], "lmstudio_known": _studio["at"] > 0}     # False: not looked at yet
    if state["lmstudio_ready"] and _studio["models"]:    # the model chosen in Settings just now, not the one
        import lmstudio                                  # that was chosen at the last look
        state["lmstudio_model"] = lmstudio.model(_studio["models"])
    return state


# ---------- Saved chats ----------

@app.get("/api/chats")
def list_chats():
    return history_store.list_chats()


@app.post("/api/chats")
def new_chat():
    return {"id": history_store.create_chat()}


@app.get("/api/chats/{chat_id}")
def chat_messages(chat_id: str):
    if not history_store.exists(chat_id):
        raise HTTPException(404, "Chat not found")
    return {"messages": history_store.get_messages(chat_id)}


@app.patch("/api/chats/{chat_id}")
def rename_chat(chat_id: str, req: RenameRequest):
    history_store.rename_chat(chat_id, req.title.strip()[:80] or "New chat")
    return {"ok": True}


@app.delete("/api/chats/{chat_id}")
def remove_chat(chat_id: str):
    history_store.delete_chat(chat_id)
    with sessions_lock:
        sessions.pop(chat_id, None)
    return {"ok": True}


# ---------- Asking the tutor ----------

_WANT = {"explain": ("Explain in normal text, without a video: {}", "اشرح بالنص بدون فيديو: {}"),
         "video": ("Make a video about {}", "اعمل فيديو عن {}"),
         "diagram": ("Show it with a diagram: {}", "وضّح برسم: {}"),
         "quiz": ("Quiz me on {}", "اختبرني في {}")}


def shaped(text, want="", course=""):
    """The question with the choices of the + menu in words. The chat keeps what the student typed."""
    if want in _WANT:
        text = _WANT[want][bool(re.search("[\u0600-\u06ff]", text))].format(text)
    if course in course_map.COURSES.values():
        text += f" (course: {course})"
    return text


@app.get("/api/course-names")
def course_names():
    return list(course_map.COURSES.values())


def run_job(job_id, chat_id, text, language, backend, level="normal", hints=True, course="", want=""):
    """Runs in the background so that long jobs (videos) cannot time out the page."""
    print(f"  (question received: {text[:60]!r}, language={language}, backend={backend})", flush=True)
    token = start_work(job_id)
    providers.use_first(backend)          # Groq chosen at the top: Groq first for all this question's work
    try:
        session = get_session(chat_id)
        def show(message):                  # for example "Gemini is busy, retrying..."
            token.check()
            with jobs_lock:
                job = jobs.get(job_id)
                if job is not None:          # forgotten as stale while this thread still works
                    job["message"] = message

        def write(so_far):                  # the answer while it is written
            token.check()
            with jobs_lock:
                if job_id in jobs:
                    jobs[job_id]["partial"] = so_far
        with session.lock:                  # one question at a time per chat
            token.check()
            result = session.ask(shaped(text, want, course), language, backend, on_status=show, level=level, on_text=write, hints=hints)
            keep_result(job_id)
            if sticker := stickers.choose(text, result, history_store.get_messages(chat_id)):      # Packo, now and then
                result = {**result, "sticker": sticker}
            title = history_store.add_exchange(chat_id, text, result)
            history_store.save_state(chat_id, session.state())
        print("  (answer ready)", flush=True)
        finish_job(job_id, "done", result={**result, "title": title})
    except cancel.Cancelled:
        print("  (answer stopped by the student)", flush=True)
    except Exception as e:
        if token.cancelled:                  # it failed because it was stopped
            print("  (answer stopped by the student)", flush=True)
            return
        traceback.print_exc()                # the full error, for debugging
        if gemini_client.is_offline(e):
            reason = gemini_client.OFFLINE
        elif gemini_client.is_busy(e):
            reason = "Gemini is very busy right now. Please try again in a minute."
        else:
            reason = str(e)[:200]
        finish_job(job_id, "error", error=f"The tutor could not answer: {reason}")


@app.post("/api/chat")
def chat(req: ChatRequest):
    text = req.message.strip()
    if not text:
        raise HTTPException(400, "Empty message")
    if not history_store.exists(req.chat_id):
        raise HTTPException(404, "Chat not found")
    job_id = new_job()
    with jobs_lock:
        jobs[job_id].update(chat_id=req.chat_id, text=text)
    threading.Thread(target=run_job, args=(job_id, req.chat_id, text, req.language, req.backend, req.level, req.hints, req.course, req.want),
                     daemon=True).start()
    return {"job_id": job_id}


def run_render(job_id, chat_id, draft_id, detail=None, length=None):
    """Make the video of an approved plan (the storyboard card's Make video button)."""
    token = start_work(job_id)

    def show(message):
        token.check()
        with jobs_lock:
            job = jobs.get(job_id)
            if job is not None:              # forgotten as stale while this thread still works
                job["message"] = message
    try:
        session = get_session(chat_id)
        with session.lock:                  # not while the tutor answers in this chat
            token.check()
            with recipes.working():
                made = video_tools.render_draft(draft_id, on_status=show, detail=detail, length=length)
            if "error" in made:
                finish_job(job_id, "error", error=made["error"])
                return
            keep_result(job_id)
            note = f"\n\n_{made['note']}_" if made.get("note") else ""     # no lesson plan for this topic yet
            reply = {"reply": f"Here is your video: **{made['video_title']}**.{note}", "tools": ["make_video_from_plan"],
                     "sources": [], "media": agent.media_from_paths([made["saved_to"]]), "model": ""}
            title = history_store.add_exchange(chat_id, "Make the video", reply)
        finish_job(job_id, "done", result={**reply, "title": title})
    except cancel.Cancelled:
        print("  (video stopped by the student)", flush=True)
    except Exception as e:
        if token.cancelled:
            print("  (video stopped by the student)", flush=True)
            return
        traceback.print_exc()
        finish_job(job_id, "error", error=f"The video could not be made: {str(e)[:200]}")


class PrepareRequest(BaseModel):
    draft_id: str
    detail: str | None = None
    length: str | None = None


@app.post("/api/video/prepare")
def prepare_video(req: PrepareRequest):
    """The plan card's detail level changed: get the plan ready at that level in the
    background, so Make video is quicker."""
    if req.detail is not None and req.detail not in settings.VIDEO_DETAILS:
        raise HTTPException(400, "Unknown detail level")
    if req.length is not None and req.length not in settings.VIDEO_LENGTHS:
        raise HTTPException(400, "Unknown video length")
    if video_tools.load_draft(req.draft_id) is None:
        raise HTTPException(404, "That video plan was not found.")
    video_tools.prepare_draft(req.draft_id, req.detail, req.length)
    return {"ok": True}


@app.post("/api/video/render")
def render_video(req: RenderRequest):
    """Make the video of a plan the student approved. Answers at once with a job id
    (the video takes minutes): ask /api/result/{job_id} like a chat answer."""
    if not history_store.exists(req.chat_id):
        raise HTTPException(404, "Chat not found")
    if video_tools.load_draft(req.draft_id) is None:
        raise HTTPException(404, "That video plan was not found (it may have been made already).")
    if req.detail is not None and req.detail not in settings.VIDEO_DETAILS:
        raise HTTPException(400, "Unknown detail level")
    if req.length is not None and req.length not in settings.VIDEO_LENGTHS:
        raise HTTPException(400, "Unknown video length")
    job_id = new_job()
    with jobs_lock:
        jobs[job_id].update(chat_id=req.chat_id)
    threading.Thread(target=run_render, args=(job_id, req.chat_id, req.draft_id, req.detail, req.length),
                     daemon=True).start()
    return {"job_id": job_id}


STOPPED = "_You stopped this answer._"


@app.post("/api/cancel/{job_id}")
def cancel_job(job_id: str):
    """The Stop button. The chat is free at once: what cannot be ended in the middle (a
    request to Gemini) finishes in the background and is thrown away."""
    with jobs_lock:
        job = jobs.get(job_id)
        if job is None or job["status"] != "working" or job.get("saving"):
            return {"cancelled": False}              # it was done just before
        job.update(status="cancelled", finished=time.time())
    job["cancel"].cancel()
    chat_id = job.get("chat_id")
    with sessions_lock:                              # its session may still be held by the stopped work:
        sessions.pop(chat_id, None)                  # the next question starts from the saved chat
    if job.get("text") and history_store.exists(chat_id):     # the question stays in the chat
        history_store.add_exchange(chat_id, job["text"], {"reply": STOPPED})
    job["event"].set()
    return {"cancelled": True}


@app.get("/api/result/{job_id}")
def result(job_id: str, wait: float = 0, seen: int = 0):
    """The result of a background job. wait: seconds to wait for it to finish (at
    most 15) - the answer then arrives the moment it is ready, without asking again
    and again. seen: how many letters of the answer the page shows already: it gets
    more of it as soon as there is more."""
    with jobs_lock:
        job = jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "Unknown job")
    if job["status"] == "working" and wait > 0:
        # wait until the job is done, or its message changes (so "Gemini is busy,
        # retrying..." shows at once)
        message, until = job.get("message", ""), time.time() + min(wait, 15)
        while time.time() < until and job.get("message", "") == message and len(job.get("partial", "")) == seen:
            if job["event"].wait(min(0.15, max(0.0, until - time.time()))):
                break
    if job["status"] == "working":
        return {"status": "working", "seconds": int(time.time() - job["started"]),
                "message": job.get("message", ""), "partial": job.get("partial", "")}
    with jobs_lock:
        jobs.pop(job_id, None)
    if job["status"] == "cancelled":
        return {"status": "cancelled", "reply": STOPPED}
    if job["status"] == "error":
        return {"status": "error", "error": job["error"]}
    return {"status": "done", **job["result"]}


# ---------- The course guide (course_guide.py, web/guide) ----------

@app.get("/api/practice/{what}")
def practice_round(what: str, count: int = 5, level: int = 0, name: str = ""):
    found = course_guide.practice_round(what, max(1, min(count, 20)), max(0, min(level, 2)), name or None)
    if found is None:
        raise HTTPException(404, "There are no questions about this.")
    return found


class ProgressRequest(BaseModel):
    topic: str
    event: str


@app.get("/api/guide")
def guide():
    return course_guide.overview()


@app.get("/api/guide/{topic}")
def guide_page(topic: str):
    page = own_lessons.guide_page(topic) if topic.startswith(own_lessons.PREFIX) else course_guide.page(topic)
    if page is None:
        raise HTTPException(404, "This topic is not in the guide.")
    return page


@app.get("/api/guide/{topic}/picture/{index}")
def guide_picture(topic: str, index: int):
    path = course_guide.picture(topic, index)
    if path is None:
        raise HTTPException(404, "There is no such picture")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-cache"})


@app.get("/api/guide/{topic}/show/{index}")
def guide_show(topic: str, index: int):
    """The picture of a section, for an answer in the chat: {"film": ...} or {"image": its address}."""
    found = course_guide.shown(topic, index)
    if found is None:
        raise HTTPException(404, "There is no such picture")
    return found


@app.get("/api/guide/{topic}/yours")
def guide_your_slides(topic: str):
    """The slides and pages of the student's own files about this topic."""
    found = your_slides.about(topic)
    if found is None:
        raise HTTPException(404, "This topic is not in the guide.")
    return {**found, "exam": past_exams.about(topic)}


@app.get("/api/material-page")
def material_page(file: str, number: int, exam: bool = True):
    """The picture of one slide or page of the student's own files. exam: with what the past exams asked, highlighted."""
    picture = past_exams.picture(file, number) if exam else your_slides.png(file, number)
    if not picture:
        raise HTTPException(404, "There is no picture of this page")
    return Response(picture, media_type="image/png", headers={"Cache-Control": "no-cache"})


@app.get("/api/guide/{topic}/slide/{index}")
def guide_slide(topic: str, index: int):
    path = course_guide.slide(topic, index)
    if path is None:
        raise HTTPException(404, "There is no such slide")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "max-age=86400"})


class TopicRequest(BaseModel):
    text: str


@app.post("/api/topic")
def topic_of(req: TopicRequest):
    """The course topic a question is about, or {}. When the AI cannot answer, the page offers its lesson."""
    import topic_pack
    entry = topic_pack.find(req.text[:500])
    return {"id": entry["id"], "title": entry["title"]} if entry else {}


@app.post("/api/progress")
def note_progress(req: ProgressRequest):
    if course_guide.course_map.by_id(req.topic) is None and not (own_lessons.page(req.topic) or {}).get("place") or req.event not in ("read", "lesson", "right", "wrong"):
        raise HTTPException(400, "Unknown topic or event")
    progress.note(req.topic, req.event)
    return {"status": progress.status(req.topic)}


@app.delete("/api/progress")
def clear_progress():
    progress.forget()
    return {"ok": True}


# ---------- Live lessons (lesson_player.py, web/player) ----------

class SoundPart(BaseModel):
    model_config = {"populate_by_name": True}
    start: float = Field(alias="from")
    to: float
    file: str
    shift: float


class LessonVideoRequest(BaseModel):
    topic: str
    fps: int = 30
    seconds: float
    parts: list[SoundPart] = Field(default=[], max_length=3000)      # a whole chapter: the pieces of its recordings


@app.get("/api/lessons")
def lessons():
    """The live lessons, for the home screen."""
    return [lesson_player.card(t) for t in lesson_player.ids()]


@app.get("/api/lesson/{topic}")
def lesson(topic: str):
    found = lesson_player.ready(topic)
    if found is None:
        raise HTTPException(404, "There is no live lesson about this yet.")
    return found


@app.get("/api/own-lessons")
def own_lesson_list():
    """The lessons that the AI made on request (own_lessons.py)."""
    return own_lessons.every()


@app.delete("/api/own-lessons/{topic}")
def forget_own_lesson(topic: str):
    own_lessons.forget(topic)
    return {"ok": True}


@app.get("/api/chapter-lesson/{course}-{number}")
def chapter_lesson(course: str, number: int):
    """A whole chapter: the pieces that the page plays as one long lesson (web/player/chapter.js)."""
    found = chapter_lessons.chapter(course, number)
    if found is None:
        raise HTTPException(404, "There is no such chapter.")
    return found


@app.get("/api/full-lesson/{topic}")
def full_lesson(topic: str):
    """One topic with everything that belongs to it."""
    found = chapter_lessons.full(topic)
    if found is None:
        raise HTTPException(404, "There is no lesson about this yet.")
    return found


@app.get("/api/lesson-voice/{name}")
def lesson_voice(name: str):
    path = lesson_player.voice_file(name)
    if path is None:
        raise HTTPException(404, "There is no such sound")
    return FileResponse(path, media_type="audio/mp4" if path.suffix == ".m4a" else "audio/ogg", headers={"Cache-Control": "no-cache"})


@app.post("/api/lesson-sound/{name}")
def make_lesson_sound(name: str):
    """A lesson or a chapter without a recording: begin to make its voice (lesson_sound.py)."""
    return lesson_sound.start(name)


@app.get("/api/lesson-sound/{name}")
def lesson_sound_state(name: str):
    return lesson_sound.state(name)


@app.post("/api/lesson-video/start")
def start_lesson_video(req: LessonVideoRequest):
    """Save a lesson as an MP4: the page then sends its pictures (lesson_video.py)."""
    if not (10 <= req.fps <= 60 and 0 < req.seconds < 7200):
        raise HTTPException(400, "That video cannot be made")
    try:
        return {"id": lesson_video.Export(req.topic, req.fps, req.seconds, [p.model_dump(by_alias=True) for p in req.parts]).id}
    except (ValueError, binaries.ToolMissing) as e:
        raise HTTPException(400, str(e))


@app.post("/api/lesson-video/{job_id}")
def add_lesson_pictures(job_id: str, frames: list[UploadFile] = File(...)):
    job = lesson_video.find(job_id)
    if job is None:
        raise HTTPException(404, "This video is no longer being made")
    try:
        job.add([f.file.read() for f in frames])
    except (ValueError, OSError) as e:
        lesson_video.drop(job_id)
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.post("/api/lesson-video/{job_id}/finish")
def finish_lesson_video(job_id: str):
    job = lesson_video.find(job_id)
    if job is None:
        raise HTTPException(404, "This video is no longer being made")
    try:
        name = job.finish()
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        raise HTTPException(500, str(e)[:200])
    finally:
        lesson_video.drop(job_id)
    return {"url": f"/files/videos/{name}", "name": name}


@app.delete("/api/lesson-video/{job_id}")
def stop_lesson_video(job_id: str):
    lesson_video.drop(job_id)
    return {"ok": True}


# ---------- Course materials ----------

MATERIALS = DATA_DIR / "materials"
ingest_lock = threading.Lock()          # add one file at a time


class Counter:
    """A number that several threads change safely (a plain "+= 1" can lose updates)."""

    def __init__(self):
        self.value = 0
        self._lock = threading.Lock()

    def add(self, n):
        with self._lock:
            self.value += n

    def __bool__(self):
        return self.value > 0


ingesting = Counter()                   # files being added right now (never quit during this)


@app.get("/api/materials")
def list_materials():
    return [{**m, "exam": past_exams.is_exam(m["name"])} for m in knowledge.materials()]


class ExamMark(BaseModel):
    name: str
    exam: bool


@app.post("/api/materials/exam")
def mark_exam(mark: ExamMark):
    """The student says that a file is a past exam, or that it is not."""
    if not any(m["name"] == mark.name for m in knowledge.materials()):
        raise HTTPException(404, "There is no such file")
    past_exams.mark(mark.name, mark.exam)
    return {"exam": past_exams.is_exam(mark.name)}


def run_ingest(job_id, path):
    def progress(message):
        jobs[job_id]["message"] = message
    try:
        _run_ingest(job_id, path, progress)
    finally:
        ingesting.add(-1)


def _run_ingest(job_id, path, progress):
    try:
        if ingest_lock.locked():
            progress("waiting for the file before it")
        with ingest_lock:
            progress("reading")
            try:
                knowledge.warm_up()             # load the meaning model safely, once
            except Exception as e:              # no internet for its first download: the search by words works without it
                print(f"  (the meaning model is not there yet, it comes later: {str(e)[:120]})", flush=True)
            pieces = ingest_lib.add_file(path, progress)
            agent.refresh_sources()
            agent.prepare_slides()
        if pieces == 0:
            raise ValueError("no text could be read from this file")
        (MATERIALS / (path.name + ".before")).unlink(missing_ok=True)
        finish_job(job_id, "done", result={
            "name": path.name, "pieces": pieces, "group": agent.classify(path.name)})
    except Exception as e:
        if not isinstance(e, ingest_lib.Unreadable):
            traceback.print_exc()
        before = MATERIALS / (path.name + ".before")
        if before.is_file():
            before.replace(path)
        elif INSTALLED and path.name not in knowledge.PIECES:
            path.unlink(missing_ok=True)
        finish_job(job_id, "error", error=f"Could not add {path.name}: {str(e)[:200]}")


@app.post("/api/materials")
def upload_material(file: UploadFile = File(...)):
    name = Path(file.filename or "").name
    if not name or Path(name).suffix.lower() not in ingest_lib.SUPPORTED:
        raise HTTPException(400, "Supported files: " + ", ".join(ingest_lib.SUPPORTED))
    MATERIALS.mkdir(exist_ok=True)
    path = MATERIALS / name
    if path.is_file():                          # a newer copy: if it can't be read, the old one comes back
        shutil.copy2(path, MATERIALS / (name + ".before"))
    with open(path, "wb") as out:               # copied in pieces, not all in memory
        shutil.copyfileobj(file.file, out, 1024 * 1024)
    job_id = new_job("reading")
    ingesting.add(1)
    threading.Thread(target=run_ingest, args=(job_id, path), daemon=True).start()
    return {"job_id": job_id}


@app.delete("/api/materials/{name}")
def delete_material(name: str):
    name = Path(name).name
    with ingest_lock:
        ingest_lib.remove_source(name)
        agent.refresh_sources()
        # The installed app keeps its own copy of every added file: delete it too.
        # (In dev mode the materials folder holds your original files, used by
        # ingest.py, so they are kept.)
        if INSTALLED:
            (MATERIALS / name).unlink(missing_ok=True)
        slide_images.forget(name)
    return {"ok": True}


# ---------- New slides for a course that is there already (new_slides.py) ----------

class NewSlides(BaseModel):
    file: str
    groups: list[int] = Field(min_length=1, max_length=40)
    course: str | None = None
    chapter: int | None = None
    backend: str = "auto"


@app.get("/api/new-slides")
def list_new_slides():
    """What is new in each slide file, and the chapters that it can go into."""
    return {"files": new_slides.every(), "chapters": new_slides.chapters()}


def run_new_slides(job_id, req):
    token = start_work(job_id)

    def show(message):
        token.check()
        with jobs_lock:
            if job_id in jobs:
                jobs[job_id]["message"] = message
    try:
        done = new_slides.add(req.file, req.groups, req.course, req.chapter, show, req.backend)
        if not done["made"] and done["failed"]:
            finish_job(job_id, "error", error=done["failed"][0]["why"] + " Try it again later, or choose another AI at the top of the window.")
        else:
            finish_job(job_id, "done", result=done)
    except cancel.Cancelled:
        print("  (new slides: stopped by the student)", flush=True)
    except own_lessons.LessonError as e:
        finish_job(job_id, "error", error=str(e))
    except Exception as e:
        if token.cancelled:
            return
        traceback.print_exc()
        finish_job(job_id, "error", error=f"The lesson could not be made: {str(e)[:200]}")


@app.post("/api/new-slides")
def add_new_slides(req: NewSlides):
    """The AI writes lessons for these slides. Answers at once with a job id, like the chat."""
    if req.file not in knowledge.PIECES:
        raise HTTPException(404, "There is no such file")
    job_id = new_job("Looking at the slides...")
    threading.Thread(target=run_new_slides, args=(job_id, req), daemon=True).start()
    return {"job_id": job_id}


# ---------- Formula tools ----------

@app.get("/api/tools")
def list_tools():
    builtin_names = {f.__name__ for f in agent.BASE_TOOLS}
    # a formula tool saved before a built-in tool got the same name is turned off
    # (see agent.all_tools); the panel says so
    custom = [{**s, "clash": s.get("name") in builtin_names} for s in formula_tools.load_specs()]
    builtin = [{"name": f.__name__,
                "about": (f.__doc__ or "").strip().split("\n")[0]}
               for f in agent.BASE_TOOLS]
    return {"custom": custom, "builtin": builtin}


@app.post("/api/tools")
def add_tool(req: FormulaToolRequest):
    raw = req.model_dump()
    name = req.name.strip()
    # only saved formula tools can be replaced, never the built-in ones
    builtin_names = {f.__name__ for f in agent.BASE_TOOLS}
    specs = formula_tools.load_specs()
    replace = (req.replace and name not in builtin_names
               and any(s.get("name") == name for s in specs))
    taken = builtin_names | {s.get("name") for s in specs}
    try:
        spec = formula_tools.add_spec(raw, taken, replace=replace)
    except ValueError as e:
        raise HTTPException(400, str(e))
    agent.reload_tools()
    return spec


@app.post("/api/tools/draft")
def draft_tool(req: DraftRequest):
    idea = req.idea.strip()
    if len(idea) < 5:
        raise HTTPException(400, "Please describe the calculation in a few words first.")
    try:
        return formula_tools.draft_from_idea(idea, agent.client, gemini_models.ready())
    except ValueError as e:
        raise HTTPException(502, str(e))


@app.post("/api/tools/test")
def test_tool(req: ToolTestRequest):
    try:
        return {"result": formula_tools.evaluate(req.formula, req.values)}
    except ZeroDivisionError:
        raise HTTPException(400, "Division by zero.")
    except (ValueError, SyntaxError, TypeError, OverflowError) as e:
        raise HTTPException(400, f"The formula has a problem: {e}")


@app.delete("/api/tools/{name}")
def delete_tool(name: str):
    formula_tools.delete_spec(name)
    agent.reload_tools()
    return {"ok": True}


# ---------- Voice in and voice out ----------

@app.post("/api/transcribe")
def transcribe_audio(audio: UploadFile = File(...), language: str = Form("auto")):
    """Turn a voice recording from the browser into text."""
    data = audio.file.read()
    if not settings.api_key() and not providers.groq_on():
        raise HTTPException(400, str(gemini_client.NoApiKey()))
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "recording"
        src.write_bytes(data)
        try:
            heard = binaries.wav_bytes(src)
        except binaries.ToolMissing as e:
            raise HTTPException(500, str(e))
        except (RuntimeError, OSError, subprocess.SubprocessError):
            raise HTTPException(400, "Could not read the audio recording.")
        from voice import transcribe
        text = transcribe(heard, language=language)
    if not text or text == "[no speech]":
        return {"text": ""}
    return {"text": text}


@app.post("/api/speak")
def speak(req: SpeakRequest):
    """Read one piece of an answer aloud (spoken.pieces: a short first one, so the sound starts
    soon). The page asks for the next piece while this one plays. X-Pieces says how many there
    are. Arabic text gets a Jordanian voice."""
    parts = spoken.pieces(spoken.plain(req.text))
    if not parts:
        raise HTTPException(400, "Nothing to read")
    if not 0 <= req.piece < len(parts):
        raise HTTPException(400, "There is no such piece")
    voices = VOICES_AR if tts.arabic(req.text) else VOICES_EN
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "speech.mp3"
        try:
            tts.synthesize(parts[req.piece], out, voices)
        except RuntimeError as e:
            raise HTTPException(502, str(e))
        return Response(out.read_bytes(), media_type="audio/mpeg", headers={"X-Pieces": str(len(parts))})


# ---------- The natural voice (natural_voice.py) ----------

@app.get("/api/voice")
def voice_status():
    return {"installed": natural_voice.available(), "megabytes": natural_voice.megabytes(), "voice": settings.voice(),
            "name": settings.voice_name() or natural_voice.VOICE, "names": natural_voice.VOICES}


def run_voice_install(job_id):
    def progress(done):
        with jobs_lock:
            if job_id in jobs:
                jobs[job_id]["message"] = f"Downloading the voice: {done:.0%}"
    try:
        natural_voice.install(progress)
        finish_job(job_id, "done", result={"installed": True})
    except Exception as e:
        print("  (voice download failed:", repr(e)[:200], ")", flush=True)
        finish_job(job_id, "error", error="The voice could not be downloaded. Is the internet working?")


@app.post("/api/voice/install")
def install_voice():
    """Download the natural voice once (a job, like an answer)."""
    job_id = new_job("Downloading the voice...")
    threading.Thread(target=run_voice_install, args=(job_id,), daemon=True).start()
    return {"job_id": job_id}


# ---------- Settings ----------

LANGUAGES = ("auto", "english", "arabic")
BACKENDS = ("auto", "gemini", "groq", "openai", "claude", "local", "lmstudio")


@app.get("/api/settings")
def get_settings():
    s = settings.load()
    key = settings.api_key()
    return {"has_key": bool(key), "key_source": settings.key_source(),
            "key_hint": ("..." + key[-4:]) if key else "",
            "default_language": s["default_language"], "default_backend": s["default_backend"],
            "look": s["look"], "new_models": s["new_models"], "video_quality": settings.video_quality(),
            "video_resolution": settings.video_resolution(), "video_detail": settings.video_detail(),
            "video_length": settings.video_length(),
            "stickers": settings.get("stickers"), "chat_packo": settings.get("chat_packo") is not False,
            "captions": settings.captions(), "mascot": settings.mascot(), "voice": settings.voice(),
            "ask_before_video": settings.ask_before_video(),
            "local_model": agent.local_model(), "app_mode": lifecycle.app_mode,
            "data_dir": str(DATA_DIR)}


@app.post("/api/redraw")
def start_redraw():
    """Settings > Look: redraw the pictures, animations and videos in the chosen look."""
    started = recipes.start()
    if started is None:
        raise HTTPException(409, "Already redrawing. Please wait for it to finish.")
    return started


@app.get("/api/redraw")
def redraw_status():
    return dict(recipes.state)


@app.post("/api/settings/key")
def set_key(req: KeyRequest):
    outcome, message = gemini_client.test_key(req.key)
    if outcome in (gemini_client.KEY_BAD, gemini_client.KEY_ERROR):
        raise HTTPException(400, message)
    settings.save({"gemini_api_key": req.key.strip()})
    if outcome == gemini_client.KEY_BUSY:      # saved, but not tested yet
        return {"ok": True, "tested": False, "message": message}
    return {"ok": True, "tested": True, "message": message + " Saved."}


@app.post("/api/settings")
def change_settings(req: SettingsRequest):
    changes = {}
    if req.default_language is not None:
        if req.default_language not in LANGUAGES:
            raise HTTPException(400, "Unknown language")
        changes["default_language"] = req.default_language
    if req.default_backend is not None:
        if req.default_backend not in BACKENDS:
            raise HTTPException(400, "Unknown AI choice")
        changes["default_backend"] = req.default_backend
    if req.local_model is not None:
        model = req.local_model.strip()
        if not re.fullmatch(r"[A-Za-z0-9._:/-]{1,80}", model):
            raise HTTPException(400, "That is not a valid model name.")
        changes["local_model"] = model
    if req.lmstudio_model is not None:
        model = req.lmstudio_model.strip()
        if model and not re.fullmatch(r"[A-Za-z0-9._:/@-]{1,120}", model):
            raise HTTPException(400, "That is not a valid model name.")
        changes["lmstudio_model"] = model
    if req.look is not None:
        if req.look not in settings.LOOKS:
            raise HTTPException(400, "Unknown look")
        changes["look"] = req.look
    if req.new_models is not None:
        if req.new_models not in ("all", "known"):
            raise HTTPException(400, "Unknown choice for new models")
        changes["new_models"] = req.new_models
    if req.video_quality is not None:
        if req.video_quality not in settings.VIDEO_QUALITIES:
            raise HTTPException(400, "Unknown video quality")
        changes["video_quality"] = req.video_quality
    if req.video_resolution is not None:
        if req.video_resolution not in settings.VIDEO_RESOLUTIONS:
            raise HTTPException(400, "Unknown video resolution")
        changes["video_resolution"] = req.video_resolution
    if req.video_detail is not None:
        if req.video_detail not in settings.VIDEO_DETAILS:
            raise HTTPException(400, "Unknown detail level")
        changes["video_detail"] = req.video_detail
    if req.video_length is not None:
        if req.video_length not in settings.VIDEO_LENGTHS:
            raise HTTPException(400, "Unknown video length")
        changes["video_length"] = req.video_length
    if req.stickers is not None:
        if req.stickers not in settings.STICKERS:
            raise HTTPException(400, "Unknown choice for the stickers")
        changes["stickers"] = req.stickers
    if req.chat_packo is not None:
        changes["chat_packo"] = bool(req.chat_packo)
    if req.captions is not None:
        changes["captions"] = bool(req.captions)
    if req.mascot is not None:
        changes["mascot"] = bool(req.mascot)
    if req.voice is not None:
        if req.voice not in settings.VOICES:
            raise HTTPException(400, "Unknown voice choice")
        changes["voice"] = req.voice
    if req.voice_name is not None:
        if req.voice_name not in natural_voice.VOICES:
            raise HTTPException(400, "Unknown voice")
        changes["voice_name"] = req.voice_name
    if req.ask_before_video is not None:
        changes["ask_before_video"] = bool(req.ask_before_video)
    settings.save(changes)
    settings._look_cache[0] = 0.0            # the pictures follow at once
    return get_settings()


# ---------- ChatGPT and Claude, paid and optional (paid_ai.py) ----------

class PaidRequest(BaseModel):
    who: str
    key: str | None = None
    model: str | None = None


def _paid_state():
    return {who: {"label": p["label"], "has_key": bool(paid_ai.key(who)), "key_hint": "..." + paid_ai.key(who)[-4:] if paid_ai.key(who) else "",
                  "model": paid_ai.model(who), "models": p["models"], "key_url": p["key_url"]} for who, p in paid_ai.PAID.items()}


@app.get("/api/paid")
def paid_settings():
    return _paid_state()


@app.post("/api/paid")
def change_paid(req: PaidRequest):
    if req.who not in paid_ai.PAID:
        raise HTTPException(400, "Unknown AI.")
    if req.key is not None:
        key = req.key.strip()
        if key and not re.fullmatch(r"sk-[A-Za-z0-9_\-]{20,300}", key):
            raise HTTPException(400, "That does not look like a key (it starts with sk-).")
        paid_ai.save_key(req.who, key)
    if req.model in paid_ai.PAID[req.who]["models"]:
        settings.save({req.who + "_model": req.model})
    return _paid_state()


# ---------- Groq, the optional backup (providers.py) ----------

def _groq_state():
    key = providers.groq_key()
    return {"enabled": bool(settings.get("groq_enabled")), "has_key": bool(key),
            "key_hint": ("..." + key[-4:]) if key else "", "model": settings.get("groq_model") or "auto",
            "models": [m["id"] for m in providers.list_models()] if key else [],
            "status": providers.status(), "key_url": providers.GROQ_KEY_URL}


if providers.groq_key():                            # Groq's model list, read again when a day old
    threading.Thread(target=providers.list_models, daemon=True, name="groq-models").start()


@app.get("/api/groq")
def groq_settings():
    return _groq_state()


@app.post("/api/groq")
def change_groq(req: GroqRequest):
    if req.key is not None:
        key = req.key.strip()
        if key and not re.fullmatch(r"[A-Za-z0-9_\-]{20,200}", key):
            raise HTTPException(400, "That does not look like a Groq key (it starts with gsk_).")
        providers.save_groq_key(key)
        if key:
            threading.Thread(target=providers.list_models, kwargs={"force": True}, daemon=True).start()
    if req.model is not None:
        if req.model != "auto" and not re.fullmatch(r"[A-Za-z0-9._:/-]{1,100}", req.model):
            raise HTTPException(400, "That is not a valid model name.")
        settings.save({"groq_model": req.model})
    if req.enabled is not None:
        settings.save({"groq_enabled": bool(req.enabled)})
    return _groq_state()


@app.post("/api/groq/refresh")
def refresh_groq_models():
    providers.list_models(force=True)
    return _groq_state()


@app.post("/api/groq/test")
def test_groq():
    """One tiny request to Groq's best model."""
    if not providers.groq_key():
        raise HTTPException(400, "Add a Groq key first.")
    was = settings.get("groq_enabled")
    providers._state["error"] = ""                  # a key marked wrong is tested again
    try:
        settings.save({"groq_enabled": True})        # a test works even while the switch is off
        answer = providers.ask_groq("Answer with one word: ready")
        message = f"Groq works: {answer.model} answered."
    except Exception as e:
        message = ("Groq key is not valid." if providers.status()["state"] == "invalid" else
                   f"Groq did not answer: {str(e)[:150]}")
        settings.save({"groq_enabled": was})
        raise HTTPException(400, message)
    settings.save({"groq_enabled": was})
    return {"ok": True, "message": message, **_groq_state()}


# ---------- Local model (Ollama) ----------

@app.get("/api/local")
def local_status():
    return local_ai.status(agent.local_model())


@app.get("/api/lmstudio")
def lmstudio_state():
    import lmstudio
    return lmstudio.status()


@app.post("/api/lmstudio/start")
def start_lmstudio():
    import lmstudio
    try:
        message = lmstudio.start()
    except Exception as e:
        raise HTTPException(503, str(e)[:300])
    return {"message": message, **lmstudio.status()}


@app.post("/api/local/start")
def local_start():
    try:
        return {"message": local_ai.start()}
    except (binaries.ToolMissing, RuntimeError) as e:
        raise HTTPException(500, str(e))


def run_pull(job_id, model):
    def progress(text, pct):
        with jobs_lock:
            job = jobs.get(job_id)
            if job is not None:              # forgotten as stale while this thread still works
                job.update(message=text, percent=pct)
    try:
        local_ai.pull(model, progress)
        finish_job(job_id, "done", result={"model": model})
    except Exception as e:
        traceback.print_exc()
        finish_job(job_id, "error", error=f"Could not download {model}: {str(e)[:200]}")


@app.post("/api/local/pull")
def local_pull(req: ModelRequest):
    model = req.model.strip()
    if not re.fullmatch(r"[A-Za-z0-9._:/-]{1,80}", model):
        raise HTTPException(400, "That is not a valid model name.")
    if local_ai.server_version() is None:
        raise HTTPException(400, "Ollama is not running. Start it first.")
    job_id = new_job("starting download")
    threading.Thread(target=run_pull, args=(job_id, model), daemon=True).start()
    return {"job_id": job_id}


# ---------- The app window: heartbeat, closing, quitting ----------

class Lifecycle:
    """In the desktop app, the server stops by itself when its window is closed.
    The page sends a heartbeat every 10 s and says "bye" when it closes. We stop
    10 s after a bye (so a reload is fine), or after 5 minutes without any
    heartbeat. In dev mode (python server.py) none of this is active."""
    BYE_GRACE = 10
    SILENCE = 300

    def __init__(self):
        self.app_mode = False
        self.on_shutdown = None
        self.pages = {}             # page id -> last heartbeat time
        self.last_bye = None
        self.started = time.time()
        self.stopping = False
        self.lock = threading.Lock()

    def enable(self, on_shutdown):
        self.app_mode = True
        self.on_shutdown = on_shutdown
        threading.Thread(target=self._watch, daemon=True, name="watchdog").start()

    def heartbeat(self, page):
        with self.lock:
            self.pages[page] = time.time()

    def bye(self, page):
        with self.lock:
            self.pages.pop(page, None)
            self.last_bye = time.time()

    def _reason_to_stop(self):
        now = time.time()
        with self.lock:
            for page, seen in list(self.pages.items()):
                if now - seen > self.SILENCE:
                    del self.pages[page]
            if self.pages:
                return None
            if self.last_bye is not None and now - self.last_bye >= self.BYE_GRACE:
                return "the window was closed"
            if now - max([self.started] + ([self.last_bye] if self.last_bye else [])) > self.SILENCE:
                return "no window has been open for 5 minutes"
        return None

    def _watch(self):
        while not self.stopping:
            time.sleep(1)
            reason = self._reason_to_stop()
            if reason and not ingesting:
                self.shutdown(reason)

    def shutdown(self, reason):
        if self.stopping:
            return
        self.stopping = True
        print(f"  (shutting down: {reason})", flush=True)
        while ingesting:                        # never stop while a file is being added
            time.sleep(0.5)
        with ingest_lock:
            local_ai.stop_if_started_by_us()
            if self.on_shutdown:
                self.on_shutdown()


lifecycle = Lifecycle()


async def _page_id(request):
    try:
        body = (await request.body()).decode(errors="ignore").strip()
    except Exception:
        body = ""
    if body.startswith("{"):
        import json
        try:
            body = str(json.loads(body).get("page", ""))
        except ValueError:
            body = ""
    return body[:64] or "page"


@app.post("/api/heartbeat")
async def heartbeat(request: Request):
    lifecycle.heartbeat(await _page_id(request))
    return {"ok": True}


@app.post("/api/bye")
async def bye(request: Request):
    lifecycle.bye(await _page_id(request))
    return {"ok": True}


@app.post("/api/quit")
def quit_app():
    if not lifecycle.app_mode:
        raise HTTPException(400, "Quit only works in the desktop app. Press Ctrl+C in the terminal.")
    threading.Thread(target=lifecycle.shutdown, args=("Quit was chosen",), daemon=True).start()
    return {"ok": True}


@app.post("/api/open-url")
def open_url(req: UrlRequest):
    """Open a web link in the computer's normal browser (used by the app window)."""
    if not re.match(r"^https?://", req.url):
        raise HTTPException(400, "Only web links can be opened.")
    binaries.open_file(req.url)
    return {"ok": True}


# The logo and other files of the web page
app.mount("/static", StaticFiles(directory=BASE / "web"), name="static")

# Pictures, videos and animations made by the tools
for folder in agent.MEDIA_FOLDERS:
    (DATA_DIR / folder).mkdir(exist_ok=True)
    app.mount(f"/files/{folder}", StaticFiles(directory=DATA_DIR / folder), name=folder)


if __name__ == "__main__":
    import uvicorn

    URL = "http://127.0.0.1:8000"
    print("Loading the search model (a few seconds)...")
    agent.warm_up()
    agent.prepare_slides()
    agent.watch_models()
    print(f"RouSanGPT is running at {URL}  (press Ctrl+C to stop)")
    threading.Timer(1.5, lambda: webbrowser.open(URL)).start()
    uvicorn.run(app, host="127.0.0.1", port=8000)