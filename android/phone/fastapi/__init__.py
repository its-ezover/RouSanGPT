"""A small stand-in for FastAPI, for the phone only.

FastAPI needs pydantic's Rust core, which nobody offers for Android. Starlette, the web framework below FastAPI, is
plain Python and runs on the phone. This file adds the part of FastAPI that server.py uses: routes as decorated
functions, whose parameters come from the address, the query, the JSON body or an uploaded form. What it doesn't know
raises an error when the app starts, not in the middle of an answer.
"""
import inspect
import json
import re
import typing

import pydantic
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

__all__ = ["FastAPI", "File", "Form", "HTTPException", "Request", "UploadFile"]
_MUST = object()


class _FromForm:
    def __init__(self, default):
        self.default = _MUST if default is ... else default


def File(default=...):
    return _FromForm(default)


def Form(default=...):
    return _FromForm(default)


def _plain(value):
    """What a route returns, as JSON can hold it."""
    if isinstance(value, pydantic.BaseModel):
        return _plain(value.model_dump(by_alias=True))
    if isinstance(value, dict):
        return {k if isinstance(k, (str, int, float, bool, type(None))) else str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_plain(v) for v in value]
    return value if isinstance(value, (str, int, float, bool, type(None))) else str(value)


class _Wrong(Exception):
    def __init__(self, problems):
        self.problems = problems


def _checked(kind, value, at):
    problems = []
    out = pydantic._checked(kind, value, at, problems)
    if problems:
        raise _Wrong(problems)
    return out


def _is_form(kind):
    return isinstance(kind, type) and issubclass(kind, pydantic.BaseModel)


def _endpoint(function, path):
    hints, takes = typing.get_type_hints(function), []            # [(name, where it comes from, type, default)]
    in_path = set(re.findall(r"{(\w+)}", path))
    for name, given in inspect.signature(function).parameters.items():
        kind, default = hints.get(name, str), _MUST if given.default is inspect.Parameter.empty else given.default
        if kind is Request:
            takes.append((name, "request", None, None))
        elif isinstance(default, _FromForm):
            takes.append((name, "form", kind, default.default))
        elif name in in_path:
            takes.append((name, "path", kind, _MUST))
        elif _is_form(kind):
            takes.append((name, "body", kind, default))
        else:
            takes.append((name, "query", kind, default))
    if left := in_path - {name for name, *_ in takes}:
        raise TypeError(f"{function.__name__} doesn't take {left} of {path}")
    form = any(where == "form" for _, where, _, _ in takes)

    async def run(request):
        given, wrong = {}, []
        uploaded = await request.form() if form else None
        for name, where, kind, default in takes:
            try:
                if where == "request":
                    given[name] = request
                elif where == "body":
                    try:
                        body = await request.body()
                        if re.match(r"application/([\w.-]+\+)?json\b", request.headers.get("content-type", "")):
                            body = json.loads(body)
                    except ValueError:
                        raise _Wrong([{"type": "json_invalid", "loc": ("body",), "msg": "JSON decode error"}]) from None
                    try:
                        given[name] = kind.model_validate(body)
                    except pydantic.ValidationError as e:
                        raise _Wrong([{**p, "loc": ("body", *p["loc"]), "type": "model_attributes_type" if not p["loc"] else p["type"]} for p in e.errors()]) from None
                else:
                    source = uploaded if where == "form" else request.path_params if where == "path" else request.query_params
                    at = ("body" if where == "form" else where, name)
                    if typing.get_origin(kind) is list:
                        given[name] = source.getlist(name)
                        if not given[name] and default is _MUST:
                            raise _Wrong([{"type": "missing", "loc": at, "msg": "Field required"}])
                    elif name not in source:
                        if default is _MUST:
                            raise _Wrong([{"type": "missing", "loc": at, "msg": "Field required"}])
                        given[name] = default
                    elif kind is UploadFile:
                        if not isinstance(source[name], UploadFile):
                            raise _Wrong([{"type": "value_error", "loc": at, "msg": "Expected UploadFile"}])
                        given[name] = source[name]
                    else:
                        given[name] = _checked(kind, source[name], at)
            except _Wrong as e:
                wrong += e.problems
        if wrong:
            return JSONResponse({"detail": _plain([{k: v for k, v in p.items() if k != "input"} for p in wrong])}, status_code=422)
        answer = await function(**given) if inspect.iscoroutinefunction(function) else await run_in_threadpool(function, **given)
        return answer if isinstance(answer, Response) else JSONResponse(_plain(answer))
    run.__name__ = function.__name__
    return run


async def _http_error(request, error):
    return JSONResponse({"detail": error.detail}, status_code=error.status_code, headers=getattr(error, "headers", None))


class FastAPI(Starlette):
    def __init__(self, title="", **more):
        super().__init__(exception_handlers={HTTPException: _http_error}, **more)
        self.title = title

    def _method(self, method, path):
        def add(function):
            self.router.add_route(path, _endpoint(function, path), methods=[method])
            return function
        return add

    def get(self, path):
        return self._method("GET", path)

    def post(self, path):
        return self._method("POST", path)

    def patch(self, path):
        return self._method("PATCH", path)

    def delete(self, path):
        return self._method("DELETE", path)

    def middleware(self, kind):
        def add(function):
            self.add_middleware(BaseHTTPMiddleware, dispatch=function)
            return function
        return add
