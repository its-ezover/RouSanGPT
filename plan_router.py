"""One pipeline for every video request: choose or make a lesson plan, check it, then
the usual write -> check -> render (video_tools._new_board).

route(topic, request, part) gives {"plan": LessonPlan, "note": ..., "series": {...}},
or {"message": ...} for the chat when no video should be made:

 a) a topic with a reviewed plan: that plan
 b) the same with the student's own numbers ("subnet 10.0.5.77/26", "RSA with p=7,
    q=13, e=5"): the plan, its inputs replaced, every number worked out again; numbers
    that cannot make a correct example (p not prime, e not coprime with phi(n)) are
    said to the student, with a request for new ones: never a wrong video
 c) a whole chapter, or several topics ("explain chapter 4", "DHCP and NAT"): their
    plans in course order, cut into parts of about PART_WORDS words; each part ends by
    offering the next
 d) a narrower question inside a planned topic ("explain the conditional GET"): only
    the matching scenes, with a short intro and summary
 e) a course topic with no plan: a plan drafted on the spot from its slides or pages
    (auto_plan), checked, saved to the data folder's auto_plans/ and added to the map; the
    chat says NO_PLAN_NOTE. One of the course's own exercises (its sources have an answer
    key): no video that solves it; its ideas, a hint or a similar problem are offered
 f) not in the course material: no video; the closest course topics are offered

A hand-written draft is used for its topic (it is better than one drafted on the spot),
with the same note as an auto plan, until it is reviewed.

Every plan a request uses is made concrete first (the numbers filled in, the calculators'
facts kept) and remembered (lesson_plans.remember), so a video made later from an
approved draft follows the same plan.
"""
import json
import re

from pydantic import BaseModel

import course_map
import lesson_plans as L

PART_WORDS = 1500            # about 10 minutes of narration in one part of a chapter
UNWRITTEN_WORDS = 100        # a scene the AI will write: about this many words
NARROW_SHARE = 0.99          # a narrow question: every word of it is in the scene's title or bullets


# ---------- plans of the map's topics ----------
def _answer_key(entry):
    """True when the topic's own materials include an answer key (a solution PDF, classified
    by knowledge.py): its draft plan's numbers are worked answers, so it stays out of videos
    unless drafts are asked for (ROUSANGPT_DRAFT_PLANS=1)."""
    import knowledge
    return any(knowledge.classify(s.get("file", "")) == "answers" for s in entry.get("sources") or [])


def plan_of(entry):
    """(plan, status) of a course topic: reviewed first, then a draft or an auto plan. A draft
    whose topic cites an answer key is skipped unless drafts are asked for."""
    best = None
    gated = _answer_key(entry) and not L.drafts_allowed()
    for f, plan, status in L.all_plans(True):
        if (plan.map_id or f.stem) == entry["id"]:
            if status == "draft" and gated:
                continue
            rank = {"reviewed": 2, "draft": 1}[status]
            if best is None or rank > best[0]:
                best = (rank, plan, "reviewed" if status == "reviewed" else ("auto" if plan.auto else "draft"))
    return (best[1], best[2]) if best else (None, "none")


def exercise(entry):
    """True for one of the course's own exercises, whose answers must stay hidden: the chat gives
    hints for it (homework.py), so a video must not work it out either."""
    return _answer_key(entry) and plan_of(entry)[0] is None


def _named_exercise(text):
    """The exercise a request names in full, or None."""
    return next((t for score, t in course_map.matches(text)[:1] if score > 10 and exercise(t)), None)


def _about_exercise(entry):
    """What the chat says instead of a video that solves an exercise."""
    words = _words(" ".join([entry["title"], *entry.get("aliases", [])])) - {"chapter", "homework", "problem", "exercise"}
    near = [(len(words & _words(" ".join([t["title"], *t.get("aliases", [])]))), -t["order"], t)
            for t in course_map.chapter_topics(entry["course"], entry["chapter"]) if not _answer_key(t)]
    near = [t["title"] for shared, _, t in sorted(near, key=lambda x: x[:2], reverse=True) if shared][:3]
    ideas = f"I can make a video about the ideas it uses: {_join(near)}. " if near else \
        "I can make a video about any topic of its chapter. "
    return {"message": f"**{entry['title']}** is one of the course's own exercises, so I will not make a video that "
                       f"solves it. 💡 {ideas}Or send me your own attempt here in the chat: I will give you a hint, or a "
                       "similar practice problem with other numbers."}


def recap(scenes, most=4):
    """The bullets of a summary without its own: the first bullet of up to `most` of the
    scenes before it, spread over the video."""
    firsts = list(dict.fromkeys(s.bullets[0] for s in scenes if s.bullets))
    if len(firsts) > most:
        firsts = [firsts[i * (len(firsts) - 1) // (most - 1)] for i in range(most)]
    return firsts


def concrete(plan, request="", status="reviewed", strict=True):
    """The plan with every number filled in from its calculators (the student's numbers
    when the request gives them), ready for one video. Raises BadNumbers."""
    import course_facts
    facts, values = {}, {}
    names = dict.fromkeys([plan.calculator, *(s.calculator for s in plan.scenes)])
    for name in names:
        if name:
            f, v = course_facts.calculate(name, request, (plan.inputs or plan.calculator_inputs)
                                          if name == plan.calculator else None, strict=strict)
            facts.update(f)
            values.update(v)

    def fill(x):
        return L.fill(x, values)

    def fill_must(m):
        if isinstance(m, dict):
            return {**m, "say": fill(m.get("say", "")), "said": [L.fill_pattern(r, values) for r in m.get("said", [])]}
        return fill(m)

    scenes = [s.model_copy(update={"title": fill(s.title), "bullets": [fill(b) for b in s.bullets],
                                   "narration": fill(s.narration), "inputs": [fill(i) for i in s.inputs],
                                   "must_say": [fill_must(m) for m in s.must_say], "calculator": ""})
              for s in plan.scenes]
    if scenes and scenes[-1].picture == "none" and not scenes[-1].bullets:     # never a summary that shows only its title
        scenes[-1] = scenes[-1].model_copy(update={"bullets": recap(scenes[:-1])})
    update = {"scenes": scenes, "calculator": "", "calculator_inputs": {}, "inputs": {},
              "facts": {**plan.facts, **facts}, "video_title": fill(plan.video_title),
              "never_say": [fill(x) for x in plan.never_say], "reviewed": status == "reviewed",
              "auto": plan.auto or status == "auto",
              "slide_typos": [t.model_copy(update={"shows": fill(t.shows), "correct": fill(t.correct)})
                              for t in plan.slide_typos]}
    if plan.prediction:
        update["prediction"] = plan.prediction.model_copy(update={"question": fill(plan.prediction.question),
                                                                  "answer": fill(plan.prediction.answer)})
    if plan.pause_question:
        update["pause_question"] = plan.pause_question.model_copy(
            update={"question": fill(plan.pause_question.question), "answer": fill(plan.pause_question.answer)})
    return plan.model_copy(update=update)


_NOISE = {"not", "way", "work", "happen", "happens", "mean", "means", "doe"}


def _words(text):
    out = set()
    for w in re.findall(r"[a-z][a-z0-9'-]*", str(text or "").lower()):
        w = w.strip("'-")
        if w and w not in course_map._STOP and w not in _NOISE and len(w) > 1:
            out.add(w[:-1] if w.endswith("s") and len(w) > 3 else w)
    return out


def _stem(word):
    for end in ("ing", "ed", "es", "s", "e"):
        if word.endswith(end) and len(word) - len(end) >= 3:
            return word[:-len(end)]
    return word


def _covered(word, words):
    """True when a word (or a longer or shorter form of it: subnet, subnetting; cache,
    caching) is in words."""
    a = _stem(word)
    return any(w == word or _stem(w) == a or (min(len(_stem(w)), len(a)) >= 4 and
                                             (_stem(w).startswith(a) or a.startswith(_stem(w)))) for w in words)


def _numbers_out(text):
    """The request without its numbers and number settings ("p=7", "10.0.5.77/26")."""
    t = re.sub(r"\b\w+\s*=\s*[\w./-]+", " ", str(text or ""))
    return re.sub(r"[\d./%]+", " ", t)


# ---------- d) a narrower question ----------
def narrow_scenes(plan, entry, text):
    """[scene index] when the request asks about only part of a planned topic: words
    beyond the topic's own name, all found in one or two scenes' titles; else []."""
    if re.search(r"\d", str(text or "")):
        return []                             # the student's numbers: the whole topic with them
    asked = _words(text) - {"video", "explain", "explanation"}
    titles = [_words(s.title) for s in plan.scenes]
    whole = [a for a in [plan.topic, *entry.get("aliases", [])]        # names of the whole topic, not of
             if not any(_words(a) and all(_covered(w, t) for w in _words(a)) for t in titles)]   # one scene
    own = _words(" ".join([entry["title"], entry["id"].replace("_", " "), *whole]))
    extra = {w for w in asked if not _covered(w, own)}
    if not extra:
        return []
    last = len(plan.scenes) - 1
    hits = []
    for k, s in enumerate(plan.scenes):
        if k == last and s.title.lower().startswith("summary"):
            continue
        have = _words(" ".join([s.title, *s.bullets]))
        if all(_covered(w, have) for w in extra):
            hits.append(k)
    return hits if 0 < len(hits) < len(plan.scenes) - 1 else []


def _join(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def narrow(plan, keep):
    """Only scenes keep of a concrete plan, with a short intro and summary."""
    chosen = [plan.scenes[k] for k in keep]
    titles = [s.title for s in chosen]
    written = all(s.narration.strip() for s in chosen)
    intro = L.PlanScene(title=f"{_join(titles)}: one part of {plan.topic}", picture="none", bullets=[f"One part of {plan.topic}"],
                        narration=(f"This short video explains {_join(titles)}, one part of {plan.topic}."
                                   if written else ""),
                        must_say=[] if written else [f"this video explains {_join(titles)}, part of {plan.topic}"])
    says = [m["say"] if isinstance(m, dict) else m for s in chosen for m in s.must_say]
    summary = L.PlanScene(title=f"Summary: {_join(titles)}", picture="none",
                          bullets=[b for s in chosen for b in s.bullets][:3],
                          narration=("To sum up, " + "; ".join(x.rstrip(".") for x in says[:3]) + "."
                                     if written and says else ""),
                          must_say=[] if written else says[:3])
    scenes = [intro, *chosen, summary]
    pred = None
    if plan.prediction and plan.prediction.before_scene - 1 in keep:
        pred = plan.prediction.model_copy(update={"before_scene": keep.index(plan.prediction.before_scene - 1) + 2})
    every = " ".join(s.narration + " " + " ".join(s.bullets) for s in chosen).lower()
    pause = plan.pause_question
    if pause and len(_words(pause.answer) - _words(every)) > len(_words(pause.answer)) / 2:
        pause = None
    return plan.model_copy(update={"scenes": scenes, "prediction": pred, "pause_question": pause,
                                   "video_title": f"{plan.topic}: {_join(titles)}"})


# ---------- c) a chapter, or several topics ----------
def _words_of(plan):
    return sum(len(s.narration.split()) if s.narration.strip() else UNWRITTEN_WORDS for s in plan.scenes)


def parts_of(plans):
    """The plans cut into parts of about PART_WORDS words (a topic is never split)."""
    parts, now, size = [], [], 0
    for p in plans:
        n = _words_of(p)
        if now and size + n > PART_WORDS:
            parts.append(now)
            now, size = [], 0
        now.append(p)
        size += n
    if now:
        parts.append(now)
    return parts


_A_NUMBER = re.compile(r"(?<![\w.])\d")      # "port 80", "106 ms"; not "rdt2.0" or "IPv6"
_ANALOGY = re.compile(r"\banalog", re.I)


def _prediction_of(plans):
    """The plan whose prediction a joined video asks (it asks one): the first that gives a
    case with numbers to work out, else the first that is not about an analogy, else None."""
    asked = [p for p in plans if p.prediction and not _ANALOGY.search(p.prediction.question)]
    return next((p for p in asked if _A_NUMBER.search(p.prediction.question)), asked[0] if asked else None)


def joined(plans, name, part, parts, label):
    """One plan of several concrete plans, in order, after an intro scene."""
    titles = [p.topic for p in plans]
    several = label == _join(titles)           # a few topics asked for together, not a chapter
    opening = (f"Part {part} of {parts} of {label} covers {_join(titles)}." if parts > 1 else
               f"This video has {len(titles)} parts: " + ", then ".join(titles) + "." if several else
               f"{label} in one video covers {_join(titles)}.")
    intro = L.PlanScene(title="What this video covers" if several else name, picture="none", bullets=titles[:4], narration=opening)
    asks = _prediction_of(plans)
    scenes, pred, pause, scope = [intro], None, None, {}
    for p in plans:
        at = len(scenes)
        for x in p.never_say:                  # a topic's never_say is about its own scenes, not the others'
            lo, hi = scope.get(x, (at, at + len(p.scenes)))
            scope[x] = [min(lo, at), max(hi, at + len(p.scenes))] if x in scope else [at, at + len(p.scenes)]
        if p is asks:
            pred = p.prediction.model_copy(update={"before_scene": p.prediction.before_scene + at})
        if p.pause_question:
            pause = p.pause_question
        scenes += p.scenes
    return L.LessonPlan(topic=name, video_title=name, scenes=scenes, prediction=pred, pause_question=pause,
                        never_say=list(dict.fromkeys(x for p in plans for x in p.never_say)),
                        never_scope=scope if len(plans) > 1 else {},
                        slide_typos=[t for p in plans for t in p.slide_typos],
                        facts={k: v for p in plans for k, v in p.facts.items()},
                        reviewed=all(p.reviewed for p in plans), auto=any(p.auto for p in plans),
                        chapter=plans[0].chapter)


def chapter_route(entries, label, part=0, draft_missing=False):
    """The plans of these course topics joined, part `part` of them (1 when 0).
    draft_missing: a topic without a plan gets one drafted on the spot (a request that
    names a few topics; a whole chapter lists them instead)."""
    have, missing, reviewed = [], [], True
    for e in entries:
        plan, status = plan_of(e)
        if plan is None and draft_missing:
            plan, status = auto_plan(e, e["title"]), "auto"
        if plan is None:
            missing.append(e["title"])
            continue
        reviewed = reviewed and status == "reviewed"
        have.append(concrete(plan, "", status, strict=False).model_copy(update={"topic": e["title"]}))
    if not have:
        return {"message": f"No lesson plan covers {label} yet, so I cannot make this video. Topics: "
                           f"{_join([e['title'] for e in entries])}. Ask for one of them and I will draft its "
                           "plan on the spot."}
    runs = parts_of(have)
    k = max(1, min(int(part or 1), len(runs)))
    many = len(runs) > 1
    name = f"{label}" + (f" (part {k} of {len(runs)})" if many else "")
    plan = joined(runs[k - 1], name, k, len(runs), label)
    series = {"chapter": label, "part": k if many else 0, "parts": len(runs) if many else 0,
              "next_part": (f"Part {k + 1} covers {_join([p.topic for p in runs[k]])}." if k < len(runs) else ""),
              "topics": [p.topic for p in have]}
    note = "" if reviewed else L.NO_PLAN_NOTE
    if missing:
        note = (note + " " if note else "") + (f"Not in this video yet (no lesson plan): {_join(missing)}.")
    return {"plan": plan, "note": note, "series": series}


# ---------- e) a plan drafted on the spot ----------
class AutoScene(BaseModel):
    title: str
    slide: str = ""
    picture: str = "none"
    inputs: list[str] = []
    must_say: list[str] = []


class AutoPrediction(BaseModel):
    before_scene: int = 0
    question: str = ""
    answer: str = ""


class AutoPlan(BaseModel):
    scenes: list[AutoScene]
    prediction: AutoPrediction | None = None
    pause_question: str = ""
    pause_answer: str = ""
    never_say: list[str] = []


AUTO_PROMPT = """You draft the LESSON PLAN of a short university video about "{topic}" ({course},
chapter {chapter}{section}). A plan fixes the scenes; another step writes the narration.

Use ONLY this course material (each slide or page is marked [file#number]):
{material}

Make 3 to 7 scenes, in teaching order (what it is, how it works, a worked example when the
material has numbers, and a final "Summary: ..." scene). For each scene give:
- title: short, from the material's own words
- slide: the ONE marked slide or page it shows, copied exactly like "{example_ref}", or "" (none)
- picture: "course_slide" when it shows its slide, one of these figures: {figures}, or "none"
- inputs: the figure's inputs (only for a figure: {figure_inputs})
- must_say: 1 to 3 short facts the narration must say, copied from the material's wording
Also: a prediction question asked before the worked-example scene (before_scene: its number,
from 1) with its answer (a case the student can reason out from the question alone, never
a detail of an analogy or a name to remember), a pause question with its answer, and never_say: 1 to 3 common
mistakes about this topic that the narration must never say. Use no fact, number or example
that is not in the material."""


def _ranges(spec):
    out = []
    for part in str(spec or "").split(","):
        a, _, b = part.strip().partition("-")
        if a.strip().isdigit():
            out += list(range(int(a), int(b or a) + 1))
    return out


def material(entry, most_chars=14000):
    """[(ref "file#n", text)] of a course topic's sources."""
    import sqlite3
    import knowledge
    import topic_scope
    out = []
    for src in entry["sources"]:
        if src.get("slides"):
            want = set(_ranges(src["slides"]))
            for n, title, text in topic_scope._deck(src["file"]):
                if n in want:
                    out.append((f"{src['file']}#{n}", f"{title}: {text}"))
        elif src.get("pages"):
            want = set(_ranges(src["pages"]))
            db = sqlite3.connect(str(knowledge.STORE_FILE))
            rows = db.execute("select location, text from pieces where source = ?", (src["file"],)).fetchall()
            db.close()
            for loc, text in rows:
                m = re.match(r"page (\d+)", str(loc))
                if m and int(m.group(1)) in want:
                    out.append((f"{src['file']}#{m.group(1)}", text))
        elif src.get("notes"):
            db = sqlite3.connect(str(knowledge.STORE_FILE))
            rows = db.execute("select location, text from pieces where source = ?", (src["notes"],)).fetchall()
            db.close()
            names = _words(" ".join([entry["title"], *entry.get("aliases", [])]))
            for loc, text in rows:
                if len(names & _words(text)) >= 2:
                    out.append((f"{src['notes']}#{loc}", text))
    seen, kept, size = set(), [], 0
    for ref, text in out:
        if ref in seen:
            continue
        seen.add(ref)
        text = re.sub(r"\s+", " ", text).strip()
        if size + len(text) > most_chars:
            break
        kept.append((ref, text))
        size += len(text)
    return kept


def _figures(entry, text):
    import explainers  # noqa: F401  (registers the kinds)
    import video_rules
    import visual_kit
    kinds = [k for k in entry.get("tools", []) if k in visual_kit.KINDS]
    kinds += [k for k, words in video_rules.DRAWS.items() if re.search(words, text, re.I) and k in visual_kit.KINDS]
    course = "crypto" if entry["course"] in course_map.SECRETS else "networks"
    return [k for k in dict.fromkeys(kinds) if visual_kit.KINDS[k]["course"] == course]


def _found(phrase, text):
    """True when most content words of a must_say phrase are in the material."""
    words = _words(phrase)
    return bool(words) and len(words & _words(text)) / len(words) >= 0.7


def auto_plan(entry, topic, request=""):
    """A plan drafted now from the topic's course material, checked and saved to
    lesson_plans.AUTO_DIR/<id>.json. None when the AI cannot draft one, and for an exercise."""
    if exercise(entry):
        return None
    import visual_kit
    import video_tools
    found = material(entry)
    if not found:
        return None
    text = " ".join(t for _, t in found)
    refs = [r for r, _ in found]
    slide_refs = [r for r in refs if not re.search(r"\.md#|top-down|kurose", r, re.I)]
    figures = _figures(entry, text)
    prompt = AUTO_PROMPT.format(
        topic=entry["title"], course=course_map.COURSES[entry["course"]], chapter=entry["chapter"],
        section=f", section {entry['section']}" if entry.get("section") else "",
        material="\n\n".join(f"[{r}] {t[:1500]}" for r, t in found), example_ref=(slide_refs or refs)[0],
        figures=", ".join(figures) or "(none)",
        figure_inputs="; ".join(f"{k}: {visual_kit.KINDS[k]['inputs']}" for k in figures) or "none")
    got = video_tools._ask_json(prompt, AutoPlan, "lesson plan draft")
    if not got or not got.scenes:
        return None
    scenes, dropped = [], []
    for s in got.scenes[:7]:
        slide = s.slide.strip() if s.slide.strip() in slide_refs else ""
        pic = s.picture.strip()
        kind = pic.split(":", 1)[-1]
        if pic == "course_slide" and slide:
            picture = "course_slide"
        elif kind in figures:
            picture = f"explainer:{kind}"
        else:
            picture = "none"
        must = [m for m in s.must_say if _found(m, text)]
        dropped += [m for m in s.must_say if m not in must]
        scenes.append(L.PlanScene(title=s.title.strip()[:80], slides=[slide] if slide else [], picture=picture,
                                  inputs=[str(x) for x in s.inputs] if picture.startswith("explainer") else [],
                                  must_say=must[:3]))
    if len(scenes) < 2:
        return None
    if not scenes[-1].title.lower().startswith("summary"):       # a video ends with its summary
        scenes.append(L.PlanScene(title=f"Summary: {entry['title']}", picture="none"))
    else:
        scenes[-1] = scenes[-1].model_copy(update={"picture": "none", "slides": [], "inputs": []})
    pred = None
    if got.prediction and got.prediction.question and 1 <= got.prediction.before_scene <= len(scenes):
        pred = L.Prediction(before_scene=got.prediction.before_scene, question=got.prediction.question,
                            answer=got.prediction.answer)
    pause = L.PauseQuestion(question=got.pause_question, answer=got.pause_answer) if got.pause_question else None
    plan = L.LessonPlan(topic=entry["title"], aliases=entry.get("aliases", []), chapter=entry["chapter"],
                        course=entry["course"], map_id=entry["id"], auto=True, scenes=scenes, prediction=pred,
                        pause_question=pause, never_say=[x for x in got.never_say if x.strip()][:3],
                        notes="Drafted on the spot for: " + str(request or topic)[:200] +
                              (f". must_say not found in the material, dropped: {dropped}" if dropped else ""))
    L.AUTO_DIR.mkdir(parents=True, exist_ok=True)
    path = L.AUTO_DIR / f"{entry['id']}.json"
    path.write_text(json.dumps(plan.model_dump(exclude_defaults=True), indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    print(f"  (lesson plan drafted on the spot: {path.name}, {len(scenes)} scenes)", flush=True)
    if course_map.by_id(entry["id"]) is None:
        course_map.add_topic({**entry, "status": "auto"})
    return plan


def find_section(text):
    """A course topic that is not in the map yet, from the slide titles of the course's
    own decks (the topic in a slide title, not just mentioned): a new map entry, or None."""
    import topic_scope
    asked = _words(_numbers_out(text)) - {"video", "explain"}
    if not asked:
        return None
    files = {}
    for t in course_map.topics():
        for s in t["sources"]:
            if s.get("slides"):
                files[s["file"]] = (t["course"], t["chapter"], t["chapter_title"])
    for f, (course, ch, ch_title) in files.items():
        hits = [n for n, title, _ in topic_scope._deck(f) if asked <= _words(title)]
        if hits:
            name = " ".join(w.capitalize() for w in sorted(asked))
            tid = re.sub(r"[^a-z0-9]+", "_", " ".join(sorted(asked))).strip("_")
            return {"id": tid, "title": name, "course": course, "chapter": ch, "chapter_title": ch_title,
                    "section": "", "sources": [{"file": f, "slides": ",".join(map(str, hits[:8]))}],
                    "aliases": [], "tools": [], "status": "auto"}
    return None


def scene_hit(text):
    """The map topic of a plan with a scene whose title has every word asked ("TCP
    states" -> the handshake plan's "The states on each side"), or None."""
    asked = _words(_numbers_out(text)) - {"video", "explain"}
    if not asked:
        return None
    for f, plan, status in L.all_plans(True):
        entry = course_map.by_id(plan.map_id or f.stem)
        if entry is None:
            continue
        if status == "draft" and _answer_key(entry) and not L.drafts_allowed():
            continue
        own = _words(" ".join([plan.topic, entry["title"]]))
        for s in plan.scenes:
            have = _words(s.title) | own
            if all(_covered(w, have) for w in asked) and any(_covered(w, _words(s.title)) for w in asked):
                return entry
    return None


def slide_hit(text, least=2):
    """The map topic whose own slides say every word asked (on at least `least` of its
    slides), or None: the topic is in the course even when no title names it."""
    import topic_scope
    asked = _words(_numbers_out(text)) - {"video", "explain"}
    if not asked:
        return None
    best = None
    for t in course_map.topics():
        for src in t["sources"]:
            if not src.get("slides"):
                continue
            want = set(_ranges(src["slides"]))
            n = sum(1 for k, title, body in topic_scope._deck(src["file"])
                    if k in want and all(_covered(w, _words(f"{title} {body}")) for w in asked))
            if n >= least and (best is None or n > best[0]):
                best = (n, t)
    return best[1] if best else None


# ---------- the route ----------
def _ask_numbers(topic, wrong):
    return {"message": f"Those numbers cannot make a correct {topic} example: {wrong}. Please give new numbers "
                       "and I will make the video with them."}


def _several(hits, text):
    """The topics a request names together ("DHCP and NAT"): 2 or more full names."""
    full = [t for score, t in hits if score >= 10]
    if len(full) < 2 or not re.search(r"\band\b|,|&", text):
        return []
    picked, used = [], []
    for t in full:
        names = [n for n in course_map._names(t) if course_map._norm(n) in course_map._norm(text)]
        best = max(names, key=len)
        if any(course_map._norm(best) in course_map._norm(u) or course_map._norm(u) in course_map._norm(best)
               for u in used):
            continue
        used.append(best)
        picked.append(t)
    return sorted(picked, key=lambda t: t["order"]) if len(picked) > 1 else []


_POINTS_BACK = re.compile(r"\b(?:this|that|it|its|them|they|these|those|both|same|above|previous|last)\b", re.I)


def in_scope(topic, request):
    """The topic without the ones only the AI added: "how SubBytes works" once came as "extended
    Euclid, GF(2^n) and SubBytes", and two thirds of the video was about something else. The
    student's own words decide, when they name a course topic and point back at nothing."""
    if not request or _POINTS_BACK.search(request) or course_map.chapter_asked(f"{topic} {request}"):
        return topic
    asked = [t["id"] for score, t in course_map.matches(request) if score >= 10]
    more = _several(course_map.matches(topic), topic)
    return request if asked and any(t["id"] not in asked for t in more) else topic


def route(topic, request="", part=0):
    """The plan of a video request (see the module's notes), or {"message": ...}."""
    topic = in_scope(topic, request)
    text = f"{topic} {request}".strip()
    named = _named_exercise(text)
    if named:                                 # ("chapter 1 homework delays" is not all of chapter 1)
        return _about_exercise(named)
    asked = course_map.chapter_asked(text)
    if asked == "ask":
        return {"message": "Which chapter do you mean: Computer Networks or Cryptography?"}
    if asked:
        course, ch = asked
        entries = course_map.chapter_topics(course, ch)
        label = f"{course_map.COURSES[course]} chapter {ch}: {entries[0]['chapter_title']}"
        return chapter_route(entries, label, part or _part_asked(text))
    hits = course_map.matches(text)
    several = _several(hits, text)
    if several:
        return chapter_route(several, _join([t["title"] for t in several]), part or _part_asked(text),
                             draft_missing=len(several) <= 3)
    entry = hits[0][1] if hits else None
    if entry is None:
        entry = scene_hit(text) or slide_hit(text) or find_section(text)
        if entry is None:
            near = course_map.closest(text)
            offer = (" The closest course topics are " + _join([f"{t['title']} ({course_map.COURSES[t['course']]} "
                                                               f"chapter {t['chapter']})" for t in near]) +
                     ". Shall I make a video about one of them?") if near else \
                " Ask me for a topic from the Computer Networks or Cryptography chapters."
            return {"message": f"\"{topic}\" is not in the course material, so I will not make a video about it."
                               + offer}
    plan, status = plan_of(entry)
    if plan is None and exercise(entry):
        return _about_exercise(entry)
    if plan is None:
        plan = auto_plan(entry, topic, request)
        status = "auto"
        if plan is None:
            return {"message": f"There is no lesson plan for {entry['title']} yet, and I could not draft one right "
                               "now (the AI did not answer). Please try again in a minute."}
    import course_facts
    try:
        plan = concrete(plan, text, status)
    except course_facts.BadNumbers as e:
        return _ask_numbers(entry["title"], e)
    keep = narrow_scenes(plan, entry, text)
    if keep:
        plan = narrow(plan, keep)
    return {"plan": plan, "note": "" if status == "reviewed" else L.NO_PLAN_NOTE, "series": {}}


def scripted(topic):
    """True when route(topic) needs no AI and the request asks for nothing but that topic: a
    chapter, or topics named in full whose lesson plans have every word written. False for a
    word no plan has ("DNS for pirates"): the chat's AI reads such a request."""
    if _named_exercise(topic):
        return True                           # (route says why there is no video: no AI either)
    if course_map.chapter_asked(topic) is not None:
        rest = re.sub(r"\b(?:chapter|ch\.?|part)\s*\d+\b", " ", str(topic), flags=re.I)
        return _words(rest) <= {"network", "computer", "crypto", "cryptography", "second", "third", "next"}
    hits = course_map.matches(topic)
    entries = _several(hits, topic) or [t for score, t in hits[:1] if score >= 10]
    have = set()
    for entry in entries:
        plan, _ = plan_of(entry)
        have |= _words(" ".join(course_map._names(entry)))
        if plan is None and exercise(entry):
            continue
        if not L.written(plan):
            return False
        have |= _words(" ".join([plan.topic, *plan.aliases,
                                 *(" ".join([s.title, *s.bullets]) for s in plan.scenes)]))
    return bool(entries) and all(_covered(w, have) for w in _words(_numbers_out(topic)))


_PART = re.compile(r"\bpart\s*(\d+)\b|\b(second|third|fourth|next) part\b", re.I)


def _part_asked(text):
    m = _PART.search(str(text or ""))
    if not m:
        return 0
    return int(m.group(1)) if m.group(1) else {"second": 2, "next": 2, "third": 3, "fourth": 4}[m.group(2).lower()]
