"""Checks of how Gemini models are chosen and found (gemini_models.py).

    python tests/test_models.py

No internet: Google's answers are faked. Includes the app a year from now, when every
model that it knows is gone.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

DATA = tempfile.mkdtemp(prefix="rousangpt-models-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
os.environ["GEMINI_API_KEY"] = "test-key-one-that-is-long-enough"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import agent  # noqa: E402
import gemini_client  # noqa: E402
import gemini_models as gm  # noqa: E402
import settings  # noqa: E402

problems = []
settings.save({"gemini_api_key": ""})


def check(what, got, want=True):
    print(("PASS  " if got == want else "FAIL  ") + what + ("" if got == want else f"\n      got {got!r}, want {want!r}"))
    if got != want:
        problems.append(what)


class Error(Exception):
    def __init__(self, code, text=""):
        super().__init__(f"{code} {text}")
        self.code = code


class Google:
    """Google with these models. answers: name -> what its test gives (default: passes)."""

    def __init__(self, names, answers=None):
        self.names, self.answers, self.tested, self.lists, self.models = names, answers or {}, [], 0, self

    def list(self):
        self.lists += 1
        if isinstance(self.names, Exception):
            raise self.names
        return [NS(name="models/" + n, supported_actions=["generateContent"]) for n in self.names]

    def generate_content(self, model, contents, config):
        self.tested.append(model)
        answer = self.answers.get(model, "red")
        if isinstance(answer, Exception):
            raise answer
        return NS(function_calls=[NS(name="report_color", args={"color": answer})] if answer else [])


clock = [1_800_000_000.0]
gm.time = NS(time=lambda: clock[0], sleep=lambda s: None)
TODAY = gm.BUILT_IN + ["gemini-3.7-flash", "gemini-4-neon", "gemini-4-carbon", "gemini-4-argon",
                       "gemini-2.5-flash", "gemini-2.5-pro", "gemini-3.1-flash-image"]


def start_over():
    gm.FILE.unlink(missing_ok=True)
    gm._state.update(key=None, data=None)
    gm.forget_failures()


# ---- names ----
for name, want in [
    ("gemini-4-hydrogen", (4.0, "hydrogen")), ("models/gemini-3.5-flash-lite", (3.5, "flash-lite")),
    ("gemini-6", (6.0, "")), ("gemini-10.5-zinc", (10.5, "zinc")), ("gemini-5-flash-image", None),
    ("gemini-5-flash-preview", None), ("gemini-5-tts", None), ("gemini-omni-flash-preview", None),
    ("gemini-nano-banana-2.1", None), ("gemma-4", None), ("gemini-flash-latest", None),
]:
    check(f"name: {name} is {want}", gm.parse(name), want)

# ---- the order ----
check("order: the newest first, the lite models last", gm.order(),
      ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"])
check("order: small jobs use the lite models first", gm.order(light=True)[:2],
      ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"])
check("order: 10 is newer than 4", sorted(["gemini-4-flash", "gemini-10-flash"], key=gm._rank)[0], "gemini-10-flash")

# ---- failures ----
DAILY = Error(429, "RESOURCE_EXHAUSTED {'quotaId': 'GenerateRequestsPerDayPerProjectPerModel-FreeTier', "
                   "'quotaValue': '20', 'retryDelay': '32571s'}")
for error, seconds in [
    (DAILY, 32572), (Error(429, "quota, limit: 0, model: x"), 7 * gm.DAY), (Error(429, "limit: 20, per day"), round(gm.next_day() - clock[0])),
    (Error(429, "slow down"), 60), (Error(503, "high demand"), 300), (Error(504), 300), (Error(404), gm.DAY),
    (TimeoutError("The read operation timed out"), 300), (Error(400, "tools are not supported"), 3600),
    (Error(400, "API key not valid"), 0), (OSError("Temporary failure in name resolution"), 0), (KeyError("x"), 0),
]:
    check(f"failure: {str(error)[:45]!r} skips the model for {seconds} s", gm._pause(error)[0], seconds)
gm.failed("gemini-4-hydrogen", Error(503))
check("failure: a busy model comes last", (gm.order()[0], gm.order()[-1]), ("gemini-3.8-flash", "gemini-4-hydrogen"))
clock[0] += 301
check("failure: after that it is first again", gm.order()[0], "gemini-4-hydrogen")
gm.failed("gemini-4-hydrogen", DAILY)
clock[0] += 9 * 3600
check("failure: a daily limit lasts as long as Google says", gm.order()[-1], "gemini-4-hydrogen")
clock[0] += 400
check("failure: and not longer", gm.order()[0], "gemini-4-hydrogen")
for m in gm.BUILT_IN:
    gm.failed(m, Error(503))
check("failure: when all failed, all can still be tried", sorted(gm.order()), sorted(gm.BUILT_IN))

# ---- today ----
start_over()
google = Google(TODAY)
check("today: the list is read", gm.refresh(google))
check("today: paid, old and picture models and second names are never tested", google.tested, [])
check("today: once a day is enough", (gm.refresh(google), google.lists), (False, 1))
clock[0] += gm.DAY + 1
check("today: the next day it looks again, without testing again",
      (gm.refresh(google), google.lists, len(google.tested)), (True, 2, 0))

# ---- new models ----
start_over()
google = Google(TODAY + ["gemini-5-flash", "gemini-5-zinc", "gemini-5-flash-lite", "gemini-5-neon", "gemini-5-pro",
                         "gemini-5-flash-preview"],
                {"gemini-5-zinc": "red", "gemini-5-flash-lite": "red"})
gm.refresh(google)
check("new: the newest version comes first, also with an unknown name",
      gm.order()[:3], ["gemini-5-flash", "gemini-5-zinc", "gemini-4-hydrogen"])
check("new: small jobs use the newest lite model", gm.order(light=True)[0], "gemini-5-flash-lite")
check("new: paid families stay out", any("neon" in m or "pro" in m for m in google.tested + gm.order()), False)
check("new: a second name of a known model is not used", "gemini-3.7-flash" in gm.order(), False)
gm._state.update(key=None, data=None)
check("new: they are remembered after a restart", gm.order()[0], "gemini-5-flash")
settings.save({"new_models": "known"})
check("new: the setting turns off unknown families, not new Flash models", gm.order()[:2],
      ["gemini-5-flash", "gemini-4-hydrogen"])
start_over()
google = Google(TODAY + ["gemini-5-zinc"])
gm.refresh(google)
check("new: with that setting they are not even tested", "gemini-5-zinc" in google.tested, False)
settings.save({"new_models": "all"})
for answer, used in (("blue", False), ("", False), (Error(429, "limit: 0"), False), (Error(400, "no tools"), False)):
    start_over()
    gm.refresh(Google(TODAY + ["gemini-5-zinc"], {"gemini-5-zinc": answer}))
    check(f"new: not used when its test gives {str(answer)!r}", "gemini-5-zinc" in gm.order(), used)
start_over()
google = Google(TODAY + ["gemini-5-zinc"], {"gemini-5-zinc": Error(503)})
gm.refresh(google)
google.answers = {}
clock[0] += 3601
gm.refresh(google)
check("new: a model that was busy is tested again an hour later", gm.order()[0], "gemini-5-zinc")
start_over()
google = Google(TODAY + [f"gemini-{n}-flash" for n in range(5, 15)])
gm.refresh(google)
check("new: few tests at a time, the newest first", google.tested,
      [f"gemini-{n}-flash" for n in (14, 13, 12, 11)])

# ---- a year from now ----
start_over()
later = Google(["gemini-7-zinc", "gemini-7-zinc-lite", "gemini-7-neon", "gemini-6.5"])
gm.refresh(later)
check("a year later: every known model is gone, only new names are left",
      gm.order(), ["gemini-7-zinc", "gemini-6.5", "gemini-7-zinc-lite"])
check("a year later: small jobs still have a lite model", gm.order(light=True)[0], "gemini-7-zinc-lite")


gm.forget_failures()

# ---- the free limits (24 December 2026: "Gemini is always busy", and it was the app) ----
SHORT = Error(429, "RESOURCE_EXHAUSTED {'quotaId': 'GenerateRequestsPerDayPerProjectPerModel-FreeTier', 'quotaValue': '20', 'retryDelay': '31s'}")
MINUTE = Error(429, "RESOURCE_EXHAUSTED {'quotaId': 'GenerateRequestsPerMinutePerProjectPerModel-FreeTier', 'retryDelay': '20s'}")
start_over()
gm.failed("gemini-4-hydrogen", SHORT)
clock[0] += 60
check("limits: a used-up day is over at midnight in California, whatever delay Google names", (gm.reason("gemini-4-hydrogen"), "gemini-4-hydrogen" in gm.ready()), (gm.USED_UP, False))
gm._state.update(key=None, data=None)
gm._skip.clear()
check("limits: also after a restart of the app", "gemini-4-hydrogen" in gm.ready(), False)
clock[0] = gm.next_day() + 1
check("limits: the next day it is the first again", gm.ready()[0], "gemini-4-hydrogen")
for day, hours in (((2026, 1, 15), 8), ((2026, 3, 8), 7), ((2026, 3, 7), 8), ((2026, 7, 1), 7), ((2026, 11, 1), 8), ((2026, 10, 31), 7)):
    noon = gm.calendar.timegm((*day, 20, 0, 0))
    check(f"limits: California is {hours} hours behind on {day}", gm._california(noon), -hours)
start_over()


def asks(answers):
    """gm.ask with Google answering `answers` {model: [error or text, ...]}: (result or error, the models asked, what the student read, the waits)"""
    asked, told, rests = [], [], []

    def call(model):
        asked.append(model)
        left = answers.get(model) or ["fine"]
        answer = left.pop(0) if len(left) > 1 else left[0]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def rest(seconds):
        rests.append(round(seconds))
        clock[0] += seconds
    try:
        out = gm.ask(call, say=told.append, sleep=rest)
    except Exception as e:
        out = e
    return out, asked, told, rests


out, asked, told, _ = asks({"gemini-4-hydrogen": [SHORT]})
check("limits: the first time, the next model answers, and the student reads the real reason", (out[1], "Today's free requests of gemini-4-hydrogen are used up" in told[0], "busy" in told[0]),
      ("gemini-3.8-flash", True, False))
out, asked, told, _ = asks({"gemini-4-hydrogen": [SHORT]})
check("limits: after that the used-up model is not asked, and nothing is said", (asked, told), (["gemini-3.8-flash"], []))
start_over()
out, asked, told, rests = asks({m: [MINUTE, "fine"] for m in gm.BUILT_IN})
check("limits: every model at the limit of the minute: one wait, as long as Google says", (out[0], rests, len(asked)), ("fine", [22], 6))
start_over()
out, asked, told, rests = asks({m: [SHORT] for m in gm.BUILT_IN})
check("limits: the whole day is used up: each model is asked once, without waiting", (len(asked), rests), (5, []))
check("limits: and the student reads when it goes on", gm.trouble().startswith("Today's free Gemini requests are used up. New ones come "))
out, asked, _, _ = asks({m: [SHORT] for m in gm.BUILT_IN})
check("limits: the next question only looks once if that is still so", len(asked), 1)
start_over()
out, asked, told, rests = asks({m: [Error(503)] for m in gm.BUILT_IN})
check("limits: Google itself is overloaded: three more rounds", (rests, len(asked), gm.trouble()), ([2, 4, 8], 20, ""))
start_over()
gm.failed("gemini-3.8-flash", Error(429, "Resource has been exhausted (e.g. check quota)."))
first = gm.wait("gemini-3.8-flash")
gm.failed("gemini-3.8-flash", Error(429, "Resource has been exhausted (e.g. check quota)."))
check("limits: 429 without a reason: the pause gets longer", (round(first), round(gm.wait("gemini-3.8-flash"))), (60, 120))
start_over()


class Chat:
    def __init__(self, model):
        self.model = model

    def send_message(self, prompt):
        if self.model in gm.BUILT_IN:
            raise Error(404, "model retired")
        return f"answer from {self.model}"

    def get_history(self):
        return []


start_over()                                     # the app was closed all year: it knows only old models
real = agent.make_chat, agent.client
agent.make_chat, agent.client = (lambda model, history=None: Chat(model)), later
session = agent.Session()
session._fresh_gemini_chat()
check("a year later: the first question already finds a new model", session.send("hi"), "answer from gemini-7-zinc")
start_over()
agent.client = Google(Error(503))
session = agent.Session()
session._fresh_gemini_chat()
try:
    session.send("hi")
    said = ""
except RuntimeError as e:
    said = str(e)
check("a year later: if Google cannot be asked, a clear message", said.startswith("Gemini is busy or not answering"))
agent.make_chat, agent.client = real
real_make = gemini_client._make


class OldModelsGone(Google):
    def generate_content(self, **kwargs):
        raise Error(404, "model retired")


gemini_client._make = lambda key, ms: OldModelsGone(["gemini-7-zinc"])
check("a year later: a good key is still accepted", gemini_client.test_key("x" * 30)[0], gemini_client.KEY_OK)
gemini_client._make = lambda key, ms: OldModelsGone(Error(400, "API key not valid"))
check("a year later: a wrong key is still refused", gemini_client.test_key("x" * 30)[0], gemini_client.KEY_BAD)
gemini_client._make = real_make

# ---- things that go wrong ----
start_over()
gm.refresh(Google(TODAY + ["gemini-5-flash"]))
clock[0] += gm.DAY + 1
for broken in (Google(Error(503)), Google([]), Google(["something-else"])):
    check(f"broken: {broken.names!r} keeps the models it had", (gm.refresh(broken), gm.order()[0]),
          (False, "gemini-5-flash"))
gm._data()["checked"] = clock[0] + 10 ** 9
check("broken: a clock that was in the future does not stop the checks", gm.refresh(Google(TODAY)))
settings.save({"gemini_api_key": "another-key-that-is-long-enough"})
check("another key starts with the known models", gm.order(), sorted(gm.BUILT_IN, key=gm._rank))
check("the file never has the key", "test-key" in gm.FILE.read_text() or "another-key" in gm.FILE.read_text(), False)
gm.FILE.write_text("not json")
gm._state.update(key=None, data=None)
check("a broken file is ignored", gm.order()[0], "gemini-4-hydrogen")
settings.save({"gemini_api_key": ""})
os.environ["GEMINI_API_KEY"] = ""
check("without a key nothing is asked", gm.refresh(Google(Error(500)), force=True), False)

# ---- the chat ----
os.environ["GEMINI_API_KEY"] = "test-key-one-that-is-long-enough"
start_over()


class Busy(Chat):
    def send_message(self, prompt):
        asked.append(self.model)
        if self.model == "gemini-4-hydrogen" and clock[0] < busy_until:
            raise Error(503, "high demand")
        return self.model


asked, busy_until = [], clock[0] + 100
agent.make_chat = lambda model, history=None: Busy(model)
session = agent.Session()
session._fresh_gemini_chat()
check("chat: a busy model is replaced, and not tried again for the next question",
      (session.send("a"), session.send("b"), asked),
      ("gemini-3.8-flash", "gemini-3.8-flash", ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.8-flash"]))
clock[0] += 301
check("chat: after the pause the newest model answers again", session.send("c"), "gemini-4-hydrogen")

# ---- the AI calls a tool that was not sent this time ----
sent = []


class Forgetful(Chat):
    def send_message(self, prompt, config=None):
        sent.append(self.model)
        if config is not None:
            raise KeyError("crc_calculate")           # (this is what Google's library does then)
        return "answer with every tool"


agent.make_chat = lambda model, history=None: Forgetful(model)
start_over()
session = agent.Session()
session._fresh_gemini_chat()
session.subject = "crypto"
check("tools: a calculator that was not sent: once more with all of them, on the same model", (session.send("x"), sent, gm.reason("gemini-4-hydrogen")),
      ("answer with every tool", ["gemini-4-hydrogen"] * 2, ""))
session.hint, sent[:] = True, []
check("tools: in hint mode the student gets a safe hint, and no other model is asked", (session.send("x").text[:24], len(sent)), ("This looks like homework", 1))
agent.make_chat = real[0]

print("\nproblems:", problems if problems else "none")
sys.exit(1 if problems else 0)
