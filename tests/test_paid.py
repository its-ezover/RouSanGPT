"""ChatGPT and Claude (paid_ai.py), with their real libraries against a stand-in server. No key, no internet.

    python tests/test_paid.py
"""
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp(prefix="rousangpt-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
asked, wrong_key, failed = [], [False], []


class Stand(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        asked.append((self.path, body))
        claude = self.path.endswith("/messages")
        again = "tool_result" in json.dumps(body) if claude else "previous_response_id" in body
        if wrong_key[0]:
            return self.send(401, {"error": {"type": "authentication_error", "message": "bad key"}})
        if claude:
            content = [{"type": "text", "text": "Claude says hello."}] if again else [{"type": "tool_use", "id": "t1", "name": "no_such_tool", "input": {}}]
            return self.send(200, {"id": "m", "type": "message", "role": "assistant", "model": body["model"], "content": content,
                                   "stop_reason": "end_turn" if again else "tool_use", "usage": {"input_tokens": 1, "output_tokens": 1}})
        out = ([{"type": "message", "id": "m", "role": "assistant", "status": "completed",
                 "content": [{"type": "output_text", "text": "ChatGPT says hello.", "annotations": []}]}] if again else
               [{"type": "function_call", "id": "f", "call_id": "c1", "name": "no_such_tool", "arguments": "{}", "status": "completed"}])
        self.send(200, {"id": "r1", "object": "response", "created_at": 1, "model": body["model"], "status": "completed", "output": out,
                        "parallel_tool_calls": True, "tool_choice": "auto", "tools": []})

    def send(self, code, data):
        raw = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


server = ThreadingHTTPServer(("127.0.0.1", 0), Stand)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}"
os.environ.update(OPENAI_BASE_URL=url + "/v1", ANTHROPIC_BASE_URL=url, OPENAI_API_KEY="", ANTHROPIC_API_KEY="")

import agent  # noqa: E402
import paid_ai  # noqa: E402


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {detail}"))
    if not ok:
        failed.append(name)


for who, label in (("openai", "ChatGPT"), ("claude", "Claude")):
    paid_ai.save_key(who, "")
    try:
        paid_ai.ask(who, "s", [{"role": "user", "content": "hi"}], [], None)
        said = ""
    except RuntimeError as e:
        said = str(e)
    check(f"{label}: without a key it says where to add one", "Settings" in said and not asked, said)
    paid_ai.save_key(who, "sk-test-" + "x" * 30)
    asked.clear()
    reply = agent.Session().ask("Why is ECB a bad choice for a picture?", language="english", backend=who)
    check(f"{label}: answers in the app, also after a tool call", f"{label} says hello." in reply["reply"] and len(asked) == 2, (reply["reply"][:200], len(asked)))
    check(f"{label}: the cheap model and the tools are sent", asked[0][1]["model"] == paid_ai.PAID[who]["models"][0] and asked[0][1].get("tools"), asked[0][1].get("model"))
    wrong_key[0] = True
    try:
        agent.Session().ask("Why is ECB a bad choice?", language="english", backend=who)
        said = ""
    except RuntimeError as e:
        said = str(e)
    check(f"{label}: a wrong key is said plainly, and no other AI takes over", "did not accept the key" in said, said)
    wrong_key[0], _ = False, asked.clear()

server.shutdown()
print("\nall passed" if not failed else f"\n{len(failed)} FAILED: {failed}")
sys.exit(bool(failed))
