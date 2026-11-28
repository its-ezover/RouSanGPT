"""Checks of the phone app's brain, with a fake Gemini (no internet needed).
    python tests/test_mobile.py
"""
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import materials     # noqa: E402

# a tiny course_materials.db, so the test does not depend on the real one
_tmp = Path(tempfile.mkdtemp()) / "course_materials.db"
_con = sqlite3.connect(_tmp)
_con.executescript("""
    CREATE TABLE pieces (id INTEGER PRIMARY KEY, source TEXT, location TEXT, grp TEXT, text TEXT);
    CREATE VIRTUAL TABLE pieces_fts USING fts5(text, content='pieces', content_rowid='id');
""")
_con.executemany("INSERT INTO pieces (source, location, grp, text) VALUES (?, ?, ?, ?)", [
    ("Chapter_3.pptx", "slide 83", "slides", "TCP 3-way handshake: SYN, SYNACK, ACK"),
    ("Chapter_3.pptx", "slide 90", "slides", "TCP congestion control: slow start, AIMD"),
    ("Ch03-Classical.pptx", "slide 27", "slides", "Playfair cipher uses a 5x5 matrix of letters"),
    ("HW3.pdf", "page 1", "homework", "Q1. Draw the TCP handshake for a connection"),
    ("Kurose.pdf", "page 278", "other", "the TCP three-way handshake is explored in homework"),
])
_con.execute("INSERT INTO pieces_fts (rowid, text) SELECT id, text FROM pieces")
_con.commit(); _con.close()
materials.DB_FILE = _tmp

import gemini_rest   # noqa: E402
import mobile_agent  # noqa: E402

# 0. searching the materials, with FTS5 and with the Python fallback
for use_fts in (True, False):
    materials._con, materials._fallback = None, None
    materials._open()
    materials._fts = materials._fts and use_fts
    found = materials.search("what is the TCP handshake?")
    labels = [f[0] for f in found]
    print("fts" if materials._fts else "python", "->", [(f[1], f[2]) for f in found])
    assert found[0][1:3] == ("Chapter_3.pptx", "slide 83"), found
    assert "HOMEWORK QUESTIONS" in labels and "BOOK/OTHER" in labels
    assert materials.search("Playfair")[0][2] == "slide 27"
    assert materials.search("the and of") == [] and materials.search('"AND" NEAR(') == []
assert materials.count() == 5
assert materials.search_course_materials("zzzz")["excerpts"] == []

# 1. every tool turns into a declaration that is plain JSON
decls = mobile_agent.DECLARATIONS
json.dumps(decls)
names = [d["name"] for d in decls]
assert len(names) == len(set(names)), "two tools with one name"
print(len(decls), "tools:", ", ".join(names))
assert "subnet_info" in names and "create_quiz" in names and "create_video" not in names
assert "search_course_materials" in names
mr = next(d for d in decls if d["name"] == "miller_rabin_test")
assert mr["parameters"]["properties"]["bases"] == {"type": "ARRAY", "items": {"type": "STRING"}}

# 2. a fake Gemini: first asks for a tool, then answers with text
sent = []
def fake_post(model, body, key, timeout=60):
    sent.append((model, json.loads(json.dumps(body))))
    if len(sent) == 1:
        raise gemini_rest.GeminiError("HTTP 503: overloaded", code=503)   # first model busy
    last = body["contents"][-1]
    if "functionResponse" in last["parts"][0]:
        result = last["parts"][0]["functionResponse"]["response"]
        return {"candidates": [{"content": {"role": "model", "parts": [
            {"text": f"The network has {result['usable_hosts']} usable hosts."}]}}]}
    return {"candidates": [{"content": {"role": "model", "parts": [
        {"functionCall": {"name": "subnet_info", "args": {"cidr": "192.168.1.0/26"}, "id": "c1"},
         "thoughtSignature": "abc"}]}}]}
gemini_rest.post = fake_post

s = mobile_agent.Session("x" * 39)
text, tools, model = s.ask("how many hosts in 192.168.1.0/26?")
print("answer:", text, "| tools:", tools, "| model:", model)
assert tools == ["subnet_info"] and "62" in text
assert model == gemini_rest.MODELS[1], "should switch after the busy model"
assert sent[-1][0] == gemini_rest.MODELS[1], "should stay on the model that worked"
fr = sent[-1][1]["contents"][-1]["parts"][0]["functionResponse"]
assert fr["id"] == "c1"
assert sent[-1][1]["contents"][1]["parts"][0]["thoughtSignature"] == "abc"

# 2b. the question was sent with the excerpts; older questions lose theirs
first_question = sent[-1][1]["contents"][0]["parts"][0]["text"]
assert first_question.startswith("Course material excerpts:") and "No course material matched" in first_question
assert "Chapter_3" in mobile_agent.Session._prompt("TCP handshake", "")
s.contents.append({"role": "user", "parts": [{"text": "Student message: next"}]})
trimmed = s._trimmed()
assert trimmed[0]["parts"][0]["text"].startswith("Student message: how many hosts")
assert s.contents[0]["parts"][0]["text"].startswith("Course material")   # saved copy unchanged
s.contents.pop()

# 3. a wrong key gives a clear message and the question is forgotten
def bad_key(model, body, key, timeout=60):
    raise gemini_rest.GeminiError("HTTP 400: API key not valid", code=400)
gemini_rest.post = bad_key
before = len(s.contents)
try:
    s.ask("hi"); raise SystemExit("should have failed")
except RuntimeError as e:
    print("bad key message:", e)
    assert "not valid" in str(e)
assert len(s.contents) == before

# 4. tool arguments with the wrong type still work
print(gemini_rest.run_tool(mobile_agent.TOOL_MAP["caesar_cipher"],
                           {"text": "meet me", "shift": 3.0})["result"])
print(gemini_rest.run_tool(mobile_agent.TOOL_MAP["modular_inverse"], {"a": 3, "n": 26}))


# 5. the chat history
import time  # noqa: E402
import chat_store  # noqa: E402
hist = chat_store.ChatStore(Path(tempfile.mkdtemp()) / "chats.db")
a = hist.save(None, chat_store.make_title("what is the TCP three-way handshake and why is it needed?"),
              [{"text": "hi", "mine": True, "footer": ""}], [{"role": "user", "parts": [{"text": "hi"}]}], 2)
time.sleep(0.01)
b = hist.save(None, "Playfair", [], [])
assert [c["id"] for c in hist.list()] == [b, a], "newest first"
time.sleep(0.01)
hist.save(a, "TCP", [{"text": "hi", "mine": True}, {"text": "hello", "mine": False}], [])
assert hist.list()[0]["id"] == a, "a chat moves to the top when it changes"
assert hist.load(a)["title"] == "TCP" and len(hist.load(a)["shown"]) == 2
assert chat_store.make_title("x" * 100).endswith("…") and len(chat_store.make_title("x" * 100)) == 40
hist.rename(b, "Ciphers"); assert hist.load(b)["title"] == "Ciphers"
hist.delete(b); assert hist.load(b) is None and len(hist.list()) == 1
hist.delete_all(); assert hist.list() == []
assert chat_store.when(time.time()).startswith("Today") and chat_store.when(time.time() - 86400) == "Yesterday"
print("chat history OK")
print("ALL GOOD")
