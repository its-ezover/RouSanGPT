"""How easy a text is to read for a beginner (a child of about 12 who knows nothing
about the subject), measured without any AI: the Flesch-Kincaid grade of its prose,
its long sentences and its long words. Code blocks, tables, formulas, numbers and
addresses are left out of the measure (they are not prose).

    too_hard(text) -> "" or why it is too hard
"""
import re

GRADE_MOST = 8.0           # school grade the prose may need at most (about age 13)
SENTENCE_MOST = 22         # words in one sentence at most (a few may be longer)
LONG_SHARE = 0.2           # share of sentences longer than SENTENCE_MOST, at most

_NOT_PROSE = re.compile(r"```.*?```|`[^`]*`|^\s*\|.*\|\s*$|^\s*[-|: ]+$", re.S | re.M)
_TOKENS = re.compile(r"(?:\d{1,3}\.){3}\d{1,3}(?:/\d{1,2})?|[A-Za-z0-9]*\d[A-Za-z0-9.^/_*+-]*|[A-Za-z']+")


def prose(text):
    """The text without code, tables, Markdown marks, formulas and emojis."""
    text = _NOT_PROSE.sub(" ", str(text or ""))
    text = re.sub(r"[*_#>]+|\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[^\x00-\x7f]", " ", text)                      # emojis, arrows
    return text


def sentences(text):
    parts = re.split(r"(?<=[.!?])\s+|\n\s*\n|\n\s*[-*\d]+[.)]?\s+", prose(text))
    return [p.strip() for p in parts if len(re.findall(r"[A-Za-z']+", p)) >= 3]


def _syllables(word):
    word = word.lower().strip("'")
    if len(word) <= 3:
        return 1
    word = re.sub(r"(?:es|ed|e)$", "", word) or word
    return max(1, len(re.findall(r"[aeiouy]+", word)))


def _words(sentence):
    """The words of a sentence that count for reading: numbers, addresses and formulas
    are read as one short word each; an acronym (TCP, CIDR) as a short word."""
    out = []
    for token in _TOKENS.findall(sentence):
        if re.search(r"\d", token) or token.isupper():
            out.append("x")
        else:
            out.append(token)
    return out


def grade(text):
    """The Flesch-Kincaid grade of the prose (0 when there is too little to measure)."""
    said = sentences(text)
    words = [w for s in said for w in _words(s)]
    if len(said) < 2 or len(words) < 20:
        return 0.0
    syllables = sum(_syllables(w) for w in words)
    return 0.39 * len(words) / len(said) + 11.8 * syllables / len(words) - 15.59


def long_sentences(text, most=SENTENCE_MOST):
    return [s for s in sentences(text) if len(_words(s)) > most]


def too_hard(text, most_grade=GRADE_MOST):
    """Why the prose is too hard for a beginner, or "" when it is easy enough."""
    said = sentences(text)
    if len(said) < 2:
        return ""
    g = grade(text)
    long = long_sentences(text)
    if g > most_grade:
        return f"it reads at school grade {g:.0f} (at most {most_grade:.0f}): use shorter sentences and everyday words"
    if len(long) > max(1, LONG_SHARE * len(said)):
        return (f"{len(long)} sentences have more than {SENTENCE_MOST} words (for example '{long[0][:70]}'): "
                "split them, one idea each")
    return ""
