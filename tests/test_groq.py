"""Checks of Groq, the optional backup (providers.py), with a fake Gemini that answers
429 and a fake Groq: Groq answers, its best model is tried first, a 401 turns Groq off,
a model that answered 429 rests (until its reset time, or midnight UTC for a daily
limit), vision calls never go to a model that cannot see, JSON is checked and asked
again once, and the ranking of Groq's models.

    python tests/test_groq.py

No Gemini, no Groq and no internet. Exit code 0 means every check passed.
"""
import atexit
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

DATA = tempfile.mkdtemp(prefix="rousangpt-groq-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
os.environ.pop("GROQ_API_KEY", None)
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

from pydantic import BaseModel  # noqa: E402

import gemini_client  # noqa: E402
import gemini_models  # noqa: E402
import providers  # noqa: E402
import settings  # noqa: E402

failed = 0


def check(name, ok):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name)
    failed += 0 if ok else 1


# ---------- fakes ----------
class Busy(Exception):
    code = 429


class FakeGemini:
    def __init__(self, *a, **k):
        self.models = SimpleNamespace(generate_content=self.generate)

    def generate(self, model, contents, config=None):
        raise Busy("429 RESOURCE_EXHAUSTED: quota used up")


class HttpError(Exception):
    def __init__(self, status, text="", headers=None):
        super().__init__(text or f"Error code: {status}")
        self.status_code = status
        self.response = SimpleNamespace(status_code=status, headers=headers or {})


calls = []
behaviour = {}           # model -> exception to raise, or a function(messages, kwargs) -> text


class FakeGroq:
    def __init__(self):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.models = SimpleNamespace(list=lambda: SimpleNamespace(data=[SimpleNamespace(model_dump=lambda m=m: m)
                                                                         for m in LISTED]))

    def create(self, model, messages, **kwargs):
        calls.append((model, kwargs, messages))
        what = behaviour.get(model, "ready")
        if isinstance(what, Exception):
            raise what
        text = what(messages, kwargs) if callable(what) else what
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text, tool_calls=None))])


LISTED = [{"id": "llama-3.1-8b-instant", "context_window": 131072},
          {"id": "whisper-large-v3", "context_window": 448},
          {"id": "meta-llama/llama-4-scout-17b-16e-instruct", "context_window": 131072},
          {"id": "openai/gpt-oss-20b", "context_window": 131072},
          {"id": "llama-3.3-70b-versatile", "context_window": 131072},
          {"id": "openai/gpt-oss-120b", "context_window": 131072},
          {"id": "meta-llama/llama-guard-4-12b", "context_window": 131072},
          {"id": "qwen/qwen3-32b", "context_window": 131072},
          {"id": "tiny-model", "context_window": 1000}]

gemini_client.LazyClient = FakeGemini
gemini_models.order = lambda light=False: ["gemini-a", "gemini-b"]
gemini_models.failed = lambda model, e: None
providers._client = FakeGroq


def reset():
    calls.clear()
    behaviour.clear()
    providers._rest.clear()
    providers._state["error"] = ""


# ---------- the ranking ----------
ranked = [m["id"] for m in providers.rank([dict(m) for m in LISTED])]
check("rank: gpt-oss-120b first, then llama-3.3-70b", ranked[:2] == ["openai/gpt-oss-120b", "llama-3.3-70b-versatile"])
check("rank: small models last", set(ranked[-3:]) >= {"llama-3.1-8b-instant", "openai/gpt-oss-20b"})
check("rank: no speech or guard models", "whisper-large-v3" not in ranked and not any("guard" in m for m in ranked))

# ---------- off without a key or the switch ----------
check("off: without a key", not providers.groq_on())
providers.save_groq_key("gsk_" + "x" * 40)
check("key: kept in .env as GROQ_API_KEY", "GROQ_API_KEY=gsk_" in (Path(DATA) / ".env").read_text())
check("off: until switched on in Settings", not providers.groq_on())
settings.save({"groq_enabled": True})
check("on: with a key and the switch", providers.groq_on())
models = providers.list_models(force=True)
check("models: read from Groq and kept for a day", (Path(DATA) / "groq_models.json").exists() and
      models[0]["id"] == "openai/gpt-oss-120b")

# ---------- Gemini busy: Groq answers, best model first ----------
reset()
answer = providers.ask_ai("Hello?")
check("fallback: Gemini 429 -> Groq answers", answer.provider == "groq" and answer.value == "ready")
check("fallback: Groq's best model is tried first", calls[0][0] == "openai/gpt-oss-120b")
check("fallback: the label names Groq and the model", answer.label == "Groq · openai/gpt-oss-120b")
check("fallback: Gemini's models were tried first", answer.tried[:2] == ["gemini:gemini-a", "gemini:gemini-b"])

# ---------- 429: the model rests, the next one answers ----------
reset()
behaviour["openai/gpt-oss-120b"] = HttpError(429, "Rate limit reached for requests per minute",
                                             {"retry-after": "120"})
answer = providers.ask_groq("Hello?")
check("429: the next model answers", answer.model == "llama-3.3-70b-versatile")
rest = providers.resting("openai/gpt-oss-120b")
check("429: the model rests until its Retry-After", rest and 100 < rest[0] - time.time() <= 121)
calls.clear()
providers.ask_groq("Again?")
check("429: a resting model is skipped", calls[0][0] == "llama-3.3-70b-versatile")
check("status: says cooling down", "Cooling down until" in providers.status()["text"])
providers._rest["openai/gpt-oss-120b"] = (time.time() - 1, "cooling down")
calls.clear()
providers.ask_groq("Later?")
check("429: after its rest the best model is used again", calls[0][0] == "openai/gpt-oss-120b")

reset()
behaviour["openai/gpt-oss-120b"] = HttpError(429, "Rate limit reached on tokens per day (TPD): Limit 200000")
providers.ask_groq("Hello?")
rest = providers.resting("openai/gpt-oss-120b")
check("429 daily: the model rests until midnight UTC", rest and rest[1] == "daily limit reached"
      and abs(rest[0] - providers._midnight_utc()) < 2)
check("status: says daily limit reached", "Daily limit reached" in providers.status()["text"])
check("reset times: Groq's '2m59.5s' is read", abs(providers._reset_seconds("2m59.5s") - 179.5) < 1e-6)

# ---------- each model at most once ----------
reset()
for m in providers.list_models():
    behaviour[m["id"]] = HttpError(500, "server error")
try:
    providers.ask_groq("Hello?")
    check("once: when every model fails, an error", False)
except Exception:
    names = [c[0] for c in calls]
    check("once: every model tried at most once", len(names) == len(set(names)))
check("context: a model whose window is too small is skipped", "tiny-model" not in [c[0] for c in calls])

# ---------- vision ----------
reset()
answer = providers.ask_groq("What is on this slide?", images=[b"\x89PNG fake"], task="vision")
check("vision: only a model that can see pictures", answer.model == "meta-llama/llama-4-scout-17b-16e-instruct")
reset()
behaviour["meta-llama/llama-4-scout-17b-16e-instruct"] = HttpError(500, "down")
try:
    providers.ask_groq("What is on this slide?", images=[b"png"], task="vision")
    check("vision: never a model that cannot see", False)
except Exception:
    check("vision: never a model that cannot see", all(c[0].startswith("meta-llama/llama-4") for c in calls))


# ---------- JSON ----------
class Plan(BaseModel):
    title: str
    scenes: int


reset()
behaviour["openai/gpt-oss-120b"] = lambda messages, kw: ('{"title": "Caching", "scenes": 5}'
                                                         if len(messages) > 1 else "not json")
answer = providers.ask_groq("Plan it", json_schema=Plan, task="json")
check("json: the schema is asked for (json_schema)", calls[0][1]["response_format"]["type"] == "json_schema")
check("json: a wrong answer is asked again once, with the error",
      len(calls) == 2 and "not valid" in calls[1][2][-1]["content"] and answer.value.title == "Caching")
reset()
behaviour["openai/gpt-oss-120b"] = HttpError(500, "down")
behaviour["llama-3.3-70b-versatile"] = lambda messages, kw: '{"title": "x", "scenes": 1}'
answer = providers.ask_groq("Plan it", json_schema=Plan, task="json")
check("json: a model without json_schema gets JSON mode and the schema in the prompt",
      calls[1][1]["response_format"]["type"] == "json_object" and "JSON schema" in calls[1][2][-1]["content"])

# ---------- 401: Groq turns itself off ----------
reset()
behaviour["openai/gpt-oss-120b"] = HttpError(401, "Invalid API Key")
try:
    providers.ask_groq("Hello?")
except Exception:
    pass
check("401: Groq is turned off", not providers.groq_on())
check("401: only one model was tried", len(calls) == 1)
check("401: Settings says the key is not valid", providers.status()["text"] == "Groq key is not valid")
providers.save_groq_key("gsk_" + "y" * 40)
check("401: a new key turns it on again", providers.groq_on())

# ---------- Groq chosen at the top of the window: Groq first, Gemini its backup ----------
reset()
gemini_asked = []


class FakeGeminiOk(FakeGemini):
    def generate(self, model, contents, config=None):
        gemini_asked.append(model)
        return SimpleNamespace(text="from gemini")


gemini_client.LazyClient = FakeGeminiOk
settings.save({"groq_enabled": False})
providers.use_first("gemini")
check("first: Gemini answers first when it is chosen", providers.ask_ai("Hi?").provider == "gemini" and not calls)
check("first: the Settings switch off and Gemini chosen: Groq is off", not providers.groq_on())
providers.use_first("groq")
check("first: Groq chosen: Groq is on even with the Settings switch off",
      providers.groq_on() and providers.groq_first())
gemini_asked.clear()
answer = providers.ask_ai("Hi?")
check("first: Groq chosen: Groq answers and Gemini is not asked", answer.provider == "groq" and not gemini_asked)
reset()
for m in LISTED:
    behaviour[m["id"]] = HttpError(503, "over capacity")
answer = providers.ask_ai("Hi?")
check("first: Groq chosen but failing: Gemini answers", answer.provider == "gemini" and answer.value == "from gemini")
reset()
providers.use_first("local")
check("first: any other choice is Gemini first", not providers.groq_first())
providers.use_first("groq")
providers._state["error"] = "invalid"
check("first: a key known to be wrong is never asked first", not providers.groq_first())
reset()
providers.use_first("gemini")
gemini_client.LazyClient = FakeGemini

# ---------- the video's script keeps who answered ----------
providers.start_record()
providers.record(providers.Answer("x", "gemini", "gemini-a"))
providers.record(providers.Answer("x", "groq", "openai/gpt-oss-120b"))
providers.record(providers.Answer("x", "groq", "openai/gpt-oss-120b"))
check("record: each provider and model once", providers.recorded() == ["Gemini · gemini-a",
                                                                       "Groq · openai/gpt-oss-120b"])

print("all passed" if not failed else f"{failed} failed")
sys.exit(1 if failed else 0)
