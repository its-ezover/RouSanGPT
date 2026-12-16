"""What belongs to a video's topic, for any topic of the course: its distinctive words, its
own section of the lecture slides, and whether a scene is about it. Used to keep a
single-topic video on its topic (video_rules, video_script.only_on_topic) and to take its
lecture slides from the topic's own section first (video_script.own_section_slides).

- distinctive topic words: the topic's words that few section headings of the course use
  ("dns", "subnetting"; never "ip", which half of chapter 4 uses);
- the topic's chapter: the chapter whose headings (slides or notes) name those words most
  (DNS: chapter 2, "DNS: the Domain Name System");
- its section: the slides of that chapter's deck whose title has a word of the topic, of
  its headings or of its key facts (the CIDR slide for subnetting), or whose text says a
  topic word at least twice while its title names no other topic (never "DHCP: Wireshark
  output", which says "subnet mask"). A slide of another chapter that only mentions the
  word (chapter 6, "a day in the life ... using DNS") is not in the section.
Nothing here needs the AI; the course materials are read once and kept."""
import re
import threading

DISTINCT_MOST = 8          # a word in more section headings than this says little about one topic
SECTION_MENTIONS = 2       # a slide whose text says a topic word this often belongs to the section
ON_TOPIC_SHARE = 1 / 3     # sentences of a scene that must name the topic when its title and bullets do not

_STOP = set("""a an the and or of to in on for with by from at as is are be it its this that these those how what
why when which who does do did work works working explain explained explaining video make makes about
introduction intro overview basics basic simple short quick detailed lesson please me my step steps using use
vs versus between part parts chapter course networks network networking computer""".split())

# ordinary words that headings use for any topic ("DNS records and MESSAGES", "how does a network
# GET the subnet PART"): never a sign that a scene or a slide is about one topic
_GENERIC = set("""name names system systems message messages get gets one part parts worked work example examples
calculation calculations more last word words still same take taking turn turns based detail details principle
principles requirement requirements scheme schemes secure conventional code codes number numbers non connection
connections request requests response responses service services function functions format formats model models
motivation abstraction approach approaches architecture case cases concept concepts data different end general
idea ideas key layer layers main new other own real role types type ways way each into but not since total
faster slower causes cause without with another discussion discussed finding find foundations split bit bits
block blocks identifies identify host hosts server servers client clients router routers switch switches packet
packets protocol protocols header headers address addresses addressing""".split())
KEY_FACTS_MOST = 3         # a key facts word counts for the section only when at most this many headings use it

_lock = threading.Lock()
_cache = {}


def reset():
    """Forget what was worked out from the materials (knowledge.refresh_sources calls it
    when the student adds or removes a course file)."""
    with _lock:
        _cache.clear()


def _tokens(text):
    return [w for w in re.findall(r"[a-z0-9]+", str(text or "").lower()) if len(w) > 1 and not w.isdigit()]


def _stem(word):
    word = word.lower()
    return word[:6] if len(word) >= 6 else re.sub(r"(?<=[a-z]{3})s$", "", word)


def _has(text, stems):
    """How many of the text's words match the stems."""
    return sum(1 for w in _tokens(text) if _stem(w) in stems)


def _headings():
    """[(course, chapter number, heading)] of every chapter in the materials (slides and notes)."""
    with _lock:
        if "headings" not in _cache:
            try:
                import knowledge
                found = [(c["course"], c["chapter"], h) for c in knowledge.chapters() for h in c["headings"]]
            except Exception as e:
                print(f"  (course headings not read: {str(e)[:80]})", flush=True)
                found = []
            if not found:                     # no materials yet: read again next time, never kept empty
                return []
            _cache["headings"] = found
        return _cache["headings"]


def _df(stem):
    return sum(1 for _, _, h in _headings() if stem in {_stem(w) for w in _tokens(h)})


def topic_stems(topic):
    """The stems of the topic's distinctive words (all its words when none is distinctive)."""
    words = [w for w in _tokens(topic) if w not in _STOP]
    stems = list(dict.fromkeys(_stem(w) for w in words))
    df = {s: _df(s) for s in stems}
    distinct = [s for s in stems if df[s] <= DISTINCT_MOST]
    if distinct:                              # the rarest ones: "caching" (1 heading), not "web" (4)
        rarest = min(df[s] for s in distinct)
        distinct = [s for s in distinct if df[s] <= max(2, 2 * rarest)]
    return set(distinct or stems)


def topic_chapter(topic):
    """The chapter number whose headings name the topic's distinctive words most, or None."""
    stems = topic_stems(topic)
    if not stems:
        return None
    score = {}
    for course, number, heading in _headings():
        if _has(heading, stems):
            score[number] = score.get(number, 0) + 1
    return max(score, key=lambda n: (score[n], -n)) if score else None


def _distinct_words(text, most=DISTINCT_MOST):
    return {_stem(w) for w in _tokens(text)
            if w not in _STOP and w not in _GENERIC and len(w) > 2 and _df(_stem(w)) <= most}


def _key_words(text):
    """The acronyms of a key fact's name that few course headings use (TTL, CIDR, MX);
    never a plain word ("run", "local", "entries"), which any neighbouring topic says too."""
    out = set()
    for word in re.findall(r"[A-Za-z0-9]+", str(text or "")):
        w = word.lower()
        if w in _STOP or w in _GENERIC or not (word.isupper() and len(word) >= 2):
            continue
        if _df(_stem(w)) <= KEY_FACTS_MOST:
            out.add(_stem(w))
    return out


def section_stems(topic):
    """The topic's stems, the distinctive words of its own headings in its chapter (DNS:
    hierarchy, resolution, iterated, recursive, records), and of its key facts' sub-topics
    (key_facts.json: CIDR for subnetting)."""
    key = ("stems", topic)
    with _lock:
        if key in _cache:
            return _cache[key]
    stems = set(topic_stems(topic))
    number = topic_chapter(topic)
    for _, n, heading in _headings():
        if n == number and _has(heading, topic_stems(topic)):
            stems |= _distinct_words(heading)
    try:
        import course_facts
        entry = course_facts.key_facts(topic) or {}
        for need in list(entry.get("must_cover") or []) + list(entry.get("facts") or []):
            stems |= _key_words(" ".join([need.get("name", ""), need.get("search", "")]))
    except Exception:
        pass
    with _lock:
        _cache[key] = stems
    return stems


def names_other(title, topic):
    """True when a slide's title names another topic of the course (a distinctive word that
    is not the topic's: "DHCP: Wireshark output" in a subnetting video)."""
    return bool(_distinct_words(title) - section_stems(topic))


def _deck(name):
    """[(slide number, title, text)] of a lecture deck (kept)."""
    with _lock:
        if name in _cache:
            return _cache[name]
    out = []
    try:
        import knowledge
        import slide_lines
        with knowledge._db_lock:
            rows = knowledge._db.execute("SELECT location FROM pieces WHERE source = ?", (name,)).fetchall()
        count = max((int(m.group(1)) for (loc,) in rows for m in [re.fullmatch(r"(?:slide|page) (\d+)", str(loc))]
                     if m), default=0)
        for n in range(1, count + 1):
            try:
                lines = slide_lines.lines(name, n, read_pictures=False)
            except Exception:
                lines = []
            texts = [line["text"] for line in lines]
            out.append((n, texts[0] if texts else "", " ".join(texts)))
    except Exception as e:
        print(f"  (slides of {name} not read: {str(e)[:80]})", flush=True)
    with _lock:
        _cache[name] = out
    return out


def section_slides(topic):
    """{(file, slide number)} of the topic's own section of the lecture slides (empty when
    the topic's chapter has no slides about it), or None when the topic's chapter is not
    known (then no slide is held back)."""
    key = ("section", topic)
    with _lock:
        if key in _cache:
            return _cache[key]
    number = topic_chapter(topic)
    found = None
    if number is not None:
        import knowledge
        stems, own, found = topic_stems(topic), section_stems(topic), set()
        for name in knowledge.SOURCES.get("slides", []):
            if knowledge.chapter_reference(name) != number:
                continue
            for n, title, text in _deck(name):
                if knowledge.is_toc(text) or re.search(r"\boutline\b", title, re.I):
                    continue
                if _has(title, own) or (_has(text, stems) >= SECTION_MENTIONS and not names_other(title, topic)):
                    found.add((name, n))
    with _lock:
        _cache[key] = found
    return found


def in_section(topic, name, number):
    """True when a lecture slide is in the topic's own section (or no section is known)."""
    found = section_slides(topic)
    return found is None or (name, int(number)) in found


def slide_title(name, number):
    return next((title for n, title, _ in _deck(name) if n == int(number)), "")


def says_key_fact(topic, text):
    """True when a text says one of the topic's key facts or must-cover sub-topics WHOLE
    (all its "said" patterns, key_facts.json), not only a word of one."""
    import course_facts
    entry = course_facts.key_facts(topic) or {}
    return any(f.get("said") and course_facts.said(f, text)
               for f in list(entry.get("facts") or []) + list(entry.get("must_cover") or []))


def on_topic(scene, topic, keep=None):
    """True when a scene is about the topic: its title or bullets name the topic or a
    heading of its section; or its narration says one of its key facts whole
    (says_key_fact; keep(text) when given); or at least ON_TOPIC_SHARE of its sentences
    name them. A scene about a neighbouring topic (DHCP in a subnetting video,
    encapsulation in a DNS video) is not."""
    import video_beats
    stems = section_stems(topic)
    if not stems or _has(" ".join([scene.title, *scene.bullets]), stems):
        return True
    said = video_beats.split_sentences(scene.narration)
    if (keep or (lambda text: says_key_fact(topic, text)))(scene.narration):
        return True
    named = sum(1 for x in said if _has(x, stems))
    return bool(said) and named >= ON_TOPIC_SHARE * len(said)
