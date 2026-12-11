"""Pictures that follow the voice (plan phase C).

C1, voice timing: edge-tts says when each word is spoken (tts.py). Here the words are
matched to the narration's sentences, so we know when each sentence starts and when
a given word ("here", "this", "look") is said.
"""
import re

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text):
    """The sentences of a narration, in order (never empty strings)."""
    return [s.strip() for s in _SENTENCE_END.split(text or "") if s.strip()]


MAX_SKIP = 12          # letters of the text that may be left unspoken between two words


def _norm(text):
    return re.sub(r"[^0-9a-z]+", "", text.lower())


def sentence_words(text, words):
    """For each sentence of `text`: the spoken words in it, as [(word, start_s, end_s)].
    words: what tts.synthesize gave, in speaking order. Words that cannot be found
    in the text are left out; a sentence can end up with no words."""
    sentences = split_sentences(text)
    spans, joined = [], ""
    for s in sentences:                       # where each sentence is in the joined text
        start = len(joined)
        joined += _norm(s)
        spans.append((start, len(joined)))
    found = [[] for _ in sentences]
    cursor = 0
    for word, start, end in words or []:
        w = _norm(str(word))
        if not w:
            continue
        at = joined.find(w, cursor)
        if at < 0 or at - cursor > MAX_SKIP:  # not in the text (or far ahead): skip it
            continue
        cursor = at + len(w)
        for k, (a, b) in enumerate(spans):
            if a <= at < b:
                found[k].append((str(word), float(start), float(end)))
                break
    return found


def sentence_times(text, words):
    """[(sentence, start_s, end_s)] for each sentence, or None when the timing is missing
    or does not fit (a sentence without words, or times that go backwards): the video
    then works as before."""
    sentences = split_sentences(text)
    per = sentence_words(text, words)
    if not sentences or any(not w for w in per):
        return None
    times = [(s, w[0][1], w[-1][2]) for s, w in zip(sentences, per)]
    starts = [t[1] for t in times]
    if starts != sorted(starts):
        return None
    return times


def word_time(text, words, sentence_index, word):
    """When `word` (for example "here") is first said in that sentence; None if it is not."""
    per = sentence_words(text, words)
    if not 0 <= sentence_index < len(per) or not word:
        return None
    target = _norm(word)
    for w, start, _ in per[sentence_index]:
        if _norm(w) == target:
            return start
    return None
