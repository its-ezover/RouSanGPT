"""Talking to Gemini on the phone, with plain web requests.

The PC app uses the google-genai package. On Android it is easier to send the
requests ourselves (urllib is built into Python), so the app needs no extra packages
that might not work on a phone.

Three jobs:
  1. turn our Python tool functions into "function declarations" Gemini understands
  2. send a request, and switch to another model when one is busy
  3. tell "Google is busy" apart from "this key is wrong"
"""
import inspect
import json
import ssl
import time
import typing
import urllib.error
import urllib.request

# Same models as the PC app (gemini_client.py), in the same order.
MODELS = ["gemini-3.1-flash-lite", "gemini-3.8-flash", "gemini-3.7-flash",
          "gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"]

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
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
    request = urllib.request.Request(
        API_URL.format(model=model),
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=_SSL) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            details = json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "")
        except Exception:
            details = ""
        raise GeminiError(f"HTTP {e.code}: {details}", code=e.code) from None
    except urllib.error.URLError as e:
        raise GeminiError(f"No connection: {e.reason}") from None


def across_models(body, key, start=0, on_status=None):
    """Try each model in turn (starting at models[start]) until one answers.
    Returns (answer, index of the model that worked)."""
    for round_no, wait in enumerate(BUSY_WAITS + (None,), start=1):
        any_busy, last = False, None
        for i in range(len(MODELS)):
            index = (start + i) % len(MODELS)
            if i and on_status:
                on_status(f"Gemini is busy, trying {MODELS[index]}...")
            try:
                return post(MODELS[index], body, key), index
            except Exception as e:
                print(f"  ({MODELS[index]} failed: {e})", flush=True)
                if is_bad_key(e):
                    raise
                any_busy = any_busy or is_busy(e)
                last = e
        if wait is None or not any_busy:
            raise last
        if on_status:
            on_status(f"Gemini is busy, retrying ({round_no} of {len(BUSY_WAITS)})...")
        time.sleep(wait)


def test_key(key):
    """Returns (ok, message) after one tiny request."""
    key = (key or "").strip()
    if len(key) < 20:
        return False, "That does not look like a Gemini API key."
    body = {"contents": [{"role": "user", "parts": [{"text": "Reply with the word OK."}]}],
            "generationConfig": {"maxOutputTokens": 5}}
    try:
        across_models(body, key)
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
