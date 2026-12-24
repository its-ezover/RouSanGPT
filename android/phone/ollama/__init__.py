"""A small stand-in for the ollama library, for the phone only. Local models don't run on a phone, so only the part that
describes the app's tools is here: Groq gets them in the same form (agent.py, _utils.convert_function_to_tool)."""


class ResponseError(Exception):
    pass


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    raise ResponseError("Local models don't run on a phone.")
