"""The requests of google-genai: one question, a live answer, the list of the models (see __init__.py)."""
import json
import os

import httpx

from . import errors, types

ADDRESS, VERSION = "https://generativelanguage.googleapis.com", "v1"


class Models:
    def __init__(self, key, options):
        options = options or types.HttpOptions()
        self._seconds = options.timeout / 1000 if options.timeout else None
        self._at = (options.base_url or os.environ.get("GOOGLE_GEMINI_BASE_URL") or ADDRESS).rstrip("/") + f"/{options.api_version or VERSION}/"
        self._http = httpx.Client(timeout=self._seconds, follow_redirects=True, headers={
            "x-goog-api-key": key, "Content-Type": "application/json", "User-Agent": "RouSanGPT-Android",
            **({"X-Server-Timeout": str(-int(-self._seconds // 1))} if self._seconds else {})})

    def _ask(self, method, path, body=None, params=None):
        # (as bytes, not json=: the letters stay as they are, and a lone surrogate from the AI can't stop a request)
        data = json.dumps(body, ensure_ascii=False).encode("utf-8", "replace") if body is not None else None
        reply = self._http.request(method, self._at + path, content=data, params=params)
        errors.check(reply)
        return reply.json() if reply.content else {}

    def generate_content(self, *, model, contents, config=None):
        return types.GenerateContentResponse.read(self._ask("POST", f"{_name(model)}:generateContent", types.request(contents, config)))

    def generate_content_stream(self, *, model, contents, config=None):
        data = json.dumps(types.request(contents, config), ensure_ascii=False).encode("utf-8", "replace")
        with self._http.stream("POST", self._at + f"{_name(model)}:streamGenerateContent", params={"alt": "sse"}, content=data) as reply:
            if reply.status_code >= 400:
                reply.read()
            errors.check(reply)
            piece = []
            for line in reply.iter_lines():                       # "data: {...}", then an empty line
                if line.startswith("data:"):
                    piece.append(line[5:].strip())
                elif not line.strip() and piece:
                    yield types.GenerateContentResponse.read(errors.whole(json.loads("\n".join(piece)), reply))
                    piece = []
            if piece:
                yield types.GenerateContentResponse.read(errors.whole(json.loads("\n".join(piece)), reply))

    def list(self, *, config=None):
        page = None
        while True:
            found = self._ask("GET", "models", params={"pageToken": page} if page else None)
            for one in found.get("models", []):
                yield types.Model.read(one)
            page = found.get("nextPageToken")
            if not page:
                return


def _name(model):
    return model if model.startswith(("models/", "tunedModels/")) else f"models/{model}"
