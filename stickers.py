"""Packo in the chat, like a friend who sends a sticker: a big pose and two or three words, at the right moment.

    choose("thanks!", result, messages) -> {"pose": "thanks", "say": "ANYTIME!"}, or None

Most answers get none: a sticker on every answer would be noise. So there is a pause between two of them (Settings > Look).
Only a greeting and the big moments (a chapter is finished, five right answers in a row) don't wait for it. It is decided here, by plain
rules and without an AI, and saved with the message, so an old chat looks the same tomorrow. The page draws them
(web/player/stickers.js).
"""
import re

import settings

GAP = {"often": 1, "sometimes": 3, "never": None}      # so many answers from one sticker to the next
SAYS = {                                               # pose: (English, Arabic). Several ones take turns
    "hello": (["HEY!", "HI THERE!"], ["أهلين!", "مرحبا!"]),
    "go": (["LET'S GO!", "READY? GO!"], ["يلا نبلش!", "جاهز؟ يلا!"]),
    "right": (["NAILED IT!", "YES!", "GOT IT!", "PERFECT!"], ["ممتاز!", "صح!", "برافو!"]),
    "streak": (["{n} IN A ROW!"], ["{n} صح ورا بعض!"]),
    "wrong": (["SO CLOSE!", "ALMOST!", "ONE MORE TRY!"], ["قريب كثير!", "كمان محاولة!"]),
    "half": (["HALFWAY!"], ["نص الطريق!"]),
    "break": (["TIME FOR TEA?"], ["وقت الشاي؟"]),
    "done": (["CHAPTER DONE!"], ["خلصنا الشابتر!"]),
    "exam": (["EXAM ALERT!", "THIS WAS ASKED!"], ["انتبه، امتحان!", "إجا بالامتحان!"]),
    "study": (["YOU'VE GOT THIS!"], ["إنت قدها!"]),
    "idea": (["LET'S SEE...", "AHA!"], ["خلينا نشوف...", "آها!"]),
    "thanks": (["ANYTIME!", "YOU'RE WELCOME!"], ["ولو!", "على راسي!"]),
    "night": (["GOOD NIGHT!"], ["تصبح على خير!"]),
    "bye": (["SEE YOU!"], ["مع السلامة!"]),
    "ready": (["IT'S READY!"], ["جاهز!"]),
    "sixseven": (["SIX SEVEN!"], ["ستة سبعة!"]),
}
GREETINGS = {"hello", "thanks", "night", "bye"}
FREE = GREETINGS | {"streak", "half", "done", "sixseven"}         # they don't wait for their turn, and nobody waits for them

_ARABIC = re.compile(r"[\u0600-\u06ff]")
# no sticker at all next to a sad or a frightening message
_SERIOUS = re.compile(r"\b(?:suicid\w*|kill(?:ing)? my ?self|hurt(?:ing)? my ?self|self[- ]harm\w*|want to die|end my life|die(?:d)?|death|funeral|depress\w*|panic attack|abus\w*|hopeless|cancer)\b"
                      r"|انتحر|انتحار|أموت|اموت|أذي نفسي|مات(?:ت)?\b|توف[يى]|اكتئاب|مكتئب", re.I)
_SHORT = [                                             # what a whole short message means
    ("sixseven", re.compile(r"\W*(?:6[\s,.-]*7+|six[\s,.-]*seven|٦[\s-]*٧)\W*", re.I)),
    ("thanks", re.compile(r"\W*(?:(?:ok(?:ay)?|great|perfect|nice|wow|cool|awesome|good)[\s,.!]+)*(?:many |so many )?(?:thanks?(?: you)?(?: so much| a lot)?|thx|ty|tysm|appreciate it)\b.{0,30}|\W*(?:شكرا|شكراً|يسلمو|مشكور|يعطيك العافية|الله يعطيك العافية|تسلم).{0,30}", re.I)),
    ("night", re.compile(r"\W*(?:good ?night|gn|i'?m going to (?:sleep|bed)|time to sleep)\b.{0,30}|\W*(?:تصبح على خير|بدي أنام|بدي انام).{0,20}", re.I)),
    ("bye", re.compile(r"\W*(?:good ?bye|bye(?: bye)?|see you(?: (?:later|tomorrow))?|that'?s (?:all|it) for today)\W*|\W*(?:مع السلامة|باي|بشوفك).{0,15}", re.I)),
]
_EXAM_SOON = re.compile(r"\b(?:exam|midterm|mid|final|quiz)\b.{0,25}\b(?:today|tomorrow|tonight|in (?:\d+|two|three|a few) (?:hours?|days?))\b|\b(?:today|tomorrow)\b.{0,25}\b(?:exam|midterm|final|quiz)\b|(?:امتحان|الفاينل|الميد).{0,15}(?:بكرا|اليوم|بعد بكرا)", re.I)
_LOST = re.compile(r"\b(?:i (?:still )?(?:don'?t|do not|can'?t) (?:get|understand)|i'?m (?:so )?(?:lost|confused)|makes no sense|too (?:hard|difficult))\b|مش فاهم|ما فهمت|صعب", re.I)
_FINAL_67 = re.compile(                                 # the answer itself is 67, not just a 67 in the steps or a slide number
    r"(?:\b(?:is|are|equals?|be|gives?|yields?)\b|=|→|⇒|←|\b(?:final\s+)?(?:answer|result|value|total|gcd)\s*(?::|=)?|هو|هي|يساوي|الإجابة|النتيجة|الحل)"
    r"\s*(?:\*\*|__|`|\$)?\s*(?:67|٦٧)(?:\*\*|__|`)?"
    r"(?=\s*(?:$|[.,;:!?)\]\u201d\"']|\b(?:because|since|so|therefore|which|as)\b))", re.I)


def _final_is_67(reply):
    """Whether the tutor's final answer is the number 67."""
    text = str(reply or "").strip()
    if not text:
        return False
    mark = r"(?:\*\*|__|`|\$)?"
    bare = mark + r"\s*(?:67|٦٧)\s*" + mark + r"\s*[.!]?"
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if re.fullmatch(bare, text, re.I) or (lines and re.fullmatch(bare, lines[-1], re.I)):
        return True
    return bool(_FINAL_67.search(text))


def _streak(messages):
    """How many check questions in a row were answered right, up to now."""
    n = 0
    for m in reversed(messages):
        if m.get("graded") == "right":
            n += 1
        elif m.get("graded") == "wrong":
            break
    return n


def _wanted(text, result, messages):
    """(the pose that fits this moment, the number that belongs to it), or None."""
    tour, answers = result.get("tour") or {}, [m for m in messages if m["role"] == "bot"]
    if result.get("graded") == "right":
        n = _streak(messages) + 1
        return ("streak", n) if n == 3 or n % 5 == 0 else ("right", n)
    if result.get("graded") == "wrong":
        return "wrong", 0
    if _final_is_67(result.get("reply")):
        return "sixseven", 0
    short = next((pose for pose, sign in _SHORT if sign.fullmatch(text)), None)
    if short:
        return short, 0
    if tour and not tour.get("next") and tour.get("of", 0) > 1 and not tour.get("show"):
        return "done", 0                               # the last slide lies behind us
    if tour.get("show"):
        k, of = tour.get("k", 0), tour.get("of", 0)
        if not any((m.get("tour") or {}).get("title") == tour.get("title") for m in answers):
            return "go", 0
        if of >= 8 and k == of // 2:
            return "half", 0
        if result.get("exam"):
            return "exam", 0
        if k % 10 == 0:
            return "break", 0
        return None
    if _EXAM_SOON.search(text):
        return "study", 0
    if result.get("made_lesson") or any(m.get("type") == "video" for m in result.get("media", [])):
        return "ready", 0
    if _LOST.search(text):
        return "idea", 0
    if not answers:
        return "hello", 0
    return None


def choose(text, result, messages, often=None):
    """The sticker for this answer, or None. messages: the chat so far, from history_store.get_messages (without this answer)."""
    gap = GAP.get(often or settings.get("stickers"), GAP["sometimes"])
    text = str(text or "").strip()
    if gap is None or any(_SERIOUS.search(m.get("text", "")) for m in [*messages[-6:], {"text": text}] if m.get("role") != "bot"):
        return None
    wanted = _wanted(text, result, messages)
    if not wanted:
        return None
    pose, n = wanted
    answers = [m for m in messages if m["role"] == "bot"]
    earlier = [(i, m["sticker"]["pose"]) for i, m in enumerate(reversed(answers), 1) if m.get("sticker")]     # (how many answers ago, pose)
    if any(ago < 3 if p == pose in GREETINGS else ago < gap and not {p, pose} & FREE for ago, p in earlier):
        return None
    arabic = len(_ARABIC.findall(result.get("reply", ""))) > .3 * len(re.findall(r"\w", result.get("reply", "")) or "x")
    says = SAYS[pose][1 if arabic else 0]
    last = next((m["sticker"]["say"] for m in reversed(answers) if m.get("sticker") and m["sticker"]["pose"] == pose), None)
    say = says[(says.index(last) + 1) % len(says)] if last in says else says[len(answers) % len(says)]
    return {"pose": pose, "say": say.replace("{n}", str(n))}
