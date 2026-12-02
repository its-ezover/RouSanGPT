"""The quiz tools for the phone (the PC version is quiz.py).

Same idea as on the PC: Gemini writes the questions, the answers stay hidden in
this file, and check_quiz_answer marks the student's answer. The phone has no
course-materials database, so the questions come from Gemini's own knowledge.
"""
import json
import re

import gemini_rest
import quiz_rules

# The quiz of the chat that is answering (mobile_agent.Session sets it before each
# answer). The app checks the answers itself (quiz_rules.handle, the same as on the PC):
# the AI sometimes called a wrong answer right and made up a score.
state = {**quiz_rules.new_state(), "key": "", "message": None}

QUIZ_SCHEMA = {
    "type": "OBJECT",
    "properties": {"questions": {"type": "ARRAY", "items": {
        "type": "OBJECT",
        "properties": {
            "type": {"type": "STRING",
                     "enum": ["multiple_choice", "fill_in_the_blank", "packet_analysis"]},
            "question": {"type": "STRING"},
            "packet_capture": {"type": "STRING"},
            "options": {"type": "ARRAY", "items": {"type": "STRING"}},
            "correct_answer": {"type": "STRING"},
            "explanation": {"type": "STRING"},
        },
        "required": ["type", "question", "packet_capture", "options",
                     "correct_answer", "explanation"],
    }}},
    "required": ["questions"],
}


def _normalize(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def create_quiz(topic: str, num_questions: int = 5, question_types: str = "mixed") -> dict:
    """Create a quiz for the student on a Computer Networks or Cryptography topic.
    topic: for example 'TCP congestion control' or 'subnetting'.
    num_questions: from 1 to 10. question_types: 'multiple_choice',
    'fill_in_the_blank', 'packet_analysis' (questions about a Wireshark-style packet
    capture), or 'mixed' (all three). Returns the questions WITHOUT answers. Show
    the questions to the student one at a time, then use check_quiz_answer."""
    num_questions = max(1, min(int(num_questions), 10))
    if question_types not in ("multiple_choice", "fill_in_the_blank", "packet_analysis", "mixed"):
        question_types = "mixed"
    types_text = ("a mix of multiple_choice, fill_in_the_blank and packet_analysis"
                  if question_types == "mixed" else f"only {question_types}")
    prompt = f"""You write quiz questions for a university course (Computer Networks,
Kurose & Ross; or Cryptography and Network Security, Stallings).
Topic: {topic}
Number of questions: {num_questions}
Question types: {types_text}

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
  of it. The answer must be a short value written exactly in the capture.
  "options" is an empty list.
Every question needs a short "explanation". Do not repeat questions."""
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json",
                                 "responseSchema": QUIZ_SCHEMA}}
    try:
        answer, _ = gemini_rest.across_models(body, state["key"])
        text = "".join(p.get("text", "") for p in
                       answer["candidates"][0]["content"]["parts"] if not p.get("thought"))
        questions = json.loads(text)["questions"]
    except Exception as e:
        print(f"  (quiz failed: {e})", flush=True)
        return {"error": "Could not create the quiz right now. Please try again."}

    # drop broken questions: a multiple-choice answer must be one of the options
    questions = [q for q in questions
                 if q.get("type") != "multiple_choice" or q.get("correct_answer") in q.get("options", [])]
    if not questions:
        return {"error": "Could not create a good quiz. Please try again."}
    state["questions"] = questions
    state["answered"] = {}
    return {
        "number_of_questions": len(questions),
        "questions": [
            {"number": i, "type": q["type"], "question": q["question"],
             "packet_capture": q.get("packet_capture", ""), "options": q.get("options", [])}
            for i, q in enumerate(questions, start=1)
        ],
    }


def check_quiz_answer(question_number: int, student_answer: str) -> dict:
    """Check the student's answer to one question of the current quiz.
    question_number: the question's number, starting at 1. student_answer: what the
    student wrote (for multiple choice, a letter A-D or the option text). Returns
    whether it is correct, the correct answer, an explanation and the running score."""
    questions = state["questions"]
    if not questions:
        return {"error": "There is no active quiz. Create one first with create_quiz."}
    if not 1 <= question_number <= len(questions):
        return {"error": f"Question number must be between 1 and {len(questions)}."}
    q = questions[question_number - 1]

    if question_number not in state["answered"] and state.get("message") is not None \
            and f" {_normalize(student_answer)} " not in f" {_normalize(state['message'])} ":
        return {"error": "The student did not write this answer. Never check an answer to see the right one."}
    given = str(student_answer).strip()
    if q["type"] == "multiple_choice" and len(given) == 1 and given.upper() in "ABCD":
        index = "ABCD".index(given.upper())
        if index < len(q["options"]):
            given = q["options"][index]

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


QUIZ_TOOLS = [create_quiz, check_quiz_answer]
