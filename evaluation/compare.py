"""RouSanGPT against Gemini alone: the same questions, the same AI model, the same day.

    python evaluation/compare.py                          all 44 questions, about 20 minutes
    python evaluation/compare.py --short                  first a small look: 14 of them, about 7 minutes
    python evaluation/compare.py --only numbers           only one part: numbers, ideas or homework
    python evaluation/compare.py --model gemini-4-hydrogen      a strong model (a free key allows only about 20 requests a day)
    python evaluation/compare.py --local gpt-oss:20b      without internet, with a model of Ollama

It uses the Gemini key of your app, and with a free key it costs nothing. You can stop it whenever you like (Ctrl+C):
the same command goes on where it stopped, also on the next day, when the free requests of today are used up.

Every question is asked in a new chat, in these ways:
    RouSanGPT           the tutor as it is after the installation, without slides of your own
    Gemini alone        the same model gets the question and nothing else, as in a plain chat
    Gemini with code    the same, and it may run Python at Google (only for the questions with numbers)

The program judges the numbers and the homework. It can't judge how good an explanation is: a person has to read them.
The result is in evaluation/results/: a page to read (.html), and every answer (.json). The test has a data folder of
its own (evaluation/data), so your chats and your progress stay as they are.
"""
import argparse
import contextlib
import importlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = HERE / "results"
sys.path.insert(0, str(HERE))

import questions as Q  # noqa: E402
from page import NUMBER_IDS, as_page, as_text, mark, names, table, ways_of  # noqa: E402

LIGHT_A_MINUTE, STRONG_A_MINUTE = 14, 4.8        # a free key allows 15 and 5 requests a minute (December 2026)
TRIES = 4


class Stop(Exception):
    """It can't go on now. The text says why, and what to do."""


# ---------------------------------------------------------------- getting ready

def right_python():
    """The packages of the app are in its folder "venv". So this file may be started with any Python: it then starts itself
    again with the right one."""
    if all(importlib.util.find_spec(name) for name in ("chromadb", "fastapi", "dotenv", "ollama")):
        return
    share = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "RouSanGPT"
    for python in (ROOT / "venv/bin/python", ROOT / ".venv/bin/python", ROOT / "venv/Scripts/python.exe", share / "venv/bin/python"):
        if python.is_file() and not os.environ.get("ROUSANGPT_COMPARE"):
            try:
                sys.exit(subprocess.call([str(python), *sys.argv], env={**os.environ, "ROUSANGPT_COMPARE": "again"}))
            except KeyboardInterrupt:
                sys.exit(0)
    sys.exit("The packages of RouSanGPT are missing. In the project folder: python -m venv venv, then venv/bin/pip install -r requirements.txt")


def keys():
    """The Gemini keys on this computer: of this folder first, then of the installed app."""
    from dotenv import dotenv_values

    def of(file):
        try:
            return str(json.loads(Path(file).read_text(encoding="utf-8")).get("gemini_api_key") or "")
        except (OSError, ValueError, AttributeError):
            return ""
    share = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    windows = Path(os.environ.get("LOCALAPPDATA") or share)
    found = [of(ROOT / "settings.json"), dotenv_values(ROOT / ".env").get("GEMINI_API_KEY") or "", os.environ.get("GEMINI_API_KEY") or "",
             of(share / "RouSanGPT/data/settings.json"), of(windows / "RouSanGPT/data/settings.json")]
    return list(dict.fromkeys(k.strip() for k in found if k.strip()))


class Google:
    """Every request to Gemini comes through here. A free key allows only some a minute, so each one waits for its turn.
    They are counted, and it is remembered when Google refuses one: such an answer is asked for again."""

    def __init__(self, a_minute):
        self.pause, self.last, self.waited = 60 / a_minute, 0.0, 0.0
        self.count, self.refused = 0, []         # refused: [(status code, what Google says)]

    def connect(self):
        """Google's library sends with httpx or, the newer versions, with httpx2: whichever there is."""
        for name in ("httpx", "httpx2"):
            if importlib.util.find_spec(name):
                client = importlib.import_module(name).Client
                client.send = self._through(client.send)

    def _through(self, real):
        def send(client, request, **more):
            if "enerateContent" not in str(request.url):
                return real(client, request, **more)
            wait = self.last + self.pause - time.monotonic()
            if self.last and wait > 0:
                time.sleep(wait)
                self.waited += wait
            self.last = time.monotonic()
            self.count += 1
            try:
                response = real(client, request, **more)
            except Exception as e:
                self.refused.append((0, repr(e)))
                raise
            if response.status_code >= 400:
                self.refused.append((response.status_code, response.read().decode("utf-8", "replace")[:3000]))
            return response
        return send


def next_day():
    """When Google counts from zero again: midnight in California, in the time of this computer."""
    try:
        from zoneinfo import ZoneInfo
        there = (datetime.now(ZoneInfo("America/Los_Angeles")) + timedelta(days=1)).replace(hour=0, minute=5)
        here = there.astimezone()
        return ("today" if here.date() == datetime.now().date() else "tomorrow") + here.strftime(" after %H:%M")
    except Exception:                            # (Windows without its list of time zones)
        return "tomorrow"


# ---------------------------------------------------------------- asking

class Side:
    """Asks a question in one of the ways. ask(way, question) -> {"text", "seconds", ...}"""

    def __init__(self, model, local=False):
        self.model, self.local = model, local
        self.google = Google(LIGHT_A_MINUTE if "lite" in model else STRONG_A_MINUTE)
        self.no_code = False

    def start(self):
        os.environ["ROUSANGPT_DATA_DIR"] = str(HERE / "data")      # (read once, when the app's files are loaded)
        sys.path.insert(0, str(ROOT))
        if self.local:
            os.environ["LOCAL_MODEL"] = self.model
        else:
            self.google.connect()
            import gemini_client
            for key in keys():
                result, says = gemini_client.test_key(key)
                if result in (gemini_client.KEY_OK, gemini_client.KEY_BUSY):
                    os.environ["GEMINI_API_KEY"] = key
                    break
            else:
                raise Stop("No Gemini key that works was found. Open RouSanGPT, add your free key in Settings, and start this again.")
            import gemini_models
            gemini_models.order = lambda light=False: [self.model]           # always the same model, also for the app's checks
        import agent
        import knowledge
        self.agent = agent
        agent.warm_up()                          # the search by meaning has to be ready, or the first answers get less material
        until = time.time() + 1200
        while knowledge._sync_state["started"] and not knowledge._sync_state["done"] and time.time() < until:
            time.sleep(.3)

    def rousangpt(self, question):
        reply = self.agent.Session().ask(question, language="english", backend="local" if self.local else "gemini")
        return {"text": reply["reply"], "tools": reply.get("tools") or [], "by": reply.get("model") or "",
                "pictures": [str(p.get("title") or "") for p in reply.get("pictures") or []],
                "sources": [f"{s['source']}, {s['location']}" for s in reply.get("sources") or []][:6]}

    def alone(self, question, code=False):
        if self.local:
            import ollama
            answer = ollama.chat(model=self.model, messages=[{"role": "user", "content": question}], keep_alive="30m",
                                 options={"num_ctx": 8192, "num_predict": 3000})         # (a small model sometimes never stops)
            return {"text": answer.message.content or "", "tools": [], "by": self.model}
        from google.genai import types
        config = types.GenerateContentConfig(tools=[types.Tool(code_execution=types.ToolCodeExecution())]) if code else None
        reply = self.agent.client.models.generate_content(model=self.model, contents=question, config=config)
        parts = (reply.candidates[0].content.parts if reply.candidates and reply.candidates[0].content else None) or []
        return {"text": "".join(p.text for p in parts if p.text and not p.thought), "by": self.model,
                "tools": ["Python at Google"] if any(p.executable_code for p in parts) else []}

    def code(self, question):
        return self.alone(question, code=True)

    def ask(self, way, question):
        """One clean answer. When Google was busy or refused something meanwhile, the question is asked again."""
        google = self.google
        for attempt in range(1, TRIES + 1):
            seen, waited, began = len(google.refused), google.waited, time.monotonic()
            record = error = None
            try:
                record = getattr(self, way)(question)
            except Exception as e:
                error = e
                while error.__cause__ is not None:           # (the app wraps Google's error in a text for the student)
                    error = error.__cause__
            seconds = round(time.monotonic() - began - (google.waited - waited), 1)
            refused = google.refused[seen:]
            if isinstance(getattr(error, "code", None), int):
                refused.append((error.code, str(error)))
            self._can_go_on(refused, error)
            if way == "code" and any(code == 400 for code, _ in refused):
                self.no_code = True
                return {"text": "", "error": "This model can't run code.", "tools": [], "seconds": 0}
            if record and record["text"].strip() and (not refused or attempt == TRIES):
                return {**record, "seconds": seconds}
            if self.local and error:
                raise Stop(f"The local model doesn't answer: {str(error)[:200]}")
            if attempt < TRIES:
                delay = re.search(r"retryDelay\W+(\d+)", " ".join(text for _, text in refused))
                time.sleep(min(90, int(delay[1]) + 2) if delay else 15 * attempt if refused or error else 1)
        raise Stop("Google is too busy now. Start the same command again later: it goes on here.")

    def _can_go_on(self, refused, error):
        import gemini_client
        for code, text in refused:
            if code == 429 and re.search(r"limit: 0\b", text):
                raise Stop(f"{self.model} isn't free for your key. Start this again without --model.")
            if code == 429 and re.search(r"PerDay|per day", text):
                raise Stop(f"The free requests of today are used up for {self.model}. Start the same command again {next_day()}: it goes on here.")
            if code == 404:
                raise Stop(f"Google doesn't know the model {self.model} (any more). Try another one with --model.")
            if code in (401, 403) or code == 400 and "API key" in text:
                raise Stop("Google says that the key isn't valid. Check it in RouSanGPT, under Settings.")
        if error is not None and not self.local and gemini_client.is_offline(error):
            raise Stop("This computer can't reach Google. Is the internet working?")


# ---------------------------------------------------------------- the whole test

def app_version():
    try:
        found = subprocess.run(["git", "-C", str(ROOT), "describe", "--tags", "--always"], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        found = ""
    return found or "(unknown version)"


def load(model, local):
    file = RESULTS / (re.sub(r"[^\w.-]+", "-", model) + ".json")
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
        if data.get("answers"):
            return file, data
    except (OSError, ValueError):
        pass
    return file, {"model": model, "local": local, "app": app_version(), "started": datetime.now().strftime("%Y-%m-%d %H:%M"), "requests": 0, "answers": {}}


def save(file, data):
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_suffix(".tmp")
    part.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    part.replace(file)
    file.with_suffix(".html").write_text(as_page(data), encoding="utf-8")


def run(side, data, file, wanted, say=print):
    """Asks what is still missing, and saves after every answer. Returns why it stopped, or ""."""
    for n, q in enumerate(wanted, 1):
        mine = data["answers"].setdefault(q["id"], {})
        for way in ways_of(q, data):
            if way in mine:
                continue
            before = side.google.count
            try:
                mine[way] = side.ask(way, q["q"] + (Q.FINAL if q["id"] in NUMBER_IDS else ""))
            except Stop as why:
                return str(why)
            finally:
                data["requests"] += side.google.count - before
            if side.no_code:
                data["no_code"] = True
                mine.pop("code", None)
            save(file, data)
        marks = "   ".join(f"{names(data)[w]}: {m}" for w in mine if (m := mark(q, mine[w])))
        say(f"{n:>3} of {len(wanted)}  {q['kind']:<18} {marks or 'both answered'}")
    return ""


def main(argv=None):
    parser = argparse.ArgumentParser(description="Asks RouSanGPT and Gemini alone the same questions.")
    parser.add_argument("--short", action="store_true", help="a small look: 14 questions")
    parser.add_argument("--only", choices=["numbers", "ideas", "homework"], help="only one part")
    parser.add_argument("--model", default="", help="another Gemini model")
    parser.add_argument("--local", default="", metavar="MODEL", help="a model of Ollama instead of Gemini")
    args = parser.parse_args(argv)
    model = args.local or args.model or "gemini-3.5-flash-lite"
    file, data = load(model, bool(args.local))
    wanted = [q for q in Q.all_questions(args.short) if not args.only or (q["kind"] == "homework") == (args.only == "homework") and q["id"].startswith("idea") == (args.only == "ideas")]
    done = sum(all(w in data["answers"].get(q["id"], {}) for w in ways_of(q, data)) for q in wanted)
    print(f"{len(wanted)} questions for {model}" + (f", {done} of them are answered already" if done else "") + ". You can stop with Ctrl+C and go on later.")
    why, side = "", Side(model, bool(args.local))
    (HERE / "data").mkdir(exist_ok=True)
    if done < len(wanted):
        print("Getting the tutor ready (the first time, this can take some minutes)...", flush=True)
        with open(HERE / "data" / "log.txt", "a", encoding="utf-8") as log:            # what the app itself prints
            screen = sys.stdout
            try:
                with contextlib.redirect_stdout(log):
                    side.start()
                    why = run(side, data, file, wanted, say=lambda line: print(line, file=screen, flush=True))
            except Stop as e:
                why = str(e)
            except KeyboardInterrupt:
                why = "Stopped. The same command goes on here."
    if why:
        print("\n" + why)
    if any(data["answers"].values()):
        save(file, data)
        if table(data)[1]:
            print("\n" + as_text(data))
        print(f"\nThe page with all answers: {file.with_suffix('.html')}\nThe file with all answers: {file}")


if __name__ == "__main__":
    right_python()
    main()
