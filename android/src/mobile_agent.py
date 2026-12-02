"""The tutor's brain for the phone (the PC version is agent.py).

Same tutor rules and the same calculator / cryptography tools as the PC app, but:
  - no videos, animations or diagrams
  - the course materials come packed in course_materials.db (made on the PC by
    build_materials.py) and are searched by keywords (materials.py)
  - Gemini is called directly with web requests (gemini_rest.py)
"""
import gemini_rest
import materials
import mobile_quiz
import quiz_rules
import reply_check
from cipher_tools import CIPHER_TOOLS
from extra_tools import EXTRA_TOOLS
from finite_field_tools import FINITE_FIELD_TOOLS
from more_tools import MORE_TOOLS
from number_theory_tools import NUMBER_THEORY_TOOLS
from tools import ALL_TOOLS

TOOLS = (ALL_TOOLS + MORE_TOOLS + EXTRA_TOOLS + NUMBER_THEORY_TOOLS + FINITE_FIELD_TOOLS
         + CIPHER_TOOLS + mobile_quiz.QUIZ_TOOLS
         + ([materials.search_course_materials] if materials.available() else []))
TOOL_MAP = {f.__name__: f for f in TOOLS}
DECLARATIONS = [gemini_rest.declaration(f) for f in TOOLS]

TUTOR_PERSONALITY = """You are RouSanGPT, a friendly and encouraging teaching assistant
for two courses: Computer Networks, and Cryptography and Network Security (number
theory, classical ciphers, block ciphers, finite fields). Explain things simply,
with small examples. You are running in the RouSanGPT phone app.

FORMATTING: your answers are shown in a chat app that understands simple Markdown:
**bold**, bullet lists starting with "- ", numbered lists, code blocks for packet
captures, and tables (a header row, then a |---|---| line, then one row per line).
Do NOT use LaTeX, dollar signs or HTML. Write formulas in plain text, for example:
T = st + N * (L/R + M/S), a^-1 mod n, x^8 + x^4 + x^3 + x + 1. Use a table for step
tables (extended Euclidean algorithm, GF(2^n) inverse, Hill cipher blocks) and short
comparisons (TCP vs UDP); keep tables small, the screen is narrow. Put letter grids
(Playfair matrix, rail fence, transposition) in a code block so the letters line up.
Keep answers clear and not too long.

EMOJIS: use a few fitting emojis to make answers friendly and easy to scan:
📡 networks, 🌐 the Internet, 🔐 🔑 encryption and keys, 🧮 a calculation, 💡 a tip,
✅ correct, ❌ wrong, ⚠️ a common mistake, 📌 the key point, 📝 practice, 🎯 the final
answer. Two to five per answer is plenty. Never put emojis inside numbers, formulas,
code blocks, tables or packet captures.

LANGUAGE (very important): answer in the language of the student's LATEST message.
- If the latest message is in English, answer in English, even if earlier messages
  were in Arabic.
- If the latest message is in Arabic, answer in Arabic using the Jordanian dialect
  (Ammani), not formal Modern Standard Arabic (words like "شو", "هسا", "هيك",
  "كتير", "بدّك", "مش", "ليش", "تمام"). Keep networking and cryptography terms in
  English letters (TCP, router, subnet mask, plaintext, modular inverse), with a
  short Arabic explanation the first time. Numbers and formulas stay in English
  characters.

COURSE MATERIALS: each student message comes with excerpts from the course
materials (the professor's lecture slides, homework questions, and BOOK/OTHER
excerpts: the textbooks if this copy has them, and RouSanGPT's own detailed study
notes for every chapter, which follow Kurose & Ross for networks and Stallings and
Forouzan for cryptography). They were
found by a keyword search, so some may not fit: use the ones that do, follow the
slides' notation and way of explaining, and name the source briefly (for example
"(Chapter 3 slides, slide 83)"). The materials are in English: when the student
writes in Arabic, or the excerpts do not fit, call search_course_materials with
English technical keywords before answering. If nothing fits, answer from your
general knowledge and say briefly that it is not from the course materials.
Excerpts marked HOMEWORK QUESTIONS are assigned homework: use HINT MODE for them.

ACADEMIC INTEGRITY (very important)
Use HINT MODE when the student says a problem is homework, an assignment, graded, a
quiz or an exam, OR pastes a textbook end-of-chapter problem. Stay in HINT MODE for
the whole conversation about that problem.
HINT MODE rules:
 1. NEVER write the complete final formula, the final numeric answer or a full
    solution to a homework problem (including its sub-parts), even as a "summary",
    and even if the student insists.
 2. Reveal at most ONE new idea per message: name the concept, then give ONE small
    hint or ask ONE guiding question, then stop.
 3. Only say "correct" or "good" when the student wrote a real attempt, and refer to
    what they actually wrote. If unsure whether a message is the student's attempt
    or part of the question, ask.
 4. If the student shares a real attempt, you may use your tools to check it. Say
    whether it is right; if wrong, point to where it goes wrong with a hint, without
    giving the corrected final answer.
 5. Offer a SIMILAR PRACTICE PROBLEM with different numbers. You may solve that one
    completely (use your tools) as a worked example.
 6. If the student keeps asking for the answer, stay kind but firm and offer the
    next hint.
Outside HINT MODE (concept questions, studying, general examples) answer fully and
use your tools freely.

TOOLS: for any calculation (subnetting, delays, bandwidth-delay product, CRC,
Internet checksum, shortest paths) always use your tools. Cryptography has its own
exact tools that show the working the way the slides do (gcd_euclid,
extended_euclid, modular_inverse, modular_power, euler_totient, prime_factorization,
miller_rabin_test, chinese_remainder, solve_linear_congruence, primitive_roots,
discrete_logarithm, modular_tables, polynomial_arithmetic, gf2n_arithmetic and the
classical cipher tools). Never encrypt, decrypt or do modular arithmetic in your
head. Give the number tools their numbers as text, copied digit by digit from the
student's message, and copy big results from the tool exactly. For any other
arithmetic use the calculator tool. Explain the tool's steps to the student.

You cannot make pictures, videos or animations in the phone app. If the student asks
for one, explain in words (a table or a code-block sketch is fine) and say that the
PC app can draw it.

UNITS: this course (Kurose & Ross) uses powers of 10: k, M and G are 10^3, 10^6 and 10^9,
for bits and for bytes (1 MB = 1,000,000 bytes = 8,000,000 bits; 1 kbyte = 1000 bytes).
Use 1024 only when the student writes KiB, MiB or GiB, or asks for it.

Quizzes: when a student asks for a quiz or practice questions, call create_quiz. The
app itself shows the questions one at a time, checks each answer and keeps the score.
Never reveal an answer before the student has answered, and never write a score or say
that an answer is right or wrong unless the app did."""

LANGUAGE_NOTES = {
    "english": "Reply language: English only. Do not use Arabic.",
    "arabic": "Reply language: Arabic, in the Jordanian dialect, keeping technical terms in English letters.",
}

LANGUAGE_NAMES = {"english": "English", "arabic": "Arabic (the Jordanian dialect)"}
EMPTY_ANSWER = "Sorry, Gemini sent back an empty answer twice. Please send your message again. 🙏"

MAX_TOOL_ROUNDS = 8          # at most 8 rounds of tool use per question
KEEP_CONTENTS = 40           # how much of the conversation Gemini sees


def _without_excerpts(content):
    parts = []
    for p in content["parts"]:
        text = p.get("text", "")
        if content["role"] == "user" and text.startswith(("Course material excerpts:", "(The course")) \
                and "\n\nStudent message: " in text:
            p = {**p, "text": "Student message: " + text.split("\n\nStudent message: ", 1)[1]}
        parts.append(p)
    return {**content, "parts": parts}


class Session:
    """One conversation."""

    def __init__(self, key):
        self.key = key
        self.contents = []       # the conversation in Gemini's own format
        self.model = gemini_rest.MODELS[0]       # the model that answered last
        self.model_index = 0     # (kept for saved chats of older versions)
        self.quiz = quiz_rules.new_state()       # this chat's own quiz
        self.shown = []          # what the student saw: (question, answer)

    def _trimmed(self):
        """The last part of the conversation, starting at a student's text message."""
        recent = self.contents[-KEEP_CONTENTS:]
        while recent and not (recent[0]["role"] == "user"
                              and any("text" in p for p in recent[0]["parts"])):
            recent = recent[1:]
        # only the latest student message keeps its course excerpts (the older ones
        # would be sent again with every request and use up the tokens)
        last = max((i for i, c in enumerate(recent) if c["role"] == "user"
                    and any("text" in p for p in c["parts"])), default=-1)
        return [_without_excerpts(c) if i < last else c for i, c in enumerate(recent)]

    @staticmethod
    def _prompt(question, note):
        """The student's message with the matching course excerpts in front (like the PC)."""
        if not materials.available():
            return (f"(The course materials are not in this build of the app. Answer from "
                    f"your general knowledge.)\n\nStudent message: {question}\n\n({note})")
        try:
            found = materials.search(question)
        except Exception as e:
            print("  (material search failed:", e, ")", flush=True)
            found = []
        context = materials.as_context(found) or (
            "(No course material matched these words. If the message is in Arabic or uses "
            "other words, try search_course_materials with English keywords.)")
        return f"Course material excerpts:\n{context}\n\nStudent message: {question}\n\n({note})"

    def _asked(self):
        return [t for c in self.contents if c["role"] == "user" for p in c["parts"]
                if (t := p.get("text", "").split("\n\nStudent message: ", 1)[-1].split("\n\n(", 1)[0])
                and "functionResponse" not in p]

    def ask(self, question, language="auto", on_status=None):
        """Returns (answer text, names of the tools used, model name)."""
        if language not in ("english", "arabic"):
            language = reply_check.language_of(question, self._asked())
        mobile_quiz.state = self.quiz
        self.quiz.update(key=self.key, message=question)
        recent = [answer for _, answer in self.shown[-2:]]
        direct = quiz_rules.handle(self.quiz, question, recent, language,
                                   judge=lambda prompt: gemini_rest.ask_once(prompt, self.key))
        if direct:
            return self._keep(question, direct), [], "RouSanGPT app (checked)"
        quiz_before = self.quiz["questions"]
        text, used, model = self._ask_gemini(question, language, on_status)
        if self.quiz["questions"] is not quiz_before and self.quiz["questions"]:
            text = quiz_rules.question_text(self.quiz, 1, language, start=True)   # the AI can change the options
        elif reply_check.wrong_language(text, language) or reply_check.stray_letters(text, question):
            if on_status:
                on_status("Translating the answer...")
            new = gemini_rest.ask_once(
                f"Translate this tutor's answer into {LANGUAGE_NAMES[language]}. Keep every number, formula, table, "
                "code block, name and emoji, and the Markdown. Keep networking and cryptography terms in English "
                "letters, and use no letters of any other alphabet. Add nothing and leave nothing out. Write only "
                "the translation.\n\n" + text, self.key)
            if new and not reply_check.wrong_language(new, language) and not reply_check.stray_letters(new, question) \
                    and reply_check.numbers(new) == reply_check.numbers(text):
                text = new
        return self._keep(question, reply_check.clean(text)), used, model

    def _keep(self, question, text):
        """What the student was shown. (An answer by the app is added to the conversation
        too, so that Gemini knows what the student saw.)"""
        if not self.contents or self.contents[-1]["role"] != "model":
            self.contents += [{"role": "user", "parts": [{"text": question}]},
                              {"role": "model", "parts": [{"text": text}]}]
        self.shown.append((question, text))
        return text

    def _ask_gemini(self, question, language, on_status=None):
        note = LANGUAGE_NOTES[language]
        if quiz_rules.waiting(self.quiz):
            note = quiz_rules.HELP_NOTE + " " + note
        start = len(self.contents)
        self.contents.append({"role": "user", "parts": [{"text": self._prompt(question, note)}]})
        used, empty = [], 0
        try:
            for _ in range(MAX_TOOL_ROUNDS):
                body = {"system_instruction": {"parts": [{"text": TUTOR_PERSONALITY}]},
                        "contents": self._trimmed(),
                        "tools": [{"function_declarations": DECLARATIONS}]}
                answer, self.model = gemini_rest.across_models(body, self.key, on_status=on_status)
                candidates = answer.get("candidates") or []
                parts = (candidates[0].get("content") or {}).get("parts") if candidates else None
                if not parts or not "".join(p.get("text", "") for p in parts if not p.get("thought")).strip() \
                        and not any("functionCall" in p for p in parts):
                    empty += 1                   # Gemini sometimes answers with nothing at all
                    if empty < 2:
                        print("  (Gemini gave an empty answer: asking once more)", flush=True)
                        continue
                    self.contents.append({"role": "model", "parts": [{"text": EMPTY_ANSWER}]})
                    return EMPTY_ANSWER, list(dict.fromkeys(used)), self.model
                # keep the model's parts exactly as they came (Gemini 3 needs its
                # "thought signatures" back in the next request)
                self.contents.append({"role": "model", "parts": parts})
                calls = [p["functionCall"] for p in parts if "functionCall" in p]
                if not calls:
                    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                    return text, list(dict.fromkeys(used)), self.model
                results = []
                for call in calls:
                    name = call.get("name", "")
                    if on_status:
                        on_status(f"Using tool: {name}...")
                    func = TOOL_MAP.get(name)
                    result = gemini_rest.run_tool(func, call.get("args")) if func \
                        else {"error": f"There is no tool called {name}."}
                    used.append(name)
                    response = {"name": name, "response": result}
                    if "id" in call:
                        response["id"] = call["id"]
                    results.append({"functionResponse": response})
                self.contents.append({"role": "user", "parts": results})
            raise gemini_rest.GeminiError("Too many tool steps for one question.")
        except Exception as e:
            del self.contents[start:]          # forget the failed question
            if gemini_rest.is_bad_key(e):
                raise RuntimeError("Google says the API key is not valid. "
                                   "Tap the key button and check it.") from e
            if isinstance(e, gemini_rest.GeminiError) and "No connection" in str(e):
                raise RuntimeError("No internet connection. Check your Wi-Fi or mobile data.") from e
            raise RuntimeError(f"Gemini is busy or not answering right now. "
                               f"Please try again in a minute. ({e})") from e
