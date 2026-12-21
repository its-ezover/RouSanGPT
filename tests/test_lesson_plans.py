"""Checks of the lesson plans (lesson_plans.py): finding a topic's plan, its numbers from
the calculators, a script that follows it exactly, and the checks after writing.

    python tests/test_lesson_plans.py

No Gemini and no internet: the AI's answers are made up here. Exit code 0 means every
check passed.
"""
import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-plans-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

import course_facts  # noqa: E402
import knowledge  # noqa: E402
import lesson_plans as L  # noqa: E402
import video_rules  # noqa: E402
import video_tools  # noqa: E402

failed = 0


def check(name, ok):
    global failed
    if not ok:
        failed += 1
    print(("PASS  " if ok else "FAIL  ") + name)


C2 = "Chapter_2_V7.01-DrRousan-July2023.pptx"
knowledge.SOURCES["slides"] = [C2, "Chapter_3_V7.01-DRRousan-July2023.pptx", "Chapter_4_V7.01-DRRousan-July2023.pptx"]

# ---------- the five plans load, and are found by their names ----------
plans = {p.topic: p for _, p, _ in L.all_plans(True)}
check(f"plans: the five topics have a plan ({sorted(plans)})",
      {"Web caching", "IP subnetting", "DNS", "TCP 3-way handshake", "RSA"} <= set(plans))
for request, topic in [("explain DNS", "DNS"), ("explain IP subnetting", "IP subnetting"),
                       ("make a video about web caching", "Web caching"),
                       ("explain the TCP three-way handshake", "TCP 3-way handshake"),
                       ("RSA with p=5, q=11, e=3, m=9", "RSA")]:
    found, _ = L.find(request, drafts=True)
    check(f"find: '{request}' -> {topic}", found is not None and found.topic == topic)
check("find: a topic without a plan finds none", L.find("explain quantum key distribution", drafts=True)[0] is None)
check("find: a draft is not used for videos unless asked for", L.find("explain DNS", drafts=False)[0] is None
      or (L.PLANS_DIR / "dns.json").exists())
check("/plans: says which topics are reviewed and which are drafts",
      "Reviewed plans:" in L.plans_text() and "Drafts" in L.plans_text() and "DNS" in L.plans_text()
      and "Coverage:" in L.plans_text())
check("/plans: the chat answers it", r'"\s*/plans?\s*"' in (ROOT / "agent.py").read_text().replace("\\\\", "\\")
      or "/plans?" in (ROOT / "agent.py").read_text())

# ---------- numbers come from the calculators ----------
rsa = plans["RSA"]
facts, values = L.computed(rsa, "RSA with p=5, q=11, e=3, m=9")
check(f"numbers: RSA's n, phi, d and c are computed ({values.get('n')}, {values.get('phi')}, {values.get('d')}, "
      f"{values.get('c')})", (values["n"], values["phi"], values["d"], values["c"]) == ("55", "40", "27", "14"))
_, other = L.computed(rsa, "RSA with p=7, q=13, e=5, m=4")
check("numbers: the student's own p, q, e and m are used", other["n"] == "91" and other["d"] == str(pow(5, -1, 72)))
fields = L.picture_fields(rsa.scenes[4], values)
check("numbers: a figure's inputs are the calculator's values (decrypt c = 14 with d = 27, n = 55)",
      fields["diagram_type"] == "anim_explainer" and fields["explainer_kind"] == "modular_power"
      and fields["explainer_inputs"] == ["14", "27", "55"])
import explainers  # noqa: E402,F401
import visual_kit  # noqa: E402
figure = visual_kit.build("modular_power", fields["explainer_inputs"])
check("numbers: the decryption figure uses d = 27 itself (11011 in binary), never a reduced exponent",
      "".join(row[0] for row in figure["details"]["rows"]) == "11011" and figure["result"] == "14^27 mod 55 = 9")
check("numbers: the inverse is worked out in words (40 = 13 times 3 plus 1, ... minus 13 plus 40 = 27)",
      values["inverse_story"] == "40 = 13 times 3 plus 1, so 3 times minus 13 leaves a remainder of 1, "
                                 "and minus 13 plus 40 = 27")
web = plans["Web caching"]
_, wv = L.computed(web)
check("numbers: web caching's 0.97% (not the slide's 9.7%) is the calculator's",
      wv["util_fast_pct"] == "0.97" and any(t.shows == "9.7%" for t in web.slide_typos))
check("numbers: the slide's typo and the right value go into the prompt",
      "the slide shows 9.7%" in L.scene_prompt(web) and "0.97%" in L.scene_prompt(web))

# ---------- a script that follows the plan ----------
dns = plans["DNS"].model_copy(update={"scenes": [s.model_copy(update={"narration": "", "bullets": []})
                                                 for s in plans["DNS"].scenes]})   # (the AI writes the words)
good = {1: "DNS turns host names into IP addresses. It runs over UDP, on port 53. DNS also gives host aliasing, "
           "mail server aliasing and load distribution.",
        2: "One central server would be a single point of failure, carry the whole traffic volume, be distant "
           "and be hard to maintain. "
           "The root servers point to the TLD servers, like .edu, and those to the authoritative servers. "
           "Your local DNS server, the resolver, sits near you.",
        3: "Here cis.poly.edu asks its local DNS server for gaia.cs.umass.edu. In an iterated query each server "
           "answers with the next server to ask. The answer is 128.119.245.12.",
        4: "In a recursive query the server asked finds the answer itself. In practice, the host's query is "
           "recursive and the local server's queries are iterated.",
        5: "A DNS server caches every mapping it learns. Each entry expires when its TTL runs out. TLD servers are "
           "usually cached, so the root is often skipped.",
        6: "Each resource record has a name, a value, a type and a TTL. Type A maps a hostname to an IP address, "
           "NS names a domain's server, CNAME gives an alias and MX a mail server.",
        7: "DNS turns names into addresses, step by step, and caches what it learns."}


def script(texts, title="How DNS works"):
    return L.PlanScript(video_title=title, scenes=[L.PlanSceneScript(number=k, bullets=["b"], narration=t)
                                                   for k, t in texts.items()])


asked = []


def fake_ask(answers):
    def ask(prompt, schema, what, fast=False):
        asked.append(prompt)
        return answers[min(len(asked), len(answers)) - 1]
    return ask


saved_ask = video_tools._ask_json
saved_all = L.all_problems
L.all_problems = lambda plan, board, request="": [(k, p) for k, p in L.problems(plan, board, request)
                                                   if k and not L.scene_written(plan, k - 1)]
video_tools._ask_json = fake_ask([script(good)])
board = L.write_board(dns, "DNS", "explain DNS")
check("write: the plan's scenes, in order, with its titles", [s.title for s in board.scenes] ==
      [s.title for s in dns.scenes] and board.lesson_plan == "DNS")
check("write: the planned picture (the DNS message exchange, with its replies)",
      board.scenes[2].diagram_type == "anim_message_exchange"
      and board.scenes[2].sequence_messages[-1] == "Local DNS -> cis.poly.edu: 128.119.245.12")
check(f"write: every must_say fact said, nothing never_say: no problems {L.problems(dns, board)}",
      L.problems(dns, board) == [])
check("write: one request when nothing is missing", len(asked) == 1)
check("write: the prompt gives each scene's must_say, the never_say and the rules",
      "MUST SAY" in asked[0] and "NEVER SAY" in asked[0] and "VIDEO RULES" in asked[0]
      and "Never add, drop, merge or move a scene" in asked[0])
check("write: the plan's prediction and pause question", board.predict_before == 3
      and "gaia.cs.umass.edu" in board.predict_question and board.think_question.startswith("Why can"))
check("write: must_lines keep each must_say sentence through later passes",
      any("128.119.245.12" in line for line in board.must_lines))

asked.clear()
missing = {**good, 6: "Records are what DNS stores."}
video_tools._ask_json = fake_ask([script(missing), script({6: good[6]})])
board2 = L.write_board(dns, "DNS", "explain DNS")
check("write: a scene that misses a must_say fact is asked again, only that scene",
      len(asked) == 2 and "THESE SCENES MISSED" in asked[1] and "scene 6" in asked[1]
      and L.problems(dns, board2) == [])

bad = {**good, 1: "DNS turns host names into IP addresses. It runs over TCP port 53. ICANN manages names."}
video_tools._ask_json = fake_ask([script(bad), script(bad)])
board3 = L.write_board(dns, "DNS", "explain DNS")
probs = L.problems(dns, board3)
check(f"check: never_say is caught (TCP port 53, ICANN) and UDP is missed: {probs}",
      any("never says" in p and "tcp" in p.lower() for _, p in probs)
      and any("never says" in p and "ICANN" in p for _, p in probs)
      and any(k == 1 and "must say" in p for k, p in probs))

moved = board.model_copy(update={"scenes": [s.model_copy(update={"diagram_type": "course_slide",
                                                                 "slide_file": C2, "slide_number": 49})
                                            if k == 1 else s for k, s in enumerate(board.scenes)]})
check("check: a scene with a picture the plan does not give is found",
      any(k == 2 and "picture" in p for k, p in L.problems(dns, moved)))
check("follow: a pass that changed a picture is put back on the plan",
      L.follow(dns, moved).scenes[1].diagram_type == "none" and L.problems(dns, L.follow(dns, moved)) == [])
built = board.model_copy(update={"scenes": [s.model_copy(update={"diagram_type": "sequence"}) if k == 2 else s
                                            for k, s in enumerate(board.scenes)]})
check("follow: a still message diagram is the same picture as its animation (not reset)",
      L.same_picture(built.scenes[2], L.picture_fields(dns.scenes[2], {})))
video_tools._ask_json = saved_ask
L.all_problems = saved_all

# ---------- the pipeline uses a plan, and says so when there is none ----------
src = (ROOT / "video_tools.py").read_text()
check("pipeline: a topic with a plan is written from it (no AI-planned scenes)",
      "lesson_plans.write_board(plan, topic" in src and "polish_plan(" in src)
check("pipeline: no reviewed plan: the chat says so", "lesson_plans.NO_PLAN_NOTE" in src and
      "No reviewed lesson plan for this topic yet - please check this video before sharing." == L.NO_PLAN_NOTE)
check("pipeline: every finished video gets its .check.txt", "video_rules.write_check(out_file" in src)

# ---------- a plan file that is broken is never used ----------
broken = Path(DATA) / "broken.json"
broken.write_text(json.dumps({"topic": "x"}))
check("load: a broken plan is reported, not used", L.load(broken) is None)
check("calculators: every plan's calculator exists",
      all(not p.calculator or p.calculator in course_facts.CALCULATOR_BY_NAME for p in plans.values()))
check("rules index names the plan checks", any("lesson_plans.problems" in r[3] for r in video_rules.RULES))

# ---------- a plan with its narration written: said word for word ----------
import video_beats  # noqa: E402
import video_script  # noqa: E402

tcp = plans["TCP 3-way handshake"]
five = ["Web caching", "IP subnetting", "DNS", "TCP 3-way handshake", "RSA"]
check("written: the five plans have every scene's narration written", all(L.written(plans[t]) for t in five))
asked.clear()
video_tools._ask_json = fake_ask([None])
token = video_tools.REQUEST.set("explain the TCP 3-way handshake")
wb = L.write_board(tcp, "TCP 3-way handshake", "explain the TCP 3-way handshake")
check("written: no AI is asked for the words", wb is not None and not asked)
check("written: the narration is the plan's, with the calculator's numbers",
      "Seq=33 and ACKnum=11" in wb.scenes[3].narration and "{" not in " ".join(s.narration for s in wb.scenes)
      and wb.video_title == "The TCP 3-way handshake")
polished = video_script.polish_plan("TCP 3-way handshake", wb, tcp)
check("written: no pass rewrites it", [s.narration for s in polished.scenes] == [s.narration for s in wb.scenes])
words_found = [p for p in video_rules.check_storyboard(wb, "explain the TCP 3-way handshake", "TCP 3-way handshake")
               if "lecture file" not in p[2]]          # (no lecture files in this test's data folder)
check(f"written: it passes every storyboard and video check ({words_found})",
      not words_found and not video_rules.check_video(wb, tcp, "explain the TCP 3-way handshake",
                                                       "TCP 3-way handshake"))
scene = wb.scenes[1]
sentences = video_beats.split_sentences(scene.narration)
beats = video_tools._fixed_beats("TCP 3-way handshake", scene, "detailed")
check("written: without an AI answer, each sentence is one beat, word for word, the steps spread over them",
      [b.sentence for b in beats] == sentences and beats[0].step == 0
      and beats[-1].step == len(video_beats.scene_steps(scene, "detailed")["steps"]) - 1)
reworded = video_tools.BeatsAnswer(scenes=[video_tools.SceneBeats.model_validate(
    {"number": 1, "beats": [{"sentence": "Something else entirely.", "step": i, "mood": "calm", "point_at": "", "on_word": "",
                "effect": "", "board": ""} for i in range(len(sentences))]})])
video_tools._ask_json = fake_ask([reworded])
beats = video_tools._fixed_beats("TCP 3-way handshake", scene, "detailed")
check("written: an AI that rewords the sentences only chooses the steps; the words stay the plan's",
      [b.sentence for b in beats] == sentences)
video_tools.REQUEST.reset(token)
video_tools._ask_json = saved_ask

import plan_router  # noqa: E402

_a = L.LessonPlan(topic="Subnets", scenes=[L.PlanScene(title="s", narration="A subnet is an island.")],
                  never_say=[r"re:\bdhcp\b"])
_b = L.LessonPlan(topic="DHCP", scenes=[L.PlanScene(title="d", narration="DHCP gives an address.")])
_j = plan_router.joined([_a, _b], "Chapter 4 (part 1 of 2)", 1, 2, "Chapter 4")
_board = L.write_board(_j, _j.topic, "")
check("chapter video: one topic's never_say is about its own scenes, not the next topic's",
      not any("never says" in m for _, m in L.problems(_j, _board)))
_board.scenes[1].narration = "A subnet is an island; DHCP is elsewhere."
check("chapter video: ... and still caught in its own scenes",
      any("never says" in m for _, m in L.problems(_j, _board)))
_one = plan_router.joined([_a], "Chapter 4 (part 3 of 6)", 3, 6, "Chapter 4")
_board = L.write_board(_one, _one.topic, "")
_board.next_part = "Part 4 covers DHCP."
_board.scenes[-1].narration += " " + _board.next_part
check("chapter video: the series' 'Part 4 covers DHCP' sentence is not the topic's never_say",
      not any("never says" in m for _, m in L.problems(_one, _board)))

_s = [L.PlanScene(title=str(k), narration="x", bullets=[f"b{k}", "more"]) for k in range(7)]
_s.append(L.PlanScene(title="Summary: x", picture="none", narration="To sum up."))
check("summary: never only a title: a recap of the scenes before it",
      plan_router.concrete(L.LessonPlan(topic="t", scenes=_s)).scenes[-1].bullets == ["b0", "b2", "b4", "b6"])


_off = [(p.topic, s.title) for _, p in ((None, x) if hasattr(x, "topic") else (x[0], x[1]) for x in L.all_plans())
        if hasattr(p, "scenes") for s in p.scenes
        if s.points and len(s.points) != len(video_beats.split_sentences(s.narration))]
check(f"points: one for each sentence ({_off})", not _off)


def _asks(topic, question):
    return L.LessonPlan(topic=topic, scenes=[L.PlanScene(title="1", narration="One."),
                                             L.PlanScene(title="2", narration="Two.")],
                        prediction=L.Prediction(before_scene=2, question=question, answer="x"))


_who = _asks("A", "In the household analogy, who plays the transport protocol?")
_rdt = _asks("B", "In rdt2.0, what goes wrong if the ACK is corrupted?")
_num = _asks("C", "Three segments reach B on port 80. How many sockets receive them?")
_pred = plan_router.joined([_who, _rdt, _num], "Chapter 3", 1, 1, "Chapter 3").prediction
check("chapter video: it asks the prediction with numbers to work out, before that topic's own scene",
      _pred.question == _num.prediction.question and _pred.before_scene == 7)
check("chapter video: without one, the first that is not about an analogy",
      plan_router.joined([_who, _rdt], "Ch", 1, 1, "Ch").prediction.question == _rdt.prediction.question)
check("chapter video: an analogy's details are never asked",
      plan_router.joined([_who], "Ch", 1, 1, "Ch").prediction is None)

# ---------- draft plans with stored answers stay out of videos (the N1 gate) ----------
import course_map  # noqa: E402
import plan_router  # noqa: E402

_hw = course_map.by_id("ch1_hw_delay")          # a homework draft citing Ch1_suggested_solution.pdf
check("gate: the homework draft is in the shipped drafts", _hw is not None)
os.environ.pop("ROUSANGPT_DRAFT_PLANS", None)
_p, _s = plan_router.plan_of(_hw)
check("gate: without ROUSANGPT_DRAFT_PLANS an answer-key draft is not routed (no stored answers spoken)",
      _p is None and _s == "none")
_hit = plan_router.scene_hit("Question 2 (c): 10 packets every 45 ms")
check("gate: ... and scene phrasing cannot reach the answers plan",
      _hit is None or _hit["id"] != "ch1_hw_delay")
check("gate: an ordinary draft (no answer key) stays routable without the flag",
      plan_router.plan_of(course_map.by_id("ipv4_datagram"))[0] is not None)
os.environ["ROUSANGPT_DRAFT_PLANS"] = "1"       # regression runs ask for drafts
_p2, _s2 = plan_router.plan_of(_hw)
check("gate: with ROUSANGPT_DRAFT_PLANS=1 the draft is used again", _p2 is not None and _s2 == "draft")
check("gate: ... and scene phrasing finds it too", (plan_router.scene_hit("Question 2 (c): 10 packets every 45 ms") or {}).get("id") == "ch1_hw_delay")
os.environ.pop("ROUSANGPT_DRAFT_PLANS", None)
check("gate: a reviewed plan routes with or without the flag", plan_router.plan_of(course_map.by_id("dns"))[0] is not None)

# ---------- unknown placeholders are reported and never break regexes (N5) ----------
import contextlib
import io
import re

_ghost = L.LessonPlan(topic="Ghost", scenes=[L.PlanScene(
    title="The {missing} case", narration="It says {missing} aloud.",
    must_say=[{"say": "{missing}", "said": [r"\b{missing}\b"]}])])
_buf = io.StringIO()
with contextlib.redirect_stdout(_buf):
    _, values = L.computed(_ghost, "")
check("a placeholder no calculator fills is reported, not shipped silently",
      "no value for {missing}" in _buf.getvalue())
pattern = L.fill_pattern(r"\b{missing}\b", {})
check("... and an unfilled regex placeholder becomes its plain word, still compiling",
      pattern == r"\bmissing\b" and re.compile(pattern) is not None)
filled = L.fill_pattern(r"\b{known}\b", {"known": "255.255.254.0"})
check("a filled regex placeholder stays escaped (its dots are not wildcards)",
      filled == r"\b255\.255\.254\.0\b" and re.search(filled, "the mask 255.255.254.0") is not None)

print("\nall passed" if not failed else f"\n{failed} failed")
sys.exit(1 if failed else 0)
