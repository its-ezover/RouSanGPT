"""A Python function as a tool, in the form that Ollama and Groq read. The same result as in the real library."""
import inspect
import re
import types
import typing

_NAMES = {str: "string", int: "integer", float: "number", bool: "boolean", list: "array", dict: "object"}


def _about(text):
    """{"": the description without its lists of arguments and results, argument: its own description}"""
    out, part, arguments = {"": ""}, "", []
    for line in (text or "").splitlines():
        start = line.lower().strip()
        if start.startswith("args:"):
            part = "args"
        elif start.startswith(("returns:", "yields:", "raises:")):
            part = "_"
        elif part == "":
            out[""] += line.strip() + "\n"
        elif part == "args":
            arguments.append(line.strip())
    last = None
    for line in arguments:
        if ":" in line:
            pieces = re.split(r"(?:\(([^)]*)\)|:)\s*", line, maxsplit=1)
            last, said = pieces[0].strip(), pieces[-1].strip()
            out[last] = said.split(":", 1)[-1].strip() if len(pieces) > 2 and pieces[1] else said
        elif last and line:
            out[last] += " " + line
    return out


def _type(kind):
    if typing.get_origin(kind) in (typing.Union, types.UnionType):
        return ", ".join(dict.fromkeys(_type(a) for a in typing.get_args(kind) if a is not type(None)))
    return _NAMES.get(typing.get_origin(kind) or kind, "string")


class _Tool:
    def __init__(self, data):
        self._data = data

    def model_dump(self, exclude_none=False):
        return self._data


def convert_function_to_tool(function):
    about, hints, properties, required = _about(inspect.getdoc(function)), typing.get_type_hints(function), {}, []
    for name, given in inspect.signature(function).parameters.items():
        kind = hints.get(name, str)
        properties[name] = {"type": _type(kind), "description": about.get(name, "")}
        if type(None) not in typing.get_args(kind):
            required.append(name)
    return _Tool({"type": "function", "function": {"name": function.__name__, "description": inspect.cleandoc(about[""]),
                                                   "parameters": {"type": "object", **({"required": required} if required else {}), "properties": properties}}})
