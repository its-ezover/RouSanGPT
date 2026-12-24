"""Which Gemini models the app uses, kept up to date without an app update.

Once a day the app asks Google which models this key can use (a free request):
  - A model that Google removed is dropped.
  - A model that this file does not know, also of a family with a new name, must first
    pass a small test: look at a picture AND call a tool. Then it is used like the others.
  - The newest version comes first; "lite" models come after the others, because they
    are weaker but have much higher free limits (3.8 Flash: 20 free requests a day).
A model that fails is skipped for a while, so one busy or used-up model does not slow
down every answer. When the free requests of a day are used up, that is until Google's
next day (midnight in California), also after a restart of the app. Google's own number
("retryDelay") is wrong there: it says about 30 seconds.

What costs money: with a free key nothing does (a paid model just refuses). With a key
that has billing on, every model costs money, and a new family can cost more. The
families known to be paid are never used; Settings can also turn off unknown families.

What this cannot survive: Google changing the API itself or how the models are named.
"""
import base64
import calendar
import hashlib
import json
import re
import threading
import time
from datetime import datetime, timezone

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
_bare = {}                                       # model -> how often in a row it said 429 without a reason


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
            now = time.time()
            for model, until in (data.get("used_up") or {}).items():       # (known from before the restart)
                if isinstance(until, (int, float)) and now < until < now + 2 * DAY:
                    _skip[model] = (until, USED_UP)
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

USED_UP, A_MINUTE, BUSY = "used up today", "limit of this minute", "busy"


def _california(t):
    """Hours from world time to California's time at the moment t (summer time: from the second Sunday in March, 2:00, to
    the first Sunday in November, 2:00). Without a list of time zones, which Windows and the phone may not have."""
    year = datetime.fromtimestamp(t, timezone.utc).year

    def sunday(month, which, hour):
        first = calendar.weekday(year, month, 1)                      # (Monday is 0)
        return calendar.timegm((year, month, 1 + (6 - first) % 7 + 7 * (which - 1), hour, 0, 0))
    return -7 if sunday(3, 2, 10) <= t < sunday(11, 1, 9) else -8


def next_day(now=None):
    """When Google counts the requests of a day from zero again: shortly after midnight in California."""
    now = time.time() if now is None else now
    here = now + _california(now) * HOUR
    midnight = (here // DAY + 1) * DAY
    return midnight - _california(midnight - _california(now) * HOUR) * HOUR + 120


def _pause(error):
    """How many seconds to skip a model after this error, and why."""
    code, text = getattr(error, "code", None), str(error)
    if re.search(r"Connect(?:Error|Timeout)|getaddrinfo|10061|11001|unreachable", f"{type(error).__name__} {text}"):
        return 0, ""                             # this computer is offline: not the model's fault
    if code == 429:
        if re.search(r"limit: 0\b", text):
            return 7 * DAY, "not free"
        wait = re.search(r"retryDelay\W+(\d+)", text)
        if re.search(r"PerDay|per day", text):
            # (the delay that Google gives here is mostly about 30 s, which only makes the next question fail, too)
            return int(wait.group(1)) + 1 if wait and int(wait.group(1)) > HOUR else round(next_day() - time.time()), USED_UP
        return min(max(int(wait.group(1)) + 1 if wait else 60, 5), DAY), A_MINUTE
    if code == 404:
        return DAY, "not available"
    if code in (400, 403):
        # (a wrong key is not the model's fault: see gemini_client.is_bad_key)
        return (0, "") if re.search(r"api.key", text, re.I) else (HOUR, "refused")
    if code is None and not re.search(r"time|deadline|unavailable", f"{type(error).__name__} {text}", re.I):
        return 0, ""                             # no internet, a bug...: not the model's fault
    return 300, BUSY


def failed(model, error):
    seconds, why = _pause(error)
    if not seconds:
        return
    data = _data()
    with _lock:
        if why == A_MINUTE and not re.search(r"retryDelay|PerMinute|per minute", str(error)):
            _bare[model] = _bare.get(model, 0) + 1                 # 429 without a reason: longer every time, 15 minutes at most
            seconds = min(seconds * 2 ** (_bare[model] - 1), 900)
        _skip[model] = (time.time() + seconds, why)
    print(f"  ({model}: {why}, skipped for {seconds} s)", flush=True)
    if why == USED_UP:
        _save({**data, "used_up": {**(data.get("used_up") or {}), model: time.time() + seconds}})


def worked(model):
    data = _data()
    with _lock:
        _skip.pop(model, None)
        _bare.pop(model, None)
    if model in (data.get("used_up") or {}):
        _save({**data, "used_up": {m: t for m, t in data["used_up"].items() if m != model}})


def forget_failures():
    with _lock:
        _skip.clear()
        _bare.clear()
        if _state["data"] and _state["data"].get("used_up"):
            _state["data"]["used_up"] = {}


def reason(model):
    """Why this model is skipped now, or ""."""
    with _lock:
        until, why = _skip.get(model, (0, ""))
    return why if until > time.time() else ""


def wait(model):
    """How many seconds a request to this model can only fail, because a limit is reached or it isn't there. 0: it can be
    asked. A model that was overloaded a moment ago can be asked: that ends at any time."""
    with _lock:
        until, why = _skip.get(model, (0, ""))
    return max(0.0, until - time.time()) if why != BUSY else 0.0


def ready(light=False):
    """Like order(), without the models that can only refuse now. When that is all of them: the one that is free first."""
    models = order(light)
    return [m for m in models if not wait(m)] or sorted(models, key=wait)[:1]


ROUNDS = (2, 4, 8)           # seconds to wait before each new round when Google is overloaded
MOST_WAIT = 65               # the longest wait for the limit of a minute


def ask(call, light=False, say=None, stop=None, sleep=None):
    """call(model) with the best model that is free now, else with the next one. Returns (its result, the model).
    Only when Google is overloaded, or when the limit of the minute ends soon, it waits and goes on; a model whose requests
    of today are used up is not asked again. say(text): for the student. stop(error): an error that every model would give."""
    say, last, waited = say or (lambda text: None), None, 0.0
    for round_no in range(len(ROUNDS) + 1):
        overloaded, before = False, ""
        for model in ready(light):
            if before:
                say(f"{instead(before)} {model} answers now...")
            try:
                result = call(model)
                worked(model)
                return result, model
            except Exception as e:
                last = e
                if stop and stop(e):
                    raise
                failed(model, e)
                overloaded, before = overloaded or reason(model) == BUSY, model
        soon = min(map(wait, order(light)))
        pause = 0 if round_no == len(ROUNDS) else ROUNDS[round_no] if overloaded else soon + .5 if soon and waited + soon <= MOST_WAIT else 0
        if not pause:
            raise last
        text = f"Google is overloaded, trying again ({round_no + 1} of {len(ROUNDS)})..." if overloaded else \
            f"The free requests of this minute are used up: it goes on in {pause:.0f} seconds..."
        print(f"  ({text})", flush=True)
        say(text)
        (sleep or time.sleep)(pause)
        waited += pause
    raise last


def instead(model):
    """Why another model answers, in one sentence for the student."""
    why = reason(model)
    return {USED_UP: f"Today's free requests of {model} are used up.", A_MINUTE: f"The free requests of this minute are used up for {model}.",
            "not free": f"{model} isn't free.", "not available": f"{model} isn't there any more.", BUSY: f"{model} is busy."}.get(why, f"{model} could not answer.")


def clock(at):
    """A time of this computer for the student: "at 10:02", or "tomorrow at 10:02"."""
    then, now = datetime.fromtimestamp(at), datetime.fromtimestamp(time.time())
    return ("at " if then.date() == now.date() else "tomorrow at ") + then.strftime("%H:%M")


def trouble():
    """Why no model has answered, in words for the student. "" when it isn't a limit."""
    whys = {m: reason(m) for m in order()}
    if whys and all(w in (USED_UP, "not free", "not available", "refused") for w in whys.values()) and USED_UP in whys.values():
        with _lock:
            first = min(_skip[m][0] for m, w in whys.items() if w == USED_UP)
        return f"Today's free Gemini requests are used up. New ones come {clock(first)}."
    if A_MINUTE in whys.values() and BUSY not in whys.values():
        return "Google's limit for free requests in one minute is reached. Please wait a minute and send it again."
    return ""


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
        data.update(listed=listed, tests=tests, used_up=_data().get("used_up") or {},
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
