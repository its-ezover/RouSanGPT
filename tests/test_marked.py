"""Mark words in an answer, and ask about them: reading the message, finding the place, and what the tutor is told.

    python tests/test_marked.py
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import agent  # noqa: E402
import history_store  # noqa: E402
import marked  # noqa: E402

failed = []


def check(name, ok, got=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"\n        got: {got!r}"))
    if not ok:
        failed.append(name)


ANSWER = ("**Go-Back-N sends several packets without waiting.**\n\nIt exists because waiting is slow.\n\n1. The sender sends 0, 1, 2 and 3, then stops.\n"
          "2. ACK 0 and ACK 1 come back. The **window slides by two**, so 4 and 5 may go out.\n\n[[picture 1]]\n\n**Check yourself:** What is sent again?")

# ---------- reading the message ----------
m = marked.split("> the window slides by two\n\nExplain this.")
check("the words and the wish", (m.words, m.wish, m.kind, m.source) == ("the window slides by two", "Explain this.", "explain", ""), m)
check("an ordinary message has no mark", marked.split("Explain NAT") is None and marked.split("5 > 3, right?") is None)
check("words over several lines, from the course guide", marked.split("> a, b\n> and c\n> — Go-Back-N\n\nwhy?") == marked.Mark("a, b and c", "why?", "Go-Back-N", "question"))
check("without a question, they are explained", marked.split("> RTT").kind == "explain")
kinds = {"Say this more simply.": "simpler", "Give me an example for this.": "example", "Tell me more about this.": "more", "what does that mean?": "explain", "why not three?": "question",
         "اشرح هاد.": "explain", "احكيها بشكل أبسط.": "simpler", "اعطيني مثال على هاد.": "example", "احكيلي أكثر عن هاد.": "more"}
check("what each button wants, in English and Arabic", all(marked.split(f"> x\n\n{w}").kind == k for w, k in kinds.items()), {w: marked.split(f"> x\n\n{w}").kind for w in kinds})
page = (Path(marked.__file__).parent / "web" / "guide" / "ask.js").read_text(encoding="utf-8")
check("the page writes the same wishes", all(f'"{w}"' in page for w in kinds if w not in ("what does that mean?", "why not three?")))
check("a very long mark is cut", len(marked.split("> " + "word " * 400 + "\n\nwhy?").words) <= marked.LONGEST + 2)

# ---------- finding the place ----------
talk = [{"role": "user", "text": "Explain Go-Back-N"}, {"role": "model", "text": ANSWER}, {"role": "user", "text": "thanks"}, {"role": "model", "text": "You're welcome."}]
n, around = marked.place(m, talk)
check("found in the right answer, although the page shows no signs", n == 1 and around.startswith("1. The sender") and "4 and 5" in around, (n, around))
check("words from nowhere have no place", marked.place(marked.Mark("something else", "why?"), talk) == (None, ""))
note = marked.note(m, around)
check("the tutor hears the words, the place and what to do", all(x in note for x in ("the window slides by two", "ACK 0 and ACK 1", "Clear up exactly these words", "do not end with a check question")), note)

# ---------- the whole way, with a pretend AI ----------
history_store.init()
session, prompts = agent.Session(), []
session.transcript = [dict(x) for x in talk[:2]]
session.check = {"topic": "go_back_n", "question": "What is sent again?", "answer": "2, 3", "asked": ""}


def pretend(prompt, backend, slides=()):
    prompts.append(prompt)
    return "The window is the group of packets that may be on their way. It moves on by two, because two ACKs came back.", [], [], "pretend"


session._answer = pretend
session._check_language = lambda text, *_: text
session._check_facts = lambda text, *_: text
result = session.ask("> the window slides by two\n\nExplain this.")
check("an answer about the marked words", result["reply"].startswith("The window is") and result["topic"]["id"] == "go_back_n", result.get("topic"))
check("the tutor gets the course's lesson and the marked words", "Clear up exactly these words" in prompts[0] and "Go-Back-N" in prompts[0] and "ACK 0 and ACK 1 come back" in prompts[0])
check("the open check question stays open", session.check["question"] == "What is sent again?", session.check)
check("the message is saved as it was, and the next questions know what it meant", session.transcript[2]["text"].startswith("> the window") and session._asked()[1] == "Explain: the window slides by two", session._asked())
chat = history_store.create_chat()
history_store.add_exchange(chat, "> the window slides by two\n\nExplain this.", result)
check("a chat gets a readable name", history_store.list_chats()[0]["title"].startswith("Explain: the window"), history_store.list_chats())
session.ask("> token bucket\n> — Leaky bucket\n\nhow is it different?")
check("words from the course guide: its page is named", "the page \"Leaky bucket\" of the course guide" in prompts[1], prompts[1][-600:])

print(f"\n{len(failed)} failed" if failed else "\nAll tests of the marked words passed")
sys.exit(bool(failed))
