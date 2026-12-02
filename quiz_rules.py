"""The quiz rules that need no AI and no other file of the app: the quiz's state, showing
a question, checking an answer and keeping the score.

The PC app (quiz.py) and the phone app (android/src/mobile_quiz.py) both use this file,
so a quiz is checked the same way on both. Only Python's own modules are used here.
"""
import json
import re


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
                "same": "(Checked word by word and by meaning. If you think yours means exactly the same, "
                        "ask me about it; the score stays as it is.)",
                "meaning": "(Your words differ, but they mean the same as **{answer}**.)",
                "start": "Here is your quiz, one question at a time. 📝",
                "try": "I can only show the answer after you try. 💪 A wrong answer is fine: you get the right one "
                       "with an explanation."},
    "arabic": {"q": "سؤال {n} من {total}", "pick": "اكتب حرف الجواب.", "write": "اكتب جوابك.",
               "right": "✅ سؤال {n}: صح!", "wrong": "❌ سؤال {n}: مش صح. الجواب الصحيح هو **{answer}**.",
               "score": "🎯 النتيجة: {score} صح من {done} جاوبتهم (الكويز {total} أسئلة)",
               "end": "هاد كان آخر سؤال. 🎉", "already": "سؤال {n} مجاوب عليه من قبل.",
               "same": "(انفحص كلمة كلمة وبالمعنى. إذا بتشوف إنه جوابك نفس المعنى بالزبط، اسألني عنه؛ النتيجة بتضل زي ما هي.)",
               "meaning": "(كلماتك مختلفة، بس معناها نفس **{answer}**.)",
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


# the course's abbreviations and what they stand for: either one is the same answer
SAME = {
    "udp": "user datagram protocol", "tcp": "transmission control protocol", "ip": "internet protocol",
    "dns": "domain name system", "dhcp": "dynamic host configuration protocol", "arp": "address resolution protocol",
    "http": "hypertext transfer protocol", "smtp": "simple mail transfer protocol", "ftp": "file transfer protocol",
    "icmp": "internet control message protocol", "nat": "network address translation", "mac": "media access control",
    "lan": "local area network", "wan": "wide area network", "crc": "cyclic redundancy check",
    "ospf": "open shortest path first", "bgp": "border gateway protocol", "rip": "routing information protocol",
    "rtt": "round trip time", "ack": "acknowledgement", "syn": "synchronize", "mtu": "maximum transmission unit",
    "ttl": "time to live", "vlan": "virtual lan", "sdn": "software defined networking", "gbn": "go back n",
    "sr": "selective repeat", "aes": "advanced encryption standard",
    "des": "data encryption standard", "rsa": "rivest shamir adleman", "isp": "internet service provider",
}
_SPELLING = {"acknowledgment": "acknowledgement", "acknowledgments": "acknowledgement"}


def _key(text):
    """The words that carry the meaning: letters of every language; dots, colons and
    slashes stay in addresses; a plural s and the course's abbreviations do not count."""
    # (the long names first: "protocol" is a filler word, but part of "user datagram protocol")
    words = [_SPELLING.get(w, w) for w in re.findall(r"[^\W_]+(?:[.:/][^\W_]+)*", text.lower())]
    words = [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") and w[:-1] in SAME.values()
             else w for w in words]
    joined = " ".join(words)
    for short, long in SAME.items():
        joined = re.sub(rf"\b{re.escape(long)}\b", short, joined)
    return [w for w in joined.split() if w not in _FILLER]


def _matches(given, right):
    return bool(_key(given)) and _key(given) == _key(right)


def _numbers(text):
    return sorted(re.findall(r"\d+(?:[.:/]\d+)*", text))


JUDGE = """A student answered a quiz question. Does the student's answer mean exactly the same as
the right answer? Spelling mistakes and other words with the same meaning count. A more
general, partly right, or different answer does not count.
Reply with one word: YES or NO.

QUESTION: {question}
RIGHT ANSWER: {right}
STUDENT'S ANSWER: {given}"""


def handle(state, message, recent=(), language="english", judge=None):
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
        meaning = False
        if not right and not q["options"] and judge and _numbers(answer) == _numbers(q["correct_answer"]):
            # other words: the AI judges, but numbers and addresses must be the same
            said = judge(JUDGE.format(question=q["question"], right=q["correct_answer"], given=answer))
            right = meaning = bool(said) and said.strip().upper().startswith("YES")
        state["answered"][n] = right
        lines = [t["right" if right else "wrong"].format(n=n, answer=q["correct_answer"])]
        if meaning:
            lines.append(t["meaning"].format(answer=q["correct_answer"]))
        if q["explanation"].strip():
            lines += ["", q["explanation"].strip()]
        if not right and not q["options"]:
            lines += ["", t["same"]]
    lines += ["", score_text(state, language), ""]
    left = _left(state)
    return "\n".join(lines + ([question_text(state, left[0], language)] if left else [t["end"]]))


def _normalize(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
