"""One place that makes Gemini clients, using the current API key.

The modules keep a module-level `client` as before, but it is a small stand-in that
builds the real client on first use and rebuilds it when the key changes in Settings.
"""
import threading
import time

import httpx
from google import genai
from google.genai import types

import gemini_models
import settings

# The models are chosen by gemini_models.order(), which also finds new ones. This is only
# the list the app knows by itself.
MODELS = gemini_models.BUILT_IN

# For testing a key: light models first. Any one answering proves the key works.
TEST_MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.6-flash",
               "gemini-3.8-flash"]


class NoApiKey(RuntimeError):
    def __init__(self):
        super().__init__("No Gemini API key yet. Open Settings and add your key "
                         "(free from aistudio.google.com).")


def _make(key, timeout_ms):
    return genai.Client(
        api_key=key,
        http_options=types.HttpOptions(
            timeout=timeout_ms,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )


class LazyClient:
    """Acts like genai.Client (client.models..., client.chats...)."""

    def __init__(self, timeout_ms):
        self._timeout = timeout_ms
        self._key = None
        self._client = None
        self._lock = threading.Lock()

    def real(self):
        key = settings.api_key()
        if not key:
            raise NoApiKey()
        with self._lock:
            if self._client is None or key != self._key:
                self._client = _make(key, self._timeout)
                self._key = key
            return self._client

    def __getattr__(self, name):
        return getattr(self.real(), name)


def key_version():
    """Changes whenever the API key changes (so chats can start a fresh connection)."""
    return settings.api_key()[-8:]


# ---- Telling "Google is busy" apart from "this key is wrong" ----

BUSY_WAITS = (2, 4, 8)       # seconds to wait before each retry when Google is busy


def _code(e):
    """The HTTP status code of a Gemini error (503, 429, ...), or None."""
    code = getattr(e, "code", None)
    return code if isinstance(code, int) else None


def is_busy(e):
    """True for temporary problems on Google's side: overloaded (503 and other 5xx),
    too many requests (429) or a request that took too long (timeout)."""
    code = _code(e)
    if code is not None and (code == 429 or code >= 500):
        return True
    if isinstance(e, (TimeoutError, httpx.TimeoutException)):
        return True
    text = str(e).lower()
    return "unavailable" in text or "timed out" in text or "deadline" in text


OFFLINE = "RouSanGPT can't reach Google. Is the internet working? Check the connection and try again."


def is_offline(e):
    """True when this computer cannot reach Google at all (no internet, no DNS, a
    refused connection), not when Google is busy."""
    for err in (e, getattr(e, "__cause__", None), getattr(e, "__context__", None)):
        if isinstance(err, (httpx.ConnectError, ConnectionRefusedError, ConnectionResetError)) \
                or type(err).__name__ in ("ConnectError", "gaierror"):
            return True
        text = str(err or "").lower()
        if any(s in text for s in ("getaddrinfo", "10061", "11001", "name or service not known",
                                   "network is unreachable", "no route to host", "failed to resolve",
                                   "nodename nor servname")):
            return True
    return False


def is_bad_key(e):
    """True when Google says the key itself is wrong (400 "API key not valid", 401, 403)."""
    code = _code(e)
    text = str(e).lower()
    if code in (401, 403):
        return True
    return "api key not valid" in text or "api_key_invalid" in text \
        or "permission_denied" in text or "unauthenticated" in text


def across_models(models, call, start=0, what="Gemini request", on_retry=None):
    """Run call(model) with each model in turn, starting at models[start], until one
    works. Returns (result, index of the model that worked).

    When a model is busy we go straight to the next one. Only when EVERY model failed
    and at least one was busy do we wait (2, then 4, then 8 seconds) and go around
    again. A wrong key stops at once (no other model will accept it either).
    on_retry(round, wait) is called before each wait, for example to tell the user."""
    for round_no, wait in enumerate(BUSY_WAITS + (None,), start=1):
        any_busy, last = False, None
        for i in range(len(models)):
            index = (start + i) % len(models)
            try:
                return call(models[index]), index
            except Exception as e:
                print(f"  ({what}: {models[index]} failed. Details: {e!r})", flush=True)
                if is_bad_key(e):
                    raise
                if is_offline(e):                    # every other model is just as unreachable
                    raise ConnectionError(OFFLINE) from e
                any_busy = any_busy or is_busy(e)
                last = e
        if wait is None or not any_busy:
            raise last
        print(f"  ({what}: every model is busy, retry {round_no} of {len(BUSY_WAITS)} "
              f"in {wait}s)", flush=True)
        if on_retry:
            on_retry(round_no, wait)
        time.sleep(wait)


KEY_OK = "ok"            # the key works
KEY_BUSY = "busy"        # Google was too busy to test it (the key is probably fine)
KEY_BAD = "bad"          # Google says the key is wrong
KEY_ERROR = "error"      # something else went wrong (for example no internet)


def test_key(key):
    """Try a key with one tiny request. Returns (result, message), where result is
    KEY_OK, KEY_BUSY, KEY_BAD or KEY_ERROR. The message is meant for the user; the
    full error is printed to the console."""
    key = (key or "").strip()
    if len(key) < 20:
        return KEY_BAD, "That does not look like a Gemini API key."
    client = _make(key, 15000)
    try:
        _, index = across_models(TEST_MODELS, lambda model: client.models.generate_content(
            model=model, contents="Reply with the single word OK.",
            config=types.GenerateContentConfig(max_output_tokens=5)), what="key test")
        return KEY_OK, f"The key works ({TEST_MODELS[index]})."
    except Exception as e:
        print(f"  (key test failed: {e!r})", flush=True)
        if is_bad_key(e):
            return KEY_BAD, "This API key isn't valid. Please check it and try again."
        if _code(e) == 404:                      # all these models are gone: the key can still be good
            try:
                next(iter(client.models.list()))
                return KEY_OK, "The key works."
            except Exception as e2:
                print(f"  (listing the models failed: {e2!r})", flush=True)
                if is_bad_key(e2):
                    return KEY_BAD, "This API key isn't valid. Please check it and try again."
        if is_busy(e):
            return KEY_BUSY, ("Google's servers are busy right now. Your key was saved but "
                              "couldn't be tested yet. It should work once things calm down.")
        return KEY_ERROR, ("Could not reach Google to test the key. Check your internet "
                           "connection and try again.")
