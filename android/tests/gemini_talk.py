"""Talks to a fake Gemini the way the app does, and writes down everything that was sent and what came back.

    python android/tests/gemini_talk.py out.json              with Google's real library (as on the PC)
    python android/tests/gemini_talk.py out.json --phone      with the phone's stand-ins (android/phone)

test_standins.py runs both and compares the two files: the phone must send exactly the same.
"""
import base64
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
if "--phone" in sys.argv:
    sys.path.insert(0, str(ROOT / "android" / "phone"))
os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp(prefix="rousangpt-talk-")
os.environ["GEMINI_API_KEY"] = "test-key-not-real-000000000000"
sent, answers = [], []                       # what was asked; what the fake Gemini says next: (status, body or [stream pieces])


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _answer(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        sent.append({"method": self.command, "path": self.path, "key": self.headers.get("x-goog-api-key"), "type": self.headers.get("Content-Type"),
                     "wait": self.headers.get("X-Server-Timeout"), "body": json.loads(body) if body else None})
        status, reply = answers.pop(0) if answers else (200, text("ok"))
        if isinstance(reply, list):
            data, kind = "".join(f"data: {json.dumps(r)}\r\n\r\n" for r in reply).encode(), "text/event-stream"
        else:
            data, kind = json.dumps(reply).encode(), "application/json"
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = _answer


def parts(*p, finish="STOP"):
    return {"candidates": [{"content": {"role": "model", "parts": list(p)}, **({"finishReason": finish} if finish else {}), "index": 0}],
            "usageMetadata": {"promptTokenCount": 3, "totalTokenCount": 9}, "modelVersion": "fake"}


def text(t, **k):
    return parts({"text": t}, **k)


def call(name, args, sign=None, **k):
    return parts({"functionCall": {"name": name, "args": args, "id": "call-1"}, **({"thoughtSignature": sign} if sign else {})}, **k)


server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=server.serve_forever, daemon=True).start()
os.environ["GOOGLE_GEMINI_BASE_URL"] = f"http://127.0.0.1:{server.server_port}"

from google.genai import types  # noqa: E402

import agent  # noqa: E402
import formula_tools  # noqa: E402
import gemini_client  # noqa: E402
import gemini_models  # noqa: E402
import own_lessons  # noqa: E402
import quiz  # noqa: E402
import video_tools  # noqa: E402

client = gemini_client.LazyClient(timeout_ms=9000)
got = {}


def note(name, make):
    first = len(sent)
    try:
        out = make()
    except Exception as e:
        out = {"error": type(e).__name__, "code": getattr(e, "code", None), "busy": gemini_client.is_busy(e), "offline": gemini_client.is_offline(e),
               "bad key": gemini_client.is_bad_key(e), "says": str(e)[:300] if getattr(e, "code", None) else ""}
    got[name] = {"result": out, "sent": sent[first:]}


def shown(content):
    """One message of a chat, as the app reads it."""
    return {"role": content.role, "parts": [{
        "text": p.text, "thought": p.thought, "signature": base64.b64encode(p.thought_signature).decode() if p.thought_signature else None,
        "call": [p.function_call.name, p.function_call.args] if p.function_call else None,
        "answer": [p.function_response.name, p.function_response.response] if p.function_response else None,
        "picture": len(p.inline_data.data) if p.inline_data else None} for p in content.parts or []]}


def talk(config, message, *replies, live=False, history=None, more=None):
    def run():
        answers[:] = [(200, r) for r in replies]
        chat = agent.make_chat("gemini-test", history)
        said = []
        if live:
            for piece in chat.send_message_stream(message, config=config):
                said.append(piece.text)
        else:
            reply = chat.send_message(message, config=config) if config else chat.send_message(message)
            said = [reply.text, [shown(c) for c in reply.automatic_function_calling_history or []]]
        if more:
            chat.send_message(more)
        return {"said": said, "history": [shown(c) for c in chat.get_history()], "tools": agent.TOOLS_VERSION > 0}
    return run


PNG = gemini_models.RED_SQUARE
SIGN = base64.b64encode(b"\x00signature\xff").decode()
subnet = {"cidr": "192.168.10.0/26"}
note("a chat with all tools", talk(None, "hello", text("Hi!")))
for subject, config in agent.SUBJECT_CONFIGS.items():
    note(f"the tools of {subject}", talk(config, "hello", text("Hi!")))
note("the tools of hint mode", talk(agent.HINT_CONFIG, "hello", text("Think about it.")))
note("a tool runs", talk(agent.SUBJECT_CONFIGS["networks"], "subnet?", call("subnet_info", subnet, SIGN), text("62 hosts"), more="and now?"))
note("a tool that fails", talk(None, "?", call("subnet_info", {"wrong": 1}), text("Sorry")))
note("two tools at once", talk(None, "?", parts({"text": "Let me see. "}, {"functionCall": {"name": "subnet_info", "args": subnet}},
                                                {"functionCall": {"name": "calculator", "args": {"expression": "2+2"}}}), text("4")))
note("live", talk(None, "?", [text("One ", finish=None), text("two", finish=None), text(" three.")], live=True, more="again"))
note("live, thinking, with a tool", talk(None, "?", [parts({"text": "hm", "thought": True}, finish=None), text("Wait. ", finish=None), call("subnet_info", subnet, SIGN)],
                                         [text("62", finish=None), parts({"text": "", "thoughtSignature": SIGN})], live=True, more="again"))
note("an empty answer", talk(None, "?", {"candidates": [{"finishReason": "SAFETY", "index": 0}]}, more="again"))
note("no answer at all", talk(None, "?", {"promptFeedback": {"blockReason": "OTHER"}}))
note("it never stops calling", talk(None, "?", *[call("subnet_info", subnet)] * 14))
note("a picture", talk(None, [types.Part(text="Look"), types.Part.from_bytes(data=PNG, mime_type="image/png")], text("red")))
note("an older chat", talk(None, "next", text("ok"), history=agent._to_contents([{"role": "user", "text": "a"}, {"role": "model", "text": "b"}])))


def one(**how):
    def run():
        answers[:] = [(200, how.pop("reply", text("ok")))]
        r = client.models.generate_content(model="gemini-test", **how)
        return {"text": r.text, "calls": [[c.name, c.args] for c in r.function_calls or []]}
    return run


note("one question", one(contents="hi"))
note("a short answer", one(contents="hi", config=types.GenerateContentConfig(max_output_tokens=5)))
note("rules and a voice", one(contents=["Write it down", types.Part.from_bytes(data=b"RIFFxx", mime_type="audio/wav")], config=types.GenerateContentConfig(system_instruction="Be short")))
FORMS = {"quiz": quiz.Quiz, "formula": formula_tools._Draft, "lesson": own_lessons.Written, "slides": own_lessons.FromSlides,
         "storyboard": video_tools.StoryboardDraft, "beats": video_tools.BeatsAnswer, "lines": video_tools.PictureLines}
for name, form in FORMS.items():
    note(f"a form: {name}", one(contents="fill in", config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=form)))
red = types.Tool(function_declarations=[types.FunctionDeclaration(name="say", description="Say it", parameters=types.Schema(
    type="OBJECT", required=["color"], properties={"color": types.Schema(type="STRING")}))])
note("a tool described by hand", one(contents="?", reply=call("say", {"color": "red"}), config=types.GenerateContentConfig(
    tools=[red], automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))))


def listed():
    answers[:] = [(200, {"models": [{"name": "models/a", "supportedGenerationMethods": ["generateContent"]}], "nextPageToken": "p2"}),
                  (200, {"models": [{"name": "models/b", "supportedGenerationMethods": ["embedContent"]}]})]
    return [[m.name, m.supported_actions] for m in client.models.list()]


note("the list of models", listed)
for code, status, message in ((400, "INVALID_ARGUMENT", "API key not valid. Please pass a valid API key."), (403, "PERMISSION_DENIED", "no"), (404, "NOT_FOUND", "gone"),
                              (429, "RESOURCE_EXHAUSTED", "quota"), (500, "INTERNAL", "oops"), (503, "UNAVAILABLE", "overloaded")):
    def failing(c=code, s=status, m=message):
        answers[:] = [(c, {"error": {"code": c, "message": m, "status": s}})]
        return client.models.generate_content(model="gemini-test", contents="hi").text
    note(f"error {code}", failing)
    note(f"error {code}, live", lambda c=code, s=status, m=message: (answers.__setitem__(slice(None), [(c, {"error": {"code": c, "message": m, "status": s}})]),
                                                                    [p.text for p in agent.make_chat("gemini-test").send_message_stream("hi")])[1])
os.environ["GOOGLE_GEMINI_BASE_URL"] = "http://127.0.0.1:9"              # nobody is there
away = gemini_client._make("test-key-not-real-000000000000", 3000)
note("no internet", lambda: away.models.generate_content(model="gemini-test", contents="hi").text)
Path(sys.argv[1]).write_text(json.dumps(got, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
print(len(got), "talks,", len(sent), "requests")
os._exit(0)
