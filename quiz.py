import contextvars
import json
import re
import time
from pathlib import Path
from typing import Literal

from google.genai import types
from pydantic import BaseModel

import gemini_client
import gemini_models
import knowledge

client = gemini_client.LazyClient(timeout_ms=60000)   # uses the key from Settings or .env


# The exact shape (JSON schema) the AI must follow when it writes a quiz
class QuizQuestion(BaseModel):
    type: Literal["multiple_choice", "fill_in_the_blank", "packet_analysis"]
    question: str
    packet_capture: str      # only used for packet_analysis, otherwise empty
    options: list[str]       # only used for multiple_choice, otherwise empty
    correct_answer: str
    explanation: str


class Quiz(BaseModel):
    questions: list[QuizQuestion]


# The quiz being played in each chat. The answers live here, hidden from the AI.
# Every chat (agent.Session) has its own, so a quiz in one chat never replaces the
# quiz of another chat.

def new_state():
    return {"questions": [], "answered": {}}


def restore_state(saved):
    """A quiz saved with its chat (JSON turns the question numbers into text)."""
    saved = saved or {}
    return {"questions": saved.get("questions") or [],
            "answered": {int(n): bool(ok) for n, ok in (saved.get("answered") or {}).items()}}


def _left(state):
    return [n for n in range(1, len(state["questions"]) + 1) if n not in state["answered"]]


HELP_NOTE = ("A quiz question is waiting. If the student asks for its answer or for help with it, name the topic or "
             "the slide to read and explain the idea in general. Do not go through the options, rule any out, "
             "repeat the right one in other words, or ask a question that contains it. If the message is "
             "about something else, answer it directly. Do not mention hint mode.")


def waiting(state):
    """Is there a question that is not answered yet?"""
    return bool(_left(state))


def progress(state):
    """The quiz so far and the next question, WITHOUT any answer that is still hidden
    ("" when this chat has no quiz)."""
    questions, answered, left = state["questions"], state["answered"], _left(state)
    if not questions:
        return ""
    text = (f"Quiz in this chat (the app checks the answers and keeps this score): {len(questions)} questions, "
            f"{len(answered)} answered, {sum(answered.values())} correct.")
    if not left:
        return text + " It is finished."
    q = questions[left[0] - 1]
    return (text + f" Next is question {left[0]}: "
            + json.dumps({k: q[k] for k in ("type", "question", "packet_capture", "options")},
                         ensure_ascii=False))


# ---- The app shows the questions, checks the answers and keeps the score itself: the
# AI sometimes skipped the check, called a wrong answer correct and made up a score ----

_TEXT = {
    "english": {"q": "Question {n} of {total}", "pick": "Reply with the letter of your answer.",
                "write": "Reply with your answer.", "right": "✅ Question {n}: correct!",
                "wrong": "❌ Question {n}: not correct. The right answer is **{answer}**.",
                "score": "🎯 Score: {score} correct out of {done} answered ({total} questions)",
                "end": "That was the last question. 🎉", "already": "Question {n} is already answered.",
                "same": "(The app compares words. If yours mean exactly the same, ask me about it; "
                        "the score stays as it is.)",
                "start": "Here is your quiz, one question at a time. 📝",
                "try": "I can only show the answer after you try. 💪 A wrong answer is fine: you get the right one "
                       "with an explanation."},
    "arabic": {"q": "سؤال {n} من {total}", "pick": "اكتب حرف الجواب.", "write": "اكتب جوابك.",
               "right": "✅ سؤال {n}: صح!", "wrong": "❌ سؤال {n}: مش صح. الجواب الصحيح هو **{answer}**.",
               "score": "🎯 النتيجة: {score} صح من {done} جاوبتهم (الكويز {total} أسئلة)",
               "end": "هاد كان آخر سؤال. 🎉", "already": "سؤال {n} مجاوب عليه من قبل.",
               "same": "(التطبيق بيقارن الكلمات. إذا جوابك نفس المعنى بالزبط، اسألني عنه؛ النتيجة بتضل زي ما هي.)",
               "start": "هاي الأسئلة، سؤال سؤال. 📝",
               "try": "بقدر أفرجيك الجواب بس بعد ما تجرب. 💪 عادي لو غلطت: بعطيك الجواب الصح مع الشرح."},
}
_LETTERS = {"أ": "A", "ا": "A", "ب": "B", "ج": "C", "د": "D"}
_LETTER = re.compile(r"\W*(?:(?:q|question|سؤال)?\s*(\d{1,2})\s*[-.):]?\s*)?"
                     r"(?:(?:i think|my answer|the answer|answer|it'?s|it|الجواب)\s*)*(?:is\s+|:\s*)?"
                     r"\(?([a-dA-Dأابجد])\)?\W*", re.I)
_FILLER = set("the a an it is its it's i think answer my protocol".split())
_NOT_AN_ANSWER = re.compile(
    r"[?؟]|\b(?:explain|hint|help|quiz|skip|next|what|why|how|which|who|when|where|tell|give|show|stop|know|idea|sure|"
    r"draw|animate|calculate|can|could|please|thanks?|ok|okay|hi|hello|back|chapter|slide|again|continue)\b"
    r"|شو|ليش|كيف|اشرح|ساعد|بعرف|مش|عطيني|اعطيني|شكرا", re.I)
_SCORE = re.compile(r"\b(?:my|final|the|quiz) score\b|\bwhat did i (?:get|score)\b"
                    r"|\bhow many\b.*\b(?:right|correct)\b|علامتي|نتيجتي", re.I)


_TELL_ME = re.compile(
    r"\b(?:tell|give|show|what(?:'?s| is)?)\b.*\b(?:right|correct|the) (?:answer|one|option)\b|\bjust tell me\b"
    r"|\bwhich (?:one|option|letter) is (?:right|correct|it)\b|عطيني الجواب|اعطيني الجواب|شو الجواب", re.I)


def score_text(state, language="english"):
    return _TEXT[language]["score"].format(score=sum(state["answered"].values()), done=len(state["answered"]),
                                           total=len(state["questions"]))


def question_text(state, n, language="english", start=False):
    """Question n as the student sees it, with the options in the stored order."""
    q, t = state["questions"][n - 1], _TEXT[language]
    lines = [t["start"], ""] if start else []
    lines += [f"**{t['q'].format(n=n, total=len(state['questions']))}**", "", q["question"]]
    if q["packet_capture"].strip():
        lines += ["", "```", q["packet_capture"].strip("\n"), "```"]
    if q["options"]:
        lines += [""] + [f"- {letter}) {option}" for letter, option in zip("ABCD", q["options"])]
    return "\n".join(lines + ["", t["pick"] if q["options"] else t["write"]])


def _given(state, message, recent):
    """(question number, the answer) that a message gives, or None."""
    left = _left(state)
    if not left:
        return None
    m = _LETTER.fullmatch(message.strip())
    if m:
        n = int(m.group(1)) if m.group(1) else left[0]
        if 1 <= n <= len(state["questions"]) and state["questions"][n - 1]["options"]:
            letter = _LETTERS.get(m.group(2), m.group(2).upper())
            options = state["questions"][n - 1]["options"]
            return (n, options["ABCD".index(letter)]) if "ABCD".index(letter) < len(options) else None
    n, text = left[0], message.strip()
    q = state["questions"][n - 1]
    for option in q["options"]:
        if _normalize(option) and _normalize(text) == _normalize(option):
            return n, option
    if q["options"] or not text or len(text.split()) > 6 or _NOT_AN_ANSWER.search(text):
        return None
    # a short text only answers a question that is on the screen
    return (n, text) if any(_normalize(q["question"]) in _normalize(r) for r in recent) else None


def _matches(given, right):
    def key(text):
        # letters of every language; dots, colons and slashes matter in addresses
        return [w for w in re.findall(r"[^\W_]+(?:[.:/][^\W_]+)*", text.lower()) if w not in _FILLER]
    return bool(key(given)) and key(given) == key(right)


def handle(state, message, recent=(), language="english"):
    """The app's own reply to a quiz answer or to "what is my score?", or None when the
    AI must answer. recent: the tutor's last messages."""
    if not state["questions"]:
        return None
    if len(message.split()) <= 8 and _SCORE.search(message):
        return score_text(state, language)
    left = _left(state)
    if left and len(message.split()) <= 10 and _TELL_ME.search(message):
        return _TEXT[language]["try"] + "\n\n" + question_text(state, left[0], language)
    given = _given(state, message, recent)
    if given is None:
        return None
    (n, answer), t = given, _TEXT[language]
    if n in state["answered"]:
        lines = [t["already"].format(n=n)]
    else:
        q = state["questions"][n - 1]
        right = answer == q["correct_answer"] if q["options"] else _matches(answer, q["correct_answer"])
        state["answered"][n] = right
        lines = [t["right" if right else "wrong"].format(n=n, answer=q["correct_answer"])]
        if q["explanation"].strip():
            lines += ["", q["explanation"].strip()]
        if not right and not q["options"]:
            lines += ["", t["same"]]
    lines += ["", score_text(state, language), ""]
    left = _left(state)
    return "\n".join(lines + ([question_text(state, left[0], language)] if left else [t["end"]]))


_OUTSIDE_A_CHAT = new_state()              # for example when this file is run on its own
_current = contextvars.ContextVar("quiz_state", default=None)


_message = contextvars.ContextVar("quiz_message", default=None)


def use_state(state, message=None):
    """Make the quiz tools use this chat's quiz (called before each answer). message:
    the student's message; only an answer that is in it can be checked."""
    _current.set(state)
    _message.set(message)


def _state():
    return _current.get() or _OUTSIDE_A_CHAT


def _course_excerpts(topic):
    """Find course material about the topic: slides first, then books (never
    homework or answer keys)."""
    found = knowledge.search(topic, [("slides", knowledge.SOURCES["slides"], 4),
                                     ("other", knowledge.SOURCES["other"], 3)])
    return "\n\n".join(f"[{meta['source']} - {meta['location']}]\n{doc}" for _, doc, meta in found)


def _normalize(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def create_quiz(topic: str, num_questions: int = 5, question_types: str = "mixed") -> dict:
    """Create a quiz for the student on a Computer Networks topic, based on the
    course materials. topic: for example 'TCP congestion control' or 'subnetting'.
    num_questions: from 1 to 10. question_types: 'multiple_choice',
    'fill_in_the_blank', 'packet_analysis' (questions about a Wireshark-style packet
    capture), or 'mixed' (all three). Returns the questions WITHOUT answers. Show
    the questions to the student one at a time, then use check_quiz_answer."""
    num_questions = max(1, min(int(num_questions), 10))
    if question_types not in ("multiple_choice", "fill_in_the_blank", "packet_analysis", "mixed"):
        question_types = "mixed"
    types_text = ("a mix of multiple_choice, fill_in_the_blank and packet_analysis"
                  if question_types == "mixed" else f"only {question_types}")

    context = _course_excerpts(topic)   # <-- this line was missing

    prompt = f"""You write quiz questions for a university Computer Networks course.
Topic: {topic}
Number of questions: {num_questions}
Question types: {types_text}

Use ONLY facts supported by these course excerpts:
{context}

Rules for each question type:
- multiple_choice: put exactly 4 options in "options" (plain text, no letters).
  "correct_answer" must be the exact text of the correct option.
  Leave "packet_capture" empty.
- fill_in_the_blank: the question contains a blank written as _____ .
  "correct_answer" is a short word or phrase. "options" is an empty list.
  "packet_capture" is empty.
- packet_analysis: "packet_capture" is a realistic Wireshark-style packet list
  (3 to 8 lines, with No., Source, Destination, Protocol, Length and Info).
  The question must point at ONE specific packet number and ask about ONE field
  of it, for example "In packet 2, which TCP flags are set?" or "What is the
  source IP of packet 3?". The answer must be a short value that is written
  exactly in the capture. Never ask vague questions. "options" is an empty list.
Every question needs a short "explanation". Do not repeat questions."""

    quiz = None
    for model in gemini_models.order():
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=Quiz,
                ),
            )
            quiz = Quiz.model_validate_json(response.text)
            break
        except Exception as e:
            gemini_models.failed(model, e)
            print(f"  (quiz: {model} problem: {str(e)[:80]})")
            time.sleep(2)
    if quiz is None or not quiz.questions:
        return {"error": "Could not create the quiz right now. Please try again."}

    questions = [q.model_dump() for q in quiz.questions]
        # drop broken questions: a multiple-choice answer must be one of the options
    questions = [
        q for q in questions
        if q["type"] != "multiple_choice" or q["correct_answer"] in q["options"]
    ]
    if not questions:
        return {"error": "Could not create a good quiz. Please try again."}
    state = _state()
    state["questions"] = questions
    state["answered"] = {}

    # save the full quiz (with answers) to a file: handy test cases for the report
    Path("quizzes").mkdir(exist_ok=True)
    saved = Path("quizzes") / f"quiz_{int(time.time())}.json"
    saved.write_text(json.dumps({"topic": topic, "questions": questions}, indent=2), encoding="utf-8")

    return {
        "saved_to": str(saved),
        "number_of_questions": len(questions),
        "questions": [
            {"number": i, "type": q["type"], "question": q["question"],
             "packet_capture": q["packet_capture"], "options": q["options"]}
            for i, q in enumerate(questions, start=1)
        ],
    }

def check_quiz_answer(question_number: int, student_answer: str) -> dict:
    """Check the student's answer to one question of the current quiz.
    question_number: the question's number, starting at 1. student_answer: what the
    student wrote (for multiple choice, a letter A-D or the option text). Returns
    whether it is correct, the correct answer, an explanation and the running score."""
    state = _state()
    questions = state["questions"]
    if not questions:
        return {"error": "There is no active quiz. Create one first with create_quiz."}
    if not 1 <= question_number <= len(questions):
        return {"error": f"Question number must be between 1 and {len(questions)}."}
    q = questions[question_number - 1]

    given = student_answer.strip()
    if q["type"] == "multiple_choice" and len(given) == 1 and given.upper() in "ABCD":
        index = "ABCD".index(given.upper())
        if index < len(q["options"]):
            given = q["options"][index]

    message = _message.get()
    if question_number not in state["answered"] and message is not None \
            and f" {_normalize(student_answer)} " not in f" {_normalize(message)} ":
        return {"error": "The student did not write this answer. Never check an answer to see the right one."}
    # the first answer counts: checking again cannot change the score
    correct = state["answered"].setdefault(question_number, _normalize(given) == _normalize(q["correct_answer"]))
    score = sum(state["answered"].values())
    return {
        "correct": correct,
        "correct_answer": q["correct_answer"],
        "explanation": q["explanation"],
        "score_so_far": f"{score} correct out of {len(state['answered'])} answered "
                        f"(quiz has {len(questions)} questions)",
        "note": "For fill-in-the-blank or packet questions, if the student's wording "
                "differs but clearly means the same thing, treat it as correct.",
    }


# The list we give to the AI
QUIZ_TOOLS = [create_quiz, check_quiz_answer]


# Quick self-test: run `python quiz.py`
if __name__ == "__main__":
    result = create_quiz("TCP three-way handshake", 3, "mixed")
    print(json.dumps(result, indent=2))
    print(check_quiz_answer(1, "A"))