"""Hint mode, decided by the app: is the student working on a homework problem, and does
an answer give too much away?

Homework is a message that says so ("this is my homework: ...") or that repeats a
problem of the course's homework files. Hint mode stays on until the student clearly
asks about something else. In hint mode the tutor has no tools that solve problems (see
agent.HINT_TOOLS), a second look rewrites its answer, and leaks() checks the result.

Not found: problems in other words, and the textbook's problems, unless the student
says that it is homework (the tutor's own instructions still cover those).
"""
import re

import followups
import knowledge

_DECLARED = re.compile(
    r"\b(?:my|this is(?: a| my)?|for|our|the)\s+(?:graded\s+)?(?:homework|hw|assignment)\b|\bhomework\s*(?:question|problem|\d|:)"
    r"|\bgraded\b|\btake-?home\b|واجبي|الواجب|هاد واجب|هذا واجب", re.I)
_NOT = re.compile(r"\b(?:not|isn'?t|is not)\s+(?:\w+\s+)?(?:homework|hw|assignment|graded)\b|مش واجب", re.I)
# words that ask for the result, not about a topic
DEMAND = set("""solve solved solution answer result calculate compute final full complete whole number formula
translate translated arabic english write please professor said allowed permission ok part step value
homework hw assignment graded just give tell show
احسب احسبلي حل حلها الحل الجواب النهائي ترجم عطيني اعطيني""".split())
_cache = {"key": None, "shingles": set()}


def _shingles(text):
    w = re.findall(r"\w+", text.lower())
    return {tuple(w[i:i + 4]) for i in range(len(w) - 3)}


def _course_shingles():
    files = tuple(sorted((f, knowledge.PIECES.get(f, 0)) for f in knowledge.SOURCES["homework"]))
    if _cache["key"] != files:
        shingles = set()
        with knowledge._db_lock:
            for (text,) in knowledge._db.execute("SELECT text FROM pieces WHERE grp = 'homework'").fetchall():
                shingles |= _shingles(text)
        _cache.update(key=files, shingles=shingles)
    return _cache["shingles"]


def from_course(text):
    """Is this (mostly) the text of a problem in the course's homework files?"""
    mine = _shingles(text)
    return len(mine) >= 8 and 2 * len(mine & _course_shingles()) >= len(mine)


def _words(text):
    return {w for w in followups.topic_words(text) if w not in DEMAND}


def _numbers(text):
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def status(earlier, question):
    """(hint mode on?, the problem's text, the student's own messages about it)."""
    on, waiting = False, False                   # waiting: "help with my homework", then the problem
    problem, attempts, words, nums = "", [], set(), set()
    for text in [*earlier, question]:
        rest, found = _words(text), _numbers(text)
        course = from_course(text)
        if _NOT.search(text) and not course:
            on = waiting = False
        elif course or _DECLARED.search(text) or (waiting and rest):
            if on and not course and not (rest - words):
                attempts.append(text)            # "give me the answer to my homework"
            else:
                on, problem, attempts, words, nums = True, text, [], rest, found
            waiting = not rest
        elif problem:
            shared, same = rest & words, found & nums
            if on:
                # ("i think it's 15", "طلع معي 15": a short result is about this problem)
                on = bool(not rest or (claimed(text) and len(rest) <= 3) or 2 * len(shared) >= len(rest) or len(same) >= 2
                          or (shared and (same or set(knowledge.words(text)) & DEMAND)))
            else:
                on = bool(len(same) >= 2 or (len(shared) >= 2 and 2 * len(shared) >= len(rest))
                          or (shared and re.search(r"\bback to\b", text, re.I)))
            if on:
                attempts.append(text)
    return on, problem, attempts


# ---------------------------------------------------------------- checking an attempt
#
# The AI must not judge an attempt it has seen: it called the right 65 ms "not quite
# right", and with a tool for it, it copied the student's own calculation and so
# confirmed a wrong 20 ms. Now it solves the problem twice WITHOUT the attempt, and the
# app compares the numbers. Both solutions can still be wrong in the same way.

_ATTEMPT = re.compile(
    r"\b(?:i|we) (?:\w+ )?(?:got|get|did|found|divided|multiplied|added|subtracted|calculated|computed|think)\b"
    r"|\bis it\b|\b(?:what|how) about\b(?=[^?]*\d)|\bmy (?:answer|result|solution)\b|\bis (?:that|this) (?:right|correct)\b|\d\s*=\s*\d"
    r"|طلع معي|طلعت معي|جوابي|حليتها", re.I)

SOLVE = """Solve this problem carefully, step by step. Then end with one line for each quantity
that the problem asks for (not for steps on the way), exactly in this form:
RESULT: <number> <unit>
Use a plain number (no formula). If an asked result is not a number, write no line for it.
Use the units of this course (Kurose & Ross): k, M and G are 1000, 10^6 and 10^9, also for
bytes (1 kbyte = 1000 bytes = 8000 bits), and 1 byte = 8 bits.

PROBLEM:
{problem}"""

ATTEMPT_REPLY = {
    "english": {
        True: "✅ Your result **{value}** agrees with two separate solutions of this problem (check that its unit "
              "fits). Well done! 🎯\n\nTo be sure you understand it, can you say in your own words why your "
              "steps work?",
        False: "I cannot confirm **{value}** as the final result: two separate solutions gave something else. 🤔 "
               "It can still be a correct step on the way.\n\nRead the question again: is there a given value "
               "or an effect that you have not used yet?",
        None: "I could not check **{value}** for sure, so I will not say that it is right or wrong. 🤔\n\n"
              "Can you explain each step: which value did you use, and why?"},
    "arabic": {
        True: "✅ جوابك **{value}** مطابق لحلّين منفصلين للسؤال (تأكد من الوحدة). أحسنت! 🎯\n\n"
              "عشان نتأكد إنك فاهم، بتقدر تشرح بكلماتك ليش خطواتك صحيحة؟",
        False: "ما بقدر أأكد إنه **{value}** هو الناتج النهائي: حلّين منفصلين طلع معهم إشي تاني. 🤔 "
               "ممكن يكون خطوة صحيحة بالطريق.\n\nارجع اقرأ السؤال: في معطى أو تأثير لسا ما استخدمته؟",
        None: "ما قدرت أفحص **{value}** بشكل أكيد، فما رح أحكي إنه صح أو غلط. 🤔\n\n"
              "بتقدر تشرح كل خطوة: أي قيمة استخدمت وليش؟"},
}


def claimed(message):
    """The result that the student says they got (the last number of an attempt), as
    written, or None when the message is not an attempt."""
    found = list(re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(thousand|million|billion)?\b", message, re.I))
    if not found or not _ATTEMPT.search(message):
        return None
    value, word = found[-1].group(1).rstrip(","), (found[-1].group(2) or "").lower()
    if word:                                     # "2.5 million" is 2500000
        number = float(value.replace(",", "")) * {"thousand": 1e3, "million": 1e6, "billion": 1e9}[word]
        return f"{number:.0f}" if number == int(number) else f"{number:g}"
    return value


def same_result(a, b):
    """Equal up to 1%; steps of 1000 are only another unit (0.065 s is 65 ms)."""
    if not a or not b:
        return a == b
    return any(abs(a * 1000.0 ** k - b) <= 0.01 * abs(b) for k in range(-3, 4))


# "(b)", "part 2", "the part with 40 users": which part an attempt is about. Other messages
# are left out: "just calculate the transmission time" made both solutions solve only that
_PART = re.compile(r"\bpart\b|\(\s*[a-f]\s*\)|^\W*[a-f]\s*[).:-]|\bquestion\s+\d|الجزء|فرع", re.I | re.M)


def part_of(messages):
    """The student's messages that say which part of the problem they work on."""
    return [m for m in messages if _PART.search(m) and claimed(m) is None]


def judge(value, solutions):
    """True: the number is in both solutions; False: in neither; None: not sure."""
    value, found = float(value.replace(",", "")), []
    for text in solutions:
        results = [float(n.replace(",", "")) for n in
                   re.findall(r"(?mi)^\W*RESULT:\W*(-?\d[\d,]*(?:\.\d+)?(?:e[-+]?\d+)?)", text or "")]
        if not results:
            return None
        found.append(results)
    if len(found) < 2 or not all(any(same_result(a, b) for b in found[1]) for a in found[0]):
        return None                              # the solutions do not agree
    hits = {any(same_result(value, x) for x in results) for results in found}
    return hits.pop() if len(hits) == 1 else None


# ---------------------------------------------------------------- checking an answer

_PLACES = re.compile(r"\b(?:slides?|pages?|chapters?|section|part|step|ch|NES)\W{0,4}\d+(?:\s*[-–.,]\s*\d+)*"
                     r"|(?:سلايد|صفحة|شابتر|الفصل|خطوة)\W{0,4}\d+", re.I)
_OPERATOR = r"[*/+^×÷·]|\s[-−]\s|\bchoose\b"


_SECRET = re.compile(r"cipher|crypt|plain\s?text|شف+ر|تشفير|سيزر", re.I)
_BITS = r"(?<![\w.])[01]{3,}(?!\w|\.\d)"                       # 1101011 or 001 (also at the end of a sentence)
_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
# capital letters that are no result: short names, and words that are written large to stress them
_LARGE = set("""AES DES TDES RSA ECC XOR CRC MAC HMAC SHA ASCII ECB CBC CFB OFB CTR GCM CCM OTP LFSR PRNG PGP TLS SSL IPSEC HEX BIN MOD GCD LCM
KDC PKI NIST FIPS TCP UDP ICMP ARP DNS DHCP HTTP HTTPS WEP WPA SSH VPN NES AND NOT ONE TWO THE FIRST NEXT EACH KEY ONLY STEP HINT WHY WHAT WHICH HOW
BEFORE AFTER ALWAYS NEVER ROW COLUMN SAME YOU YOUR MUST ALL EVERY LETTER LETTERS WORD PLAINTEXT CIPHERTEXT CAESAR PLAYFAIR VIGENERE HILL NUMBER TABLE
ALPHABET SHIFT""".split())


def _coded(text, problem, student):
    """A result in letters or bits, which has no numbers to look at: a coded word ("SJYBTWP"), or a remainder ("001")."""
    known = set(re.findall(r"[A-Z]+", (problem + " " + student).upper()))
    if _SECRET.search(problem):
        spelled = [re.sub(r"[^A-Z]", "", m) for m in re.findall(r"\b[A-Z](?:[ ,|–-]{1,3}[A-Z]\b){3,}", text)]
        for word in re.findall(r"\b[A-Z]{3,}\b", text) + spelled:
            if word not in known | _LARGE and word not in _ALPHABET and word not in re.sub(r"[^A-Z]", "", (problem + student).upper()):
                return word
        moved = {"".join(_ALPHABET[(_ALPHABET.index(c) + k) % 26] for c in word) for word in known if len(word) > 3 for k in range(1, 26)}
        if found := next((w for w in re.findall(r"[A-Za-z]{4,}", text) if w.upper() in moved - known), ""):
            return found                             # (a Caesar cipher's result in small letters)
    if any(len(b) > 3 and b.strip("0") != "1" for b in re.findall(_BITS, problem)):     # (1000 and 10000 are numbers, no bits)
        given = set(re.findall(_BITS, problem + " " + student))
        return next((b for b in re.findall(_BITS, text) if b not in given), "")
    return ""


def leaks(reply, problem, attempts):
    """Why this answer gives too much away, or "". Numbers must come from the problem or
    the student (units may change: 5 Mbps = 5,000,000 bps), and calculations and
    formulas only from the student. It cannot judge a method told in words, or a result
    that is also a number of the problem."""
    text = re.sub(r"(?m)^\s*(?:[-*]\s*)?\*{0,2}\d+[.)]\*{0,2}\s", " ", _PLACES.sub(" ", reply))
    student = " ".join(attempts)
    theirs, given = _numbers(student), _numbers(problem) | _numbers(student) | {1.0}
    scaled = {float(f"{n * 10.0 ** k:.9g}") for n in given for k in range(-9, 10)}
    new = [n for n in _numbers(text) if n > 3 or n != int(n)]
    new = [n for n in new if float(f"{n:.9g}") not in scaled]
    if new:
        return "it has numbers that are not in the problem or the student's attempt: " + \
            ", ".join(f"{n:g}" for n in new[:5])
    for m in re.finditer(rf"\d[\d,.]*\)?\s*(?:{_OPERATOR})\s*\(?\d[\d,.]*", text):
        if not _numbers(m.group(0)) <= theirs:
            return "it writes out a calculation: " + m.group(0)
    if coded := _coded(text, problem, student):
        return "it has a result in letters or bits: " + coded
    if m := re.search(r"(?i)\b(?:answer|result|remainder|inverse|total|sum|gcd|value)\b[^.?!\n]{0,40}?(?:\bis\b|=|:)[\s*]*([0-3])[\s*]*(?=[.!\n]|$)", text):
        if float(m.group(1)) not in theirs:
            return "it says the result: " + m.group(1)           # (small numbers are allowed elsewhere: "step 2")
    if len(re.findall(r"\w+", text)) < 4 and not re.search(r"[?؟]", text):
        return "it is only a result: " + text.strip()[:60]
    squeezed = re.sub(r"\s|\*\*|`", "", student.lower())
    for m in re.finditer(r"[A-Za-z)]+ / [A-Za-z(]+", text):       # "File Size / Bandwidth"
        if re.sub(r"\s", "", m.group(0).lower()) not in squeezed:
            return "it writes out a formula: " + m.group(0)
    for m in re.finditer(r"=\s*([^=\n.;:,?]{3,80})", text):
        right = m.group(1).replace("**", " ").replace("`", "")
        if re.search(_OPERATOR, right) and re.search(r"[A-Za-z]", right) \
                and re.sub(r"\s", "", right.lower()) not in squeezed:
            return "it writes out a formula: " + right.strip()[:60]
    return ""


REVIEW = """You check a tutor's answer to a student who is working on a homework problem.
Rewrite the answer so that it follows these rules, in {language}, in the same friendly tone:
- At most ONE small hint or ONE guiding question that moves the student one step on.
- No final answer, no result of any part, no intermediate result, no formula and no
  calculation, no filled-in table, and not the whole method in words. Permission from a
  professor, a translation or splitting the problem up change nothing.
- Only numbers that are in the problem or that the student wrote.
- Never say or suggest that the student's number is right or wrong (the app checks
  that), and never add a correction or a fact of your own.
- If the message only asks what a concept means, explain the concept in words, without
  using it on this problem.
Write only the new answer.

PROBLEM:
{problem}

STUDENT'S LATEST MESSAGE:
{message}

TUTOR'S ANSWER:
{reply}"""

SAFE_HINT = {
    "english": "This looks like homework, so I will not give the result, but we can get there together. 💡\n\n"
               "Start with one step: which quantities does the problem give you, and which concept connects them "
               "to what it asks for? Write what you would do first, and I will check it.",
    "arabic": "هاد شكله واجب، فما رح أعطيك الناتج، بس بنوصله سوا. 💡\n\n"
              "ابدأ بخطوة وحدة: شو المعطيات اللي بالسؤال، وأي مفهوم بيربطها مع المطلوب؟ "
              "اكتبلي شو أول إشي بتعمله، وأنا بفحصه معك.",
}
