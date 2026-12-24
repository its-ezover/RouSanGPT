"""A chat of google-genai: it keeps what was said, and lets the AI use the app's tools (see __init__.py)."""
from . import types

MOST_CALLS = 10                     # requests for one message, tool calls included: the same as in the real library


def _good(content):
    return bool(content and content.parts and all(p != types.Part() for p in content.parts))


def _curated(history):
    """The history without the turns that Gemini left empty: only these are sent again."""
    out, i = [], 0
    while i < len(history):
        if history[i].role == "user":
            out.append(history[i])
            i += 1
            continue
        if history[i].role != "model":
            raise ValueError(f"Role must be user or model, but got {history[i].role}")
        said = []
        while i < len(history) and history[i].role == "model":
            said.append(history[i])
            i += 1
        if all(_good(c) for c in said):
            out += said
        elif out:
            out.pop()
    return out


def _numbers(value):
    """3.0 is 3: JSON doesn't know the difference, a tool does."""
    if isinstance(value, dict):
        return {k: _numbers(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_numbers(v) for v in value]
    return int(value) if isinstance(value, float) and value.is_integer() else value


def _run(content, functions):
    """What the tools say that Gemini has called in this message, as the parts of the next one."""
    out = []
    for part in (content.parts if content else None) or []:
        call = part.function_call
        if not call or call.name is None or call.args is None:
            continue
        try:
            known = types.inspect.signature(functions[call.name]).parameters
            said = {"result": functions[call.name](**{k: v for k, v in _numbers(call.args).items() if k in known})}
        except Exception as e:
            if call.name not in functions:
                raise
            said = {"error": str(e)}
        out.append(types.Part(function_response=types.FunctionResponse(id=call.id, name=call.name, response=said)))
    return out


class Chat:
    def __init__(self, *, modules, model, config=None, history=()):
        self._modules, self._model, self._config = modules, model, config
        self._all, self._sent = list(history), _curated(list(history))

    def get_history(self, curated=False):
        return self._sent if curated else self._all

    def _record(self, asked, said, good):
        turn = [asked, *(said or [types.Content(role="model", parts=[])])]
        self._all += turn
        if good:
            self._sent += turn

    def _start(self, message, config):
        config = config or self._config
        off = config and config.automatic_function_calling and config.automatic_function_calling.disable
        functions = {} if off or not config else config.functions()
        asked = types.as_content(message)
        return config, functions, asked, [*self._sent, asked]

    def send_message(self, message, config=None):
        config, functions, asked, talk = self._start(message, config)
        for turn in range(1, MOST_CALLS + 1):
            reply = self._modules.generate_content(model=self._model, contents=talk, config=config)
            said = reply.candidates[0].content if reply.candidates else None
            answers = _run(said, functions) if functions and turn < MOST_CALLS else []
            if not answers:
                break
            after = types.Content(role="user", parts=answers)
            talk += [said, after]
            self._record(asked, [said], _good(said))
            asked = after
        self._record(asked, [said] if said else [], _good(said))
        return reply

    def send_message_stream(self, message, config=None):
        config, functions, asked, talk = self._start(message, config)
        for turn in range(1, MOST_CALLS + 1):
            said, answers, good, ended = [], [], True, False
            for piece in self._modules.generate_content_stream(model=self._model, contents=talk, config=config):
                one = piece.candidates[0] if piece.candidates else None
                good = good and _good(one.content if one else None)
                if functions and turn < MOST_CALLS and one:
                    answers += _run(one.content, functions)
                if one and one.content:
                    said.append(one.content)
                ended = ended or bool(one and one.finish_reason)
                yield piece
            if not answers:
                break
            after = types.Content(role="user", parts=answers)
            talk += [*said, after]
            self._record(asked, said, good and ended)
            asked = after
        self._record(asked, said, good and ended)


class Chats:
    def __init__(self, modules):
        self._modules = modules

    def create(self, *, model, config=None, history=None):
        return Chat(modules=self._modules, model=model, config=config, history=history or [])
