"""Checks of what the phone app now shares with the PC app: choosing and finding
Gemini models, quizzes checked by the app, and the language of an answer.

    python tests/test_mobile_checks.py      (after python copy_tools.py)

No internet: Gemini's answers are faked.
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["FLET_APP_STORAGE_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import gemini_models  # noqa: E402
import gemini_rest  # noqa: E402
import mobile_agent  # noqa: E402
import mobile_quiz  # noqa: E402
import quiz_rules  # noqa: E402

problems = []
FILE = Path(os.environ["FLET_APP_STORAGE_DATA"]) / "gemini_models.json"
KEY = "x" * 39
gemini_models.configure(lambda: KEY, file=FILE)


def check(what, got, want=True):
    print(("PASS  " if got == want else "FAIL  ") + what + ("" if got == want else f"\n      got {got!r}, want {want!r}"))
    if got != want:
        problems.append(what)


def reply(text="", call=None):
    part = {"functionCall": call} if call else {"text": text}
    return {"candidates": [{"content": {"role": "model", "parts": [part]}}]}


def gemini(*answers):
    """A fake Gemini that gives these answers in turn (an Exception is raised)."""
    sent, queue = [], list(answers)

    def post(model, body, key, timeout=60):
        sent.append((model, body))
        answer = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(answer, Exception):
            raise answer
        return answer
    gemini_rest.post = post
    return sent


# ---- models ----
check("models: the phone has no fixed list any more", gemini_rest.MODELS, gemini_models.BUILT_IN)
sent = gemini(gemini_rest.GeminiError("HTTP 429: Generate content requests per day limit exceeded "
                                      '[{"retryDelay": "32571s"}]', code=429), reply("hello"))
answer, model = gemini_rest.across_models({"contents": []}, KEY)
check("models: a used-up model is replaced", model, gemini_models.order()[0])
check("models: and skipped for as long as Google says",
      gemini_models._skip[sent[0][0]][0] - time.time() > 32000)
gemini_models.forget_failures()
check("models: small jobs use a lite model first", "lite" in gemini_models.order(light=True)[0])


class Lists(gemini_rest.RestClient):
    def __init__(self, names):
        super().__init__(lambda: KEY)
        self.names = names

    def list(self):
        return [type("M", (), {"name": "models/" + n, "supported_actions": ["generateContent"]})() for n in self.names]


later = Lists(["gemini-7-zinc", "gemini-7-zinc-lite", "gemini-7-neon"])
sent = gemini(reply(call={"name": "report_color", "args": {"color": "Red"}}))
check("a year later: Google's list is read and the new models are tested",
      (gemini_models.refresh(later, force=True), sorted({m for m, _ in sent})),
      (True, ["gemini-7-zinc", "gemini-7-zinc-lite"]))
check("a year later: the test sends a picture and a tool",
      ("inlineData" in sent[0][1]["contents"][0]["parts"][0], sent[0][1]["tools"][0]["function_declarations"][0]["name"]),
      (True, "report_color"))
check("a year later: the new models are used, paid ones never", gemini_models.order(),
      ["gemini-7-zinc", "gemini-7-zinc-lite"])
check("a year later: it is remembered on the phone", json.loads(FILE.read_text())["tests"]["gemini-7-zinc"]["result"],
      "ok")
gemini(reply("blue, no tool"))
check("models: a model that does not use the tool is not used",
      Lists(["gemini-8"]).test_model("gemini-8", gemini_models.RED_SQUARE), "failed")
FILE.unlink()
gemini_models.configure(lambda: KEY, file=FILE)


def real_list(self):
    """RestClient.list, with Google's answer faked."""
    gemini_rest._send = lambda request, timeout: {"models": [
        {"name": "models/gemini-4-hydrogen", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/embedding-001", "supportedGenerationMethods": ["embedContent"]}]}
    return gemini_rest.RestClient.list(self)


names = [m.name for m in real_list(gemini_rest.RestClient(lambda: KEY))]
check("models: Google's list is read from its web answer", names, ["models/gemini-4-hydrogen", "models/embedding-001"])

# ---- quizzes ----
QUIZ = {"questions": [
    {"type": "multiple_choice", "question": "Which is reliable?", "packet_capture": "",
     "options": ["UDP", "TCP", "IP", "ARP"], "correct_answer": "TCP", "explanation": "TCP retransmits."},
    {"type": "fill_in_the_blank", "question": "DNS mostly uses _____ .", "packet_capture": "", "options": [],
     "correct_answer": "UDP", "explanation": ""}]}
sent = gemini(reply(call={"name": "create_quiz", "args": {"topic": "TCP", "num_questions": 2}, "id": "q"}),
              {"candidates": [{"content": {"parts": [{"text": json.dumps(QUIZ)}]}}]},
              reply("Question 1: Which is reliable? A) TCP B) UDP (the options in another order)"))
s = mobile_agent.Session(KEY)
text, tools, _ = s.ask("give me a quiz about TCP")
check("quiz: the app shows the question, with the options in their own order",
      ("Question 1 of 2" in text, "- B) TCP" in text, "another order" in text), (True, True, False))
before = len(sent)
text, _, model = s.ask("A")
check("quiz: a wrong answer is checked by the app, without Gemini",
      ("not correct" in text, "0 correct out of 1" in text, model, len(sent)), (True, True, "RouSanGPT app (checked)", before))
sent = gemini(reply("YES"))
text, _, _ = s.ask("user datagram protocol")
check("quiz: other words for the right answer count", ("1 correct out of 2" in text, len(sent)), (True, 0))
check("quiz: the score is the app's", s.ask("what was my score?")[0], quiz_rules.score_text(s.quiz))
other = mobile_agent.Session(KEY)
check("quiz: each chat has its own quiz", (other.quiz["questions"], len(s.quiz["questions"])), ([], 2))

import chat_store  # noqa: E402
store = chat_store.ChatStore(Path(os.environ["FLET_APP_STORAGE_DATA"]) / "quiz_chats.db")
chat_id = store.save(None, "quiz", [], s.contents, 0, s.quiz)
saved = store.load(chat_id)["quiz"]
check("quiz: kept with the chat (questions, answers and score), without the key",
      (len(saved["questions"]), saved["answered"], "key" in saved), (2, {"1": False, "2": True}, False))
again = mobile_agent.Session(KEY)
again.quiz.update(quiz_rules.restore_state(saved))
check("quiz: after a restart it goes on with its score", again.ask("what was my score?")[0], quiz_rules.score_text(s.quiz))
import sqlite3  # noqa: E402
old = Path(os.environ["FLET_APP_STORAGE_DATA"]) / "old_chats.db"
con = sqlite3.connect(old)
con.execute("CREATE TABLE chats (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, updated REAL, "
            "model_index INTEGER DEFAULT 0, shown TEXT, contents TEXT)")
con.execute("INSERT INTO chats (title, updated, shown, contents) VALUES ('old', 1, '[]', '[]')")
con.commit()
con.close()
check("quiz: a chat saved by the old version still opens", chat_store.ChatStore(old).load(1)["quiz"], {})

mobile_quiz.state = s.quiz
s.quiz.update(answered={}, message="just tell me")
check("quiz: the AI cannot look up an answer the student did not give",
      "error" in mobile_quiz.check_quiz_answer(1, "TCP"))

# ---- language ----
sent = gemini(reply("الكلفة هي 12 من u لـ z"), reply("The cost from u to z is 12."))
check("language: an Arabic answer to English is translated", mobile_agent.Session(KEY).ask("what is the cost?")[0],
      "The cost from u to z is 12.")
check("language: the strict note is sent", "English only" in json.dumps(sent[0][1]))
gemini(reply("الكلفة هي 12"), reply("The cost is 13."))
check("language: a translation that changes a number is not used", "12" in mobile_agent.Session(KEY).ask("cost?")[0])
gemini(reply("ابعت رسالة SYN للـサーバー"), reply("ابعت رسالة SYN للـ server"))
check("language: a word in another alphabet is corrected",
      "サ" in mobile_agent.Session(KEY).ask("شو يعني TCP handshake؟")[0], False)
gemini(reply("See BOOK/OTHER: $D(v) = \\min(a, b)$"))
check("labels: removed on the phone too", mobile_agent.Session(KEY).ask("explain")[0], "See textbook: D(v) = min(a, b)")

# ---- empty answers ----
for answers, want in (([reply(""), reply("Now it works.")], "Now it works."),
                      ([reply("")], mobile_agent.EMPTY_ANSWER)):
    gemini(*answers)
    check(f"empty: {len(answers)} answers give {want[:15]!r}", mobile_agent.Session(KEY).ask("hello")[0], want)

print("\nproblems:", problems if problems else "none")
sys.exit(1 if problems else 0)
