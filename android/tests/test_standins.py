"""Do the phone's small stand-ins (android/phone: pydantic, google-genai, ollama, fastapi) do the same as the real libraries?

    python android/tests/test_standins.py            in the environment of the PC app (requirements.txt)

It lets both do the same work and compares: every data class of the app with thousands of good and bad inputs, every request
to Gemini, every tool, and the answers of the server. When the app begins to use something new of a library, this test (or the
start of the phone app) says so.
"""
import ast
import importlib.util
import json
import os
import random
import subprocess
import sys
import tempfile
import typing
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
PHONE = HERE.parent / "phone"
os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp(prefix="rousangpt-standins-")
sys.path.insert(0, str(ROOT))
import pydantic as real  # noqa: E402

import courses  # noqa: E402

spec = importlib.util.spec_from_file_location("small", PHONE / "pydantic" / "__init__.py")
small = importlib.util.module_from_spec(spec)
spec.loader.exec_module(small)
problems = []


def check(what, ok, found=""):
    print(("PASS  " if ok else "FAIL  ") + what + ("" if ok else f"   {str(found)[:1500]}"), flush=True)
    if not ok:
        problems.append(what)


def differences(a, b, at=""):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted({*a, *b}, key=str):
            yield from differences(a.get(k, "(missing)"), b.get(k, "(missing)"), f"{at}/{k}")
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from differences(x, y, f"{at}[{i}]")
    elif a != b:
        yield at, a, b


# ---------- pydantic: every data class of the app ----------
FILES = [p for p in sorted(ROOT.glob("*.py")) if "(BaseModel)" in p.read_text(encoding="utf-8")]


def classes(library):
    """The data classes of all files, made with this library: {(file, name): class}."""
    space, out = {"Any": typing.Any, "Literal": typing.Literal, "courses": courses, "Field": library.Field, "ConfigDict": library.ConfigDict}, {}
    for path in FILES:
        known = {"BaseModel"}
        here = {**space, "BaseModel": library.BaseModel, "__name__": f"{path.stem}_{library.__name__}"}
        module = sys.modules[here["__name__"]] = type(sys)(here["__name__"])
        module.__dict__.update(here)
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.ClassDef) and any(isinstance(b, ast.Name) and b.id in known for b in node.bases):
                known.add(node.name)
                exec(compile(ast.Module([node], []), str(path), "exec"), module.__dict__)
                out[path.stem, node.name] = space[node.name] = module.__dict__[node.name]
    return out


rnd = random.Random(5)
ODD = [None, True, False, 0, 1, -3, 2.0, 2.5, "", "x", "12", " 7 ", "3.0", "3.5", "true", "No", [], ["a"], {}, {"a": 1}, "none", "é"]


def fitting(kind):
    origin, args = typing.get_origin(kind), typing.get_args(kind)
    if kind is typing.Any:
        return rnd.choice(["a", 3, {"b": [1]}, None])
    simple = {str: ["", "abc", "سلام", "12"], int: [0, 5, -2], float: [0.0, 1, 2.25], bool: [True, False], type(None): [None], list: [[1, "a"]], dict: [{"k": 1}]}
    if kind in simple:
        return rnd.choice(simple[kind])
    if origin is typing.Literal:
        return rnd.choice(args)
    if origin is list:
        return [fitting(args[0]) for _ in range(rnd.randint(0, 3))]
    if origin is dict:
        return {"k": 1}
    return fitting(rnd.choice(args)) if args else data(kind)


def data(cls, odd=0.0):
    out = {}
    for name, info in cls.model_fields.items():
        if not info.is_required() and rnd.random() < .4 or rnd.random() < odd / 3:
            continue
        out[info.alias or name] = rnd.choice(ODD) if rnd.random() < odd else fitting(info.annotation)
    return out


def result(library, cls, how, value):
    try:
        made = getattr(cls, how)(value)
    except library.ValidationError as e:
        return "refused", sorted((tuple(map(str, p["loc"])), p["type"].replace("model_attributes_type", "model_type")) for p in e.errors())
    return ("accepted", made.model_dump(), made.model_dump_json(), made.model_dump_json(indent=1), made.model_dump(exclude_defaults=True), made.model_dump(by_alias=True),
            made.model_copy(update={"x": 1}).model_dump())


theirs, ours = classes(real), classes(small)
wrong = [k for k in theirs if theirs[k].model_json_schema() != ours[k].model_json_schema()]
check(f"pydantic: the {len(theirs)} data classes of {len(FILES)} files are described in the same way", not wrong and len(theirs) > 50, wrong)
wrong, tried = [], 0
for k in theirs:
    for i in range(250):
        value = data(theirs[k], 0 if i < 80 else .12)
        for how, given in (("model_validate", value), ("model_validate_json", json.dumps(value))):
            tried += 1
            a, b = result(real, theirs[k], how, given), result(small, ours[k], how, given)
            if a[0] != b[0] or repr(a) != repr(b):
                wrong.append((k, how, given, a[:2], b[:2]))
check(f"pydantic: the same answer to {tried} good and bad inputs", not wrong, (len(wrong), wrong[:2]))


# ---------- the same work in two programs: with the real libraries, and with the stand-ins ----------
def both(name, *command):
    """What this program writes into a file, once with the real libraries and once with those of the phone."""
    out = []
    for more in ((), ("--phone",)):
        path = Path(os.environ["ROUSANGPT_DATA_DIR"]) / f"{name}{len(more)}.json"
        run = subprocess.run([sys.executable, *command, str(path), *more], capture_output=True, text=True)
        if not path.is_file():
            check(f"{name}: runs {'with the stand-ins' if more else 'with the real libraries'}", False, run.stderr[-1500:])
            return None, None
        out.append(json.loads(path.read_text(encoding="utf-8")))
    return out


a, b = both("gemini", str(HERE / "gemini_talk.py"))
if a:
    sent, found = sum(len(t["sent"]) for t in a.values()), list(differences(a, b))
    check(f"google-genai: {sent} requests in {len(a)} talks, with every tool and form of the app: the same letter for letter", not found and sent > 50, found[:3])

TOOLS = """
import json, os, sys, tempfile
sys.path[:0] = ([r"{phone}"] if "--phone" in sys.argv else []) + [r"{root}"]
os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp()
import agent
from ollama._utils import convert_function_to_tool
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps([convert_function_to_tool(f).model_dump(exclude_none=True) for f in agent.TOOL_MAP.values()]))
os._exit(0)
"""
SERVER = """
import json, os, sys, tempfile
sys.path[:0] = ([r"{phone}"] if "--phone" in sys.argv else []) + [r"{root}"]
os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp()
import server
from fastapi.testclient import TestClient
c, out = TestClient(server.app, base_url="http://127.0.0.1", raise_server_exceptions=False), []
chat = c.post("/api/chats").json()["id"]
def ask(method, path, **how):
    r = c.request(method, path.replace("CHAT", chat), **how)
    kind = r.headers.get("content-type", "")
    body = r.json() if "json" in kind else len(r.content)
    if r.status_code == 422:
        body = sorted(".".join(map(str, p["loc"])) + " " + p["type"] for p in body["detail"])
    out.append([method, path, str(how).replace(chat, "CHAT")[:80], r.status_code, kind, json.dumps(body, sort_keys=True).replace(chat, "CHAT").replace(os.environ["ROUSANGPT_DATA_DIR"], "DATA")[:4000], r.headers.get("cache-control"), r.headers.get("content-range")])
for path in ("/", "/api/chats/CHAT", "/api/chats/none", "/api/guide", "/api/guide/nat", "/api/guide/none", "/api/guide/nat/show/1", "/api/guide/nat/show/x", "/api/guide/nat/yours", "/api/lessons", "/api/lesson/rsa",
             "/api/lesson/none", "/api/chapter-lesson/networks-3", "/api/chapter-lesson/networks-x", "/api/full-lesson/nat", "/api/lesson-voice/rsa.ogg", "/api/lesson-voice/..%2Fx", "/api/materials", "/api/material-page",
             "/api/material-page?file=a&number=b", "/api/new-slides", "/api/tools", "/api/result/none?wait=0", "/api/result/none?wait=x", "/api/practice/none", "/static/phone.js", "/static/none", "/nowhere", "/api/own-lessons"):
    ask("GET", path)
ask("GET", "/api/lesson-voice/rsa.ogg", headers={{"Range": "bytes=100-299"}})
ask("GET", "/", headers={{"Host": "evil.example"}})
ask("GET", "/", headers={{"Origin": "http://evil.example"}})
ask("DELETE", "/")
for path, body in (("/api/chat", {{}}), ("/api/chat", {{"chat_id": "none", "message": "hi"}}), ("/api/chat", {{"chat_id": chat, "message": " "}}), ("/api/chat", {{"chat_id": 5, "message": None, "level": 3}}),
                   ("/api/topic", {{"text": "how does NAT work"}}), ("/api/topic", []), ("/api/progress", {{"topic": "nat", "event": "read"}}), ("/api/progress", {{"topic": "nat", "event": "x"}}),
                   ("/api/settings", {{"look": "y2k"}}), ("/api/settings", {{"look": "no"}}), ("/api/settings", {{"captions": "maybe"}}), ("/api/tools/test", {{"formula": "a*2", "values": {{"a": 4}}}}),
                   ("/api/tools/test", {{"formula": "1/0"}}), ("/api/tools", {{"name": "x"}}), ("/api/new-slides", {{"file": "a", "groups": []}}), ("/api/new-slides", {{"file": "a", "groups": [1]}}),
                   ("/api/lesson-video/start", {{"topic": "nat", "seconds": 5, "parts": [{{"from": 0, "to": 1}}]}}), ("/api/speak", {{"text": ""}}), ("/api/quit", None), ("/api/heartbeat", {{"page": "a"}})):
    ask("POST", path, json=body)
ask("POST", "/api/chat", content=b"no json")
ask("PATCH", "/api/chats/CHAT", json={{"title": "New"}})
ask("POST", "/api/transcribe", files={{"audio": ("a", b"x")}}, data={{"language": "english"}})
ask("POST", "/api/transcribe", data={{"language": "english"}})
ask("POST", "/api/materials", files={{"file": ("a.exe", b"x")}})
ask("POST", "/api/materials")
ask("POST", "/api/lesson-video/none", files=[("frames", ("a", b"x")), ("frames", ("b", b"y"))])
ask("POST", "/api/lesson-video/none")
ask("DELETE", "/api/chats/CHAT")
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(out))
os._exit(0)
"""
GROQ = """
import json, os, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path[:0] = ([r"{phone}"] if "--phone" in sys.argv else []) + [r"{root}"]
os.environ["ROUSANGPT_DATA_DIR"], os.environ["GROQ_API_KEY"] = tempfile.mkdtemp(), "gsk_not_a_real_key_0000000000"
seen, answers = [], []
class Groq(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def any(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        kind = self.headers.get("Content-Type") or ""
        if "multipart" in kind:                       # the border between the parts is random, and their order is free
            edge = kind.split("boundary=")[1].strip('"').encode()
            body = sorted(p.strip().decode("latin-1").lower().split("\\r\\n\\r\\n")[-1] for p in body.split(b"--" + edge) if p.strip(b"-\\r\\n "))
        else:
            body = json.loads(body) if body else None
        seen.append([self.command, self.path, self.headers.get("Authorization"), kind.split(";")[0], body])
        code, reply, more = answers.pop(0)
        data = json.dumps(reply).encode()
        self.send_response(code)
        for k, v in dict(more, **{{"Content-Type": "application/json", "Content-Length": str(len(data))}}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(data)
    do_GET = do_POST = any
web = ThreadingHTTPServer(("127.0.0.1", 0), Groq); threading.Thread(target=web.serve_forever, daemon=True).start()
import agent, providers, quiz, settings, voice
from ollama._utils import convert_function_to_tool
providers.GROQ_URL = f"http://127.0.0.1:{{web.server_port}}/openai/v1"
settings.save({{"groq_enabled": True}})
model = lambda n: {{"id": n, "object": "model", "created": 1, "owned_by": "x", "active": True, "context_window": 131072}}
said = lambda text, calls=None: {{"id": "1", "object": "chat.completion", "created": 1, "model": "m", "choices": [{{"index": 0, "finish_reason": "stop", "message": {{"role": "assistant", "content": text, **({{"tool_calls": calls}} if calls else {{}})}}}}]}}
out = []
def note(what, test):
    try: found = test()
    except Exception as e: found = [str(providers._status_code(e)), type(e).__name__ == "NoError"]
    out.append([what, found, seen[:]]); seen.clear()
answers[:] = [(200, {{"object": "list", "data": [model("openai/gpt-oss-120b"), model("llama-3.3-70b-versatile"), model("whisper-large-v3")]}}, {{}})]
note("models", lambda: providers.list_models(force=True))
answers[:] = [(200, said("ready"), {{}})]
note("a question", lambda: [providers.ask_groq("Say ready").value, providers.ask_groq.__name__])
good = json.dumps({{"questions": []}})
answers[:] = [(200, said("no json"), {{}}), (200, said(good), {{}})]
note("a form", lambda: providers.ask_groq("A quiz", quiz.Quiz, task="json").value.model_dump())
for request in out[-1][2]:                            # "this is no JSON" is said in other words; the rest must be the same
    for m in (request[4] or {{}}).get("messages", []):
        if "Invalid JSON" in str(m.get("content")): m["content"] = m["content"].split(":")[0] + m["content"][m["content"].rindex("Answer again"):]
call = [{{"id": "c1", "type": "function", "function": {{"name": "subnet_info", "arguments": json.dumps({{"cidr": "10.0.0.0/30"}})}}}}]
answers[:] = [(200, said(None, call), {{}}), (200, said("2 hosts"), {{}})]
session = agent.Session(); session.on_status = None
note("a chat with tools", lambda: list(session._ask_groq("How many hosts?")))
answers[:] = [(429, {{"error": {{"message": "Rate limit reached: requests per day (RPD)"}}}}, {{"Retry-After": "7"}}), (200, said("second"), {{}})]
note("a model that needs a rest", lambda: [providers.ask_groq("x").model, providers.resting("openai/gpt-oss-120b")[1]])
answers[:] = [(200, {{"object": "list", "data": [model("whisper-large-v3")]}}, {{}}), (200, {{"text": " Hello "}}, {{}})]
note("speech", lambda: voice._groq_transcribe(b"RIFFdata", "audio/wav", "english"))
answers[:] = [(401, {{"error": {{"message": "Invalid API Key"}}}}, {{}})]
note("a wrong key", lambda: providers.ask_groq("x").value)
out.append(providers.status())
providers._state["error"], providers.GROQ_URL = "", "http://127.0.0.1:9/openai/v1"
note("no internet", lambda: providers.ask_groq("x").value)
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(out, default=str).replace(os.environ["ROUSANGPT_DATA_DIR"], "DATA"))
os._exit(0)
"""
for name, code, least in (("ollama", TOOLS, 60), ("fastapi", SERVER, 60), ("openai", GROQ, 9)):
    a, b = both(name, "-c", code.format(phone=PHONE, root=ROOT))
    if a:
        found = list(differences(a, b))
        check(f"{name}: {len(a)} {'tools described' if name == 'ollama' else 'requests answered' if name == 'fastapi' else 'talks with Groq go'} in the same way", not found and len(a) >= least, found[:4])

print("\nproblems:", ", ".join(problems) or "none")
os._exit(bool(problems))
