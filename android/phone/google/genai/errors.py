"""The errors of google-genai, with the same names, codes and texts (see __init__.py)."""


class APIError(Exception):
    def __init__(self, code, details, response=None):
        inner = details.get("error", details) if isinstance(details, dict) else {}
        self.code, self.status, self.message = inner.get("code", code), inner.get("status"), inner.get("message")
        self.details, self.response = details, response
        super().__init__(f"{self.code} {self.status}. {details}")


class ClientError(APIError):
    pass


class ServerError(APIError):
    pass


def _of(code, details, response):
    return (ServerError if code >= 500 else ClientError if code >= 400 else APIError)(code, details, response)


def check(response):
    """Raise what Google says, if it says that something is wrong."""
    if response.status_code < 400:
        return
    try:
        details = response.json()
        if isinstance(details, list):                             # a live answer packs its error into a list
            details = details[0]
    except (ValueError, IndexError):
        details = {"message": response.text[:500], "status": response.reason_phrase}
    raise _of(response.status_code, details, response)


def whole(piece, response):
    """A piece of a live answer; an error can also come in the middle of one."""
    if "error" in piece:
        raise _of(int(piece["error"].get("code") or 500), piece, response)
    return piece
