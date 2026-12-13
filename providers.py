"""The AI providers: Gemini first (the main one), Groq as an optional backup.

ask_ai(prompt, json_schema=None, images=None, task="chat") asks Gemini's models (best
first, gemini_models.order()); when every one fails (busy, 429, quota, timeout) and Groq
is on in Settings, Groq's models are asked (best first). It returns an Answer: the text
(or the parsed schema object), and which provider and model answered.

Groq (free, OpenAI-compatible API at https://api.groq.com/openai/v1):
- its model list is read from /models and kept for 24 hours (DATA_DIR/groq_models.json),
  ranked best first (openai/gpt-oss-120b, llama-3.3-70b-versatile, other big models,
  then small ones); speech, guard and TTS models are never used for text;
- a model that answers 429 rests until the time in Retry-After / X-RateLimit-Reset (or
  60 s); one whose DAILY limit is reached rests until midnight UTC;
- a 401/403 turns Groq off and Settings shows "Groq key is not valid";
- each model is tried at most once per call;
- task "vision": only models that can see pictures (none: the call stays on Gemini);
  task "json": the schema is asked for (json_schema, else JSON mode), the answer is
  checked with the Pydantic model, once more with the error, then the next model;
  a prompt too long for a model's context window skips that model.
The key is kept in .env (GROQ_API_KEY), never in the repo or settings.json.
"""
import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from app_paths import CODE_DIR, DATA_DIR

import settings

GROQ_URL = "https://api.groq.com/openai/v1"
GROQ_KEY_URL = "https://console.groq.com/keys"
MODELS_FILE = DATA_DIR / "groq_models.json"
ENV_FILE = DATA_DIR / ".env"          # the installed app's own .env (in dev mode DATA_DIR is the repo)
MODELS_DAYS = 1                       # the model list is read again after 24 hours
DEFAULT_REST = 60                     # seconds a model rests after a 429 that says no time
GROQ_TIMEOUT = 60

# best first; only names in Groq's live list are used, others are ranked by their size
PREFERRED = ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "moonshotai/kimi-k2-instruct-0905",
             "moonshotai/kimi-k2-instruct", "meta-llama/llama-4-maverick-17b-128e-instruct", "qwen/qwen3-32b",
             "meta-llama/llama-4-scout-17b-16e-instruct"]
NOT_TEXT = re.compile(r"whisper|guard|tts|playai|orpheus|speech|embed|moderation|compound|safeguard", re.I)
SMALL = re.compile(r"mini|\b8b\b|-8b|instant|20b|1b\b|3b\b|-1b|-3b|gemma", re.I)
VISION = re.compile(r"llama-4|vision|scout|maverick|-vl\b|-vl-", re.I)
JSON_SCHEMA_MODELS = re.compile(r"gpt-oss|kimi-k2|llama-4", re.I)    # structured outputs (json_schema)

_lock = threading.Lock()
_rest = {}                            # model -> (until, why): resting after a 429
_state = {"error": ""}                # "key invalid" after a 401/403


@dataclass
class Answer:
    value: object                     # the text, or the parsed schema object
    provider: str                     # "gemini" or "groq"
    model: str
    tried: list = field(default_factory=list)

    @property
    def label(self):
        return f"{'Groq' if self.provider == 'groq' else 'Gemini'} · {self.model}"


# ---------------------------------------------------------------- the Groq key and switch

def _load_env():
    from dotenv import load_dotenv
    load_dotenv(ENV_FILE, override=False)
    load_dotenv(CODE_DIR / ".env", override=False)


def groq_key():
    _load_env()
    return (os.getenv("GROQ_API_KEY") or "").strip()


def save_groq_key(key):
    """Keep the key in DATA_DIR/.env as GROQ_API_KEY (readable only by this user)."""
    key = str(key or "").strip()
    lines = []
    try:
        lines = [ln for ln in ENV_FILE.read_text(encoding="utf-8").splitlines() if not ln.startswith("GROQ_API_KEY=")]
    except OSError:
        pass
    if key:
        lines.append(f"GROQ_API_KEY={key}")
    ENV_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = ENV_FILE.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(ENV_FILE)
    if key:
        os.environ["GROQ_API_KEY"] = key
    else:
        os.environ.pop("GROQ_API_KEY", None)
    with _lock:
        _state["error"] = ""
        _rest.clear()


_first = {"provider": "gemini"}       # who answers first: the AI chosen at the top of the window


def use_first(provider):
    """The AI the student chose for this question ("groq": Groq first, Gemini as its backup;
    anything else: Gemini first). Kept for the work the question starts (a video's scenes
    are written in other threads)."""
    _first["provider"] = "groq" if provider == "groq" else "gemini"


def groq_first():
    """Groq answers first: chosen at the top of the window, with a key that is not known to be wrong."""
    return _first["provider"] == "groq" and bool(groq_key()) and not _state["error"]


def groq_on():
    """Groq can answer: switched on in Settings (or chosen at the top of the window) and
    has a key that is not known to be wrong."""
    return (bool(settings.get("groq_enabled")) or _first["provider"] == "groq") and bool(groq_key()) \
        and not _state["error"]


def _client():
    from openai import OpenAI
    return OpenAI(api_key=groq_key(), base_url=GROQ_URL, timeout=GROQ_TIMEOUT, max_retries=0)


# ---------------------------------------------------------------- Groq's models

def _size(name):
    """The model's size in billions of parameters from its name (0 when not given)."""
    sizes = [float(m) * (1000 if unit.lower() == "t" else 1)
             for m, unit in re.findall(r"(\d+(?:\.\d+)?)([bBtT])\b", name)]
    if re.search(r"kimi-k2", name, re.I):
        sizes.append(1000)                            # a 1T model, its name says no size
    return max(sizes, default=0)


def rank(models):
    """Text models best first: the preferred ones in their order, then big ones (bigger
    first), then small ones ("mini", "8b", "instant", "20b") last."""
    usable = [m for m in models if not NOT_TEXT.search(m["id"])]

    def key(m):
        name = m["id"]
        if name in PREFERRED:
            return (0, PREFERRED.index(name), 0, name)
        return (1 if not SMALL.search(name) else 2, 0, -_size(name), name)
    return sorted(usable, key=key)


def list_models(force=False):
    """Groq's chat models, best first: [{"id", "context_window", "vision"}]. Read from
    Groq at most once a day (force: now), else from the kept list; [] without a key."""
    try:
        kept = json.loads(MODELS_FILE.read_text(encoding="utf-8"))
        fresh = time.time() - kept["time"] < MODELS_DAYS * 86400
    except (OSError, ValueError, KeyError):
        kept, fresh = None, False
    if kept and fresh and not force:
        return kept["models"]
    if not groq_key():
        return kept["models"] if kept else []
    try:
        listed = _client().models.list()
        models = []
        for m in listed.data:
            data = m.model_dump() if hasattr(m, "model_dump") else dict(m)
            if data.get("active") is False:
                continue
            models.append({"id": data["id"], "context_window": int(data.get("context_window") or 8192),
                           "vision": bool(VISION.search(data["id"]))})
        models = rank(models)
        MODELS_FILE.write_text(json.dumps({"time": time.time(), "models": models}), encoding="utf-8")
        return models
    except Exception as e:
        _note_failure(None, e)
        print(f"  (Groq's model list could not be read: {str(e)[:100]})", flush=True)
        return kept["models"] if kept else []


def whisper_model():
    """Groq's best speech-to-text model, or None."""
    try:
        listed = [m.id for m in _client().models.list().data]
    except Exception:
        return None
    for name in ("whisper-large-v3", "whisper-large-v3-turbo", "distil-whisper-large-v3-en"):
        if name in listed:
            return name
    return next((n for n in listed if "whisper" in n), None)


# ---------------------------------------------------------------- resting models

def _midnight_utc():
    now = datetime.now(timezone.utc)
    return (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def _status_code(e):
    code = getattr(e, "status_code", None) or getattr(getattr(e, "response", None), "status_code", None)
    return code if isinstance(code, int) else None


def _reset_seconds(value):
    """Groq's reset times: "7.66s", "2m59.56s", "1h2m3s", or plain seconds."""
    value = str(value or "").strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        pass
    total, found = 0.0, False
    for amount, unit in re.findall(r"(\d+(?:\.\d+)?)(ms|h|m|s)", value):
        found = True
        total += float(amount) * {"h": 3600, "m": 60, "s": 1, "ms": 0.001}[unit]
    return total if found else None


def _note_failure(model, e):
    """Remember why a model failed: a rest after 429, Groq off after 401/403."""
    code = _status_code(e)
    text = str(e)
    if code in (401, 403):
        with _lock:
            _state["error"] = "key invalid"
        print("  (Groq key is not valid: Groq is turned off)", flush=True)
        return
    if model and code == 429:
        headers = getattr(getattr(e, "response", None), "headers", None) or {}
        daily = bool(re.search(r"per day|daily|\bRPD\b|\bTPD\b", text, re.I))
        if daily:
            until, why = _midnight_utc(), "daily limit reached"
        else:
            wait = _reset_seconds(headers.get("retry-after")) or _reset_seconds(
                headers.get("x-ratelimit-reset-requests")) or _reset_seconds(headers.get("x-ratelimit-reset-tokens"))
            until, why = time.time() + (wait or DEFAULT_REST), "cooling down"
        with _lock:
            _rest[model] = (until, why)


def resting(model):
    """(until, why) when a model is resting now, else None."""
    with _lock:
        rest = _rest.get(model)
        if rest and rest[0] <= time.time():
            del _rest[model]
            rest = None
    return rest


def status():
    """What Settings shows about Groq: off, no key, key invalid, working, cooling down
    until HH:MM, or daily limit reached."""
    if _state["error"]:
        return {"state": "invalid", "text": "Groq key is not valid"}
    if not groq_key():
        return {"state": "nokey", "text": "No Groq key yet"}
    if not settings.get("groq_enabled"):
        return {"state": "off", "text": "Off"}
    models = list_models()
    chosen = _chosen(models)
    if not chosen:
        return {"state": "none", "text": "No Groq models found (press Refresh models)"}
    rest = resting(chosen[0]["id"])
    if rest:
        until = datetime.fromtimestamp(rest[0]).strftime("%H:%M")
        text = "Daily limit reached" if rest[1].startswith("daily") else f"Cooling down until {until}"
        return {"state": "resting", "text": f"{text} ({chosen[0]['id']})"}
    return {"state": "working", "text": f"Working ({chosen[0]['id']})"}


def _chosen(models):
    """The models to use: the one chosen in Settings first, or all (Auto)."""
    wanted = str(settings.get("groq_model") or "auto")
    if wanted != "auto":
        first = [m for m in models if m["id"] == wanted]
        return first + [m for m in models if m["id"] != wanted]
    return list(models)


# ---------------------------------------------------------------- asking Groq

def _tokens(text):
    return len(str(text)) // 3 + 1                    # about 3 to 4 characters a token: errs long


def groq_models_for(task, prompt_text, images=None):
    """The Groq models that can do this task, best first (resting ones left out)."""
    models = _chosen(list_models())
    need = _tokens(prompt_text) + 2048                # room for the answer too
    out = []
    for m in models:
        if (task == "vision" or images) and not m.get("vision"):
            continue
        if m.get("context_window", 8192) < need:
            continue
        if resting(m["id"]):
            continue
        out.append(m)
    return out


def _content(prompt, images):
    if not images:
        return prompt
    import base64
    parts = [{"type": "text", "text": prompt}]
    for png in images:
        parts.append({"type": "image_url", "image_url": {
            "url": "data:image/png;base64," + base64.b64encode(png).decode()}})
    return parts


def _schema_of(model_cls):
    schema = model_cls.model_json_schema()
    return {"name": model_cls.__name__, "schema": schema, "strict": False}


def ask_groq(prompt, json_schema=None, images=None, task="chat", system=None, tried=None):
    """Ask Groq's models (best first, each at most once). Returns an Answer, or raises
    the last error (RuntimeError when there is no model to ask)."""
    if not groq_on():
        raise RuntimeError("Groq is off")
    text_of_prompt = prompt if isinstance(prompt, str) else json.dumps(prompt, default=str)
    models = groq_models_for(task, text_of_prompt, images)
    if not models:
        raise RuntimeError("no Groq model can do this now")
    client = _client()
    last = None
    tried = tried if tried is not None else []
    for m in models:
        name = m["id"]
        tried.append(f"groq:{name}")
        messages = ([{"role": "system", "content": system}] if system else []) + \
            [{"role": "user", "content": _content(prompt, images)}]
        for attempt in range(2 if json_schema else 1):
            try:
                kwargs = {}
                if json_schema is not None:
                    if JSON_SCHEMA_MODELS.search(name):
                        kwargs["response_format"] = {"type": "json_schema", "json_schema": _schema_of(json_schema)}
                    else:
                        kwargs["response_format"] = {"type": "json_object"}
                        if attempt == 0:
                            messages[-1]["content"] = _content(
                                f"{prompt}\n\nAnswer with JSON only, following this JSON schema:\n"
                                f"{json.dumps(json_schema.model_json_schema())}", images)
                reply = client.chat.completions.create(model=name, messages=messages, **kwargs)
                text = reply.choices[0].message.content or ""
                if json_schema is None:
                    return Answer(text, "groq", name, tried)
                try:
                    return Answer(json_schema.model_validate_json(text), "groq", name, tried)
                except Exception as e:                # once more, with the error
                    last = e
                    messages += [{"role": "assistant", "content": text},
                                 {"role": "user", "content": f"That JSON is not valid: {str(e)[:500]}. "
                                                             "Answer again with the corrected JSON only."}]
                    continue
            except Exception as e:
                last = e
                _note_failure(name, e)
                print(f"  (Groq: {name} failed: {str(e)[:100]})", flush=True)
                if _state["error"]:
                    raise
                break                                  # the next model
    raise last or RuntimeError("Groq did not answer")


# ---------------------------------------------------------------- one entry point

def ask_ai(prompt, *, json_schema=None, images=None, task="chat", fast=False, system=None):
    """Ask Gemini (best model first), then Groq if it is on; Groq first when the student
    chose it (groq_first), then Gemini. prompt: text (or Gemini contents, for Gemini
    only). Returns an Answer; raises when no provider answered."""
    groq_tried = False
    if groq_first() and not isinstance(prompt, (list, tuple)):
        groq_tried = True
        try:
            return ask_groq(prompt, json_schema, images, task, system)
        except Exception as e:
            print(f"  (Groq did not answer: {str(e)[:100]}... asking Gemini)", flush=True)
    import gemini_client
    import gemini_models
    from google.genai import types
    tried = []
    client = gemini_client.LazyClient(timeout_ms=40000 if fast else 90000)
    contents = prompt
    if images:
        contents = [*(types.Part.from_bytes(data=png, mime_type="image/png") for png in images), prompt]
    config = None
    if json_schema is not None or system:
        config = types.GenerateContentConfig(
            response_mime_type="application/json" if json_schema is not None else None,
            response_schema=json_schema, system_instruction=system)
    gemini_error = None
    for model in gemini_models.order():
        tried.append(f"gemini:{model}")
        try:
            response = client.models.generate_content(model=model, contents=contents, config=config)
            gemini_models.worked(model)
            value = json_schema.model_validate_json(response.text) if json_schema is not None else \
                (response.text or "")
            return Answer(value, "gemini", model, tried)
        except Exception as e:
            gemini_error = e
            gemini_models.failed(model, e)
            print(f"  ({task}: {model} failed: {str(e)[:70]})", flush=True)
            if gemini_client.is_offline(e) or isinstance(e, gemini_client.NoApiKey) or gemini_client.is_bad_key(e):
                break                                # every other Gemini model fails the same way
    if groq_on() and not groq_tried and not isinstance(prompt, (list, tuple)):
        try:
            return ask_groq(prompt, json_schema, images, task, system, tried)
        except Exception as e:
            print(f"  (Groq did not answer either: {str(e)[:100]})", flush=True)
    raise gemini_error or RuntimeError("no AI provider answered")


# ---------------------------------------------------------------- who answered (videos keep it)
# One list for the video being planned and made (its scenes are written in several threads).
_used = []


def start_record():
    """A new video: forget who answered before."""
    with _lock:
        _used.clear()


def record(answer):
    if answer is None:
        return
    with _lock:
        if answer.label not in _used:
            _used.append(answer.label)


def recorded():
    with _lock:
        return list(_used)
