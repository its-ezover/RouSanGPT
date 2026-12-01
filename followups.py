"""What a message is about, read together with the student's earlier messages.

The course search only sees words. On its own, "explain the process" after a Dijkstra
animation finds the slides about operating system processes, and those excerpts pull
the tutor away from the chat. So each message is first sorted, with simple rules (no
extra request to the AI, so no extra waiting):

  slide    names a slide ("slide 14", also "next slide"; the chapter can come from an
           earlier message)
  vague    has no topic word of its own ("explain the process", "why?", "animate", a
           quiz answer): it is about the topic before it
  linked   short, with a word that points back ("how does it find the path"): its own
           words and the topic before it
  return   goes back to an earlier topic ("back to my network", "what is my name?")
  chat     about the whole chat ("what did we talk about?")
  new      everything else

Together these links make the chat map: every message of the student with the one it
continues. The tutor gets it before each answer (see chat_map). The rules can be wrong,
so the map says that the links are a guide; the messages themselves are always exact.
"""
import re
from dataclasses import dataclass, field

import knowledge

# Words that name no course topic by themselves
GENERIC = set("""chapter chapters chap ch slide slides page number dr rousan professor course material materials
process processes step steps stage stages part parts point points example examples detail details detailed
more again further deeper better simple simpler simply short shorter longer summary summarize summarise
animate animation animated draw drawing drawn diagram picture image figure video make create generate redo
repeat continue go keep next previous first second third last final other another one ones thing things
answer answers result results solution solve question questions mean means meaning reason understand
understood get got know idea help want need try check look see tell say said now just only also too still
here above below before after same all any some every each very really much many if because so then
choose chose chosen choosing pick picked select selected use used using work works worked working happen
happens happened did does done was were had has have should would could am im don dont didn doesn isn
not no yes yeah yep sure thanks thank hi hello hey great good nice correct right wrong true false
he she him her us our out up down off over there let lets like way clear clearly quick quickly
back were whats thats hows new old original originally earlier before ago return remember told asked gave
talked discussed mentioned start begin stop instead change replace
table graph value values line lines arrow arrows color colour red
اشرح اشرحلي اشرحها وضح وضحلي اكتر أكثر اكثر كمان العملية الخطوات خطوة مثال ليش كيف شو هاي هاد هاذ هذا هذه
هسا طيب تمام اه نعم لا ارسم ارسمها حرك حركها عيد مرة تانية ثانية كمل الحل الجواب شكرا مش فاهم فهمت سلايد شابتر""".split())

_POINTS_BACK = re.compile(
    r"\b(it|its|this|that|these|those|they|them|their|above|previous|earlier|same)\b"
    r"|\bthe (new|old|original|final|first|second|last|other) \w+"
    r"|\bdid (we|you)\b|\byou (said|did|used|wrote|drew|made|chose|showed|explained)\b", re.I)
# "what about...", "now with...": continues even with topic words of its own
_CONTINUES = re.compile(r"^\W*(?:and|but|or|so|ok|okay)?\W*(?:what about|how about|what if|now (?:with|for|do|try|make|the)"
                        r"|which (?:one|of them)|with|(?:give|show) me (?:an?|another|one more) (?:\w+ )?example(?! of)|the same (?:for|with))\b", re.I)
# points to something earlier than the last message
_GOES_BACK = re.compile(r"\b(?:go(?:ing)? back|back to|return to|earlier|before|previously|originally|remember"
                        r"|(?:i|you|we) (?:said|told|asked|gave|did|made|used|changed|talked|discussed)"
                        r"|did (?:i|we|you))\b|ارجع|نرجع|قبل شوي|حكيت|حكينا", re.I)
_WHOLE_CHAT = re.compile(r"\b(?:this|our|the whole|the entire) (?:chat|conversation)\b|\bso far\b"
                         r"|\bwe (?:have )?(?:talked about|covered|discussed)\b(?=\W*$)", re.I)
_AND = re.compile(r"^\W*(?:and|but|or|also|then)\b", re.I)       # "and the mask?"
_WHY = re.compile(r"^\W*(?:but |and |so )?(?:why|how come)\b", re.I)
_THE = re.compile(r"\bthe \w+", re.I)         # "what's the mask?", when the answer before had a mask
_AGAIN = re.compile(r"\bagain\b", re.I)            # "tell me about BGP again": its own words only
_MINE = re.compile(r"\bmy (?:own )?(\w+)", re.I)
_TELLS = re.compile(r"\bmy (?:\w+ ){1,3}(?:is|are|has|=)\s(?=\S*\d)", re.I)    # "my network is 10.0.0.0/8": new
_CHANGES = re.compile(r"^\W*(?:now |ok |okay |then |please )*(?:change|set|make|replace|add|remove|delete|redo"
                      r"|repeat)\b", re.I)
_LAST_SLIDE = re.compile(r"\b(?:last|final) slide\b(?!.*\b(?:we|i|you)\b)|آخر سلايد|اخر سلايد", re.I)
_LINKED_WORDS = 3            # a longer message has enough words of its own

_NEXT = re.compile(r"\b(?:next|following)\s+(slide|one)\b|\b(slide)\s+after\b|(سلايد)\s*(?:الجاي|التالي|اللي بعد)", re.I)
_BACK = re.compile(r"\b(?:previous|prior)\s+(slide|one)\b|\b(slide)\s+before\b|\bback\s+(?:one|a)\s+(slide)\b"
                   r"|(سلايد)\s*(?:السابق|اللي قبل)", re.I)
# the whole message, while a slide is being discussed
_ONLY_NEXT = re.compile(r"\W*(?:and\s+|ok\s+|now\s+)?(?:the\s+)?next(?:\s+please)?\W*", re.I)
_ONLY_BACK = re.compile(r"\W*(?:go\s+back|previous)(?:\s+please)?\W*", re.I)


_PROTOCOL = re.compile(r"\bgo[\s-]*back[\s-]*n\b", re.I)


def _cues(text):
    """The text without names that look like "go back"."""
    return _PROTOCOL.sub("GBN", text)


def _singular(word):
    """costs -> cost, so that they match (not address, DNS or status)."""
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")) else word


def topic_words(text):
    """The words of a message that can name a course topic."""
    text = _cues(text)
    text = knowledge._CHAPTER.sub(" ", knowledge._NTH_SLIDE.sub(" ", knowledge._SLIDE.sub(" ", text)))
    return [_singular(w) for w in knowledge.words(text) if w not in GENERIC and not w.isdigit()]


@dataclass
class Turn:
    kind: str = "new"
    slides: tuple = None     # (chapter or None, [numbers]) of the slide being discussed
    topic: str = ""          # the text of the topic being discussed ("" for just a slide)
    parent: int = 0          # the number of the message it continues (0: none)
    linked: list = field(default_factory=list)   # all the messages it belongs with, oldest first


@dataclass
class _Thread:
    """One topic of the chat and the messages about it."""
    slides: tuple
    topic: str
    messages: list
    origin: int = 0          # "next slide" starts from another thread's message
    words: set = field(default_factory=set)      # the student's own topic words
    hints: set = field(default_factory=set)      # words of the answers and the tools
    mine: set = field(default_factory=set)       # "my network" -> network


def _moved(text, numbers, on_slide):
    """'next slide' / 'previous slide' -> the new number, or None. 'next one' only
    counts while a slide is being discussed (not in a quiz)."""
    for pattern, alone, step in ((_NEXT, _ONLY_NEXT, 1), (_BACK, _ONLY_BACK, -1)):
        m = pattern.search(text)
        one = m and (m.group(1) or "").lower() == "one"
        if (m and (on_slide or not one)) or (on_slide and alone.fullmatch(text)):
            return max(1, (numbers[-1] if step > 0 else numbers[0]) + step)
    return None


def _earlier_thread(text, own, threads):
    """The earlier topic a message goes back to, or None. With words like "back to" the
    answers and tools count too (rare words more). Without them it needs something the
    student called "my ...", or at least two, and half, of its topic words in common."""
    own, best, best_score = set(own), None, 0
    mine = {w.lower() for w in _MINE.findall(text)} - GENERIC
    back, again = _GOES_BACK.search(_cues(text)), _AGAIN.search(text)
    common = {w: sum(w in t.hints for t in threads) for w in own}
    for thread in threads:                       # (>=: the newest of two equal ones)
        shared = len(own & thread.words)
        called = 6 * len(mine & thread.mine)     # "my network", not just any "network"
        if back:
            score = 3 * shared + called + sum(1 / common[w] for w in own & thread.hints)
        elif called or (shared and again) or (shared >= 2 and 2 * shared >= len(own)):
            score = 3 * shared + called
        else:
            score = 0
        if score and score >= best_score:
            best, best_score = thread, score
    return best


def link(earlier, question, hints=(), last_slide=None):
    """Link all the student's messages: the Turn of each earlier message (oldest first)
    and then of this question. Messages are numbered from 1. hints: for each earlier
    message, words of its answer and tools ("Dijkstra" for "animate slide 14").
    last_slide(chapter): the number of its last slide, or None."""
    turns, threads, thread = [], [], None
    chapter, numbers = None, None
    for n, text in enumerate([*earlier, question], 1):
        named = knowledge.slide_reference(text)
        in_text = knowledge.chapter_reference(text)
        if not named and last_slide and _LAST_SLIDE.search(text):
            number = last_slide(in_text if in_text is not None else chapter)
            named = (in_text, [number]) if number else None
        on_slide = thread is not None and thread.slides is not None
        moved = _moved(text, numbers, on_slide) if numbers and not named else None
        own = topic_words(text)
        last = thread.messages[-1] if thread else 0
        if not named and in_text is not None and not own and on_slide and thread.slides[0] is None:
            named = (in_text, numbers)           # "slide 14" (which chapter?) "chapter 6"
            thread.slides = (in_text, numbers)
        if _WHOLE_CHAT.search(text) and n > 1:
            turns.append(Turn("chat", None, text, n - 1, list(range(1, n))))
            continue                             # the topic stays what it was
        if named or moved:
            if named:
                chapter = named[0] if named[0] is not None else chapter
                numbers = named[1]
            else:
                numbers = [moved]
            kind, place = "slide", (chapter, numbers)
            known = next((t for t in threads if t.slides == place), None)
            if known:
                thread, parent = known, known.messages[-1]
            else:                                # the next slide, or the slide of "chapter 5"
                parent = last if moved or (named[0] is None and chapter is not None) else 0
                thread = _Thread(place, "", [], origin=parent)
                threads.append(thread)
            topic = text if own else ""
        else:
            back, tells = None, _TELLS.search(text)
            # "change the link and animate it again" is about what is on the screen
            here = thread and _CHANGES.search(text) and not _GOES_BACK.search(_cues(text))
            if own and threads and not tells and not here:
                back = _earlier_thread(text, own, threads)
            if in_text is not None and not (back and _GOES_BACK.search(_cues(text))):
                chapter, numbers = in_text, None     # "chapter 5", and then "slide 14"
                kind = "new"
            elif thread and not own:
                kind = "vague"
            elif back and back is not thread:
                kind, thread = "return", back
            elif tells:
                kind = "new"
            elif thread and (here or back or _CONTINUES.search(text)
                             or (len(own) <= _LINKED_WORDS
                                 and (_POINTS_BACK.search(text) or _AND.search(text)))
                             or 2 * len(set(own) & thread.words) >= len(set(own))
                             or (len(own) <= 3 and _WHY.search(text) and set(own) & (thread.words | thread.hints))
                             or (len(own) <= 2 and _THE.search(text) and set(own) <= thread.hints)):
                kind = "linked"
            else:
                kind = "new"
            if kind == "new":
                thread = _Thread(None, text, [])
                threads.append(thread)
            elif thread.slides:                  # "next slide" starts from this one
                chapter, numbers = thread.slides
            topic, parent = thread.topic, (thread.messages[-1] if thread.messages else 0)
        before = [m for t in threads if thread.origin in t.messages for m in t.messages if m <= thread.origin]
        turns.append(Turn(kind, thread.slides, topic, parent, sorted({*before, *thread.messages})))
        thread.messages.append(n)
        thread.words.update(own)
        thread.mine.update({w.lower() for w in _MINE.findall(text)} - GENERIC)
        if n <= len(hints):
            thread.hints.update(topic_words(hints[n - 1]))
    return turns


def read(earlier, question, hints=()):
    """The Turn of this question (see link)."""
    return link(earlier, question, hints)[-1]


_MAP_LINKED, _MAP_TOTAL = 600, 9000              # characters: one linked message, the whole map
_KIND_TEXT = {"chat": "about the whole chat", "return": "goes back to", "new": "new topic"}


def _link_text(turn):
    if turn.kind in ("new", "chat"):
        return _KIND_TEXT[turn.kind]
    if not turn.parent:
        return "new topic"
    return f"{_KIND_TEXT.get(turn.kind, 'continues')} #{turn.parent}"


def chat_map(earlier, question, turns):
    """All the student's messages with their links, for the tutor. The messages that go
    with this question are given (nearly) whole; the others get shorter in a long chat,
    but none is left out. "" for the first message."""
    if not earlier:
        return ""
    now = turns[-1]
    whole = set(now.linked) if now.kind != "chat" else set()
    short = max(40, min(200, (_MAP_TOTAL - _MAP_LINKED * min(len(whole), 8)) // len(earlier)))
    whole = set(sorted(whole)[:1] + sorted(whole)[-7:])
    lines = []
    for n, (text, turn) in enumerate(zip(earlier, turns), 1):
        text, limit = " ".join(text.split()), _MAP_LINKED if n in whole else short
        if len(text) > limit:
            text = text[:limit] + "... (cut)"
        lines.append(f'{"*" if n in now.linked else "-"} #{n} ({_link_text(turn)}): "{text}"')
    return ("CHAT MAP: every message of the student in this chat, oldest first, and the one it continues "
            "(* = belongs with the new message). The words are exact; the links are a guide.\n"
            + "\n".join(lines) + f"\nNOW #{len(earlier) + 1}: "
            + (f"looks like a new topic, but that is not sure: it can also continue #{len(earlier)} or go back "
               "to another message" if now.kind == "new" else _link_text(now)))


def link_note(earlier, turns):
    """One line next to the new message: what it is linked to."""
    now = turns[-1]
    if not earlier or now.kind == "chat" or not now.parent:
        return ""
    text = " ".join(earlier[now.parent - 1].split())[:150]
    return (f'Link: this is message #{len(earlier) + 1} and it {_link_text(now)} ("{text}"). Check this '
            "link in the chat map before you answer.")


def slide_topic(texts):
    """What a slide is about, for the search: its first real lines (not the node names
    and numbers of a figure)."""
    lines = [line.strip() for text in texts for line in text.splitlines()
             if len(re.findall(r"[^\W\d_]{3,}", line)) >= 2 and not line.startswith("(")]
    return " ".join(lines[:3])[:250]


def search_text(question, turn, slide_texts):
    """The words to search the materials with."""
    before = " ".join(t for t in (turn.topic, slide_topic(slide_texts)) if t)
    if turn.kind == "vague":
        return before or question
    if turn.kind in ("linked", "return"):
        if len(topic_words(question)) > 12:      # a pasted problem has enough words of its own
            return question
        return f"{question} {before}".strip()
    if turn.kind == "slide" and not turn.topic:
        return before or question
    return question                              # its own words (also a pasted homework question)
