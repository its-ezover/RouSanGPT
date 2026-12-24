"""LM Studio: a local model that answers through LM Studio's server (OpenAI-compatible,
http://127.0.0.1:1234/v1 by default), chosen as "LM Studio" at the top of the window.

Models are downloaded and loaded in LM Studio itself (it loads one when asked for it).
The model used: the one chosen in Settings, else the Ollama model name when LM Studio has
it too, else the one that is loaded, else a mixture of experts with 4 bits (Q4). Answers come back in Ollama's shape
(response.message.content and .tool_calls[i].function.name/.arguments), so agent.py
uses the same tool loop for both.
"""
import http.client
import json
import socket
import sys
import time
import urllib.request
from pathlib import Path

import binaries
import cancel
import local_ai
import settings

DEFAULT_URL = "http://127.0.0.1:1234/v1"
TIMEOUT = 900                         # a big model on a long prompt can take minutes
MOST = 8000                           # tokens of an answer (with the thinking): a small model that got lost never stops by itself


class _Connection(http.client.HTTPConnection):
    """A connection that Stop can cut: LM Studio then stops writing its answer."""

    def cut(self):
        if self.sock is not None:
            self.sock.shutdown(socket.SHUT_RDWR)

    def getresponse(self):
        with cancel.stops(self.cut):               # LM Studio answers only when its answer is complete
            return super().getresponse()


class _Handler(urllib.request.HTTPHandler):
    def http_open(self, request):
        return self.do_open(_Connection, request)


_open = urllib.request.build_opener(urllib.request.ProxyHandler({}), _Handler).open   # never through a proxy


def url():
    """LM Studio's server: Settings' lmstudio_url, else local_url (older setting), else the default."""
    return (settings.get("lmstudio_url") or settings.get("local_url") or DEFAULT_URL).strip().rstrip("/")


def _get(path, timeout=1.5):
    with _open(url() + path, timeout=timeout) as r:
        return json.loads(r.read().decode())


def models(timeout=1.5):
    """The text models LM Studio can answer with (downloaded; it loads one when asked), or
    [] when its server is not answering."""
    try:
        data = _get("/models", timeout).get("data", [])
    except Exception:
        return []
    return [m["id"] for m in data if m.get("id") and "embed" not in m["id"].lower()]


def details(timeout=1.5):
    """{model: {"name", "quant", "moe", "loaded"}} from LM Studio's own list, {} when it is an older version without one."""
    try:
        base = url().removesuffix("/v1")
        with _open(base + "/api/v0/models", timeout=timeout) as r:
            data = json.loads(r.read().decode()).get("data", [])
    except Exception:
        return {}
    return {m["id"]: {"name": m["id"], "quant": m.get("quantization") or "", "moe": local_ai.is_moe(m["id"], m.get("arch") or ""), "loaded": m.get("state") == "loaded"}
            for m in data if m.get("id") and m.get("type") != "embeddings"}


def running():
    try:
        _get("/models")
        return True
    except Exception:
        return False


def model(available=None):
    """The model to use, or "" when LM Studio has none: the chosen one, then the one that is loaded already, then a mixture
    of experts with 4 bits (Q4)."""
    available = models() if available is None else available
    for wanted in (settings.get("lmstudio_model"), settings.get("local_model")):
        if wanted and wanted in available:
            return wanted
    if len(available) < 2:
        return available[0] if available else ""
    known = details()
    loaded = [m for m in available if known.get(m, {}).get("loaded")]
    return local_ai.best([known.get(m, {"name": m}) for m in loaded or available]) or available[0]


def lms():
    """LM Studio's command-line tool, if it is installed."""
    found = binaries.find_tool("lms")
    home = Path.home() / ".lmstudio" / "bin" / ("lms.exe" if sys.platform.startswith("win") else "lms")
    return found or (str(home) if home.exists() else None)


def installed():
    return lms() is not None or running()


def start():
    """Start LM Studio's server if it is not answering yet. Returns a message."""
    if running():
        return "LM Studio's server is running."
    tool = lms()
    if tool is None:
        raise RuntimeError(f"Nothing answers at {url()}. Open LM Studio and start its server.")
    import subprocess
    subprocess.run([tool, "server", "start"], capture_output=True, timeout=60)
    for _ in range(60):
        if running():
            return "LM Studio's server started."
        time.sleep(0.5)
    raise RuntimeError(f"LM Studio's server did not start. Nothing answers at {url()}.")


def status():
    """For the window and Settings."""
    available = models()
    return {"running": bool(available) or running(), "installed": installed(), "models": available, "details": details() if available else {},
            "model": model(available), "chosen": settings.get("lmstudio_model") or "", "url": url()}


# ---- chatting, in Ollama's shape ----

class _Function:
    def __init__(self, name, arguments):
        self.name, self.arguments = name, arguments


class _ToolCall:
    def __init__(self, call_id, name, arguments):
        self.id, self.function = call_id, _Function(name, arguments)


class Message:
    """An answer from LM Studio, shaped like Ollama's."""

    def __init__(self, raw):
        self.raw = raw
        self.content = raw.get("content") or ""
        self.tool_calls = []
        for call in raw.get("tool_calls") or []:
            fn = call.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except ValueError:
                args = {}
            self.tool_calls.append(_ToolCall(call.get("id", ""), fn.get("name", ""),
                                             args if isinstance(args, dict) else {}))


class _Response:
    def __init__(self, choice):
        self.message = Message(choice["message"])
        self.cut = choice.get("finish_reason") == "length"         # it stopped at MOST
        if (short := local_ai.in_circles(self.message.content)) is not None:
            self.message.content, self.cut = short, True


def openai_messages(messages):
    """Ollama-style messages to OpenAI's: each tool result gets the id of its call."""
    out, pending = [], []
    for m in messages:
        if isinstance(m, Message):
            out.append({"role": "assistant", "content": m.raw.get("content") or "",
                        "tool_calls": m.raw.get("tool_calls") or []})
            pending = [c.id for c in m.tool_calls]
        elif isinstance(m, dict) and m.get("role") == "tool":
            out.append({"role": "tool", "tool_call_id": pending.pop(0) if pending else "",
                        "content": m.get("content", "")})
        else:
            out.append({"role": m["role"], "content": m.get("content", "")})
    return out


def chat(model_name, messages, tools):
    """One request to LM Studio's model, with tools (Python functions)."""
    from ollama._utils import convert_function_to_tool
    specs = []
    for f in tools:
        try:
            specs.append(convert_function_to_tool(f).model_dump(exclude_none=True))
        except Exception:
            pass
    body = {"model": model_name, "messages": openai_messages(messages), "stream": False, "max_tokens": MOST}
    if specs:
        body["tools"] = specs
    request = urllib.request.Request(url() + "/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    last = None
    for _ in range(3):                       # the first request after LM Studio loads a model can fail once
        cancel.check()
        try:
            with _open(request, timeout=TIMEOUT) as r:
                data = json.loads(r.read().decode())
            return _Response(data["choices"][0])
        except Exception as e:
            last = e
            cancel.check()
            time.sleep(2)
    raise RuntimeError(f"LM Studio's model did not answer ({url()}): {str(last)[:200]}")
