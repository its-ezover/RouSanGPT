"""Checks of LM Studio as a choice at the top of the window (lmstudio.py), with a fake
LM Studio server: its models (no embedding models), which model is used, a question
whose answer calls a tool and then answers, and the first request after a model load
failing once.

    python tests/test_lmstudio.py

No LM Studio and no internet. Exit code 0 means every check passed.
"""
import atexit
import json
import os
import shutil
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-lmstudio-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

import lmstudio  # noqa: E402
import settings  # noqa: E402

failed = 0


def check(name, ok):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name)
    failed += 0 if ok else 1


MODELS = ["gemma-4-26b-a4b-it", "inkling-2-mini", "text-embedding-nomic-embed-text-v1.5"]
asked = []
fail_next = {"n": 0}


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/v1/models":
            self._send(200, {"data": [{"id": m} for m in MODELS]})
        else:
            self._send(404, {})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        asked.append(body)
        if fail_next["n"]:
            fail_next["n"] -= 1
            self._send(500, {"error": "model is loading"})
            return
        if not any(m["role"] == "tool" for m in body["messages"]):      # first: call the tool
            message = {"role": "assistant", "content": "", "tool_calls": [
                {"id": "call_1", "type": "function", "function": {"name": "add", "arguments": '{"a": 2, "b": 3}'}}]}
        else:
            result = [m for m in body["messages"] if m["role"] == "tool"][-1]["content"]
            message = {"role": "assistant", "content": f"The sum is {json.loads(result)['sum']}."}
        if "get lost" in body["messages"][-1]["content"]:               # a small model that never stops by itself
            message = {"role": "assistant", "content": "We add: " + "and then again " * 90}
        self._send(200, {"choices": [{"message": message, "finish_reason": "length" if "too long" in body["messages"][-1]["content"] else "stop"}]})


server = HTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=server.serve_forever, daemon=True).start()
settings.save({"lmstudio_url": f"http://127.0.0.1:{server.server_port}/v1"})

check("models: the text models, no embedding model", lmstudio.models() == MODELS[:2])
check("model: the Ollama model's name when LM Studio has it", settings.save({"local_model": "inkling-2-mini"})
      or lmstudio.model() == "inkling-2-mini")
settings.save({"lmstudio_model": "gemma-4-26b-a4b-it"})
check("model: the one chosen in Settings wins", lmstudio.model() == "gemma-4-26b-a4b-it")
settings.save({"lmstudio_model": "not-there", "local_model": "also-not-there"})
check("model: else the first LM Studio has", lmstudio.model() == "gemma-4-26b-a4b-it")
check("status: running, with its models", lmstudio.status()["running"] and lmstudio.status()["models"] == MODELS[:2])


def add(a: int, b: int) -> dict:
    """Add two numbers.

    Args:
        a: the first number
        b: the second number
    """
    return {"sum": a + b}


messages = [{"role": "user", "content": "2 + 3?"}]
first = lmstudio.chat("inkling-2-mini", messages, [add]).message
check("tools: the model's tool call comes back in Ollama's shape",
      first.tool_calls and first.tool_calls[0].function.name == "add"
      and first.tool_calls[0].function.arguments == {"a": 2, "b": 3})
check("tools: the tool is described to LM Studio", asked[-1]["tools"][0]["function"]["name"] == "add")
messages += [first, {"role": "tool", "tool_name": "add", "content": json.dumps(add(2, 3))}]
fail_next["n"] = 1
second = lmstudio.chat("inkling-2-mini", messages, [add]).message
check("retry: the first request after a model load may fail once", second.content == "The sum is 5.")
sent = asked[-1]["messages"]
check("tools: the tool's result carries its call's id", sent[-1] == {"role": "tool", "tool_call_id": "call_1",
                                                                     "content": json.dumps({"sum": 5})})

lost = lmstudio.chat("inkling-2-mini", [{"role": "user", "content": "get lost"}], [])
check("a model that goes in circles: the piece stays once, and the app knows it", (lost.message.content, lost.cut) == ("We add: and then again ", True))
check("a limit: every request has one, and an answer that reached it is marked", asked[-1]["max_tokens"] == lmstudio.MOST
      and lmstudio.chat("m", [{"role": "user", "content": "too long"}], []).cut and not lmstudio.chat("m", [{"role": "user", "content": "hi"}], []).cut)

server.shutdown()
check("not running: no models, not running", lmstudio.models() == [] and not lmstudio.running())


# the window's status never waits for LM Studio (on Windows a refused connection takes seconds)
import time as _time  # noqa: E402
import server  # noqa: E402
_slow = lmstudio.models
lmstudio.models = lambda timeout=1.5: (_time.sleep(5), [])[1]
server._studio["at"] = 0.0
check("status: says when LM Studio was not looked at yet (the page waits, it does not switch to Auto)",
      server._lmstudio_brief()["lmstudio_known"] is False)
server._studio.update(at=0.0, busy=False)
_t = _time.time()
_brief = server._lmstudio_brief()
check(f"status: answers at once while LM Studio is slow ({_time.time() - _t:.2f} s)",
      _time.time() - _t < 0.5 and "lmstudio_ready" in _brief)
lmstudio.models = _slow

# a model chosen in Settings shows at the top at once, not at the next look at LM Studio
server._studio.update(models=MODELS[:2], at=_time.time(), busy=False)
server._studio["state"] = {"lmstudio_ready": True, "lmstudio_model": "inkling-2-mini", "lmstudio_installed": True}
settings.save({"lmstudio_model": "gemma-4-26b-a4b-it"})
check("status: the model chosen just now", server._lmstudio_brief()["lmstudio_model"] == "gemma-4-26b-a4b-it")

print("all passed" if not failed else f"{failed} failed")
sys.exit(1 if failed else 0)
