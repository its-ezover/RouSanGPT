"""The data classes of google-genai that the app uses, and how they are written in a request (see __init__.py)."""
import base64
import inspect
import types as _types
import typing
from typing import Any, Literal

from pydantic import BaseModel


class Blob(BaseModel):
    data: Any = None
    mime_type: str | None = None


class FunctionCall(BaseModel):
    id: str | None = None
    name: str | None = None
    args: dict | None = None


class FunctionResponse(BaseModel):
    id: str | None = None
    name: str | None = None
    response: dict | None = None


class Part(BaseModel):
    text: str | None = None
    thought: bool | None = None
    thought_signature: Any = None
    inline_data: Blob | None = None
    function_call: FunctionCall | None = None
    function_response: FunctionResponse | None = None

    @classmethod
    def from_bytes(cls, *, data, mime_type):
        return cls(inline_data=Blob(data=data, mime_type=mime_type))

    @classmethod
    def from_text(cls, *, text):
        return cls(text=text)

    @classmethod
    def read(cls, d):
        call, answer, blob, sign = d.get("functionCall"), d.get("functionResponse"), d.get("inlineData"), d.get("thoughtSignature")
        return cls(text=d.get("text"), thought=d.get("thought"), thought_signature=_bytes(sign) if sign else None,
                   inline_data=Blob(data=_bytes(blob.get("data", "")), mime_type=blob.get("mimeType")) if blob else None,
                   function_call=FunctionCall(id=call.get("id"), name=call.get("name"), args=call.get("args")) if call else None,
                   function_response=FunctionResponse(id=answer.get("id"), name=answer.get("name"), response=answer.get("response")) if answer else None)

    def written(self):
        out = {}
        if self.text is not None:
            out["text"] = self.text
        if self.thought is not None:
            out["thought"] = self.thought
        if self.thought_signature is not None:
            out["thoughtSignature"] = _letters(self.thought_signature)
        if self.inline_data:
            out["inlineData"] = {"data": _letters(self.inline_data.data), "mime_type": self.inline_data.mime_type}
        if self.function_call:
            out["functionCall"] = self.function_call.model_dump(exclude_none=True)
        if self.function_response:
            out["functionResponse"] = self.function_response.model_dump(exclude_none=True)
        return out


def _bytes(text):
    text = text.replace("-", "+").replace("_", "/")
    return base64.b64decode(text + "=" * (-len(text) % 4))


def _letters(data):
    return base64.urlsafe_b64encode(data).decode()


class Content(BaseModel):
    role: str | None = None
    parts: list[Part] | None = None

    def written(self):
        return {"parts": [p.written() for p in self.parts or []], **({"role": self.role} if self.role else {})}


class Candidate(BaseModel):
    content: Content | None = None
    finish_reason: str | None = None


class GenerateContentResponse(BaseModel):
    candidates: list[Candidate] | None = None
    automatic_function_calling_history: list[Content] | None = None
    prompt_feedback: Any = None
    usage_metadata: Any = None

    @classmethod
    def read(cls, d):
        found = []
        for one in d.get("candidates") or []:
            said = one.get("content")
            found.append(Candidate(finish_reason=one.get("finishReason"), content=Content(
                role=said.get("role"), parts=[Part.read(p) for p in said["parts"]] if said.get("parts") is not None else None) if said else None))
        return cls(candidates=found or None, prompt_feedback=d.get("promptFeedback"), usage_metadata=d.get("usageMetadata"))

    @property
    def parts(self):
        content = self.candidates[0].content if self.candidates else None
        return content.parts if content else None

    @property
    def text(self):
        said = [p.text for p in self.parts or [] if isinstance(p.text, str) and not p.thought]
        return "".join(said) if said else None

    @property
    def function_calls(self):
        return [p.function_call for p in self.parts or [] if p.function_call] or None


class Model(BaseModel):
    name: str | None = None
    display_name: str | None = None
    supported_actions: list[str] | None = None

    @classmethod
    def read(cls, d):
        return cls(name=d.get("name"), display_name=d.get("displayName"), supported_actions=d.get("supportedGenerationMethods"))


class HttpRetryOptions(BaseModel):
    attempts: int | None = None


class HttpOptions(BaseModel):
    timeout: int | None = None
    base_url: str | None = None
    api_version: str | None = None
    retry_options: HttpRetryOptions | None = None                 # (one attempt: the app has its own way to try again)


class AutomaticFunctionCallingConfig(BaseModel):
    disable: bool | None = None
    maximum_remote_calls: int | None = None


class Schema(BaseModel):
    type: str | None = None
    description: str | None = None
    enum: list[str] | None = None
    items: Any = None
    properties: dict | None = None
    required: list[str] | None = None

    def written(self):
        out = self.model_dump(exclude_none=True)
        if self.items:
            out["items"] = self.items.written()
        if self.properties:
            out["properties"] = {k: v.written() for k, v in self.properties.items()}
        return out


class FunctionDeclaration(BaseModel):
    name: str | None = None
    description: str | None = None
    parameters: Schema | None = None
    parameters_json_schema: Any = None
    response_json_schema: Any = None

    @classmethod
    def from_callable(cls, *, callable, client=None):
        """A Python function as a tool: its name, its description, and the types of what it takes and gives."""
        hints, properties, required = typing.get_type_hints(callable), {}, []
        for name, given in inspect.signature(callable).parameters.items():
            properties[name] = _json_type(hints.get(name, Any), callable.__name__)
            if given.default is not inspect.Parameter.empty:
                properties[name]["default"] = given.default
            else:
                required.append(name)
        made = cls(name=callable.__name__, description=inspect.cleandoc(callable.__doc__ or ""))
        if properties:
            made.parameters_json_schema = {"type": "object", "properties": properties, "required": required}
            if "return" in hints:
                made.response_json_schema = _json_type(hints["return"], callable.__name__)
        return made

    def written(self):
        return {"name": self.name, "description": self.description, **({"parameters": self.parameters.written()} if self.parameters else {}),
                **{k: v for k in ("parameters_json_schema", "response_json_schema") if (v := getattr(self, k)) is not None}}


_JSON = {str: "string", int: "integer", float: "number", bool: "boolean"}


def _json_type(kind, where):
    origin, args = typing.get_origin(kind), typing.get_args(kind)
    if kind in _JSON:
        return {"type": _JSON[kind]}
    if kind is Any:
        return {}
    if origin is list or kind is list:
        return {"type": "array", "items": _json_type(args[0], where) if args else {}}
    if origin is dict or kind is dict:
        return {"type": "object", "additionalProperties": _json_type(args[1], where) or True if args else True}
    if origin is Literal:
        return {"type": "string", **({"enum": list(args)} if len(args) > 1 else {"const": args[0]})}
    if origin in (typing.Union, _types.UnionType):
        return {"anyOf": [{"type": "null"} if a is type(None) else _json_type(a, where) for a in args]}
    raise ValueError(f"The phone can't describe the type {kind!r} of the tool {where} (android/phone/google/genai/types.py)")


class Tool(BaseModel):
    function_declarations: list[FunctionDeclaration] | None = None


class GenerateContentConfig(BaseModel):
    system_instruction: str | None = None
    tools: list[Any] | None = None                                # Python functions, or Tool
    response_mime_type: str | None = None
    response_schema: Any = None                                   # a pydantic class
    max_output_tokens: int | None = None
    temperature: float | None = None
    automatic_function_calling: AutomaticFunctionCallingConfig | None = None

    def functions(self):
        return {f.__name__: f for f in self.tools or [] if callable(f) and not isinstance(f, Tool)}


# ---------- a request ----------

def as_content(message):
    """What the student or the app says, as one message."""
    if isinstance(message, Content):
        return message
    pieces = message if isinstance(message, (list, tuple)) else [message]
    return Content(role="user", parts=[p if isinstance(p, Part) else Part(text=p) for p in pieces])


def _contents(given):
    if isinstance(given, (list, tuple)) and any(isinstance(x, Content) for x in given):
        return [as_content(x) for x in given]
    return [as_content(given)]


def _form(schema, defs):
    """A JSON schema as Gemini's own kind of schema."""
    if "$ref" in schema:
        return _form({**defs[schema["$ref"].rpartition("/")[2]], **{k: v for k, v in schema.items() if k != "$ref"}}, defs)
    schema = dict(schema)
    if "anyOf" in schema:
        some = [s for s in schema.pop("anyOf") if s.get("type") != "null"]
        if len(some) != 1:
            raise ValueError("The phone can't describe a form with a choice between types (android/phone/google/genai/types.py)")
        return {**_form({**some[0], **{k: v for k, v in schema.items() if k != "title" or "title" not in some[0] and "$ref" not in some[0]}}, defs), "nullable": True}
    out = {k: v for k, v in schema.items() if k in ("title", "description", "enum", "required", "minItems", "maxItems") or k == "default" and v is not None}
    if "const" in schema:
        out["enum"] = [schema["const"]]
    out["type"] = schema["type"].upper()
    if "items" in schema:
        out["items"] = _form(schema["items"], defs)
    if "properties" in schema:
        out["properties"] = {k: _form(v, defs) for k, v in schema["properties"].items()}
        if len(out["properties"]) > 1:
            out["property_ordering"] = list(out["properties"])
    return out


def request(contents, config):
    body = {"contents": [c.written() for c in _contents(contents)]}
    if config is None:
        return body
    how = {}
    if config.max_output_tokens is not None:
        how["maxOutputTokens"] = config.max_output_tokens
    if config.temperature is not None:
        how["temperature"] = config.temperature
    if config.response_mime_type is not None:
        how["responseMimeType"] = config.response_mime_type
    if config.response_schema is not None:
        schema = config.response_schema.model_json_schema()
        how["responseSchema"] = _form({k: v for k, v in schema.items() if k != "$defs"}, schema.get("$defs", {}))
    body["generationConfig"] = how
    if config.system_instruction is not None:
        body["systemInstruction"] = {"parts": [{"text": config.system_instruction}], "role": "user"}
    if config.tools:
        described = []
        for tool in config.tools:
            described += [d.written() for d in tool.function_declarations or []] if isinstance(tool, Tool) else [FunctionDeclaration.from_callable(callable=tool).written()]
        body["tools"] = [{"functionDeclarations": described}]
    return body
