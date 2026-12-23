"""Words that the student has marked in an answer (or in the course guide), and what he wants to know about them.

    split("> the window slides by two\\n\\nExplain this.") -> Mark(words, wish, source), or None

The page (web/guide/ask.js) puts the marked words in front of the message, as a quotation. So the message stays an
ordinary text: it is saved with the chat, and an old chat shows it again. agent.Session.ask_marked answers it.
"""
import re
from dataclasses import dataclass

LONGEST = 700                                           # letters of a quotation that go to the tutor


@dataclass(frozen=True)
class Mark:
    words: str                                          # what was marked
    wish: str                                           # what he wrote or pressed
    source: str = ""                                    # the page of the course guide, when it was marked there
    kind: str = "question"                              # explain, simpler, example, more or question


_KINDS = (
    ("simpler", r"\bsimpl(?:er|y)\b|\beasier\b|أبسط|ابسط|بسّ?طها"),
    ("example", r"\b(?:an?|another|one) (?:\w+ )?example\b|^\W*example\W*$|مثال"),
    ("more", r"\bmore (?:detail|about)|\bgo deeper\b|\bexpand\b|\btell me more\b|أكثر|اكثر|توسّ?ع"),
    ("explain", r"^\W*(?:please )?(?:explain|clear up|what does (?:this|that|it) mean|what is (?:this|that))\b.{0,24}$|^\W*(?:اشرح|وضّ?ح|شو يعني|شو معنى).{0,24}$"),
)
_KINDS = tuple((name, re.compile(pattern, re.I | re.S)) for name, pattern in _KINDS)

# The rules for the tutor. {words} and {place} are filled in
_WISHES = {
    "explain": "Clear up exactly these words. Say in the first sentence what they mean. Then say what every technical term in them means, "
               "and why it is like that here. Two to six short sentences, and one small example with the numbers of your earlier answer if there are any.",
    "simpler": "Say exactly these words again in much simpler words: short sentences, no technical term without a plain word beside it, and one "
               "comparison from everyday life that really fits. At most six sentences.",
    "example": "Give one small worked example for exactly these words, with concrete numbers or names, step by step. It must be a new one, not the one "
               "from your earlier answer. End with one sentence: what the example shows.",
    "more": "Expand on exactly these words: how it works inside, why it was built like that, and one special case or common mistake that belongs to it. "
            "At most 200 words, with a list only if there are real steps.",
    "question": "Answer the student's question about exactly these words. The first sentence is the answer.",
}
NOTE = ("THE STUDENT HAS MARKED WORDS in {where}. The marked words: \"{words}\"{place}. {wish} Do not repeat the rest of the earlier answer, do not "
        "greet, and do not end with a check question. If the marked words are wrong or could be misunderstood, say so and correct them.")


def split(text):
    """The marked words and the wish, or None when nothing was marked."""
    lines = str(text or "").strip().split("\n")
    count = next((i for i, line in enumerate(lines) if not line.startswith(">")), len(lines))
    if not count:
        return None
    quote = [line[1:].strip() for line in lines[:count]]
    source = quote.pop()[1:].strip() if len(quote) > 1 and quote[-1].startswith("—") else ""
    words, wish = " ".join(" ".join(quote).split()), "\n".join(lines[count:]).strip()
    if not words:
        return None
    if len(words) > LONGEST:
        words = words[:LONGEST].rsplit(" ", 1)[0] + " …"
    kind = next((name for name, sign in _KINDS if len(wish) < 90 and sign.search(wish)), "question") if wish else "explain"
    return Mark(words, wish or "Explain this.", source, kind)


def _plain(text):
    return re.sub(r"[^\w\u0600-\u06ff]+", " ", re.sub(r"\[\[[^\]]*\]\]", " ", str(text or ""))).lower().split()


def place(mark, transcript):
    """(the number of the message that holds the words, the paragraph around them), or (None, ""). The page shows an
    answer without its signs (** and #), so only the letters are compared. The newest answer comes first."""
    want = " ".join(_plain(mark.words.removesuffix(" …")))
    for n in range(len(transcript) - 1, -1, -1):
        if transcript[n]["role"] != "model" or not want or want not in " ".join(_plain(transcript[n]["text"])):
            continue
        around = [p.strip() for p in re.split(r"\n\s*\n", transcript[n]["text"]) if want in " ".join(_plain(p))]
        return n, around[0] if around else ""
    return None, ""


def note(mark, around=""):
    """What the tutor is told about the marked words."""
    more = around if len(around) > len(mark.words) + 15 else ""
    return NOTE.format(where=f"the page \"{mark.source}\" of the course guide" if mark.source else "your earlier answer", words=mark.words,
                       place=f", in this paragraph: \"{more[:900]}\"" if more else "", wish=_WISHES[mark.kind])


def meaning(mark):
    """The message as one plain question: for the questions that follow, and for the name of the chat."""
    words = mark.words if len(mark.words) <= 160 else mark.words[:160].rsplit(" ", 1)[0] + " …"
    ask = {"explain": "Explain", "simpler": "Explain more simply", "example": "An example for", "more": "More about"}.get(mark.kind)
    return f"{ask}: {words}" if ask else f"{mark.wish} ({words})"
