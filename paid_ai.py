"""ChatGPT (OpenAI) and Claude: optional PAID AIs with the student's own key.

They answer only when the student picks them at the top of the window. They are never a
silent backup, so nothing is charged by surprise. Keys are kept in .env, like Groq's."""
import json
import os

import cancel
import providers
import settings

PAID = {
    "openai": {"label": "ChatGPT", "env": "OPENAI_API_KEY", "models": ["gpt-6-luna", "gpt-6.2-sol"],
               "key_url": "https://platform.openai.com/api-keys"},
    "claude": {"label": "Claude", "env": "ANTHROPIC_API_KEY", "models": ["claude-haiku-5-5", "claude-sonnet-5-6"],
               "key_url": "https://platform.claude.com/settings/keys"},
}                                          # the first model of each is the cheap one, and the default
MOST_TOKENS = 8000                         # of one answer
ROUNDS = 6                                 # of tool use


def key(who):
    providers._load_env()
    return (os.getenv(PAID[who]["env"]) or "").strip()


def save_key(who, value):
    """Keep the key in DATA_DIR/.env (an empty value removes it)."""
    name, value, file = PAID[who]["env"], str(value or "").strip(), providers.ENV_FILE
    try:
        lines = [ln for ln in file.read_text(encoding="utf-8").splitlines() if not ln.startswith(name + "=")]
    except OSError:
        lines = []
    if value:
        lines.append(f"{name}={value}")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("".join(ln + "\n" for ln in lines), encoding="utf-8")
    try:
        os.chmod(file, 0o600)
    except OSError:
        pass
    if value:
        os.environ[name] = value
    else:
        os.environ.pop(name, None)


def model(who):
    chosen = settings.get(who + "_model")
    return chosen if chosen in PAID[who]["models"] else PAID[who]["models"][0]


def trouble(who, error):
    """Why it did not answer, in words for a student."""
    name, code, text = PAID[who]["label"], getattr(error, "status_code", None), str(error)
    if code in (401, 403):
        return f"{name} did not accept the key. Check it in Settings."
    if "credit balance" in text or "insufficient_quota" in text:
        return f"The {name} account has no credit. Add credit on its website, or choose Gemini at the top."
    if code == 429:
        return f"{name} says: too many requests. Wait a minute and try again."
    return f"{name} did not answer: {text[:160]}"


def _openai(system, history, functions, run):
    from openai import OpenAI
    client = OpenAI(api_key=key("openai"), timeout=120, max_retries=1)
    # (the Responses API: its new models refuse tools on the older chat connection)
    ask = {"model": model("openai"), "instructions": system, "input": history, "max_output_tokens": MOST_TOKENS}
    if functions:
        ask["tools"] = [{"type": "function", "name": f["name"], "description": f.get("description", ""),
                         "parameters": f.get("parameters") or {"type": "object", "properties": {}}, "strict": False}
                        for f in functions]
    for _ in range(ROUNDS):
        cancel.check()
        reply = client.responses.create(**ask)
        calls = [item for item in reply.output if item.type == "function_call"]
        if not calls:
            return reply.output_text
        ask["input"] = [{"type": "function_call_output", "call_id": c.call_id, "output": run(c.name, c.arguments)} for c in calls]
        ask["previous_response_id"] = reply.id
    return ""


def _claude(system, history, functions, run):
    import anthropic
    client = anthropic.Anthropic(api_key=key("claude"), timeout=120, max_retries=1)
    messages = list(history)
    while messages and messages[0]["role"] != "user":
        del messages[0]
    ask = {"model": model("claude"), "max_tokens": MOST_TOKENS, "system": system}
    if functions:
        ask["tools"] = [{"name": f["name"], "description": f.get("description", ""),
                         "input_schema": f.get("parameters") or {"type": "object", "properties": {}}} for f in functions]
    for _ in range(ROUNDS):
        cancel.check()
        reply = client.messages.create(messages=messages, **ask)
        if reply.stop_reason != "tool_use":
            return "".join(b.text for b in reply.content if b.type == "text")
        messages += [{"role": "assistant", "content": reply.content},
                     {"role": "user", "content": [{"type": "tool_result", "tool_use_id": b.id, "content": run(b.name, json.dumps(b.input))}
                                                  for b in reply.content if b.type == "tool_use"]}]
    return ""


def ask(who, system, history, functions, run):
    """The answer's text. history: [{"role": "user"|"assistant", "content": text}], the question last.
    functions: [{"name", "description", "parameters"}]; run(name, arguments as JSON) -> the result as text."""
    if not key(who):
        raise RuntimeError(f"Add your {PAID[who]['label']} key in Settings first.")
    try:
        text = (_openai if who == "openai" else _claude)(system, [m for m in history if m["content"]], functions, run)
    except cancel.Cancelled:
        raise
    except Exception as e:
        raise RuntimeError(trouble(who, e)) from e
    if not (text or "").strip():
        raise RuntimeError(f"{PAID[who]['label']} sent back no answer. Please try again.")
    return text
