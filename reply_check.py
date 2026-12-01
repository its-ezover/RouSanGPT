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
    return any(not _BEFORE.search(m.group(0)) for m in _CLAIMS.finditer(text))


NOTHING_MADE = {
    "english": "⚠️ Checked by the app: no animation, picture or video was made with this answer.",
    "arabic": "⚠️ فحص التطبيق: ما انعمل أي فيديو أو أنيميشن أو رسمة مع هاد الجواب.",
}
_LATEX = {r"\min": "min", r"\max": "max", r"\infty": "infinity", r"\cdot": "*", r"\times": "*",
          r"\leq": "<=", r"\le": "<=", r"\geq": ">=", r"\ge": ">=", r"\rightarrow": "->", r"\to": "->"}


def _plain_math(match):
    inside = match.group(1)
    if not re.search(r"[\\^_=(]|^\s*[A-Za-z]'?\s*$", inside):
        return match.group(0)                    # "$5 and $10" is money
    for latex, plain in _LATEX.items():
        inside = re.sub(re.escape(latex) + r"(?![A-Za-z])", lambda _: plain, inside)
    return inside


def clean(text):
    """Remove the labels and the LaTeX that the tutor must not show."""
    parts = re.split(r"(```.*?```)", text, flags=re.S)
    for i in range(0, len(parts), 2):            # not inside code blocks
        part = re.sub(r"[ \t]*\[Picture of: [^\]\n]*\][ \t]*\n?", "", parts[i])
        part = re.sub(r"\*{0,2}BOOK/OTHER\*{0,2}", "textbook", part)
        part = re.sub(r"\*{0,2}REQUESTED SLIDE\*{0,2}", "slide", part)
        parts[i] = re.sub(r"\$([^$\n]+)\$", _plain_math, part)
    return "".join(parts).strip()
