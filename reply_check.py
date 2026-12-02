"""Checks of an answer that need no AI: its language, claims about files that were not
made, and the app's internal labels."""
import re

_ARABIC = re.compile(r"[؀-ۿ]")
_TO_ENGLISH = re.compile(r"\b(?:in|to|into) english\b|بالانجليزي|بالإنجليزي|بالانكليزي|انجليزي", re.I)
_TO_ARABIC = re.compile(r"\b(?:in|to|into) arabic\b|بالعربي|بالعربية", re.I)


def arabic_share(text):
    """How much of the text's letters are Arabic (0 to 1), without code; None: no letters."""
    text = re.sub(r"```.*?```|`[^`]*`", " ", text, flags=re.S)
    letters = re.findall(r"[A-Za-z؀-ۿ]", text)
    return sum(bool(_ARABIC.match(c)) for c in letters) / len(letters) if letters else None


def language_of(question, earlier=()):
    """'english' or 'arabic': what the student asks for, or the language of the message.
    A message without words ("B", "5?") keeps the language of the one before."""
    for text in [question, *reversed(list(earlier))]:
        if _TO_ENGLISH.search(text):
            return "english"
        if _TO_ARABIC.search(text):
            return "arabic"
        share = arabic_share(text)
        if share is not None and share >= 0.2:   # 'شو يعني TCP handshake؟' is Arabic
            return "arabic"
        if share is not None and re.search(r"[A-Za-z]{2,}", text):
            return "english"
    return "english"


# Japanese, Chinese, Korean, Cyrillic, Hebrew, Hindi and Thai letters, and the Persian and Urdu
# ones that Arabic does not have: the AI sometimes writes one such word in an answer
_STRAY = re.compile(r"[\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF\u0400-\u04FF\u0590-\u05FF\u0900-\u097F\u0E00-\u0E7F"
                    r"\u067E\u0686\u0698\u06AF\u06A9\u06CC]")


def stray_letters(text, question=""):
    """Letters of another alphabet that the student did not use."""
    return sorted(set(_STRAY.findall(text)) - set(question))


def wrong_language(text, language):
    share = arabic_share(text)
    if share is None or len(text) < 20:
        return False
    return share > 0.15 if language == "english" else share < 0.25


def numbers(text):
    """The numbers of a text, sorted (Arabic digits are read too)."""
    return sorted(float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text))


_THING = r"(?:animation|video|clip|diagram|picture|drawing)"
_CLAIMS = re.compile(
    rf"\bI(?:'ve|’ve| have)?(?: just| also| now)* (?:created|made|drawn|drew|generated|animated|prepared|updated)\b[^.\n]{{0,80}}\b{_THING}"
    rf"|\bI (?:already )?have an? (?:\w+ )?{_THING}\b|\bhere(?:'s| is) (?:an?|the|your) (?:\w+ )?(?:animation|video|clip)\b"
    r"|(?:عملت|عملتلك|جهزت|جهزتلك|رسمت|رسمتلك|أنشأت|قمت بإنشاء)[^.\n]{0,40}(?:فيديو|أنيميشن|انيميشن|رسمة)"
    r"|عندي (?:فيديو|أنيميشن|انيميشن)", re.I)
_BEFORE = re.compile(r"\b(?:earlier|before|previous(?:ly)?|last time)\b|قبل|سابق", re.I)


def false_claim(text):
    """Does the text say that something was made (or exists) in this answer?"""
    return fake_call(text) or any((_CLAIMS.search(x) or _READY.search(x)) and not _BEFORE.search(x) and not _OFFER.search(x)
               for x in re.split(_SENTENCE.pattern + r"|\n", text))


_READY = re.compile(
    rf"\b(?:the|this|your)\s+(?:\w+\s+){{0,4}}?{_THING}\b[^.\n]{{0,60}}\b(?:is|was|has been)\s+(?:now\s+)?"
    r"(?:ready|playing|created|made|opened)\b"
    r"|ال(?:فيديو|أنيميشن|انيميشن|رسمة)\s+(?:صار\s+)?جاهز", re.I)
_SENTENCE = re.compile(r"(?<=[.!?؟:])\s+(?!https?:)")     # (a link belongs to its sentence)
# sentences that only make sense next to a file: "in this animation you will see"
_SHOWS = re.compile(
    rf"\b(?:in|watch|play|see|check out|look at)\s+(?:this|the|your)\s+(?:\w+\s+){{0,3}}?{_THING}\b"
    rf"|\b(?:the|this|your)\s+(?:\w+\s+){{0,4}}?{_THING}\b[^.\n]{{0,60}}\b(?:is|was|has been|are)\s+(?:now\s+)?"
    r"(?:ready|shown|playing|created|made|opened|displayed|below|above)\b"
    rf"|\b{_THING}\s+(?:below|above|shows|starts|is (?:now )?(?:ready|playing))\b"
    r"|(?:بهاد|بهذا|في هذا|شوف|شاهد|تفرج على)\s+(?:ال)?(?:فيديو|أنيميشن|انيميشن|رسمة|عرض)"
    r"|(?:ال)(?:فيديو|أنيميشن|انيميشن|رسمة)\s+(?:صار|جاهز|فوق|تحت)", re.I)
_OFFER = re.compile(r"\b(?:would you like|do you want|if you(?:'d)? (?:like|want)|i can|i could|shall i|let me know|"
                    r"could not|couldn['’]t|cannot|can['’]t|unable|not able|was not|no (?:animation|video))\b"
                    r"|https?://|بدك|بدّك|حابب|بقدر|ما قدرت|إذا", re.I)

NOTHING_MADE = {
    "english": "⚠️ No animation, picture or video was made for this answer. (Checked by the app. "
               "You can ask for it again.)",
    "arabic": "⚠️ ما انعمل أي فيديو أو أنيميشن أو رسمة لهاد الجواب. (فحص التطبيق. بتقدر تطلبها مرة تانية.)",
}


# a tool call written as text: nothing ran, and the student sees code
_FAKE_CALL = re.compile(r"```(?:json|tool_code|python)?[ \t]*\n(?=(?:(?!```).)*(?:\"(?:participants|edges|dot_code|"
                        r"fields|inputs|flow_nodes)\"\s*:|\b(?:draw|animate)_[a-z_]+\s*\())(?:(?!```).)*```\n?", re.S)


def fake_call(text):
    return bool(_FAKE_CALL.search(text))


# "Using draw_explainer with ip_fragmentation, here are ..." when no tool ran
_TOOL_WORDS = r"(?:(?:the |our |my )?(?:`?[\w-]+`?\s+)?tool|`?[a-z]+_[a-z_]+`?)"
_USED_TOOL = re.compile(rf"\b(?:Using|Used|With|Via|By calling|Calling)\s+{_TOOL_WORDS}(?:\s+(?:with|and|for)\s+"
                        rf"{_TOOL_WORDS})*\s*,\s*", re.I)
_TOOL_NOTE = re.compile(rf"\s*\((?:as\s+)?(?:calculated|computed|checked|made|drawn)\s+(?:by|with)\s+{_TOOL_WORDS}\)", re.I)


def without_tool_claims(text):
    """For an answer that used no tool: "Using draw_explainer, here is ..." becomes
    "Here is ...". Only these phrases are removed."""
    new = _TOOL_NOTE.sub("", text)
    new = _USED_TOOL.sub(lambda m: "", new)
    return re.sub(r"(^|[.!?:]\s+|\n\s*)([a-z])", lambda m: m.group(1) + m.group(2).upper(), new) if new != text else text


def without_claims(text, language):
    """For an answer without a file: the sentences that say there is one are removed, and
    the note comes first. The rest of the explanation stays."""
    lines, code = [], False
    for line in _FAKE_CALL.sub("", text).split("\n"):
        if line.lstrip().startswith("```"):
            code = not code
        if code or line.lstrip().startswith(("|", "```")):
            lines.append(line)
            continue
        sentences = _SENTENCE.split(line)
        kept = [x for x in sentences if _OFFER.search(x) or _BEFORE.search(x)
                or not (_CLAIMS.search(x) or _SHOWS.search(x))]
        if len(kept) == len(sentences):
            lines.append(line)
        elif re.search(r"\w", re.sub(r"^[\s#>*\d.)-]+", "", " ".join(kept))):
            lines.append(" ".join(kept))
    rest = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return NOTHING_MADE[language] + ("\n\n" + rest if rest else "")


_LATEX = {r"\approx": "~", r"\left": "", r"\right": "", r"\,": " ", r"\;": " ", r"\quad": " ", r"\min": "min", r"\max": "max", r"\infty": "infinity", r"\cdot": "*", r"\times": "*",
          r"\leq": "<=", r"\le": "<=", r"\geq": ">=", r"\ge": ">=", r"\rightarrow": "->", r"\to": "->"}


def _plain_math(match):
    inside = match.group(1)
    if not re.search(r"[\\^_=(<>]|^\s*[A-Za-z]'?\s*$", inside):
        return match.group(0)                    # "$5 and $10" is money
    for latex, plain in _LATEX.items():
        inside = re.sub(re.escape(latex) + r"(?![A-Za-z])", lambda _: plain, inside)
    return _plain_parts(inside)


def _plain_parts(text):
    """\\text{Mbps} -> Mbps, \\frac{a}{b} -> (a)/(b), d_{prop} -> d_prop."""
    for _ in range(3):                           # (they can be inside each other)
        text = re.sub(r"\\(?:text|mathrm|textbf|mathbf|operatorname)\s*\{([^{}]*)\}", r"\1", text)
        text = re.sub(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"(\1)/(\2)", text)
        text = re.sub(r"_\{([^{}]*)\}", r"_\1", text)
    return text


_BARE_LATEX = [(re.compile(r"\\pmod\s*\{([^{}]*)\}"), r"(mod \1)"), (re.compile(r"\\(?:bmod|mod)\b"), "mod"),
               (re.compile(r"\\equiv\b"), "="), (re.compile(r"\\(?:cdot|times)\b"), "*"),
               (re.compile(r"\\(?:leq|le)\b"), "<="), (re.compile(r"\\(?:geq|ge)\b"), ">="),
               (re.compile(r"\\(?:to|rightarrow)\b"), "->"), (re.compile(r"\\infty\b"), "infinity"),
               (re.compile(r"\\(?:min|max)\b"), lambda m: m.group(0)[1:])]


_HEADING_SLIDE = re.compile(r"\b(slide)\s+(\d{1,3})\b|(سلايد)\s+(\d{1,3})", re.I)


def right_slide(text, numbers):
    """The first line of an answer about one slide names that slide: it once said "Slide
    22" for slide 21. Other lines may name other slides, so only the first is changed."""
    if len(numbers) != 1:
        return text
    first, _, rest = text.partition("\n")

    def fix(m):
        word, number = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        return f"{word} {numbers[0]}" if int(number) != numbers[0] else m.group(0)
    return _HEADING_SLIDE.sub(fix, first, count=1) + ("\n" + rest if rest or _ else "")


def clean(text):
    """Remove the labels, the LaTeX and the tool calls written as text that the tutor
    must not show."""
    text = _FAKE_CALL.sub("", text)
    parts = re.split(r"(```.*?```)", text, flags=re.S)
    for i in range(0, len(parts), 2):            # not inside code blocks
        part = re.sub(r"[ \t]*\[Picture of: [^\]\n]*\][ \t]*\n?", "", parts[i])
        part = re.sub(r"\*{0,2}BOOK/OTHER\*{0,2}", "textbook", part)
        part = re.sub(r"\*{0,2}REQUESTED SLIDE\*{0,2}", "slide", part)
        part = re.sub(r"\$([^$\n]+)\$", _plain_math, part)
        for pattern, plain in _BARE_LATEX:      # (LaTeX without $ around it)
            part = pattern.sub(plain, part)
        part = _plain_parts(part)
        parts[i] = part
    return "".join(parts).strip()
