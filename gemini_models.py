"""Which Gemini models the app uses, kept up to date without an app update.

Once a day the app asks Google which models this key can use (a free request):
  - A model that Google removed is dropped.
  - A model that this file does not know, also of a family with a new name, must first
    pass a small test: look at a picture AND call a tool. Then it is used like the others.
  - The newest version comes first; "lite" models come after the others, because they
    are weaker but have much higher free limits (3.8 Flash: 20 free requests a day).
A model that fails is skipped for a while (as long as Google says when a limit is
reached), so one busy or used-up model does not slow down every answer.

What costs money: with a free key nothing does (a paid model just refuses). With a key
that has billing on, every model costs money, and a new family can cost more. The
families known to be paid are never used; Settings can also turn off unknown families.

What this cannot survive: Google changing the API itself or how the models are named.
"""
import hashlib
import json
import re
import threading
import time

import base64

try:                                             # the PC app; the phone app calls configure()
    import settings
    from app_paths import DATA_DIR
except ImportError:
    settings, DATA_DIR = None, None

# Known to work with text, pictures and tools on a free key (December 2026). Not here:
# 3.7 Flash and 3.5 Flash, which Google now answers with 3.8 and 3.6 Flash.
BUILT_IN = ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash",
            "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
SAME_AS_OTHERS = {"gemini-3.7-flash", "gemini-3.5-flash"}      # (they would only use up the same limits)
FREE_FAMILIES = {"hydrogen", "flash", "flash-lite"}
PAID_FAMILIES = {"pro", "ultra", "neon", "carbon", "argon"}
OLDEST = 3.1                                     # older models are not looked at

FILE = DATA_DIR / "gemini_models.json" if DATA_DIR else None
REFRESH_EVERY = 24 * 3600
TEST_AGAIN = {"failed": 7 * 24 * 3600, "busy": 3600}     # seconds until a model is tested again
MAX_TESTS = 4                                    # new models tested per refresh
HOUR, DAY = 3600, 24 * 3600

# gemini-4-hydrogen, gemini-5, gemini-5.5-flash-lite; not ...-preview, ...-image, ...-tts
_NAME = re.compile(r"gemini-(\d+(?:\.\d+)?)(?:-([a-z]+(?:-lite)?))?")
_NOT_CHAT = {"image", "tts", "audio", "live", "embedding", "omni", "robotics", "vision", "video", "nano",
             "banana", "preview", "exp", "experimental", "latest", "computer", "customtools"}

_config = {"key": None, "new_models": None}


def configure(api_key, new_models=lambda: "all", file=None):
    """For an app without settings.py (the phone): where the key and the setting come
    from (functions), and the file that keeps what was found."""
    global FILE
    _config.update(key=api_key, new_models=new_models)
    FILE = file
    _state.update(key=None, data=None)


def _api_key():
    return (_config["key"]() if _config["key"] else settings.api_key() if settings else "") or ""


def _setting():
    return _config["new_models"]() if _config["new_models"] else settings.get("new_models") if settings else "all"


_lock = threading.RLock()
_refresh_lock = threading.Lock()
_skip = {}                                       # model -> (until when, why)
_state = {"key": None, "data": None}


def parse(name):
    """(version, family) of a chat model's name, or None."""
    m = _NAME.fullmatch(name.removeprefix("models/"))
    if not m or set((m.group(2) or "").split("-")) & _NOT_CHAT:
        return None
    return float(m.group(1)), m.group(2) or ""


def _is_lite(name):
    parsed = parse(name)
    return bool(parsed) and parsed[1].split("-")[-1] == "lite"


def _rank(name):
    version, family = parse(name) or (0.0, "")
    return _is_lite(name), -version, family not in FREE_FAMILIES, name


def allowed(name):
    """May the app use (or test) this model?"""
    parsed = parse(name)
    if not parsed or name in SAME_AS_OTHERS or parsed[0] < OLDEST or parsed[1].split("-")[0] in PAID_FAMILIES:
        return False
    return parsed[1] in FREE_FAMILIES or _setting() != "known"


# ---------------------------------------------------------------- what is known

def _key_id():
    return hashlib.sha256(_api_key().encode()).hexdigest()[:16]


def _data():
    """{"key", "checked", "listed": [names], "tests": {name: {"result", "time"}}} of the
    current key (another key can have other models)."""
    with _lock:
        key = _key_id()
        if _state["key"] != key:
            data = {}
            try:
                data = json.loads(FILE.read_text(encoding="utf-8")) if FILE else {}
            except (OSError, ValueError):
                pass
            if not isinstance(data, dict) or data.get("key") != key:
                data = {"key": key, "checked": 0, "listed": [], "tests": {}}
            _state.update(key=key, data=data)
            _skip.clear()
        return _state["data"]


def _save(data):
    with _lock:
        if data["key"] != _key_id():
            return                               # the key was changed during a refresh
        _state["data"] = data
        if not FILE:
            return
        try:
            part = FILE.with_suffix(".tmp")
            part.write_text(json.dumps(data, indent=1), encoding="utf-8")
            part.replace(FILE)
        except OSError as e:
            print("  (could not save the list of models:", str(e)[:100], ")")


def order(light=False):
    """The models to try, best first. light: for small jobs (checks, translations,
    speech), the lite models first, to keep the others' few free requests for answers.
    Models that just failed come last (they are only tried when all others fail)."""
    data = _data()
    with _lock:
        listed, tests = set(data["listed"]), dict(data["tests"])
        skip = {m: until for m, (until, _) in _skip.items() if until > time.time()}
    good = [m for m in BUILT_IN if not listed or m in listed]
    good += [m for m, t in tests.items() if t["result"] == "ok" and m not in good
             and allowed(m) and (not listed or m in listed)]
    names = sorted(good or BUILT_IN, key=_rank)
    if light:
        names.sort(key=lambda m: not _is_lite(m))      # (stable: the newest lite model first)
    return sorted(names, key=lambda m: skip.get(m, 0))


# ---------------------------------------------------------------- failures

def _pause(error):
    """How many seconds to skip a model after this error, and why."""
    code, text = getattr(error, "code", None), str(error)
    if re.search(r"Connect(?:Error|Timeout)|getaddrinfo|10061|11001|unreachable", f"{type(error).__name__} {text}"):
        return 0, ""                             # this computer is offline: not the model's fault
    if code == 429:
        if re.search(r"limit: 0\b", text):
            return 7 * DAY, "not free"
        wait = re.search(r"retryDelay\W+(\d+)", text)
        seconds = int(wait.group(1)) + 1 if wait else HOUR if "PerDay" in text or "per day" in text else 60
        return min(max(seconds, 10), DAY), "limit reached"
    if code == 404:
        return DAY, "not available"
    if code in (400, 403):
        # (a wrong key is not the model's fault: see gemini_client.is_bad_key)
        return (0, "") if re.search(r"api.key", text, re.I) else (HOUR, "refused")
    if code is None and not re.search(r"time|deadline|unavailable", f"{type(error).__name__} {text}", re.I):
        return 0, ""                             # no internet, a bug...: not the model's fault
    return 300, "busy"


def failed(model, error):
    seconds, why = _pause(error)
    if seconds:
        with _lock:
            _skip[model] = (time.time() + seconds, why)
        print(f"  ({model}: {why}, skipped for {seconds} s)", flush=True)


def worked(model):
    with _lock:
        _skip.pop(model, None)


def forget_failures():
    with _lock:
        _skip.clear()


# ---------------------------------------------------------------- finding new models

# a red square, 64 x 64 pixels (a PNG file), for the test of a new model
RED_SQUARE = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAAUElEQVR42u3PQREAAAQAMGTQP54cUni42xospzs+q3hOQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBA4N4CJicBjrXE4KEAAAAASUVORK5CYII=")


def test_model(client, name):
    """Can it look at a picture and call a tool? 'ok', 'failed' or 'busy' (not known).
    A client without google-genai (the phone) brings its own test_model(name, png)."""
    if hasattr(client, "test_model"):
        try:
            return client.test_model(name, RED_SQUARE)
        except Exception as e:
            seconds, why = _pause(e)
            return "failed" if why in ("not free", "not available", "refused") else "busy"
    from google.genai import types
    tool = types.Tool(function_declarations=[types.FunctionDeclaration(
        name="report_color", description="Report the color of the picture.",
        parameters=types.Schema(type="OBJECT", required=["color"],
                                properties={"color": types.Schema(type="STRING")}))])
    try:
        reply = client.models.generate_content(
            model=name, contents=[types.Part.from_bytes(data=RED_SQUARE, mime_type="image/png"),
                                  "Call report_color with the color of this picture, as one English word."],
            config=types.GenerateContentConfig(
                tools=[tool], automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)))
        calls = reply.function_calls or []
        return "ok" if any(c.name == "report_color" and "red" in str((c.args or {}).get("color", "")).lower()
                           for c in calls) else "failed"
    except Exception as e:
        seconds, why = _pause(e)
        print(f"  (testing the new model {name}: {str(e)[:100]})", flush=True)
        return "failed" if why in ("not free", "not available", "refused") else "busy"


def refresh(client, force=False):
    """Ask Google for the models of this key and test the new ones. Once a day, or at
    once with force. Returns True when it got Google's list. Never raises."""
    if not _api_key() or not _refresh_lock.acquire(blocking=force):
        return False
    try:
        data = json.loads(json.dumps(_data()))   # a copy: order() can be used meanwhile
        now = time.time()
        # (a clock that was wrong, in the future, must not stop the checks)
        if not force and 0 <= now - data["checked"] < REFRESH_EVERY:
            return False
        listed = [m.name.removeprefix("models/") for m in client.models.list()
                  if "generateContent" in (m.supported_actions or [])]
        listed = [m for m in listed if parse(m)]
        if not listed:                           # not believable: keep what we have
            return False
        tests = {m: t for m, t in data["tests"].items() if m in listed}
        new = [m for m in sorted(listed, key=_rank) if m not in BUILT_IN and allowed(m)
               and not (m in tests and (tests[m]["result"] == "ok"
                                        or 0 <= now - tests[m]["time"] < TEST_AGAIN[tests[m]["result"]]))]
        # the newest ones; an unknown lite model counts too (it keeps the app usable)
        for name in new[:MAX_TESTS]:
            tests[name] = {"result": test_model(client, name), "time": now}
            print(f"  (new Gemini model {name}: {tests[name]['result']})", flush=True)
        waiting = len(new) > MAX_TESTS or any(t["result"] == "busy" for t in tests.values())
        data.update(listed=listed, tests=tests,
                    checked=now - REFRESH_EVERY + TEST_AGAIN["busy"] if waiting else now)
        _save(data)
        return True
    except Exception as e:
        print("  (could not check for new Gemini models:", str(e)[:120], ")", flush=True)
        return False
    finally:
        _refresh_lock.release()


_watch = {"running": False}


def keep_up_to_date(client):
    """Check in the background now, and again while the app stays open."""
    with _lock:
        if _watch["running"]:
            return
        _watch["running"] = True

    def work():
        while True:
            refresh(client)
            time.sleep(HOUR)                     # (refresh itself knows when a day is over)
    threading.Thread(target=work, daemon=True, name="gemini-models").start()
