"""A small stand-in for pydantic, for the phone only.

The real pydantic has a core written in Rust, and nobody offers that core for Android. The app uses only a small part
of pydantic: classes with typed fields that are checked, written as JSON, and described as a JSON schema. This file does
that part in plain Python, with the same results (android/tests/test_standins.py compares it with the real one on every
data class of the app). Something that it doesn't know raises an error at once, instead of doing it wrongly.
"""
import collections
import copy
import inspect
import json
import types
import typing

__all__ = ["BaseModel", "ConfigDict", "Field", "ValidationError"]
VERSION = "phone"
_NOTHING = object()                      # no default: the field must be given


class ValidationError(ValueError):
    """What is wrong with the data: errors() gives [{"loc": (...), "msg": ..., "type": ...}]."""

    def __init__(self, title, problems):
        self.title, self._problems = title, problems
        lines = [f"{len(problems)} validation error{'s' if len(problems) != 1 else ''} for {title}"]
        for p in problems:
            lines += [".".join(map(str, p["loc"])), f"  {p['msg']} [type={p['type']}]"]
        super().__init__("\n".join(lines))

    def errors(self):
        return [dict(p) for p in self._problems]


class FieldInfo:
    def __init__(self, default=_NOTHING, default_factory=None, alias=None, description=None, min_length=None, max_length=None):
        self.default, self.default_factory, self.alias = default, default_factory, alias
        self.description, self.min_length, self.max_length = description, min_length, max_length
        self.annotation = None

    def is_required(self):
        return self.default is _NOTHING and self.default_factory is None

    def value(self):
        return self.default_factory() if self.default_factory else copy.deepcopy(self.default)


def Field(default=_NOTHING, *, default_factory=None, alias=None, description=None, min_length=None, max_length=None):
    return FieldInfo(_NOTHING if default is ... else default, default_factory, alias, description, min_length, max_length)


_CONFIG = {"from_attributes", "populate_by_name"}


def ConfigDict(**settings):
    if unknown := set(settings) - _CONFIG:
        raise NotImplementedError(f"The phone's pydantic doesn't know the setting {', '.join(sorted(unknown))} (android/phone/pydantic)")
    return settings


# ---------- checking a value ----------

class _Wrong(Exception):
    def __init__(self, kind, message):
        self.kind, self.message = kind, message


_TRUE, _FALSE = {"1", "true", "t", "yes", "y", "on"}, {"0", "false", "f", "no", "n", "off"}


def _text(value):
    if isinstance(value, str):
        return str(value)
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode()
    raise _Wrong("string_type", "Input should be a valid string")


def _whole(value):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise _Wrong("finite_number", "Input should be a finite number")
        if value != int(value):
            raise _Wrong("int_from_float", "Input should be a valid integer, got a number with a fractional part")
        if abs(value) >= 2 ** 63:
            raise _Wrong("int_parsing_size", "Unable to parse input string as an integer, exceeded maximum size")
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        whole, dot, rest = text.partition(".")
        try:
            return int(whole) if not dot or rest and not rest.strip("0") else int(text)
        except ValueError:
            raise _Wrong("int_parsing", "Input should be a valid integer, unable to parse string as an integer") from None
    raise _Wrong("int_type", "Input should be a valid integer")


def _number(value):
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            raise _Wrong("float_parsing", "Input should be a valid number, unable to parse string as a number") from None
    raise _Wrong("float_type", "Input should be a valid number")


def _yes_no(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.lower() in _TRUE | _FALSE:
        return value.lower() in _TRUE
    raise _Wrong("bool_parsing" if isinstance(value, (str, int)) or isinstance(value, float) and value.is_integer() and abs(value) < 2 ** 63 else "bool_type", "Input should be a valid boolean")


_SIMPLE = {str: _text, int: _whole, float: _number, bool: _yes_no}


def _exactly(kind, value):
    """Is the value already of this type? (A union takes this choice first.)"""
    origin = typing.get_origin(kind)
    if kind is None or kind is type(None):
        return value is None
    if origin is typing.Literal:
        return any(type(value) is type(a) and value == a for a in typing.get_args(kind))
    if origin in (list, dict):
        return isinstance(value, origin)
    return isinstance(kind, type) and (type(value) is kind or kind not in _SIMPLE and isinstance(value, kind))


def _checked(kind, value, at, problems):
    """The value as this type. What is wrong is added to problems, with its place."""
    origin, args = typing.get_origin(kind), typing.get_args(kind)
    try:
        if kind is typing.Any or kind is object:
            return value
        if kind is None or kind is type(None):
            if value is not None:
                raise _Wrong("none_required", "Input should be None")
            return None
        if kind in _SIMPLE:
            return _SIMPLE[kind](value)
        if origin is typing.Literal:
            for allowed in args:
                if type(value) is type(allowed) and value == allowed:
                    return allowed
            shown = [repr(a) for a in args]
            raise _Wrong("literal_error", "Input should be " + (", ".join(shown[:-1]) + " or " + shown[-1] if len(shown) > 1 else shown[0]))
        if kind is list or origin is list:
            if not isinstance(value, (list, tuple, set, frozenset, collections.deque, types.GeneratorType)):
                raise _Wrong("list_type", "Input should be a valid list")
            return [_checked(args[0], v, (*at, i), problems) for i, v in enumerate(value)] if args else list(value)
        if kind is dict or origin is dict:
            if not isinstance(value, collections.abc.Mapping):
                raise _Wrong("dict_type", "Input should be a valid dictionary")
            return {_checked(args[0], k, (*at, k, "[key]"), problems): _checked(args[1], v, (*at, k), problems)
                    for k, v in value.items()} if args else dict(value)
        if origin is typing.Union or origin is types.UnionType:
            for one in args:
                if _exactly(one, value):
                    found = []
                    good = _checked(one, value, at, found)
                    if not found:
                        return good
            every, optional = [], len(args) == 2 and type(None) in args          # "X | None" is only an X that may be missing
            for one in args:
                found = []
                good = _checked(one, value, at if optional else (*at, getattr(one, "__name__", str(one))), found)
                if not found:
                    return good
                every += found
            problems += [p for p in every if p["type"] != "none_required"] or every
            return None
        if isinstance(kind, type) and issubclass(kind, BaseModel):
            return kind._made_from(value, at, problems)
    except _Wrong as e:
        problems.append({"type": e.kind, "loc": tuple(at), "msg": e.message, "input": value})
        return None
    raise NotImplementedError(f"The phone's pydantic doesn't know the type {kind!r} (android/phone/pydantic)")


# ---------- writing ----------

def _plain(value, **how):
    if isinstance(value, BaseModel):
        return value.model_dump(**how)
    if isinstance(value, (list, tuple)):
        return [_plain(v, **how) for v in value]
    if isinstance(value, dict):
        return {k: _plain(v, **how) for k, v in value.items()}
    return value


_NAMES = {str: "string", int: "integer", float: "number", bool: "boolean"}


def _schema(kind, defs):
    origin, args = typing.get_origin(kind), typing.get_args(kind)
    if kind is typing.Any or kind is object:
        return {}
    if kind is None or kind is type(None):
        return {"type": "null"}
    if kind in _NAMES:
        return {"type": _NAMES[kind]}
    if origin is typing.Literal:
        types_ = {type(a) for a in args}
        one = {"const": args[0]} if len(args) == 1 else {"enum": list(args)}
        return {**one, **({"type": _NAMES[types_.pop()]} if len(types_) == 1 else {})}
    if kind is list or origin is list:
        return {"type": "array", "items": _schema(args[0], defs) if args else {}}
    if kind is dict or origin is dict:
        more = _schema(args[1], defs) if args else {}
        return {"type": "object", "additionalProperties": more or True}
    if origin is typing.Union or origin is types.UnionType:
        return {"anyOf": [_schema(a, defs) for a in args]}
    if isinstance(kind, type) and issubclass(kind, BaseModel):
        if kind.__name__ not in defs:
            defs[kind.__name__] = {}                 # first the name: a class may contain itself
            defs[kind.__name__] = kind._own_schema(defs)
        return {"$ref": f"#/$defs/{kind.__name__}"}
    raise NotImplementedError(f"The phone's pydantic can't describe the type {kind!r} (android/phone/pydantic)")


class _Fields:
    """model_fields: asked of the class, like in pydantic."""

    def __get__(self, _, cls):
        return cls._all_fields()


class BaseModel:
    model_config = {}
    model_fields = _Fields()

    def __init_subclass__(cls, **more):
        super().__init_subclass__(**more)
        ConfigDict(**cls.__dict__.get("model_config", {}))
        cls._fields_found = None

    @classmethod
    def _all_fields(cls):
        """{name: FieldInfo}, those of the parent classes first. Looked up at the first use: a class may name a later one."""
        if cls.__dict__.get("_fields_found") is None:
            hints, found = typing.get_type_hints(cls), {}
            for base in reversed(cls.__mro__):
                for name in inspect.get_annotations(base) if base is not object else ():
                    if name.startswith("_") or name == "model_config" or typing.get_origin(hints[name]) is typing.ClassVar:
                        continue
                    given = base.__dict__.get(name, _NOTHING)
                    info = copy.copy(given) if isinstance(given, FieldInfo) else FieldInfo(given)
                    info.annotation = hints[name]
                    found[name] = info
            cls._fields_found = found
        return cls._fields_found

    def __init__(self, /, **data):
        problems = []
        self._take(data, (), problems)
        if problems:
            raise ValidationError(type(self).__name__, problems)

    def _take(self, data, at, problems):
        by_name = self.model_config.get("populate_by_name")
        for name, info in self._all_fields().items():
            outside = info.alias or name
            value = data.get(outside, _NOTHING)
            if value is _NOTHING and by_name:
                value = data.get(name, _NOTHING)
            if value is _NOTHING:
                if info.is_required():
                    problems.append({"type": "missing", "loc": (*at, outside), "msg": "Field required", "input": data})
                else:
                    self.__dict__[name] = info.value()
                continue
            before = len(problems)
            value = _checked(info.annotation, value, (*at, outside), problems)
            if len(problems) == before and isinstance(value, (str, list, dict)):
                what = "characters" if isinstance(value, str) else "items"
                kind = "string" if isinstance(value, str) else "List" if isinstance(value, list) else "Dictionary"
                if info.min_length is not None and len(value) < info.min_length:
                    problems.append({"type": f"{'string_' if kind == 'string' else ''}too_short", "loc": (*at, outside), "input": value,
                                     "msg": f"{kind.capitalize()} should have at least {info.min_length} {what}"})
                if info.max_length is not None and len(value) > info.max_length:
                    problems.append({"type": f"{'string_' if kind == 'string' else ''}too_long", "loc": (*at, outside), "input": value,
                                     "msg": f"{kind.capitalize()} should have at most {info.max_length} {what}"})
            self.__dict__[name] = value

    @classmethod
    def _made_from(cls, value, at, problems):
        if isinstance(value, cls):
            return value
        if not isinstance(value, dict):
            if not cls.model_config.get("from_attributes") or isinstance(value, (str, bytes, int, float, list, tuple, type(None))):
                raise _Wrong("model_type", f"Input should be a valid dictionary or instance of {cls.__name__}")
            value = {info.alias or name: getattr(value, name) for name, info in cls._all_fields().items() if hasattr(value, name)}
        made = cls.__new__(cls)
        made._take(value, at, problems)
        return made

    @classmethod
    def model_validate(cls, value):
        problems = []
        try:
            made = cls._made_from(value, (), problems)
        except _Wrong as e:
            made, problems = None, [{"type": e.kind, "loc": (), "msg": e.message, "input": value}]
        if problems:
            raise ValidationError(cls.__name__, problems)
        return made

    @classmethod
    def model_validate_json(cls, text):
        try:
            value = json.loads(text)
        except (ValueError, TypeError) as e:
            raise ValidationError(cls.__name__, [{"type": "json_invalid", "loc": (), "msg": f"Invalid JSON: {e}", "input": text}]) from None
        return cls.model_validate(value)

    def model_dump(self, *, exclude=None, exclude_defaults=False, exclude_none=False, by_alias=False):
        out, how = {}, {"exclude_defaults": exclude_defaults, "exclude_none": exclude_none, "by_alias": by_alias}
        for name, info in self._all_fields().items():
            value = self.__dict__.get(name)
            if exclude and name in exclude or exclude_none and value is None or \
                    exclude_defaults and not info.is_required() and info.default_factory is None and value == info.default:
                continue
            out[info.alias if by_alias and info.alias else name] = _plain(value, **how)
        return out

    def model_dump_json(self, *, indent=None, **how):
        return json.dumps(self.model_dump(**how), ensure_ascii=False, indent=indent, separators=(",", ": ") if indent else (",", ":"))

    def model_copy(self, *, update=None, deep=False):
        made = type(self).__new__(type(self))
        made.__dict__.update(copy.deepcopy(self.__dict__) if deep else self.__dict__)
        made.__dict__.update(update or {})
        return made

    @classmethod
    def _own_schema(cls, defs):
        properties, required = {}, []
        for name, info in cls._all_fields().items():
            outside = info.alias or name
            one = _schema(info.annotation, defs)
            bare = "$ref" in one or len(one.get("anyOf", ())) == 2 and {"type": "null"} in one["anyOf"] and any("$ref" in x for x in one["anyOf"])
            title = {} if bare else {"title": outside.replace("_", " ").title()}
            if info.is_required():
                required.append(outside)
            elif info.default_factory is None:
                one = {**one, "default": _plain(info.default)}
            if info.description is not None:
                one = {**one, "description": info.description}
            for limit, short in ((info.min_length, "min"), (info.max_length, "max")):
                if limit is not None:
                    one[short + ("Items" if one.get("type") == "array" else "Length")] = limit
            properties[outside] = {**one, **title}
        about = inspect.cleandoc(cls.__doc__) if cls.__dict__.get("__doc__") else ""
        return {**({"description": about} if about else {}), "properties": properties, **({"required": required} if required else {}),
                "title": cls.__name__, "type": "object"}

    @classmethod
    def model_json_schema(cls):
        defs = {}
        own = cls._own_schema(defs)
        return {**({"$defs": defs} if defs else {}), **own}

    def __eq__(self, other):
        return type(self) is type(other) and self.__dict__ == other.__dict__

    __hash__ = None

    def __repr__(self):
        return f"{type(self).__name__}({', '.join(f'{k}={v!r}' for k, v in self.__dict__.items())})"
