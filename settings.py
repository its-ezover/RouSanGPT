"""The app's settings, kept in DATA_DIR/settings.json (never in the repo).

The Gemini API key is read from settings.json first, then from .env (dev mode).
"""
import json
import os
import threading
import time

from dotenv import load_dotenv

from app_paths import CODE_DIR, SETTINGS_FILE

load_dotenv(CODE_DIR / ".env")        # dev mode: the repo's .env, if there is one

DEFAULTS = {
    "gemini_api_key": "",
    "local_model": "",
    "lmstudio_url": "",               # LM Studio's server (empty: http://127.0.0.1:1234/v1); see lmstudio.py
    "lmstudio_model": "",             # empty: the Ollama model's name when LM Studio has it, else its first
    "default_language": "auto",       # auto, english or arabic
    "default_backend": "auto",        # auto, gemini, groq, local (Ollama) or lmstudio
    "new_models": "all",              # all, or known: no Gemini families with an unknown name
    "look": "minimal",                # minimal (the default), classic, aero, cybercore or y2k (see looks.py)
    "video_quality": "normal",        # normal, or light for slower laptops (see video_tools.py)
    "video_resolution": "720p",       # 480p, 720p, or 1080p (the 720p frames scaled up)
    "video_detail": "detailed",       # quick, normal, detailed or full (Full details: everything, no time limit)
    "video_length": "fit",            # fit (scenes kept to a time, a chapter about 5 minutes) or full (no limit)
    "captions": True,                 # captions burnt into new videos
    "stickers": "sometimes",          # Packo's stickers in the chat: often, sometimes or never (stickers.py)
    "chat_packo": True,               # Packo behind the message box
    "mascot": True,                   # the talking mascot in new videos (mascot.py)
    "notebook_page": False,           # calculations written on a notebook page beside the slide (notebook.py)
    "voice": "auto",                  # auto (the natural voice when it is installed), natural or online (tts.py)
    "voice_name": "",                 # which natural voice (natural_voice.VOICES); empty: the default one
    "ask_before_video": True,         # show the video's plan first (video_tools.plan_video)
    "groq_enabled": False,            # Groq as a backup when Gemini is busy or out of quota (providers.py)
    "openai_model": "gpt-6-luna",     # ChatGPT, paid and optional (paid_ai.py)
    "claude_model": "claude-haiku-5-5",
    "groq_model": "auto",             # auto (the best one available) or a Groq model's id
}
LOOKS = ("minimal", "classic", "aero", "cybercore", "y2k")
STICKERS = ("often", "sometimes", "never")
VOICES = ("auto", "natural", "online")
VIDEO_QUALITIES = ("normal", "light")
VIDEO_DETAILS = ("quick", "normal", "detailed", "full")
VIDEO_LENGTHS = ("fit", "full")
# The frames are drawn at 1280 x 720. 480p is made smaller; 1080p is scaled up (the
# captions are drawn at 1080p, the rest is no sharper than 720p).
VIDEO_RESOLUTIONS = {"480p": (854, 480), "720p": (1280, 720), "1080p": (1920, 1080)}
_lock = threading.Lock()


def load():
    data = dict(DEFAULTS)
    try:
        data.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return data


def save(changes):
    """Update some settings and write the file (readable only by this user)."""
    with _lock:
        data = load()
        data.update(changes)
        tmp = SETTINGS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        tmp.replace(SETTINGS_FILE)
    return data


def get(key):
    return load().get(key, DEFAULTS.get(key))


def api_key():
    return (get("gemini_api_key") or os.getenv("GEMINI_API_KEY") or "").strip()


def key_source():
    """Where the key comes from: 'settings', 'env' or ''."""
    if (get("gemini_api_key") or "").strip():
        return "settings"
    if (os.getenv("GEMINI_API_KEY") or "").strip():
        return "env"
    return ""


_look_cache = [0.0, DEFAULTS["look"]]


def look():
    """The look chosen in Settings > Look: minimal, classic, aero, cybercore or y2k. The pictures
    and animations ask for every frame, so the answer is kept for one second instead
    of reading the file each time."""
    now = time.monotonic()
    if now - _look_cache[0] > 1.0:
        try:
            value = get("look")
            _look_cache[1] = value if value in LOOKS else DEFAULTS["look"]
        except Exception:
            _look_cache[1] = DEFAULTS["look"]
        _look_cache[0] = now
    return _look_cache[1]


def video_quality():
    """Settings > Videos > Video quality: "normal" (everything) or "light" (for slower
    laptops: no slow zoom, the mascot only blinks, smaller files)."""
    value = get("video_quality")
    return value if value in VIDEO_QUALITIES else DEFAULTS["video_quality"]


def video_resolution():
    """Settings > Videos > Resolution: "480p", "720p" (the default) or "1080p"."""
    value = get("video_resolution")
    return value if value in VIDEO_RESOLUTIONS else DEFAULTS["video_resolution"]


def video_detail():
    """Settings > Videos > Detail: "quick", "normal" or "detailed" (the default): how
    much a new video explains each step of its pictures (video_beats.DETAILS). The plan
    card can choose another one for one video."""
    value = get("video_detail")
    return value if value in VIDEO_DETAILS else DEFAULTS["video_detail"]


def video_length():
    """Settings > Videos > Length: "fit" (the default: each scene kept to its words, a
    whole chapter about 5 minutes) or "full" (no limit: every scene says all it needs)."""
    value = get("video_length")
    return value if value in VIDEO_LENGTHS else DEFAULTS["video_length"]


def video_size():
    """(width, height) of new videos."""
    return VIDEO_RESOLUTIONS[video_resolution()]


def light_videos():
    return video_quality() == "light"


def ask_before_video():
    """Settings > Videos > Ask before making a video (on by default)."""
    return get("ask_before_video") is not False


def mascot():
    """Settings > Videos > Mascot (on by default)."""
    return get("mascot") is not False


def notebook():
    """Calculations written on a page beside the slide while they are said. Off: the page cut
    off the slide's text at the left (overhaul step 0.5). "notebook_page": true in settings.json
    turns it back on."""
    return get("notebook_page") is True


def voice():
    """Settings > Voice: "auto", "natural" or "online" (tts.py)."""
    value = get("voice")
    return value if value in VOICES else "auto"


def voice_name():
    """The natural voice's name ("" for the default one)."""
    import natural_voice
    name = get("voice_name")
    return name if name in natural_voice.VOICES else ""


def captions():
    """Settings > Videos > Captions in videos (on by default)."""
    return get("captions") is not False


def aero():
    """True when the Frutiger Aero look is chosen."""
    return look() == "aero"


def local_model():
    """The model of the local AI: the chosen one, or the one that fits this computer best (local_ai.default_model)."""
    chosen = get("local_model") or os.getenv("LOCAL_MODEL")
    if not chosen:
        import local_ai
        chosen = local_ai.default_model()
    return chosen.strip()
