"""Talking to Gemini on the phone, with plain web requests.

The PC app uses the google-genai package. On Android it is easier to send the
requests ourselves (urllib is built into Python), so the app needs no extra packages
that might not work on a phone.

Three jobs:
  1. turn our Python tool functions into "function declarations" Gemini understands
  2. send a request, and switch to another model when one is busy
  3. tell "Google is busy" apart from "this key is wrong"
"""
import base64
import inspect
import json
import ssl
import time
import typing
import urllib.error
import urllib.request

import gemini_models

# The models are chosen like in the PC app (gemini_models.py, copied by copy_tools.py):
# the newest first, new ones found and tested once a day, and one that is busy or used
# up is skipped for a while. This is only the list the app knows by itself.
MODELS = gemini_models.BUILT_IN

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
LIST_URL = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000"
BUSY_WAITS = (2, 4, 8)        # seconds to wait when every model is busy


def _ssl_context():
    """Android's Python does not always find the phone's certificates, so use the
    certifi bundle when it is there."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


_SSL = _ssl_context()


class GeminiError(RuntimeError):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def is_bad_key(e):
    text = str(e).lower()
    return getattr(e, "code", None) in (401, 403) or "api key not valid" in text \
        or "api_key_invalid" in text or "permission_denied" in text


def is_busy(e):
    code = getattr(e, "code", None)
    if code is not None and (code == 429 or code >= 500):
        return True
    text = str(e).lower()
    return isinstance(e, TimeoutError) or "timed out" in text or "unavailable" in text


def post(model, body, key, timeout=60):
    """One request to one model. Returns Gemini's answer as a Python dict."""
    return _send(urllib.request.Request(
        API_URL.format(model=model),
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    ), timeout)


def _send(request, timeout):
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=_SSL) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            error = json.loads(e.read().decode("utf-8")).get("error", {})
            # (all of it: the details say how long a used-up limit lasts)
            details = error.get("message", "") + " " + json.dumps(error.get("details", []))[:1500]
        except Exception:
            details = ""
        raise GeminiError(f"HTTP {e.code}: {details}", code=e.code) from None
    except urllib.error.URLError as e:
        raise GeminiError(f"No connection: {e.reason}") from None


def across_models(body, key, on_status=None, light=False, start=None):
    """Try the models in turn (see gemini_models.order; light: for small jobs) until one
    answers. Returns (answer, the model's name)."""
    for round_no, wait in enumerate(BUSY_WAITS + (None,), start=1):
        any_busy, last = False, None
        for i, model in enumerate(gemini_models.order(light)):
            if i and on_status:
                on_status(f"Gemini is busy, trying {model}...")
            try:
                answer = post(model, body, key)
                gemini_models.worked(model)
                return answer, model
            except Exception as e:
                print(f"  ({model} failed: {str(e)[:200]})", flush=True)
                if is_bad_key(e):
                    raise
                gemini_models.failed(model, e)
                any_busy = any_busy or is_busy(e)
                last = e
        if wait is None or not any_busy:
            raise last
        if on_status:
            on_status(f"Gemini is busy, retrying ({round_no} of {len(BUSY_WAITS)})...")
        time.sleep(wait)


def text_of(answer):
    """The text of an answer (without its thoughts)."""
    candidates = answer.get("candidates") or [{}]
    return "".join(p.get("text", "") for p in candidates[0].get("content", {}).get("parts", [])
                   if not p.get("thought"))


def ask_once(prompt, key):
    """One short request without tools, on a light model (checks and translations).
    The text, or None when it fails."""
    try:
        answer, _ = across_models({"contents": [{"role": "user", "parts": [{"text": prompt}]}]}, key, light=True)
        return text_of(answer).strip() or None
    except Exception as e:
        print(f"  (check failed: {str(e)[:120]})", flush=True)
        return None


class RestClient:
    """What gemini_models.refresh needs, with web requests: the list of models, and the
    test of a new one (look at a picture and call a tool)."""

    def __init__(self, key):
        self.key, self.models = key, self               # key: a function that returns it

    def list(self):
        answer = _send(urllib.request.Request(LIST_URL, headers={"x-goog-api-key": self.key()}), 30)
        return [type("Model", (), {"name": m.get("name", ""),
                                   "supported_actions": m.get("supportedGenerationMethods", [])})()
                for m in answer.get("models", [])]

    def test_model(self, name, png):
        body = {"contents": [{"role": "user", "parts": [
                    {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(png).decode()}},
                    {"text": "Call report_color with the color of this picture, as one English word."}]}],
                "tools": [{"function_declarations": [{
                    "name": "report_color", "description": "Report the color of the picture.",
                    "parameters": {"type": "OBJECT", "required": ["color"],
                                   "properties": {"color": {"type": "STRING"}}}}]}]}
        parts = (post(name, body, self.key(), timeout=30).get("candidates") or [{}])[0] \
            .get("content", {}).get("parts", [])
        return "ok" if any(p.get("functionCall", {}).get("name") == "report_color"
                           and "red" in str(p["functionCall"].get("args", {}).get("color", "")).lower()
                           for p in parts) else "failed"


def test_key(key):
    """Returns (ok, message) after one tiny request."""
    key = (key or "").strip()
    if len(key) < 20:
        return False, "That does not look like a Gemini API key."
    body = {"contents": [{"role": "user", "parts": [{"text": "Reply with the word OK."}]}],
            "generationConfig": {"maxOutputTokens": 5}}
    try:
        across_models(body, key, light=True)
        return True, "The key works."
    except Exception as e:
        if is_bad_key(e):
            return False, "This API key isn't valid. Please check it."
        if is_busy(e):
            return True, "Google is busy right now, but the key was saved."
        return False, "Could not reach Google. Check your internet connection."


# ---------- Python function -> Gemini function declaration ----------

_SIMPLE = {str: "STRING", int: "INTEGER", float: "NUMBER", bool: "BOOLEAN", dict: "OBJECT"}


def _schema(annotation):
    if annotation in _SIMPLE:
        return {"type": _SIMPLE[annotation]}
    origin = typing.get_origin(annotation)
    if origin is list:
        args = typing.get_args(annotation)
        return {"type": "ARRAY", "items": _schema(args[0]) if args else {"type": "STRING"}}
    if origin is typing.Literal:
        return {"type": "STRING", "enum": [str(a) for a in typing.get_args(annotation)]}
    return {"type": "STRING"}          # anything unusual: send it as text


def declaration(func):
    """{'name', 'description', 'parameters'} for one tool, read from its signature
    and docstring (the same information the PC app's google-genai package reads)."""
    hints = typing.get_type_hints(func)
    properties, required = {}, []
    for name, param in inspect.signature(func).parameters.items():
        properties[name] = _schema(hints.get(name, str))
        if param.default is inspect.Parameter.empty:
            required.append(name)
    parameters = {"type": "OBJECT", "properties": properties}
    if required:
        parameters["required"] = required
    return {"name": func.__name__,
            "description": inspect.getdoc(func) or func.__name__,
            "parameters": parameters}


def _convert(value, annotation):
    """Gemini sometimes sends 3.0 for an int, or a number for a str. Fix the type."""
    try:
        if annotation is int and not isinstance(value, bool):
            return int(value)
        if annotation is float:
            return float(value)
        if annotation is str and not isinstance(value, str):
            return str(value)
        if typing.get_origin(annotation) is list and isinstance(value, list):
            inner = (typing.get_args(annotation) or (str,))[0]
            return [_convert(v, inner) for v in value]
    except (TypeError, ValueError):
        pass
    return value


def run_tool(func, args):
    """Call a tool with Gemini's arguments. Always returns a dict."""
    hints = typing.get_type_hints(func)
    allowed = inspect.signature(func).parameters
    clean = {k: _convert(v, hints.get(k, str)) for k, v in (args or {}).items() if k in allowed}
    try:
        result = func(**clean)
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}
    if not isinstance(result, dict):
        result = {"result": result}
    return json.loads(json.dumps(result, default=str))     # make sure it is plain JSON
