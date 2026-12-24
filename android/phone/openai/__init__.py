"""A small stand-in for the openai library, for the phone only: asking Groq (providers.py).

The real one needs two parts written in Rust that nobody offers for Android. The app asks Groq for three things: its
models, an answer (with tools, or as JSON), and the words of a recording.
"""
import httpx


class _Told:
    """A piece of an answer: its fields as attributes, like in the real library."""

    def __init__(self, data):
        self._data = data

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        value = self._data.get(name)
        return _Told(value) if isinstance(value, dict) else [_Told(v) if isinstance(v, dict) else v for v in value] if isinstance(value, list) else value

    def model_dump(self, exclude_none=False):
        return _without_nothing(self._data) if exclude_none else dict(self._data)


def _without_nothing(value):
    if isinstance(value, dict):
        return {k: _without_nothing(v) for k, v in value.items() if v is not None}
    return [_without_nothing(v) for v in value] if isinstance(value, list) else value


class APIError(Exception):
    pass


class APIStatusError(APIError):
    def __init__(self, response):
        try:
            body = response.json()
        except ValueError:
            body = response.text[:500]
        self.response, self.status_code, self.body = response, response.status_code, body
        super().__init__(f"Error code: {response.status_code} - {body}")


class APIConnectionError(APIError):
    pass


class OpenAI:
    def __init__(self, *, api_key, base_url, timeout=60, max_retries=0):
        self._at = str(base_url).rstrip("/")
        self._http = httpx.Client(timeout=timeout, headers={"Authorization": f"Bearer {api_key}"})
        self.models, self.chat, self.audio = _Models(self), _Chat(self), _Audio(self)

    def _ask(self, method, path, **how):
        try:
            reply = self._http.request(method, self._at + path, **how)
        except httpx.TransportError as e:
            raise APIConnectionError(f"Connection error: {e}") from e
        if reply.status_code >= 400:
            raise APIStatusError(reply)
        return _Told(reply.json())


class _Models:
    def __init__(self, client):
        self._client = client

    def list(self):
        return self._client._ask("GET", "/models")


class _Chat:
    def __init__(self, client):
        self._client, self.completions = client, self

    def create(self, *, model, messages, **more):                 # tools, response_format
        return self._client._ask("POST", "/chat/completions", json={"model": model, "messages": messages, **more})


class _Audio:
    def __init__(self, client):
        self._client, self.transcriptions = client, self

    def create(self, *, model, file, **more):                     # language
        return self._client._ask("POST", "/audio/transcriptions", data={"model": model, **more}, files={"file": file})
