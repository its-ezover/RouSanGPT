"""Checks of the step-by-step videos: every figure says what each of its steps shows,
the voice holds each step until its sentences are said, the Detail level (Quick,
Normal, Detailed) changes how much is explained, and a picture that does not belong
to its scene, or that the student asked for and is missing, is caught.

    python tests/test_detail.py

No Gemini and no internet. Exit code 0 means every check passed.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-detail-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

import explainers  # noqa: E402,F401  (registers the figure kinds)
import settings  # noqa: E402
import video_beats  # noqa: E402
import video_check  # noqa: E402
import video_tools  # noqa: E402
import visual_kit  # noqa: E402
import diagram_tools  # noqa: E402
import net_visuals  # noqa: E402

problems = []


def check(name, ok):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        problems.append(name)


def scene(**fields):
    data = {**video_tools._BLANK_SCENE, "title": "t", "bullets": ["b"], "narration": "n.",
            "diagram_type": "none", **fields}
    return video_tools.Scene.model_validate(data)


def beat(sentence, step=-1, **extra):
    return video_tools.Beat(sentence=sentence, step=step, mood=extra.get("mood", "calm"),
                            point_at=extra.get("point_at", ""), on_word="", effect="")


# ---- every figure says what each step shows ----
missing = []
for kind in visual_kit.KINDS:
    v = visual_kit.build(kind, [])
    texts = v.get("step_texts") or []
    if len(texts) != v["steps"] or not any(str(t).strip() for t in texts):
        missing.append(kind)
check(f"figures: all {len(visual_kit.KINDS)} kinds describe every step {missing}", not missing)
gcd = visual_kit.build("gcd", ["1970", "1066"])["step_texts"]
check("figures: a table step is said with its meaning, not as a list of columns",
      gcd[0].startswith("1066 goes into 1970 once, remainder 904, because 1970 = 1 times 1066 plus 904"))
caesar = visual_kit.build("caesar", ["meet", "3"])["step_texts"]
check("figures: a Caesar step says the letter's number and the sum", caesar[0] == "m is letter number 12; "
      "(12 + 3) mod 26 = 15, which is P")
gbn = visual_kit.build("go_back_n", ["4", "10", "3"])["step_texts"]
check("figures: Go-Back-N says the loss, the discards, the timeout and the resend",
      any("packet 3, but it is lost" in t for t in gbn) and any("discards it and sends ACK 2 again" in t for t in gbn)
      and any("runs out: the sender goes back and resends packet 3" in t for t in gbn))
check("figures: a duplicate ACK does not slide the window",
      any("a duplicate ACK 2 reaches the sender" in t for t in gbn)
      and not any("ACK 2 reaches the sender: everything up to packet 2" in t for t in gbn[12:]))
sr = visual_kit.build("selective_repeat", ["4", "10", "2"])["step_texts"]
check("figures: Selective Repeat resends only the lost packet and delivers the buffer",
      any("resends only packet 2" in t for t in sr) and any("delivers packets 2–5 from its buffer" in t for t in sr))
reno = visual_kit.build("tcp_congestion", ["8", "15", "9:3dup, 13:timeout", "reno"])["step_texts"]
check("figures: congestion control names the phase of every round, and Tahoe only when drawn",
      "slow start" in reno[0] and "fast recovery" in reno[8] and "timeout" in reno[12]
      and not any("Tahoe" in t for t in reno))
crc = visual_kit.build("crc", ["101110", "1001"])["step_texts"]
check("figures: each CRC step says where G goes and what the XOR gives", crc[0].startswith("the first 1 left is bit 1"))

# ---- steps of a scene: grouped to the detail level, and ending with the result ----
texts, frames = video_beats.group_steps([str(k) for k in range(23)], list(range(23)), 6)
check(f"steps: 23 steps become at most 6 groups ({len(texts)}), each starting at its first frame",
      len(texts) <= 6 and frames[0] == 0 and frames == sorted(frames) and texts[0] == "0; 1; 2; 3")
fig = scene(diagram_type="anim_explainer", explainer_kind="caesar", explainer_inputs=["meet me after the toga party", "3"])
for level, most in (("quick", 6), ("normal", 8), ("detailed", 12)):
    info = video_beats.scene_steps(fig, level)
    check(f"steps: {level} cuts the Caesar figure into at most {most} steps ({len(info['steps'])})",
          len(info["steps"]) <= most and len(info["frames"]) == len(info["steps"]))
info = video_beats.scene_steps(fig, "detailed")
check("steps: the last step is the result, and why it is right (never 'the finished figure')",
      info["steps"][-1].startswith("the result") and
      ": PHHWPHDIWHUWKHWRJDSDUWB; shifting back by k undoes it" in info["steps"][-1]
      and info["frames"][-1] == 23)
gbn_scene = scene(diagram_type="anim_explainer", explainer_kind="go_back_n", explainer_inputs=["4", "10", "3"])
info = video_beats.scene_steps(gbn_scene, "detailed")
check("steps: quiet moments of a figure (nobody sends anything) are not steps",
      all(t.strip() for t in info["steps"]) and len(info["steps"]) <= 12)

# ---- still pictures are built step by step, except at Quick ----
still = scene(diagram_type="explainer", explainer_kind="gcd", explainer_inputs=["1970", "1066"])
check("built: a still figure is built step by step at Detailed and Normal",
      video_beats.built_in_video(still, "detailed") == "anim_explainer"
      and video_beats.built_in_video(still, "normal") == "anim_explainer")
check("built: at Quick it stays a still figure", video_beats.built_in_video(still, "quick") == "explainer")
seq = scene(diagram_type="sequence", sequence_participants=["Client", "Server"],
            sequence_messages=["Client -> Server: SYN", "Server -> Client: SYN-ACK", "Client -> Server: ACK"])
check("built: a message diagram becomes the message animation", video_beats.built_in_video(seq, "detailed")
      == "anim_message_exchange")
board = video_tools.Storyboard(video_title="v", scenes=[scene(), still, seq], detail="normal")
check("built: the storyboard keeps its detail and converts its pictures",
      [s.diagram_type for s in video_tools.built_step_by_step(board).scenes]
      == ["none", "anim_explainer", "anim_message_exchange"])

# ---- beats: several sentences per step, and every step explained ----
three = scene(diagram_type="anim_message_exchange", sequence_participants=["Client", "Server"],
              sequence_messages=["Client -> Server: SYN", "Server -> Client: SYN-ACK", "Client -> Server: ACK"])
taught = [beat("Here are the client and the server."), beat("First the client sends a SYN.", 0),
          beat("It picks its first sequence number."), beat("Then the server answers with a SYN-ACK.", 1),
          beat("It acknowledges the client's number plus one."), beat("Finally the client sends an ACK.", 2),
          beat("Now the connection is open.")]
check("beats: two sentences per step are kept at Detailed", video_beats.clean_beats(three, taught, "detailed") is not None)
check("beats: too many sentences for Quick are refused",
      video_beats.clean_beats(three, taught + [beat(f"Extra {k}.") for k in range(8)], "quick") is None)
skipped = [beat("First the client sends a SYN.", 0), beat("That is all.")]
check("beats: most steps without their sentence are refused", video_beats.clean_beats(three, skipped, "detailed") is None)

one_each = [beat("First the client sends a SYN.", 0), beat("Then the server answers with a SYN-ACK.", 1),
            beat("Finally the client sends an ACK.", 2)]
check("beats: one sentence per step is too thin for Detailed", video_beats.thin(three, one_each, "detailed") != "")
check("beats: ...and enough for Quick", video_beats.thin(three, one_each, "quick") == "")
check("beats: two sentences per step are enough for Detailed", video_beats.thin(three, taught, "detailed") == "")
robot = [beat("Step 0 shows the client sending a SYN.", 0)] + taught[2:]
check("beats: reading the step numbers aloud is refused", "step 0" in video_beats.thin(three, robot, "detailed"))

said = video_beats.unnumbered([beat("Here is the figure."), beat("Step 0 shows the client sending a SYN.", 0),
                                beat("Step 1: the server answers.", 1)])
check("beats: step numbers read aloud are reworded when a thin answer is used anyway",
      [b.sentence for b in said] == ["Here is the figure.", "Here we see the client sending a SYN.",
                                     "The server answers."])
check("beats: the prompt says what each picture is",
      "PICTURE: a timing diagram" in video_beats.beats_prompt("x", [gbn_scene], "detailed")
      and video_beats.picture_name(scene(diagram_type="explainer", explainer_kind="gcd")) == "a table")

# one request per scene; a thin answer is asked again, and used when nothing better comes
calls = []


def fake_ask(answers):
    def ask(prompt, schema, what, **_):
        calls.append(prompt)
        beats = answers[min(len(calls), len(answers)) - 1]
        return video_tools.BeatsAnswer(scenes=[video_tools.SceneBeats(number=1, beats=beats)])
    return ask


real_ask = video_tools._ask_json
video_tools._ask_json = fake_ask([one_each, taught])
got = video_tools._scene_beats("TCP", three, "detailed")
check("beats: a thin answer is asked again, with the reason", len(calls) == 2 and "too little" in calls[1]
      and got is not None and len(got) == len(taught))
calls.clear()
video_tools._ask_json = fake_ask([one_each, one_each])
got = video_tools._scene_beats("TCP", three, "detailed")
check("beats: when both answers are thin, the thin one is used (better than none)",
      len(calls) == 2 and got is not None and len(got) == 3)
calls.clear()
video_tools._ask_json = fake_ask([taught])
two_scenes = video_tools.Storyboard(video_title="v", scenes=[three, three], detail="detailed")
out = video_tools.add_beats("TCP", two_scenes)
check("beats: every scene is asked for on its own (a second scene never says the first one's sentences again)",
      len(calls) == 2 and len(out.scenes[0].beats) == len(taught) and 0 < len(out.scenes[1].beats) < len(taught)
      and all(s.step_frames == [0, 1, 2] for s in out.scenes))
video_tools._ask_json = real_ask

# ---- the voice holds each step until its sentences are said ----
times = [(b.sentence, 2.0 * k, 2.0 * k + 1.8) for k, b in enumerate(taught)]
pairs = video_beats.step_anchors(taught, times, [0.8, 2.0, 3.2], None)
check("hold: each step starts with its own sentence", pairs == [(2.0, 0.8), (6.0, 2.0), (10.0, 3.2)])
at = video_beats.warp(pairs, 5.0, 14.0)
check("hold: the animation waits on a step while its second sentence is said",
      at(3.9) < 2.0 and at(5.9) < 2.0 and at(6.05) >= 2.0)
frames_pairs = video_beats.step_anchors(taught, times, [0.0, 0.5, 1.0, 1.5, 2.0], [0, 2, 4])
check("hold: grouped steps start at their own frames", [a for _, a in frames_pairs] == [0.0, 1.0, 2.0])
check("hold: a frame the animation does not have is not used",
      video_beats.step_anchors(taught, times, [0.0, 0.5], [0, 2, 4]) is None)

# ---- the detail level ----
check("detail: Detailed by default", settings.video_detail() == "detailed" and video_beats.detail_level() == "detailed")
settings.save({"video_detail": "quick"})
check("detail: the setting is used when the plan has none", video_beats.detail_level("") == "quick")
check("detail: an unknown value falls back to the setting", video_beats.detail_level("loud") == "quick")
settings.save({"video_detail": "detailed"})
prompt_quick = video_beats.beats_prompt("TCP", [three], "quick")
prompt_detailed = video_beats.beats_prompt("TCP", [three], "detailed")
check("detail: the prompt asks for one sentence at Quick and two or three at Detailed",
      "ONE short sentence per step" in prompt_quick and "TWO OR THREE sentences per step" in prompt_detailed)
check("detail: a Detailed scene may have more sentences", "at most 40 sentences" in prompt_detailed
      and "at most 10 sentences" in prompt_quick)
plan_board = video_tools.Storyboard(video_title="v", scenes=[scene(), fig, still, scene()], detail="detailed")
minutes = {d: video_tools.video_minutes(plan_board, d) for d in video_beats.DETAILS}
check(f"detail: the plan says about how long each level is {minutes}",
      minutes["quick"] <= minutes["normal"] <= minutes["detailed"] and minutes["quick"] < minutes["detailed"])
answer = video_tools.plan_answer("abc123", plan_board, "Plan.", show=False)
check("detail: the plan card gets the level and the minutes",
      answer["video_plan"]["detail"] == "detailed" and set(answer["video_plan"]["minutes"]) == set(video_beats.DETAILS)
      and "Detailed" in answer["message"])
check("detail: 'explain it in more detail' only changes the level",
      video_tools._only_detail("explain it in more detail") and not video_tools._only_detail("add a scene about OSPF"))
low, high = video_beats.DETAILS["detailed"]["words"]
words_board = video_tools.Storyboard(video_title="v", detail="detailed",
                                     scenes=[scene(narration=" ".join(["word"] * 40) + ".")])
check("detail: a Detailed script asks for longer narration",
      any(f"not {low} to {high}" in p for _, _, p in video_check.check_storyboard(words_board)))

# ---- small things found by the test videos ----
saw1 = visual_kit.build("stop_and_wait", ["8000", "1e9", "30", "1"])["step_texts"]
check("found: stop-and-wait with N = 1 does not talk about pipelining 1 packets",
      not any("1 packets" in t for t in saw1) and "no pipelining" in saw1[2])
saw3 = visual_kit.build("stop_and_wait", ["8000", "1e9", "30", "3"])["step_texts"]
check("found: L/R is said as 0.008 ms, not 0.008000", "L/R = 0.008 ms" in saw3[0] and "0.000267" in saw3[3])
twice = video_check.check_storyboard(video_tools.Storyboard(video_title="v", detail="quick", scenes=[
    scene(title="Stop and wait", diagram_type="explainer", explainer_kind="stop_and_wait",
          narration=" ".join(["word"] * 40) + "."),
    scene(title="Stop and wait pipelined", diagram_type="anim_explainer", explainer_kind="stop_and_wait",
          narration=" ".join(["word"] * 40) + ".")]))
check("found: the same figure, still and built step by step, is the same picture",
      any("same picture" in p for _, _, p in twice))

lpm = visual_kit.build("longest_prefix_match", ["200.23.24.170", "200.23.20.1", "200.23.16.0/21:0",
                                                 "200.23.24.0/24:1", "200.23.24.0/21:2", "default:3"])
check("found: longest prefix match looks up two addresses, each with its own answer",
      "200.23.24.170 matches 3 entries and the longest is /24, so it goes to link 1" in lpm["result"]
      and "200.23.20.1 matches 2 entries and the longest is /21, so it goes to link 0" in lpm["result"]
      and lpm["details"]["columns"][-2:] == ["A matches?", "B matches?"] and len(lpm["step_texts"]) == 4)
one = visual_kit.build("longest_prefix_match", [])
check("found: one address still works as before", "link 1" in one["result"]
      and one["details"]["columns"][-1] == "matches?")
check("found: four addresses are refused", "error" in explainers.draw_explainer(
    "longest_prefix_match", ["1.1.1.1", "2.2.2.2", "3.3.3.3", "4.4.4.4", "default:0"]))

notes = "[slides] TCP uses a three-way handshake. 4G and 5G cellular networks give wide-area access."
check("course: a topic the materials never mention is found", video_tools.not_in_course(
    "blockchain consensus", notes) == ["blockchain", "consensus"])
check("course: a topic in the materials is not", video_tools.not_in_course("how 5G phones work", notes) == []
      and video_tools.not_in_course("what happens in a TCP handshake", notes) == [])
check("course: a missing version number counts (HTTP/3)", video_tools.not_in_course("HTTP/3", notes) == ["http/3"])
plan = video_tools.plan_answer("abc123abc123", video_tools.Storyboard(video_title="v", scenes=[]), "m.",
                               show=False, topic="blockchain consensus")
check("course: the plan tells the tutor to say it is not in the course", "not in the course" in plan["message"]
      or video_tools.not_in_course("blockchain consensus") == [])

talks = video_tools.Storyboard(video_title="v", scenes=[scene(
    title="Wireless radio", narration="Let's look at the diagram here to understand radio links.")])
check("words: narration about a diagram in a bullets-only scene is caught",
      any("only bullet points" in p for _, _, p in video_check.check_storyboard(talks)))
fine = video_tools.Storyboard(video_title="v", scenes=[scene(title="Wireless radio",
                                                             narration="Radio links have no wire.")])
check("words: plain narration in a bullets scene is fine",
      not any("only bullet points" in p for _, _, p in video_check.check_storyboard(fine)))

# ---- teaching a beginner: every figure has a lesson, every step says what it means ----
import math  # noqa: E402
import random  # noqa: E402

import teaching  # noqa: E402

no_lesson = [k for k in visual_kit.KINDS if not visual_kit.build(k, []).get("lesson")]
check(f"teach: every figure has a lesson (why, terms, formula, how to read) {no_lesson}", not no_lesson)
dumps = [k for k in visual_kit.KINDS for t in visual_kit.build(k, []).get("step_texts") or []
         if video_beats._DUMP.search(str(t))]
check(f"teach: no figure's step is a list of column values {sorted(set(dumps))}", not dumps)
lpm = visual_kit.build("gf2n_multiply", ["x^5 + x^2 + x", "x^7 + x^4 + x^3 + x^2 + x"])
check("teach: GF is explained (Galois field, XOR, irreducible) before the steps",
      "Galois field" in " ".join(lpm["lesson"]["terms"]) and "irreducible" in " ".join(lpm["lesson"]["terms"]).lower())
check("teach: a GF step says why it XORs with 00011011",
      "x^8 = x^4 + x^3 + x + 1, so we XOR with 00011011" in lpm["step_texts"][1])
ee = visual_kit.build("extended_euclid", ["1759", "550"])
check("teach: the extended Euclid result says what it means (the inverse) and checks it",
      "the inverse of 550 modulo 1759 is 355" in ee["lesson"]["because"] and "195250 mod 1759 = 1" in ee["lesson"]["because"])

rnd = random.Random(3)
wrong = []
for _ in range(150):
    a, b = rnd.randint(2, 5000), rnd.randint(2, 5000)
    if math.gcd(a, b) == 1 and a > b:
        v = visual_kit.build("extended_euclid", [str(a), str(b)])
        inv = pow(b, -1, a)
        if f"the inverse of {b} modulo {a} is {inv}" not in v["lesson"]["because"]:
            wrong.append(("inverse", a, b))
    base, e, n = rnd.randint(2, 99), rnd.randint(1, 300), rnd.randint(3, 999)
    v = visual_kit.build("modular_power", [str(base), str(e), str(n)])
    if v.get("lesson") and f"= {pow(base, e, n)}" not in v["lesson"]["because"]:
        wrong.append(("power", base, e, n))
    x, y = rnd.randint(1, 255), rnd.randint(1, 255)
    pa, pb = teaching._poly(x), teaching._poly(y)
    v = visual_kit.build("gf2n_multiply", [pa, pb])
    if v["result"].split("= ")[2].split(" ")[0] not in v["lesson"]["because"]:
        wrong.append(("gf", x, y))
check(f"teach: lesson numbers are right for 150 random inputs of each kind {wrong[:3]}", not wrong)
crt = visual_kit.build("chinese_remainder", ["2, 3, 2", "3, 5, 7"])
check("teach: CRT checks its answer against every remainder", "23 mod 3 = 2, 23 mod 5 = 3, 23 mod 7 = 2"
      in crt["lesson"]["because"])

ee_scene = scene(diagram_type="anim_explainer", explainer_kind="extended_euclid", explainer_inputs=["1759", "550"])
steps_ee = len(video_beats.scene_steps(ee_scene, "detailed")["steps"])
dumped = [beat("This table finds an inverse."), beat("We need it for RSA."), beat("Remainders matter here."),
          beat("On row 0, we see i equals -1, r equals 1759, x equals 1, and y equals 0.", 0)] + \
    [beat(f"Next we divide again and look at the remainder {k}.", k) for k in range(1, steps_ee)] + \
    [beat("Each remainder is smaller, so it ends.")] * steps_ee
check("teach: reading a row as 'i equals -1, r equals 1759' is sent back", "reads the table" in
      video_beats.thin(ee_scene, dumped, "detailed"))
mid = [beat("Here it is."), beat("Now step 0 appears on screen.", 0)]
check("teach: 'now step 0 appears' is caught anywhere in a sentence", "step 0" in video_beats.thin(three, mid, "detailed"))
ee_steps = video_beats.scene_steps(ee_scene, "detailed")["steps"]


def with_numbers(k):
    return " ".join(video_beats._numbers(ee_steps[k])[:3]) or "it"


bare = [beat("We work with 1759 and 550.")] + \
    [beat(f"Next we divide and keep {with_numbers(k)}.", k) for k in range(steps_ee)] + \
    [beat("That is how it works out in the end.")] * steps_ee
check("teach: steps without the terms (gcd, inverse) are sent back", "never explained" in
      video_beats.thin(ee_scene, bare, "detailed"))
taught_ee = [beat("We want the greatest common divisor, the gcd, the biggest number dividing both."),
             beat("Mod means the remainder after dividing."), beat("The inverse undoes a multiplication."),
             beat("Our example is 1759 and 550.")] + \
    [beat(f"Here we divide again: {with_numbers(k)}.", k) for k in range(steps_ee)] + \
    [beat("That leftover tells us the next row.")] * steps_ee
check("teach: terms first, then every step, is accepted", video_beats.thin(ee_scene, taught_ee, "detailed") == "")
check("teach: the lesson is in the narration prompt", "LESSON (teach this first)" in
      video_beats.beats_prompt("x", [ee_scene], "detailed") and "WHY IT WORKS" in
      video_beats.beats_prompt("x", [ee_scene], "detailed"))
check("teach: 'now step 0 appears' is reworded when used anyway",
      "step 0" not in video_beats.unnumbered([beat("Now step 0 appears.", 0)])[0].sentence)

gfi = visual_kit.build("gf2n_inverse", ["x^2 + 1", "x^4 + x + 1"])
check("teach: GF(2^4) is said to have 16 elements of 4 bits (not 256)", "2^4 = 16" in gfi["lesson"]["terms"][1]
      and "256" not in " ".join(gfi["lesson"]["terms"]))
check("teach: the last row of an inverse table says where it stops (not '1 divided by 0')",
      gfi["step_texts"][-1].startswith("the remainder r2 is now 0, so we stop")
      and visual_kit.build("modular_inverse", ["11", "26"])["step_texts"][-1].endswith("or 19 after adding 26 to make it positive"))
gf_a = scene(diagram_type="anim_explainer", explainer_kind="gf2n_multiply", explainer_inputs=[])
gf_b = scene(diagram_type="anim_explainer", explainer_kind="gf2n_inverse", explainer_inputs=["x^2 + 1", "x^4 + x + 1"])
known = video_beats.taught_before([gf_a, gf_b], "detailed")
check("teach: a term taught in an earlier scene is only recalled later",
      "ALREADY TAUGHT" in video_beats.beats_prompt("x", [gf_b], "detailed", known[1])
      and "ALREADY TAUGHT" not in video_beats.beats_prompt("x", [gf_a], "detailed", known[0]))
check("teach: 'Aes' is said as AES", "AES" in video_beats.clean_beats(
    scene(), [beat("Aes uses it.", 0)], "detailed")[0].sentence)
prime = scene(title="Exploring Prime Finite Fields", bullets=["every element has an inverse"],
              diagram_type="anim_explainer", explainer_kind="modular_inverse",
              explainer_inputs=["11", "26"])
board_p = video_tools.Storyboard(video_title="v", scenes=[prime])
found_p = video_check.check_storyboard(board_p)
fixed = video_check.make_safe(board_p, found_p).scenes[0]
check("fit: a prime-field scene computing mod 26 is caught, and its numbers are fixed (the figure stays)",
      any("not prime" in w for _, _, w in found_p) and fixed.diagram_type == "anim_explainer"
      and fixed.explainer_inputs == ["3", "7"])

check("digits: number words become digits", video_beats.in_digits(
    "so seventeen mod five is two, and two hundred fifty six values") == "so 17 mod 5 is 2, and 256 values")
check("digits: a lone 'one' stays a word", video_beats.in_digits("one way to see it") == "one way to see it")
swapped = scene(title="Prime Fields of Order p", bullets=["each element has an inverse"],
                diagram_type="anim_explainer", explainer_kind="modular_inverse", explainer_inputs=["7", "3"])
check("fit: the inverse of 7 mod 3 (number bigger than the modulus) is caught",
      "smaller than the modulus" in (video_check.unfit_example(swapped) or ""))

# ---- never point at what is not on screen; never talk over an empty slide ----
slide3 = scene(title="Welcome", bullets=["Galois fields matter", "They give clean results", "Size is finite"])
early = [beat("Hello, let us look at finite fields.", point_at="bullet 1"), beat("Why care?"),
         beat("Ciphers need exact maths.", point_at="bullet 2"), beat("Real numbers lose precision."),
         beat("Finite fields wrap around.", point_at="bullet 3"), beat("So we can always undo."),
         beat("Galois fields matter for ciphers.", 0, point_at="bullet 1"),
         beat("They give clean results.", 1, point_at="bullet 2"), beat("And their size is finite.", 2)]
fixed = video_beats.clean_beats(slide3, early, "detailed")
check("pointer: a sentence pointing at the next bullet shows that bullet (no pointer at an empty slide)",
      [b.step for b in fixed] == [0, -1, 1, -1, 2, -1, -1, -1, -1])
jump = [beat("Look at the last point first.", point_at="bullet 3"), beat("Galois fields matter.", 0),
        beat("They give clean results.", 1), beat("And the size is finite.", 2)]
got = video_beats.clean_beats(slide3, jump, "detailed")
check("pointer: a pointer at a bullet that cannot appear yet is dropped", got[0].point_at == "" and
      [b.step for b in got] == [-1, 0, 1, 2])
talky = [beat("Hello there."), beat("Let us think."), beat("Why do we care?"), beat("Ciphers need it."),
         beat("Galois fields matter.", 0), beat("They give clean results.", 1), beat("Size is finite.", 2)]
check("empty slide: a bullet slide shows its first bullet by its second sentence",
      [b.step for b in video_beats.clean_beats(slide3, talky, "detailed")][:5] == [-1, 0, -1, -1, -1])
back = [beat("Galois fields matter.", 0), beat("Size is finite.", 2), beat("They give clean results.", 1)]
check("steps going back are still not trusted", video_beats.clean_beats(slide3, back, "detailed") is None)

# ---- the board: a teacher writes each term while saying it, before the figure ----
gf = scene(title="GF multiplication", diagram_type="anim_explainer", explainer_kind="gf2n_multiply",
           explainer_inputs=[])
n_gf = len(video_beats.scene_steps(gf, "detailed")["steps"])
teach = [beat("AES mixes bytes by multiplying them."),
         beat("GF stands for Galois field, after Evariste Galois."),
         beat("Each bit is a coefficient of a power of x, so the bit string is a polynomial."),
         beat("Adding and subtracting elements is just XOR, where equal bits give 0."),
         beat("We use an irreducible polynomial, like a prime number."),
         beat("The table shows each shift.")]
gf_beats = teach + [beat(f"Here the value is shifted once more, row {k}.", k) for k in range(n_gf)]
lesson_gf = video_beats.scene_steps(gf, "detailed")["lesson"]
notes, end = video_beats.board_notes(gf, gf_beats, lesson_gf)
check(f"board: each term is written while it is said ({notes})", notes == [
    (1, "GF = Galois field"), (2, "Bits = coefficients of a polynomial"), (3, "Add = subtract = XOR (1 + 1 = 0)"),
    (4, "m(x): irreducible, like a prime")])
check("board: the figure comes when the narration turns to the table", end == 5)
own = [b.model_copy(update={"board": "AES multiplies bytes"}) if k == 0 else b for k, b in enumerate(gf_beats)]
check("board: Gemini's note is used where no lesson line fits, when it is about its sentence",
      video_beats.board_notes(gf, own, lesson_gf)[0][0] == (0, "AES multiplies bytes"))
dup = [b.model_copy(update={"board": "1 + 1 = 0, so adding is XOR"}) if k == 3 else b for k, b in enumerate(gf_beats)]
check("board: a note that repeats one on the board is not written twice",
      sum("XOR" in n for _, n in video_beats.board_notes(gf, dup, lesson_gf)[0]) == 1)
early_note = [b.model_copy(update={"board": "Irreducible = cannot be split"}) if k == 0 else b
              for k, b in enumerate(gf_beats)]
check("board: Gemini's note for another sentence is not written early",
      all(n != "Irreducible = cannot be split" for _, n in video_beats.board_notes(gf, early_note, lesson_gf)[0]))
got = video_beats.clean_beats(gf, [beat("M(x) is irreducible, like a prime."), beat("A times b is the product.")]
                              + [beat(f"Here the value is shifted once more, row {k}.", k) for k in range(n_gf)],
                              "detailed")
check("case: 'M(x)' and 'A times b' at the start of a sentence are written as the figure does",
      got[0].sentence.startswith("m(x) is") and got[1].sentence.startswith("a times b"))
check("case: 'A field' and 'M is the message' (encapsulation) are left alone",
      video_beats._math_case("A field is a set.", "a = 1") == "A field is a set."
      and video_beats._math_case("M is the message.", "M is the message from the application") == "M is the message.")
check("board: a long note is left out, never cut", video_beats.board_note("x" * 61) == "" and
      video_beats.board_note("m(x) is irreducible") == "m(x) is irreducible")
check("board: every figure has its board notes, none longer than 60 characters",
      all((visual_kit.build(k, []).get("lesson") or {}).get("board") for k in visual_kit.KINDS)
      and all(len(n) <= 60 for ns in teaching.BOARD.values() for n in ns))
check("board: none for a bullet slide", video_beats.board_notes(slide3, early, None) == ([], 0))

from PIL import Image  # noqa: E402

RED = Image.new("RGB", (1280, 720), (255, 0, 0))
gf_scene = gf.model_copy(update={"beats": gf_beats})
times_gf = [(b.sentence, 3.0 * k, 3.0 * k + 2.5) for k, b in enumerate(gf_beats)]
made = video_tools.scene_frames(gf_scene, 1, 3, (lambda a: RED, float(n_gf), list(range(n_gf)), {}), None,
                                times_gf, 3.0 * len(gf_beats))
frame_fn = made[0]


def red_share(img):
    small = img.convert("RGB").resize((64, 36))
    return sum(1 for px in small.getdata() if px[0] > 200 and px[1] < 60) / (64 * 36)


check("first second: a scene with a picture opens on it, never on a lone board of notes",
      not video_tools.BOARD_FIRST and red_share(frame_fn(1.0)) > 0.9 and red_share(frame_fn(13.0)) > 0.9)
check("board: from the sentence about the table on, the figure is shown", red_share(frame_fn(15.0 + 1.0)) > 0.9)
check("board: the board is never a recap checklist", video_tools.draw_slide("t", ["a", "b"], 3, 3, None, board=True)[0]
      .tobytes() != video_tools.draw_slide("t", ["a", "b"], 3, 3, None)[0].tobytes())
import pathlib  # noqa: E402
import tempfile  # noqa: E402

card_png = str(pathlib.Path(tempfile.mkdtemp()) / "card.png")
Image.new("RGB", (800, 400), "white").save(card_png)
long_title = "Polynomial Arithmetic in GF(2^n)"
on_board = video_tools.draw_slide(long_title, ["GF = Galois field"], 2, 5, None, board=True)
on_figure = video_tools.draw_slide(long_title, [], 2, 5, None, diagram_png=card_png)
tx1, ty1, tx2, _ = on_figure[1]["title"]
check("board: its title is the figure's title (same size and place: nothing moves when it swaps)",
      on_board[1]["title"] == on_figure[1]["title"] and on_board[0].crop((tx1, ty1, tx2, ty1 + 46)).tobytes()
      == on_figure[0].crop((tx1, ty1, tx2, ty1 + 46)).tobytes())
check("digits: 'seven and three' stays two numbers", video_beats.in_digits("when seven and three share") ==
      "when 7 and 3 share")
check("digits: 'r two' is written r2 as in the table, 'one plus one' as 1 plus 1",
      video_beats.in_digits("r two as one plus one") == "r2 as 1 plus 1")
check("digits: 'one way' and 'one of them' stay words",
      video_beats.in_digits("There is one way, and one of them is easy.") == "There is one way, and one of them is easy.")

# ---- teach the subject, not the slide; protocols with their setup; headers with meanings ----
check("slide talk: 'the second bullet appears providing X' is said about X",
      video_beats.unslide("Next, the second bullet appears providing reliable data transfer.")
      == "Next, we look at reliable data transfer.")
check("slide talk: 'in the third bullet' and 'on the screen' are left out",
      video_beats.unslide("Finally, we see multiplexing in the third bullet.") == "Finally, we see multiplexing."
      and video_beats.unslide("Next, let us look at flow control on the screen.") == "Next, let us look at flow control.")
check("slide talk: 'a buffer', 'a point on the curve' are not slide talk",
      not video_beats._SLIDE_TALK.search("The receiver uses a buffer. Each point on the curve is a sample."))
talk = [beat("Hello."), beat("Look, the bullet shows TCP.", 0)]
check("slide talk: what cannot be repaired is sent back", "talks about the slide" in
      video_beats.thin(scene(bullets=["TCP"]), talk, "detailed"))
check("step talk: the advice never asks to describe the screen",
      "screen" not in video_beats.thin(three, [beat("Step 0 is here.", 0)], "detailed"))
check("reworded: 'Step 1 has the sender push packet 3' -> 'Here we see the sender push packet 3'",
      video_beats.unnumbered([beat("Step 1 has the sender push packet 3.", 1)])[0].sentence
      == "Here we see the sender push packet 3.")
check("reworded: 'Step 7 finishes the transfer' -> 'Now we finish the transfer'",
      video_beats.unnumbered([beat("Step 7 finishes the transfer.", 7)])[0].sentence == "Now we finish the transfer.")
check("events: the sender's packets are said together, with the loss",
      video_beats.merge_events("the sender sends packet 0; the sender sends packet 1; the sender sends packet 2, but it "
                               "is lost on the way") == "the sender sends packets 0, 1 and 2; packet 2 is lost on the way")
check("events: what an ACK makes happen stays after it",
      video_beats.merge_events("the sender sends packet 3; ACK 0 reaches the sender: everything up to packet 0 is "
                               "acknowledged and the window slides; the sender sends packet 4").count("sends packet") == 2)
gbn = visual_kit.build("go_back_n", ["4", "9", "2"])["lesson"]
check("go-back-n: the example's setup comes first (window 4, packets 0 to 8, packet 2 lost)",
      gbn["terms"][0].startswith("in this example the window is N = 4") and "packets 0 to 8" in gbn["terms"][0]
      and "packet 2 is lost" in gbn["terms"][0])
check("go-back-n: the result says what was resent and why",
      gbn["because"].startswith("13 sends for 9 packets, so 4 were sent again (2, 3, 4 and 5)"))
sr = visual_kit.build("selective_repeat", ["4", "9", "2"])["lesson"]
check("selective repeat: only the lost packet is resent, and why", sr["because"].startswith(
      "10 sends for 9 packets, so only 1 was sent again (2)") and "buffer" in sr["because"])
udp = teaching.header_lesson(["Source port:16", "Dest port:16", "Length:16", "Checksum:16"])
check("header: UDP length is explained (bytes of the whole segment, header plus data)",
      any(t.startswith("LENGTH (16 bits): the number of bytes in the whole UDP segment") for t in udp["terms"]))
check("header: how to read it (rows of 32 bits, which field is where)",
      "row 2 holds Length (16 bits) and Checksum (16 bits)" in udp["read"] and udp["because"] == "the header is 64 bits, 8 bytes")
ip = teaching.header_lesson(["Version:4", "Header length:4", "Type of service:8", "Datagram length:16", "Identifier:16",
                             "Flags:3", "Fragment offset:13", "Time-to-live:8", "Upper-layer protocol:8",
                             "Header checksum:16", "Source IP address:32", "Destination IP address:32"])
check("header: the IP header is 20 bytes; its flags are about fragments", ip["because"] == "the header is 160 bits, "
      "20 bytes" and any(t.startswith("FLAGS (3 bits): bits for fragmentation") for t in ip["terms"]))
hdr = scene(diagram_type="packet_header", header_fields=["Source port:16", "Dest port:16", "Length:16", "Checksum:16"])
sizes_only = [beat("This is the UDP header."), beat("The source port takes 16 bits."), beat("The dest port takes 16 bits."),
              beat("The length takes 16 bits."), beat("The checksum takes 16 bits.")]
check("header: only the sizes is sent back (what the Length field is for is missing)",
      "what the Length field is for" in video_beats.thin(hdr, sizes_only, "detailed"))
quic = scene(bullets=["TCP and UDP for 40 years", "QUIC moves to the app layer"])
said_twice = [beat("For 40 years TCP and UDP have been the 2 main protocols for moving data across the Internet."),
              beat("QUIC is new.", 0), beat("TCP and UDP dominated the landscape for 40 years."),
              beat("It moves transport work into the application.", 1)]
check("repeat: the same point said twice on a slide is said once",
      len(video_beats.clean_beats(quic, said_twice, "detailed")) == 3)
late = [beat("For 40 years TCP and UDP have been the 2 main protocols for moving data across the Internet."),
        beat("We call these transport protocols."), beat("Engineers made many versions."), beat("QUIC is new."),
        beat("TCP and UDP dominated the landscape for 40 years.", 0, point_at="bullet 1"),
        beat("It moves transport work into the application.", 1)]
fixed_late = video_beats.clean_beats(quic, late, "detailed")
check("repeat: caught also when the bullet was moved earlier (the 5:22 case)",
      sum("dominated" in b.sentence for b in fixed_late) == 0 and len(fixed_late) == 5)
walk = [beat("The length is the number of bytes in the whole segment, header plus data."),
        beat("The checksum finds flipped bits."),
        beat("Look here, at the length field, the number of bytes in the whole segment.", point_at="Length")]
once = video_beats.clean_beats(hdr, walk, "detailed")
check("repeat: a picture walked through twice is said once, and the pointer moves to the kept sentence",
      len(once) == 2 and once[0].point_at == "Length")
gbn_scene = scene(diagram_type="anim_explainer", explainer_kind="go_back_n", explainer_inputs=["4", "9", "2"])
n_gbn = len(video_beats.scene_steps(gbn_scene, "detailed")["steps"])
no_setup = [beat("Go-Back-N recovers lost packets."), beat("The window is how many packets may be in flight."),
            beat("An ACK is cumulative, so we resend.")] + \
    [beat(f"Here {' '.join(video_beats._numbers(video_beats.scene_steps(gbn_scene, 'detailed')['steps'][k])[:2])} "
          f"happens.", k) for k in range(n_gbn)] + \
    [beat("That is how the run goes on.")] * n_gbn
check("go-back-n: a run without its setup (window 4, 9 packets, packet 2 lost) is sent back",
      "the example is never set up" in video_beats.thin(gbn_scene, no_setup, "detailed"))
half = [beat("Our window is 4, and of the 9 we send, packet 2 is lost."), *no_setup]
check("go-back-n: ...and with the setup but not 'packets 0 to 8', the run's packets are asked for",
      "the example's packets (0 to 8)" in video_beats.thin(gbn_scene, half, "detailed"))
# ---- the same fixes for every figure, not one example ----
check("general: events with one changing number are said together, in any figure",
      video_beats.merge_events("packet 1 leaves A for R1; packet 2 leaves A for R1") == "packets 1 and 2 leave A for R1"
      and video_beats.merge_events("message 1 goes to H3; message 2 goes to H3") == "messages 1 and 2 go to H3")
check("general: events with several changing numbers are never jumbled together",
      video_beats.merge_events("bit 0: data 1 XOR key 0 = 1; bit 1: data 0 XOR key 0 = 0").count(";") == 1)
check("general: an event with 'it' is not merged (it would need 'them')",
      video_beats.merge_events("packet 1 arrives at R1, which sends it on; packet 2 arrives at R1, which sends it on")
      .count(";") == 1)
caesar = scene(diagram_type="anim_explainer", explainer_kind="caesar", explainer_inputs=["meet me", "3"])
n_c = len(video_beats.scene_steps(caesar, "detailed")["steps"])
c_steps = video_beats.scene_steps(caesar, "detailed")["steps"]
no_example = [beat("Caesar shifts letters."), beat("The key is the shift."), beat("Mod means the remainder."),
              beat("Letters are numbered a = 0 up to z = 25.")] + \
    [beat(f"Here {' '.join(video_beats._numbers(c_steps[k])[:2])} is worked out.", k) for k in range(n_c)] + \
    [beat("That is the rule.")] * n_c
check("general: any figure whose example is never set up is sent back (here a Caesar cipher)",
      "the example is never set up" in video_beats.thin(caesar, no_example, "detailed"))
with_example = [beat("We encrypt meet me with key 3."), *no_example[1:]]
check("general: ...and accepted once the example is said",
      "the example" not in video_beats.thin(caesar, with_example, "detailed"))
vague = [beat("We encrypt meet me with key 3."), *no_example[1:4]] + \
    [beat("Here the next letter is worked out.", k) for k in range(n_c)] + [beat("That is the rule.")] * n_c
check("general: steps told without their numbers are sent back, in any figure",
      "without their numbers" in video_beats.thin(caesar, vague, "detailed"))
check("general: the prompt gives the example to say first",
      "EXAMPLE (say it before the first step" in video_beats.beats_prompt("x", [caesar], "detailed"))
for kind in ("sequence", "topology"):
    check(f"general: a {kind} picture tells Gemini how it reads, never as something to say",
          bool(teaching.TYPE_LESSONS[kind]["read"])
          and not any(video_beats.is_reading(t) for t in teaching.TYPE_LESSONS[kind]["terms"])
          and "never tell the student how to read it" in teaching.lesson_text(teaching.TYPE_LESSONS[kind]))
rows = scene(diagram_type="anim_explainer", explainer_kind="gcd", explainer_inputs=["1970", "1066"])
check("repeat: different numbers are never a repeat ('1066 divided by 904' after '1970 divided by 1066')",
      not video_beats._repeats("1066 divided by 904 leaves quotient 1 and remainder 162.",
                               ["1970 divided by 1066 gives quotient 1 with a remainder of 904."]))

# ---- the picture must belong to its scene ----
dhcp = scene(title="Connecting via DHCP and UDP", bullets=["DHCP gives an address"], diagram_type="anim_explainer",
             explainer_kind="encapsulation")
check("relevance: a figure of another topic is caught", video_check.off_topic(dhcp) is not None)
ok = scene(title="Encapsulation down the stack", bullets=["each layer adds a header"],
           diagram_type="anim_explainer", explainer_kind="encapsulation")
check("relevance: a figure of the scene's topic is fine", video_check.off_topic(ok) is None)
rtt = scene(title="Buffering and bufferbloat risks", bullets=["big buffers add delay"], diagram_type="explainer",
            explainer_kind="tcp_rtt")
check("relevance: the RTT table in a bufferbloat scene is caught", video_check.off_topic(rtt) is not None)
division = scene(title="Performing Modulo Two Division", bullets=["append three zeros", "XOR under each 1"],
                 diagram_type="anim_explainer", explainer_kind="crc", explainer_inputs=["1101011011", "1011"])
check("relevance: the CRC division in a 'modulo two division' scene is fine (it was wrongly caught)",
      video_check.off_topic(division) is None)
told = scene(title="Preparing the data", bullets=["the message bits"], narration="This CRC figure shows the data.",
             diagram_type="anim_explainer", explainer_kind="crc")
check("relevance: the narration naming the figure's subject counts", video_check.off_topic(told) is None)
poly = scene(title="Polyalphabetic substitution", bullets=["each letter shifts by a key letter"],
             diagram_type="anim_explainer", explainer_kind="vigenere")
check("relevance: Vigenere in a 'polyalphabetic' scene is fine", video_check.off_topic(poly) is None)

request = ("Make a 7-scene video. Then show RSA with p = 5, q = 11 and e = 3 as a flowchart of key generation, "
           "encryption and decryption, compute d.")
rsa_board = video_tools.Storyboard(video_title="v", detail="quick", scenes=[
    scene(title="Welcome"), scene(title="GF multiplication"), scene(title="RSA Key Generation Basics",
                                                                    bullets=["choose p and q"]),
    scene(title="Summary")])
found = video_check.missing_pictures(rsa_board, request)
check(f"request: a flowchart the student asked for is missing, and goes to the RSA scene {found}",
      len(found) == 1 and found[0][0] == 3 and "flowchart" in found[0][1])
rsa_board.scenes[2] = rsa_board.scenes[2].model_copy(update={"diagram_type": "flowchart",
                                                             "topology_dot": "digraph { A -> B; }"})
check("request: no problem once a scene has it", video_check.missing_pictures(rsa_board, request) == [])
check("request: a missing picture is not made safe by turning a scene into bullets",
      video_check.make_safe(rsa_board, [(3, video_check.REQUEST, "x")]).scenes[2].diagram_type == "flowchart")

# ---- faster: the voice is kept, and never spoken twice at the same time ----
import threading  # noqa: E402
import time  # noqa: E402

import tts  # noqa: E402

spoken = []
real_synth = tts.synthesize


def slow_synth(text, out_path, voices, rate="+0%", words=None):
    spoken.append(text)
    time.sleep(0.3)
    Path(out_path).write_bytes(b"mp3")
    if words is not None:
        words.extend([("Hello", 0.1, 0.4), ("there", 0.5, 0.9)])


tts.synthesize = slow_synth
outs = [Path(DATA) / f"v{k}.mp3" for k in range(3)]
threads = [threading.Thread(target=video_tools.text_to_speech, args=("Hello there.", o)) for o in outs]
[t.start() for t in threads]
[t.join() for t in threads]
check(f"voice: the same text asked three times at once is spoken once ({len(spoken)})",
      len(spoken) == 1 and all(o.read_bytes() == b"mp3" for o in outs))
words = video_tools.text_to_speech("Hello there.", Path(DATA) / "again.mp3")
check("voice: spoken again later, it comes from the kept voice, with its word times",
      len(spoken) == 1 and words == [("Hello", 0.1, 0.4), ("there", 0.5, 0.9)])
job = video_tools.warm_voice("A new sentence.")
job.result(timeout=10)
check("voice: a scene's voice can be made early, in the background", spoken[-1] == "A new sentence.")

# ---- faster: a plan is prepared while the student reads it ----
asked_for = []


def counting_ask(prompt, schema, what, **_):
    asked_for.append(what)
    if schema is video_tools.BeatsAnswer:
        return video_tools.BeatsAnswer(scenes=[video_tools.SceneBeats(number=1, beats=taught)])
    return None


video_tools._ask_json = counting_ask
plan = video_tools.Storyboard(video_title="v", scenes=[three], detail="detailed")
draft = video_tools.save_draft("TCP", plan)
job = video_tools.prepare_draft(draft)
ready = job.result(timeout=30)
check("prepare: the plan's beats are written in the background", asked_for == ["video beats"]
      and len(ready.scenes[0].beats) == len(taught))
check("prepare: asking again for the same plan does not prepare it twice", video_tools.prepare_draft(draft) is job)
got = video_tools._ready_prepared(draft, plan, "detailed")
check("prepare: Make video gets the prepared storyboard (no new request)",
      got is not None and len(got.scenes[0].beats) == len(taught) and asked_for == ["video beats"])
other = video_tools._ready_prepared(draft, plan, "quick")
check("prepare: another detail level is not mixed up with it", other is None)
changed = plan.model_copy(update={"scenes": [three, three.model_copy(update={"title": "Closing"})]})
video_tools.save_draft("TCP", changed, draft)
video_tools.prepare_draft(draft).result(timeout=30)
check(f"prepare: after a change, only the new scene is asked for ({asked_for})", asked_for == ["video beats"] * 2)
check("prepare: an unknown plan prepares nothing", video_tools.prepare_draft("ffffffffffff") is None)
video_tools._ask_json = real_ask
tts.synthesize = real_synth

# ---- faster: a held step is drawn once ----
drawn = []


def counting_frame(t):
    drawn.append(t)
    from PIL import Image
    return Image.new("RGB", (1280, 720))


held = scene(diagram_type="anim_message_exchange", sequence_participants=["Client", "Server"],
             sequence_messages=["Client -> Server: SYN", "Server -> Client: SYN-ACK", "Client -> Server: ACK"],
             beats=taught)
times = [(b.sentence, 2.0 * k, 2.0 * k + 1.8) for k, b in enumerate(taught)]
frame, duration, _ = video_tools.scene_frames(held, 1, 3, (counting_frame, 5.0, [0.8, 2.0, 3.2], {}), None,
                                              times, 14.0)
pictures = [frame(k / 30) for k in range(int(duration * 30))]
check(f"frames: only the moving frames are drawn, a held step once ({len(drawn)} drawn for {len(pictures)} frames;"
      " the animation moves for 5 s = 150 frames)", len(drawn) <= 5.0 * 30 + 10 < len(pictures))
check("frames: a held frame is the very same picture (its bytes are reused)",
      pictures[100] is pictures[101])


# ---- the chapter-4 test video's problems, fixed for every video ----
from PIL import Image  # noqa: E402

import animation_tools  # noqa: E402
import tts  # noqa: E402
import video_fx  # noqa: E402

white = Image.new("RGB", (1280, 720), (255, 255, 255))
lit = video_fx.pointer(white, "spotlight", (400, 300, 700, 360), 5.0)
check("spotlight: the target stays exactly as it is (no white haze, no blur)", lit.getpixel((550, 330)) == (255, 255, 255))
outside = lit.getpixel((100, 100))
check(f"spotlight: everything outside is darkened with black at about 55 % ({outside})",
      all(abs(c - 255 * 0.45) <= 3 for c in outside))
check("spotlight: the hole has a sharp edge (just outside it is fully dark)",
      lit.getpixel((375, 330)) == outside)


def animation_of(kind, inputs=()):
    captured = []
    animation_tools._CAPTURE = captured
    try:
        visual_kit.save_animation(visual_kit.build(kind, list(inputs)), kind)
    finally:
        animation_tools._CAPTURE = None
    return captured[0]


table = scene(title="Longest prefix match", diagram_type="anim_explainer", explainer_kind="longest_prefix_match")
check("pointers: a table built row by row offers 'row' to point at, not the whole card",
      "row" in video_beats.scene_steps(table, "normal")["anchors"])
fn, natural, step_times, anchors = video_tools._figure_in_card(table, 2, 6, animation_of("longest_prefix_match"))
rows = [anchors["row"](t + 0.1) for t in step_times]
check("pointers: each step's row box is lower than the one before (the arrow follows the highlighted row)",
      all(a and b and b[1] > a[1] for a, b in zip(rows, rows[1:-1])))
check("pointers: the result step highlights no row, so no arrow is drawn", rows[-1] is None)
row_box = rows[1]
probe = fn(step_times[1] + 0.1)
mid = (int((row_box[0] + row_box[2]) / 2), int((row_box[1] + row_box[3]) / 2))
check("pointers: the row box is where the highlighted row is drawn (its colour, not the card's)",
      probe.getpixel((mid[0] - 200, mid[1])) != probe.getpixel((mid[0] - 200, int(row_box[3] + 30))))
def B(sentence, step=-1, point_at=""):
    return video_tools.Beat(sentence=sentence, step=step, mood="calm", point_at=point_at, on_word="", effect="")


beats_row = [B("Look at this row.", 0, "picture")]
items = video_tools._overlay_items(table.model_copy(update={"beats": beats_row}), [("x", 0.0, 2.0)], None, 3.0)
check("pointers: a table built row by row highlights its own row: no arrow, and no second box on it",
      not [i for i in items if i["kind"] == "pointer"] and not [i for i in items if i["target"] == "row"])
still = scene(title="Fragments", diagram_type="explainer", explainer_kind="ip_fragmentation",
              beats=[B("Look at the table.", -1, "picture")])
check("pointers: a still figure gets no arrow at its card's corner",
      not [i for i in video_tools._overlay_items(still, [("x", 0.0, 2.0)], None, 3.0) if i["kind"] == "pointer"])

visual_kit.TABLE_SIZE[0] = 0
inv = animation_of("gf2n_inverse")
with visual_kit.bare():
    inv[0](inv[2][1] + 0.1)
check(f"tables: long cells go over two lines in a video, so the text stays big ({visual_kit.TABLE_SIZE[0]} px "
      "before the card's 0.8 scale)", visual_kit.TABLE_SIZE[0] >= visual_kit.VIDEO_MIN_TEXT)
check("tables: a cell is broken at the ' + ' nearest its middle",
      visual_kit._two_lines("x^8 + x^4 + x^3 + x + 1") == "x^8 + x^4 +\nx^3 + x + 1")

router = visual_kit.build("router_architecture", [])
check("router picture: input ports, fabric, output ports and the routing processor, one step each",
      router["steps"] == 6 and "switching fabric" in " ".join(router["step_texts"]))
check("router picture: a lesson that names ports, the fabric and queues",
      {"input port", "queue"} <= {m.split("|")[0] for m in router["lesson"]["must"]} and
      "SWITCHING FABRIC" in " ".join(router["lesson"]["terms"]))
for bad in (["5"], ["3", "0", "1"], ["3", "1", "4"]):
    try:
        visual_kit.build("router_architecture", bad)
        check(f"router picture: {bad} is refused", False)
    except ValueError:
        check(f"router picture: {bad} is refused", True)

check("voice: an IP address with its prefix is said in parts",
      tts.say_in_full("Send it to 200.23.16.0/21.")[0] == "Send it to 200 dot 23 dot 16 dot 0 slash 21.")
check("voice: bit strings are said digit by digit, in fours",
      tts.say_in_full("The bits 11001000 00010111.")[0] == "The bits 1 1 0 0, 1 0 0 0, 0 0 0 1, 0 1 1 1.")
check("voice: a short bit string after 'generator' is bits; a year and a decimal stay numbers",
      tts.say_in_full("The generator 1001 in 1970 and 3.14.")[0] == "The generator 1 0 0 1 in 1970 and 3.14.")
check("voice: a MAC address is said pair by pair",
      tts.say_in_full("It is 1A-2F-BB-76-09-AD.")[0] == "It is 1 A, 2 F, B B, 7 6, 0 9, A D.")
check("voice: the timing comes back under the address as written (captions and pointers still match)",
      tts._restore([("to", 0, 1), ("10", 1, 2), ("dot", 2, 3), ("0", 3, 4), ("dot", 4, 5), ("0", 5, 6), ("dot", 6, 7),
                    ("1", 7, 8)], tts.say_in_full("to 10.0.0.1")[1]) == [("to", 0, 1), ("10.0.0.1", 1, 8)])

flow = scene(diagram_type="flowchart", topology_dot='digraph { rankdir=LR; node [shape=box]; A [label="Datagram '
             'arrives"]; B [label="Look up"]; A -> B [label="check"]; }')
parts = video_beats.parts_text(video_beats.graph_parts(flow.topology_dot))
check("flowchart: Gemini is given its real boxes, arrows, labels and direction",
      '"Datagram arrives" (box)' in parts and 'labelled "check"' in parts and "LEFT TO RIGHT" in parts)
check("flowchart: a diamond that is not there is refused",
      "diamond" in video_beats.picture_mismatch(flow, "The diamond asks a question."))
check("flowchart: 'the top' is refused when it reads left to right",
      "direction" in video_beats.picture_mismatch(flow, "At the top, a datagram arrives."))
check("flowchart: a true description passes",
      video_beats.picture_mismatch(flow, "From the left, a datagram arrives and is looked up.") == "")

check("filler: 'the backbone of the internet' says nothing", video_beats.is_filler("IP is the backbone of the internet."))
check("filler: a teaching sentence is never filler", not video_beats.is_filler(
    "A router uses its forwarding table to choose an output port, which plays a key role for 3 networks."))
intro = video_beats.short_intro([B("Let's dive in!", 0), B("Routers move datagrams.", 1), B("Each has a table.", 2),
                                 B("More.")])
check("intro: at most 2 sentences, filler first left out",
      [b.sentence for b in intro] == ["Routers move datagrams.", "Each has a table."])

a = scene(title="IPv4 addressing", bullets=["Subnets share a prefix", "CIDR a.b.c.d/x", "DHCP gives addresses"])
b = scene(title="IPv4 addressing again", bullets=["Subnets share a prefix", "CIDR a.b.c.d/x", "NAT"])
c = scene(title="IPv6", bullets=["128-bit addresses", "No checksum", "Tunneling through IPv4"])
check("script: two scenes on the same topic are caught", video_check.same_topic(a, b))
check("script: different topics are not", not video_check.same_topic(a, c))
check("script: a bullets-only scene about router architecture must get the router picture",
      video_check.drawable(scene(title="Router architecture", diagram_type="none")) == "explainer router_architecture")
check("script: a header scene must get the header picture",
      video_check.drawable(scene(title="The IP datagram header", diagram_type="none")) == "packet_header")

secs = [{"title": t, "headings": h} for t, h in [
    ("Network layer functions", ["a", "b", "c", "d"]), ("Router architecture", ["e", "f", "g"]),
    ("Switching fabrics", ["h", "i", "j", "k"]), ("Scheduling", ["l", "m"]), ("IPv4 addressing and subnets", ["n", "o", "p", "q"]),
    ("Subnets", ["r", "s", "t"]), ("DHCP and NAT", ["u", "v", "w"]), ("IPv6 and SDN", ["x", "y", "z"])]]
fewer = video_tools._fewer(secs)
check(f"chapter: 8 main sections are joined to 6 where they are about the same thing ({[s['title'] for s in fewer]})",
      len(fewer) == 6 and any(s["headings"] == ["n", "o", "p", "q", "r", "s", "t"] for s in fewer))
big = video_tools._split_big({"title": "IP", "headings": ["IP datagram format", "IP fragmentation", "Fragment offsets",
                                                           "IP addressing intro", "Subnets", "CIDR", "Subnetting"]})
check("chapter: a section with too many headings is split in two", len(big) == 2)
real = video_tools.knowledge.chapters
video_tools.knowledge.chapters = lambda number=None: [
    c for c in [{"course": "Networks", "chapter": 4, "title": "Network Layer Data Plane", "file": "n4", "headings": []},
                {"course": "Networks", "chapter": 5, "title": "Network Layer Control Plane", "file": "n5", "headings": []},
                {"course": "Crypto", "chapter": 4, "title": "Block Cipher Concepts", "file": "c4", "headings": []}]
    if number is None or c["chapter"] == number]
try:
    found = {t: video_tools.find_chapter(t) for t in ("chapter 4", "networks chapter 4", "the network layer",
                                                     "IP fragmentation from chapter 4", "block ciphers")}
finally:
    video_tools.knowledge.chapters = real
check("chapter: 'chapter 4' with two courses asks which one", found["chapter 4"][0] is None and found["chapter 4"][1])
check("chapter: 'networks chapter 4' is that chapter", found["networks chapter 4"][0]["file"] == "n4")
check("chapter: 'the network layer' fits chapters 4 and 5: asks", found["the network layer"][1] and
      "chapter 5" in found["the network layer"][1])
check("chapter: a topic inside a chapter is an ordinary video", found["IP fragmentation from chapter 4"] == (None, None))
check("chapter: a chapter's own name is the whole chapter", found["block ciphers"][0]["file"] == "c4")

import fact_check  # noqa: E402

big_box = (120, 290, 380, 500)
end = video_fx.arrow_path(big_box, video_fx.default_source(big_box))[-1]
check(f"arrows: an arrow ends at the middle of a side, never at a corner ({end})",
      abs(end[0] - 250) < 1 or abs(end[1] - 395) < 1)
row = (110, 425, 1005, 470)
start = video_fx.default_source(row)
check("arrows: a table row is pointed at from the side, so no other row is crossed", abs(start[1] - 447.5) < 1)
router_scene = scene(title="Inside a router", diagram_type="explainer", explainer_kind="router_architecture")
check("figures: the router's parts can be pointed at",
      {"input ports", "switching fabric", "output ports", "routing processor"}
      <= set(video_beats.scene_steps(router_scene, "quick")["anchors"]))
check("facts: 'the header length counts bytes' is caught",
      bool(fact_check.mistakes("Head len uses 4 bits to count the number of bytes in the header.")))
check("facts: the right meaning passes",
      not fact_check.mistakes("Head len counts the header in 32-bit words, so 5 means 20 bytes."))

long_beats = [B("A router moves datagrams."), B("This sentence is long and adds a lot of extra words " * 4),
              B("The first step.", 0), B("The second step.", 1)]
trimmed = video_beats.trim_to(long_beats, 20)
check("length: a too long scene loses its longest sentence that shows no step, never a step",
      [b.step for b in trimmed] == [-1, 0, 1])
check("welcome: a scene after the first never welcomes again",
      [b.sentence for b in video_beats.no_second_welcome([B("Welcome to chapter 4."), B("Routers forward.")])]
      == ["Routers forward."])

# every part of a picture is explained; a picture of many parts may take longer
fields = ["Version:4", "Head len:4", "Type of service:8", "Datagram length (bytes):16", "16-bit identifier:16",
          "Flags:3", "Fragment offset:13", "Time to live:8", "Upper-layer protocol:8", "Header checksum:16",
          "Source IP address:32", "Destination IP address:32", "Options (if any):32", "Data (variable length):32"]
header = scene(title="IPv4 datagram format", diagram_type="packet_header", header_fields=fields)
half = ("Version tells us IP version 4 or 6. Head len measures the header length in 32-bit words. Type of service "
        "helps routers prioritize. Datagram length gives the size in bytes. Identifier and flags help reassemble "
        "fragmented packets. Time to live drops at each router. Source and destination IP addresses guide it.")
check("parts: a header explained halfway names the fields left out",
      video_beats.unsaid_parts(header, half) == ["Fragment offset", "Upper-layer protocol", "Header checksum",
                                                 "Options (if any)"])
whole = half + (" Fragment offset says where a piece belongs. Upper-layer protocol names TCP or UDP. Header checksum "
                "catches errors. Options are rarely used. Data carries the segment.")
check("parts: a header explained whole passes", not video_beats.unsaid_parts(header, whole))
check("parts: a short form counts ('header length' says Head len)",
      not video_beats.unsaid_parts(scene(diagram_type="packet_header", header_fields=["Head len:4"]),
                                   "The header length counts 32-bit words."))
check("parts: a header of 14 fields gets more room than 110 words", video_beats.room_for(header, 110) > 140)
check("parts: a bullet scene keeps its limit", video_beats.room_for(scene(diagram_type="none"), 110) == 110)
check("parts: beats that skip fields are sent back",
      "never explained" in video_beats.thin(header, [B(s) for s in video_beats.split_sentences(half)], "quick"))
check("length: trimming never drops a sentence that points at a part",
      [b.point_at for b in video_beats.trim_to([B("Intro."), B("Long words here " * 12, point_at="Flags")], 5)]
      == ["", "Flags"])

# Settings > Videos > Length: "full" lifts every word limit
fit = video_tools.Storyboard(video_title="x", scenes=[header], detail="quick", chapter="Networks chapter 4: x")
full = fit.model_copy(update={"length": "full"})
check("length: a chapter kept to time has its 80 to 110 words", video_tools.scene_words(fit) == (80, 110))
check("length: 'no limit' has no most", video_tools.scene_words(full)[1] is None)
check("length: 'no limit' finds no scene too long",
      not [p for p in video_check.check_storyboard(full.model_copy(update={"scenes": [
          header.model_copy(update={"narration": whole * 3})]})) if "words" in p[2] and "narration has" in p[2]])
check("length: the script rules of 'no limit' ask for everything",
      "as long as it needs" in video_tools._script_rules("TCP", "detailed", (60, None)))
check("length: the setting knows fit and full", settings.VIDEO_LENGTHS == ("fit", "full")
      and settings.video_length() in settings.VIDEO_LENGTHS)

check("length: asking for a detailed video lifts the limit", video_tools.length_asked("", "detailed") == "full")
check("length: a choice the student made wins", video_tools.length_asked("fit", "detailed") == "fit")
check("length: nothing asked keeps the setting", video_tools.length_asked("", "quick") == "")
check("length: a plan prepared with no limit is kept apart from one kept to time",
      video_tools._level("quick", full) != video_tools._level("quick", fit)
      and video_tools._plan_key(full, "quick") != video_tools._plan_key(fit, "quick"))

# every bullet a scene shows is taught (at least 2 sentences), not mentioned in passing
frag = scene(title="IPv4 datagrams", diagram_type="packet_header", header_fields=fields,
             bullets=["IP fragmentation and reassembly", "Network Address Translation"])
passing = "Identifier and flags help reassemble fragmented packets. NAT shares one address."
check("bullets: a passing mention does not teach a bullet",
      video_beats.untaught_bullets(frag, passing) == ["IP fragmentation and reassembly", "Network Address Translation"])
taught = ("A link can carry only so many bytes, so a router cuts a big datagram into fragments. The receiver "
          "uses the identifier and offset for reassembly of the fragments. NAT lets a home network share one public "
          "address. The NAT router rewrites each source address and keeps a table.")
check("bullets: two sentences each teach them (an acronym counts)", not video_beats.untaught_bullets(frag, taught))
check("bullets: each bullet adds room to say it", video_beats.room_for(frag, 110) >= 30 + 9 * len(fields) + 50)
said = [B(x) for x in video_beats.split_sentences(passing)]
plain = frag.model_copy(update={"diagram_type": "flowchart", "header_fields": [], "topology_dot": ""})
check("bullets: narration that skips a bullet is sent back",
      "never taught" in (video_beats.thin(plain, said, "quick", teach_bullets=True) or ""))
check("bullets: the intro and summary are not asked to teach bullets",
      "never taught" not in (video_beats.thin(plain, said, "quick") or ""))
middle = video_tools.Storyboard(video_title="x", detail="quick", scenes=[
    scene(title="Intro", narration="Routers move packets. Here is why."),
    frag.model_copy(update={"narration": passing}),
    scene(title="Summary", narration="That is all.")])
check("bullets: the script check finds a bullet never taught",
      any("never taught" in p[2] and p[0] == 2 for p in video_check.check_storyboard(middle)))

# a header field the narration still skips gets the course's own sentence, in its place
import teaching  # noqa: E402
skipped = [B("Version says IP 4 or 6.", point_at="Version"), B("Time to live stops loops.", point_at="Time to live")]
small = scene(diagram_type="packet_header", header_fields=["Version:4", "Header checksum:16", "Time to live:8"])
filled = video_beats.fill_parts(small, skipped)
check("fields: a skipped field gets its own sentence from the course, pointing at it",
      [b.point_at for b in filled] == ["Version", "Header checksum", "Time to live"]
      and "flipped" in filled[1].sentence and not video_beats.unsaid_parts(small, " ".join(b.sentence for b in filled)))
check("fields: 'Data (variable length)' is the data, not a length",
      "layer above" in teaching.field_meaning("Data (variable length)", ["Version:4", "Data (variable length):32"]))

# Quick: one sentence ABOUT the bullet; a passing mention in a sentence about something else is not enough
one = scene(title="IPv4", diagram_type="flowchart", bullets=["IP fragmentation"])
check("taught at Quick: a sentence with the bullet as its subject",
      not video_beats.untaught_bullets(one, "Fragmentation splits a big datagram into pieces that fit the link.",
                                       None, "quick"))
check("taught at Quick: a passing mention is not",
      video_beats.untaught_bullets(one, "Identifier and flags help reassemble fragmented packets.", None, "quick"))
check("taught at Detailed: two sentences are needed",
      video_beats.untaught_bullets(one, "Fragmentation splits a big datagram into pieces.", None, "detailed"))
steps = scene(title="Forwarding", diagram_type="none", bullets=["Forwarding moves packets", "Routing plans paths"])
told = [B("Forwarding moves a packet inside one router.", 0), B("It takes nanoseconds.", -1),
        B("Routing plans the whole path.", 1)]
check("taught: a bullet scene counts the sentences of each bullet's own step",
      video_beats.untaught_bullets(steps, " ".join(b.sentence for b in told), told, "detailed") == ["Routing plans paths"])
everywhere = scene(title="Addresses", diagram_type="flowchart", bullets=["Network address translation"])
check("taught: words in every sentence prove nothing ('network address' is not NAT)",
      video_beats.untaught_bullets(everywhere, "A network address has a network part. The network address ends in 0. "
                                               "Each network address is unique. The address tells the network.",
                                   None, "quick"))
check("names: a spelled-out short name counts, other words with the same letters do not",
      video_beats.spelled_out("sdn", "software defined networking") and not video_beats.spelled_out("nat", "not a thing"))
sec = "IPv4 addressing: Subnets; CIDR: Classless InterDomain Routing; NAT: network address translation"
only_mask = scene(title="Addresses", bullets=[], narration="The mask /23 has 23 ones. The host part is 9 bits.")
check("sections: a scene that leaves out most of its section's topics is sent back",
      "leaves out" in video_beats.missed_section(only_mask, only_mask.narration, sec))
all_three = only_mask.model_copy(update={"narration": "Subnets group hosts. CIDR writes a prefix. NAT shares one "
                                                      "address."})
check("sections: naming each topic (short names count) passes", not video_check.missed_headings(all_three, sec))

# ---------- one picture topic per scene, chapter series, pointer rules ----------
import teaching  # noqa: E402
import video_fx  # noqa: E402
from PIL import Image as PILImage, ImageDraw as PILDraw  # noqa: E402


def _raises(fn):
    try:
        fn()
    except Exception as e:
        return e
    return None

TOPICS = ["Network layer overview: Two key network-layer functions; Data plane and control plane",
          "Router architecture: Router architecture overview; Input port functions; Switching fabrics",
          "IP datagram format (IPv4): IP datagram format (IPv4)",
          "IP addressing: IP addressing: introduction; Subnets; CIDR: Classless InterDomain Routing",
          "IPv6 tunneling: IPv6",
          "Longest prefix matching: Destination-based forwarding and longest prefix matching",
          "DHCP: how a host gets an IP address: How does a host get an IP address: DHCP",
          "NAT: network address translation: NAT: network address translation",
          "Generalized forwarding and SDN (match plus action): Generalized forwarding and SDN (match plus action)"]


def others(k):
    return [t for j, t in enumerate(TOPICS) if j != k]


addr = scene(title="IP addressing", diagram_type="explainer", explainer_kind="ip_address", bullets=[])
said = ("An IP address has a network part and a host part. CIDR writes the prefix length after a slash. "
        "DHCP gives each host its address. NAT lets a home share one public address.")
away = video_beats.off_picture(addr, said, TOPICS[3], others(3))
check(f"one topic: sentences about another scene's topic (DHCP, NAT) are found {away}",
      [name for _, name in away] == ["DHCP", "NAT"])
tunnel = scene(title="IPv6 tunneling", diagram_type="explainer", explainer_kind="ipv6_tunneling", bullets=[])
check("one topic: a named term counts too ('generalized forwarding' in the IPv6 tunneling scene)",
      [n for _, n in video_beats.off_picture(tunnel, "B wraps the IPv6 datagram in an IPv4 datagram. Generalized "
                                                     "forwarding matches any field.", TOPICS[4], others(4))]
      == ["generalized forwarding"])
v4 = scene(title="IPv4 header", diagram_type="packet_header", bullets=[],
           header_fields=list(video_check.STANDARD_HEADERS["IPv4"]))
check("one topic: what the picture shows is never off it (IPv4 and fragments on the IPv4 header)",
      not video_beats.off_picture(v4, "The version says IPv4. The fragment offset places a fragment. TTL stops "
                                      "loops.", TOPICS[2], others(2)))
over = scene(title="Overview", diagram_type="explainer", explainer_kind="forwarding_routing", bullets=[])
check("one topic: a name in most sections (IP) says nothing",
      not video_beats.off_picture(over, "IP is the network layer protocol of the Internet.", TOPICS[0], others(0)))
check("one topic: the check is only for chapter scenes (no other topics: nothing)",
      not video_beats.off_picture(addr, said, TOPICS[3], []))
kept = video_beats.drop_off_picture(addr, [beat("An IP address has two parts."),
                                           beat("DHCP gives hosts addresses.", 0, point_at="picture"),
                                           beat("The prefix is the network part.")], TOPICS[3], others(3))
check("one topic: an off-topic sentence is left out, and its step and pointer move to the next one",
      [b.sentence for b in kept] == ["An IP address has two parts.", "The prefix is the network part."]
      and kept[1].step == 0 and kept[1].point_at == "picture")
problem = video_beats.thin(addr, [beat(s) for s in video_beats.split_sentences(said)], "quick", None, None, True,
                           TOPICS[3], False, others(3))
check(f"one topic: beats about another topic are sent back ({problem[:60]})", "another" in problem)
prompt = video_beats.beats_prompt("t", [addr], "quick", None, 100, True, TOPICS[3], False, others(3))
check("one topic: the beats prompt names the topics other scenes teach", "ONE TOPIC" in prompt and "DHCP" in prompt)
check("one topic: the section prompt no longer says 'beyond the picture'", "beyond the picture" not in prompt)

# the chapter split: a section becomes one-picture topics; the series
old_text = video_tools.knowledge.section_text
notes = {"IPv6": "IPv6 - **IPv6 datagram format:** fields ... **Transition from IPv4 to IPv6:** routers ... "
                 "**Tunneling:** carried inside IPv4"}
video_tools.knowledge.section_text = lambda file, heads: " ".join(notes.get(h, h) for h in heads)
chapter = {"file": "ch4.md", "course": "Networks", "chapter": 4, "title": "Network layer",
           "headings": ["Network-layer services", "Two key network-layer functions", "Data plane and control plane",
                        "Router architecture overview", "Destination-based forwarding and longest prefix matching",
                        "Switching fabrics", "Input port queueing", "Buffer management and packet scheduling",
                        "IP datagram format (IPv4)", "IP fragmentation and reassembly", "IP addressing: introduction",
                        "Subnets", "How does a host get an IP address: DHCP", "NAT: network address translation",
                        "IPv6", "Generalized forwarding and SDN (match plus action)", "Middleboxes"]}
H = chapter["headings"]
video_tools._SECTIONS_CACHE[(chapter["file"], tuple(H))] = [
    {"title": "Overview", "headings": H[0:3]}, {"title": "Router", "headings": H[3:6]},
    {"title": "Buffers", "headings": H[6:8]}, {"title": "IPv4 datagram", "headings": H[8:10]},
    {"title": "Addressing: subnets, DHCP, NAT", "headings": H[10:14]},
    {"title": "IPv6 and SDN", "headings": H[14:17]}]
real_ask = video_tools._ask_json
video_tools._ask_json = lambda *a, **k: None          # Gemini cannot answer: the sections give the areas
try:
    split = video_tools.picture_topics({"title": "IPv6 and SDN", "headings": H[14:17]}, chapter)
    check(f"chapter: a heading whose notes label two pictures gives two topics, one picture each "
          f"{[t['picture'] for t in split]}",
          [t["picture"] for t in split] == ["packet_header:IPv6", "explainer:ipv6_tunneling", "explainer:flow_table"])
    check("chapter: a heading without a picture goes with the topic before it, as context only",
          "Middleboxes" in split[2]["headings"] and "Middleboxes" not in split[2]["shown"])
    video_tools.SERIES_FILE.unlink(missing_ok=True)
    series = video_tools.chapter_series(chapter)
    first = [t["picture"] for t in series[0]]
    check(f"chapter: part 1 has each section's main picture; the overview is forwarding vs routing {first}",
          first == ["explainer:forwarding_routing", "explainer:router_architecture", "explainer:hol_blocking",
                    "packet_header:IPv4", "explainer:ip_address", "explainer:ipv6_tunneling"])
    check(f"chapter: part 2 has the rest {[t['picture'] for t in series[1]]}",
          [t["picture"] for t in series[1]] == ["explainer:longest_prefix_match", "explainer:ip_fragmentation",
                                                 "sequence:dhcp", "explainer:nat", "packet_header:IPv6",
                                                 "explainer:flow_table"])
    check(f"chapter: a deeper look at the router (switching fabrics, scheduling) is a short last part "
          f"{[t['picture'] for t in series[-1]]}",
          len(series) == 3 and [t["picture"] for t in series[2]] == ["explainer:switching_fabrics",
                                                                     "explainer:packet_scheduling"])
    check("chapter: ...planned with the topic before it, so parts 1 and 2 do not change, and given back after",
          "Switching fabrics" not in series[0][1]["headings"] and "Switching fabrics" in series[2][0]["shown"])
    text3 = video_tools.next_part_text({"part": 2, "next": series[2]})
    check(f"chapter: part 2's summary says what part 3 covers ({text3})",
          text3.startswith("Part 3 covers: ") and "switching fabrics" in text3.lower())
    same = video_tools.picture_topics({"title": "Router", "headings": ["Router architecture overview",
                                                                       "Inside a router"]}, chapter)
    check("chapter: the same picture twice in a section is one topic (two router headings)",
          len(same) == 1 and same[0]["picture"] == "explainer:router_architecture")
    areas = [1, 2, 2, 2, 3, 3, 4, 4, 4, 5, 5, 6]        # Gemini's areas: queueing goes with the router
    video_tools._ask_json = lambda prompt, schema, *a, **k: schema(area_of_topic=areas)
    check("series: once grouped, a chapter's parts are kept: part 2 is what part 1 promised",
          video_tools.chapter_series(chapter) == series)
    video_tools.SERIES_FILE.unlink(missing_ok=True)
    gem = video_tools.chapter_series(chapter)
    check(f"chapter: Gemini's areas give part 1: the first topic of each area {[t['picture'] for t in gem[0]]}",
          [t["picture"] for t in gem[0]] == ["explainer:forwarding_routing", "explainer:router_architecture",
                                              "packet_header:IPv4", "explainer:ip_address",
                                              "explainer:ipv6_tunneling", "explainer:flow_table"])
    video_tools._AREAS_CACHE.clear()
    video_tools._ask_json = lambda prompt, schema, *a, **k: schema(area_of_topic=[1, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4])
    video_tools.SERIES_FILE.unlink(missing_ok=True)
    few = video_tools.chapter_series(chapter)
    check("chapter: too few areas for part 1: the next topics fill it, a new sort of picture first",
          len(few[0]) == 6 and len({video_tools._picture_sort(t) for t in few[0]}) == 6)
    video_tools._AREAS_CACHE.clear()
    video_tools._ask_json = lambda *a, **k: None
    video_tools.SERIES_FILE.unlink(missing_ok=True)
    text = video_tools.next_part_text({"part": 1, "next": series[1]})
    check(f"chapter: the summary ends with what part 2 covers ({text})",
          text.startswith("Part 2 covers: ") and "DHCP, NAT" in text and "generalized forwarding" in text)
    video_tools.REQUEST.set("explain networks chapter 4 part 2")
    real_find = video_tools.find_chapter
    video_tools.find_chapter = lambda topic, request="": (chapter, None)
    plan = video_tools.chapter_plan("networks chapter 4 part 2")
    check("chapter: 'part 2' in the student's words makes part 2, and part 3 comes next",
          plan["part"] == 2 and plan["parts"] == 3 and plan["sections"] == series[1] and plan["next"] == series[2])
    video_tools.REQUEST.set("explain networks chapter 4")
    plan1 = video_tools.chapter_plan("networks chapter 4")
    check("chapter: without a part, part 1 is made (not a question), with what comes next",
          plan1["part"] == 1 and plan1["next"] == series[1] and len(plan1["every"]) == 14)
    video_tools.find_chapter = real_find
    video_tools.REQUEST.set("")
finally:
    video_tools.knowledge.section_text = old_text
    video_tools._ask_json = real_ask
check("chapter: short names in the list ('NAT: network address translation' -> NAT)",
      video_tools.short_name({"title": "NAT: network address translation"}) == "NAT"
      and video_tools.short_name({"title": "DHCP: how a host gets an IP address"}) == "DHCP"
      and video_tools.short_name({"title": "IPv6 datagram format"}) == "the IPv6 datagram format")

# the planned picture replaces another one
blank = {name: ([] if "list" in str(f.annotation) else 0 if f.annotation is int else "")
         for name, f in video_tools.Storyboard.model_fields.items() if name != "scenes"}
wrong = video_tools.Storyboard.model_validate({**blank, "video_title": "Ch4", "pictures": [
    "explainer:forwarding_routing", "packet_header:IPv6", "sequence:dhcp"], "scenes": [
    scene(title="Intro").model_dump(), scene(title="Overview", diagram_type="explainer",
                                             explainer_kind="encapsulation").model_dump(),
    scene(title="IPv6", diagram_type="topology", topology_dot="digraph{a->b}").model_dump(),
    scene(title="DHCP").model_dump(), scene(title="Summary").model_dump()]})
fixed = video_tools.force_pictures(wrong).scenes
check("pictures: the overview gets forwarding vs routing, not the encapsulation stack",
      fixed[1].explainer_kind == "forwarding_routing")
check("pictures: an IPv6 header topic gets the IPv6 header (and the old picture's code is gone)",
      fixed[2].diagram_type == "packet_header" and "Flow label:20" in fixed[2].header_fields
      and not fixed[2].topology_dot)
check("pictures: DHCP gets its discover, offer, request, ACK exchange",
      fixed[3].diagram_type == "sequence" and len(fixed[3].sequence_messages) == 4)
check("pictures: the intro and the summary are never changed", fixed[0] == wrong.scenes[0] and fixed[4] == wrong.scenes[4])
check("pictures: a plan with scenes added or taken away is left alone",
      video_tools.force_pictures(wrong.model_copy(update={"scenes": wrong.scenes[:4]})).scenes[1].explainer_kind
      == "encapsulation")
ends = video_tools.with_next_part([beat("That was part 1."), beat("See you in part 2!")], "Part 2 covers: NAT.")
check("series: the summary's last sentence is what part 2 covers (no other 'part 2' line)",
      [b.sentence for b in ends] == ["That was part 1.", "Part 2 covers: NAT."])

# the new pictures
for kind, n_parts in (("hol_blocking", 4), ("forwarding_routing", 5), ("ipv6_tunneling", 5), ("nat", 4),
                      ("flow_table", 0)):
    v = visual_kit.build(kind, [])
    check(f"pictures: {kind} draws every step, with its parts", len(visual_kit.parts_of(v)) == n_parts
          and v["steps"] >= 4 and all(v["draw"](PILDraw.Draw(PILImage.new("RGB", (1280, 720))),
                                                visual_kit.DARK, k) is None for k in [None, *range(v["steps"])]))
check("pictures: NAT checks its addresses", "private" in str(_raises(lambda: visual_kit.build("nat", ["8.8.8.8:1",
                                                                                                "1.2.3.4:5", "5.6.7.8:80"]))))
hol = animation_of("hol_blocking")
tun = animation_of("ipv6_tunneling")
check("pointers: an animated figure's part has no box before the step that draws it (the tunnel at step 2)",
      tun[3]["tunnel"](tun[2][0] + 0.1) is None and tun[3]["tunnel"](tun[2][2] + 0.1) is not None)
check("pointers: a part drawn in every step has a box in every step",
      all(hol[3]["switching fabric"](t + 0.1) for t in hol[2]))

# IPv6 header fields
six = video_check.STANDARD_HEADERS["IPv6"]
check("IPv6 header: flow label, hop limit and next header have their own meanings",
      "flow" in teaching.field_meaning("Flow label", six) and "router" in teaching.field_meaning("Hop limit", six)
      and "TCP or UDP" in teaching.field_meaning("Next header", six))
check("headers: the size counts the fixed header only (no data, no options)",
      teaching.header_lesson(six)["because"] == "the header is 320 bits, 40 bytes"
      and teaching.header_lesson(video_check.STANDARD_HEADERS["IPv4"])["because"]
      == "the header is 160 bits, 20 bytes without options")

# pointer rules
tops = [("a", 0.0, 1.0), ("b", 1.0, 2.0), ("c", 2.0, 3.0), ("d", 3.0, 4.0), ("e", 4.0, 5.0)]
bul = scene(title="B", bullets=["one", "two", "three", "four", "five"], beats=[
    beat("First comes one.", 0), beat("Look here at two.", 1), beat("This is three.", 2),
    beat("Notice four.", 3), beat("And five.", 4)])
ptrs = [i for i in video_tools._overlay_items(bul, tops, None, 6.0) if i["kind"] == "pointer"]
check(f"pointers: at most 2 a scene, only on sentences that point (look, notice before 'this') "
      f"{[p['target'] for p in ptrs]}", [p["target"] for p in ptrs] == ["bullet 2", "bullet 4"])
check("pointers: never before its bullet is on screen",
      ptrs[0]["start"] >= 1.0 + video_fx.EFFECT and ptrs[1]["start"] >= 3.0 + video_fx.EFFECT)
hdr = scene(title="H", diagram_type="packet_header", header_fields=["Source port:16", "Destination port:16"],
            beats=[beat("Look here at the source port.", point_at="Source port", effect="arrow")])
hi = video_tools._overlay_items(hdr, tops[:1], None, 2.0)
check("pointers: a header field gets a box and no arrow", [(i["kind"], i["effect"]) for i in hi] == [("emphasis", "box")])
start, tip = video_fx.bullet_arrow((80, 300, 900, 380))
check("pointers: a bullet's arrow ends at the middle of the whole bullet's right side",
      tip == (912, 340.0) and start[1] == 340.0 and start[0] > tip[0])
check("pointers: no room on the right: the arrow comes from above on the right",
      video_fx.bullet_arrow((80, 300, 1200, 380))[0][1] < 300)
check("pointers: an arrow that would cross another label becomes a circle",
      video_fx.arrow_or_circle((100, 100, 200, 150), (500, 500), [(250, 250, 400, 400)]) == "circle"
      and video_fx.arrow_or_circle((100, 100, 200, 150), (500, 500), [(600, 100, 700, 150)]) == "arrow")
check("pointers: a box that holds the target (the picture) is not in the way",
      video_fx.arrow_or_circle((100, 100, 200, 150), (500, 500), [(0, 0, 1280, 720)]) == "arrow")

bad_patterns = [(kind, m) for kind, lesson in teaching.STATIC.items() for m in lesson.get("must") or []
                if any(ord(ch) < 32 for ch in m)]
check(f"lessons: no pattern has a control character (a lost backslash) {bad_patterns[:2]}", not bad_patterns)

blank_b = {name: ([] if "list" in str(f.annotation) else 0 if f.annotation is int else "")
           for name, f in video_tools.Storyboard.model_fields.items() if name != "scenes"}
long_words = " ".join(["Routers forward datagrams between links every second."] * 12)
wordy = video_tools.Storyboard.model_validate({**blank_b, "video_title": "V", "detail": "quick", "scenes": [
    scene(title="Intro", narration="Hello. Today: routers.").model_dump(),
    scene(title="Routers", bullets=["Quantum entanglement teleports bits"], narration=long_words).model_dump(),
    scene(title="End", narration="Routers forward. That is all.").model_dump()]})
said = video_check.as_text(video_check.check_storyboard(wordy, ""))
check(f"checks: an untaught bullet does not change the narration's word count ({'1 words' in said})",
      "untaught" not in said and "never taught" in said and "has 1 words" not in said)

bad_inputs = wrong.model_copy(update={"scenes": [wrong.scenes[0], wrong.scenes[1].model_copy(update={
    "explainer_kind": "forwarding_routing", "explainer_inputs": ["ports", "input port"]}), *wrong.scenes[2:]]})
check("pictures: the planned figure with inputs it cannot draw gets the slides' example",
      video_tools.force_pictures(bad_inputs).scenes[1].explainer_inputs == [])


# ---- polish: the IPv4 header's beats, reading sentences, countdown, captions, tables, DHCP, new figures ----
ipv4 = scene(title="IPv4", diagram_type="packet_header", bullets=["a", "b", "c"], header_fields=[
    "Version:4", "Head len:4", "Type of service:8", "Datagram length (bytes):16", "16-bit identifier:16", "Flags:3",
    "Fragment offset:13", "Time to live:8", "Upper-layer protocol:8", "Header checksum:16", "Source IP address:32",
    "Destination IP address:32", "Options (if any):32", "Data (variable length):32"])
check(f"header: a 14-field header may have a sentence per field at Quick ({video_beats.most_beats(ipv4, 'quick')})",
      video_beats.most_beats(ipv4, "quick") >= 17)
fields = [f.rsplit(":", 1)[0] for f in ipv4.header_fields]
jobs = ["says which IP version this is", "gives the header's length in 32-bit words", "marks the service class",
        "counts the whole datagram in bytes", "ties the fragments of one datagram together",
        "say whether more fragments follow", "places a fragment's bytes in the original", "stops loops: 1 less per router",
        "names TCP or UDP inside", "catches a damaged header", "is the sender's 32-bit address",
        "tells every router where the datagram must go", "adds rare extras such as timestamps", "carries the segment itself"]
fifteen = [beat("This is the IPv4 header, which every datagram carries.")] + \
    [beat(f"The {f.lower()} field {job}.", point_at=f) for f, job in zip(fields, jobs)]
kept15 = video_beats.clean_beats(ipv4, fifteen, "quick")
check("header: its 15 beats are no longer thrown away (the IPv4 header had no highlights)",
      kept15 is not None and len(kept15) == 15)
check("header: the beats prompt allows a sentence per field", "at most 4 sentences" not in
      video_beats.beats_prompt("t", [ipv4], "quick") and f"at most {video_beats.most_beats(ipv4, 'quick')} sentences"
      in video_beats.beats_prompt("t", [ipv4], "quick"))

for said in ("Each arrow is one message, sent from one side to the other, while time goes down.",
             "The parties are the columns, so we read the arrows from top to bottom.", "Time goes down the page.",
             "Each row is one fragment.", "Read the table from top to bottom."):
    check(f"reading: '{said[:40]}' tells how to read the picture", video_beats.is_reading(said))
for said in ("The client sends a DHCP discover to find a server.", "Each fragment carries 1480 bytes of data.",
             "Each router has a forwarding table.", "The time to live goes down by 1 at each router.",
             "Every host is a device with an address."):
    check(f"reading: '{said[:40]}' is teaching, not reading", not video_beats.is_reading(said))
seq4 = scene(title="DHCP", diagram_type="anim_message_exchange", sequence_participants=["Client", "Server"],
             sequence_messages=["Client -> Server: discover", "Server -> Client: offer",
                                "Client -> Server: request", "Server -> Client: ACK"])
steps4 = [beat("Each arrow is one message, and time goes down.", 0), beat("The client asks who can give it an address.")]
steps4 += [beat(f"Message {k + 1} does its own job.", k) for k in range(1, 4)]
moved = video_beats.without_reading(steps4)
check("reading: such a sentence is left out, and its step starts with the next sentence",
      len(moved) == 4 and moved[0].step == 0 and moved[0].sentence.startswith("The client"))
check("reading: the beats prompt forbids it", "how to read the picture" in video_beats.beats_prompt("t", [seq4], "quick"))
check("reading: thin sends it back", "how to read" in video_beats.thin(seq4, steps4, "quick"))
blank_r = {name: ([] if "list" in str(f.annotation) else 0 if f.annotation is int else "")
           for name, f in video_tools.Storyboard.model_fields.items() if name != "scenes"}
reader = video_tools.Storyboard.model_validate({**blank_r, "video_title": "V", "scenes": [
    scene(title="Intro", narration="Hello. Today: DHCP.").model_dump(),
    seq4.model_copy(update={"diagram_type": "sequence", "narration": "Each arrow is one message. The client "
                            "asks for an address. The server offers one."}).model_dump(),
    scene(title="End", narration="DHCP gives addresses. That is all.").model_dump()]})
found_r = video_check.check_storyboard(reader, "")
check("reading: the script check names it", any("how to read the picture" in why for _, _, why in found_r))
check("reading: what is still there after the fix is left out",
      "Each arrow" not in video_check.make_safe(reader, found_r).scenes[1].narration)
check("reading: the script rules forbid it", "how to read the picture" in video_tools._script_rules("t", "quick"))
check("countdown: the script rules no longer ask for one", "never write one" in video_tools._script_rules("t"))

check("countdown: '3, 2, 1.' is taken out of the answer",
      video_check.no_countdown("It carries IPv6 inside IPv4 packets. 3, 2, 1.") == "It carries IPv6 inside IPv4 packets.")
check("countdown: 'Three, two, one!' too", video_check.no_countdown("Three, two, one! NAT shares one address.")
      == "NAT shares one address.")
check("countdown: other numbers stay", video_check.no_countdown("IPv4 has 32 bits and IPv6 has 128.")
      == "IPv4 has 32 bits and IPv6 has 128.")
q = video_check.safe_question(reader.model_copy(update={"think_question": "What does DHCP give?",
                                                        "think_answer": "An IP address. 3, 2, 1."}))
check("countdown: the storyboard's answer is cleaned", q.think_answer == "An IP address.")

import tempfile as _tf
with _tf.TemporaryDirectory() as tmp_srt:
    video_tools._write_srt([[("Last of scene 1.", 0.0, 5.2)], [("First of scene 2.", 0.0, 3.0)]], [0.0, 5.0], tmp_srt)
    srt = (Path(tmp_srt) / "captions.srt").read_text(encoding="utf-8")
check(f"captions: two captions are never on screen at once (libass would push one up) {srt.splitlines()[1]}",
      "00:00:04,950" in srt.splitlines()[1])

check("box: around a thin header row the box hugs it", video_fx.hug((0, 0, 200, 24))[0] <= 3
      and video_fx.hug((0, 0, 400, 200)) == (8, 6))

check("quick: a short table is built row by row at Quick (longest prefix matching)",
      video_beats.built_in_video(scene(diagram_type="explainer", explainer_kind="longest_prefix_match"), "quick")
      == "anim_explainer")
check("quick: the router drawing stays still at Quick",
      video_beats.built_in_video(scene(diagram_type="explainer", explainer_kind="router_architecture"), "quick")
      == "explainer")
check("quick: DHCP's 4 messages are drawn one by one at Quick", video_beats.built_in_video(
    seq4.model_copy(update={"diagram_type": "sequence"}), "quick") == "anim_message_exchange")

lpm_end = visual_kit.parts_of(visual_kit.build("longest_prefix_match", []))
check(f"tables: once every row is said, the winning row is outlined (longest prefix match) {lpm_end.get('longest match')}",
      "longest match" in lpm_end and 100 < lpm_end["longest match"][1] < 300)
frag_end = visual_kit.parts_of(visual_kit.build("ip_fragmentation", []))
check("tables: each fragment's data bar is a part (lit with its row)",
      all(f"fragment {k} data" in frag_end for k in (1, 2, 3)))
import animation_tools as _at
_at._CAPTURE = []
_at.animate_message_exchange("DHCP", ["Client", "Server"], list(seq4.sequence_messages), "test_dhcp_anim")
fn_m, dur_m, steps_m, anchors_m = _at._CAPTURE[0]
_at._CAPTURE = None
with visual_kit.bare():
    m3_before, m3_after, client_box = anchors_m["message 3"](0.1), anchors_m["message 3"](dur_m), anchors_m["Client"](0)
    bare_img = fn_m(dur_m)
plain_m3 = anchors_m["message 3"](dur_m)
check("dhcp: a message's box exists only once its arrow is drawn (its highlight waits for it)",
      m3_before is None and m3_after is not None and client_box is not None)
with visual_kit.bare():
    m4_bare = anchors_m["message 4"](dur_m)
check(f"dhcp: in a video card the arrows spread over the whole height (no title of its own) {m4_bare}",
      m4_bare[1] > 450)
seq_big = diagram_tools.sequence_picture("DHCP", ["Client", "Server"], list(seq4.sequence_messages), "test_seq_big",
                                         big=True)
from PIL import Image as _Img
w_big, h_big = _Img.open(seq_big["saved_to"]).size
check(f"dhcp: the still message picture for a video is shaped like the card ({w_big}x{h_big})",
      w_big / h_big > 1.7 and "message 4" in seq_big["anchors"])
Path(seq_big["saved_to"]).unlink(missing_ok=True)

check("new figure: the three switching fabrics, one per step",
      visual_kit.build("switching_fabrics", [])["steps"] == 3
      and {"switching via memory", "switching via a bus", "crossbar"} <= set(visual_kit.parts_of(
          visual_kit.build("switching_fabrics", []))))
waiting = [("1", "A"), ("2", "B"), ("3", "A"), ("4", "A"), ("5", "B")]
orders = {pol: net_visuals.scheduled(waiting, pol, {"A": 2, "B": 1}) for pol in ("fifo", "priority", "round_robin",
                                                                                   "wfq")}
check(f"new figure: scheduling orders are worked out {orders}",
      orders == {"fifo": list("12345"), "priority": list("13425"), "round_robin": list("12354"),
                 "wfq": list("13245")})
check("new figure: the scheduling figure has a step per policy",
      visual_kit.build("packet_scheduling", [])["steps"] == 4)
check("new figure: their headings get them (not the router or HOL drawing)",
      video_tools._pictures_in("Switching fabrics")[0] == "explainer:switching_fabrics"
      and video_tools._pictures_in("Buffer management and packet scheduling")[0] == "explainer:packet_scheduling")

check("length: an address counts as the words the voice says (200 dot 23 dot 16 dot 0 slash 21)",
      video_beats.spoken_words("Check 200.23.16.0/21 now.") == 11)
lpm_s = scene(title="LPM", diagram_type="anim_explainer", explainer_kind="longest_prefix_match")
wordy_rows = [beat("A router picks the most specific entry for an address.")] + [
    beat(f"Entry 200.23.{16 + k}.0/2{k} for link {k}: 200.23.24.170 is checked against 200.23.{16 + k}.0/2{k}, "
         f"and 200.23.24.170 then goes on.", k) for k in range(4)] + [beat("So it leaves by link 1.")]
check("length: a scene that reads every address in full is sent back as too long to say",
      "too long" in video_beats.thin(lpm_s, wordy_rows, "quick", None, 60))
check("length: at Quick a step's sentence is short (the picture shows the rest of the row)",
      "at most 15 words" in video_beats.DETAILS["quick"]["per_step"])
check("pointers: 'in this chapter' points at nothing", not video_tools._POINTING_SOFT.search(
    "Let us summarize what we learned in this chapter.") and video_tools._POINTING_SOFT.search(
    "This is the switching fabric."))

numbered = video_beats.clean_beats(lpm_s, [beat("A router picks the most specific entry.")] + [
    beat(f"{k}: the entry for link {k} is checked.", k) for k in range(4)] + [beat("4: so it leaves by link 1.")],
    "quick")
check(f"steps: a step number written before a sentence is never read aloud ({numbered[1].sentence})",
      numbered and not any(b.sentence[0].isdigit() for b in numbered) and numbered[1].sentence.startswith("The entry"))

# ---- final polish: captions, first second, part titles, IP address steps, length
long_caption = ("With the ID the receiver knows which fragments belong together, with the offsets where each piece "
                "goes, and the flag 0 tells it which one is last, giving 3 fragments with offset equal to data byte "
                "position divided by 8.")
pieces = video_tools.caption_pieces(long_caption, 10.0, 20.0)
check(f"captions: a long sentence is cut into pieces of at most 2 lines ({len(pieces)} pieces)",
      len(pieces) >= 2 and all(video_tools.caption_width(p) <= 2 * video_tools.CAPTION_LINE for p, _, _ in pieces)
      and " ".join(p for p, _, _ in pieces) == long_caption)
check("captions: the pieces share the sentence's time, in order",
      pieces[0][1] == 10.0 and abs(pieces[-1][2] - 20.0) < 1e-6 and all(a[2] <= b[1] + 1e-6 for a, b in
                                                                       zip(pieces, pieces[1:])))
check("captions: a cut comes after a comma where one is near", pieces[0][0].endswith(","))
check("captions: a short sentence stays one caption", video_tools.caption_pieces("Short one.", 0, 2) == [("Short one.", 0, 2)])
cap_dir = pathlib.Path(tempfile.mkdtemp())
video_tools._write_srt([[(long_caption, 0.0, 6.0)]], [0.0], cap_dir)
check("captions: the written captions are the 2-line pieces",
      (cap_dir / "captions.srt").read_text(encoding="utf-8").count(" --> ") == len(pieces))
check("sentences: a long one is cut in two where it reads well", video_beats.split_long(
    "The router compares the destination address with every entry in its table, and it picks the entry whose "
    "prefix is the longest of all matches.") == ["The router compares the destination address with every entry in "
                                                 "its table.", "It picks the entry whose prefix is the longest of "
                                                                "all matches."])
check("sentences: ', which' becomes a new sentence starting 'This'", video_beats.split_long(
    "The NAT router replaces the source address and port with its own public address and a new port, which lets "
    "many hosts share one address.")[1] == "This lets many hosts share one address.")
check("sentences: a list 'A, B, and C' is never cut there", len(video_beats.split_long(
    "It needs an address, a mask, and a router before it can send anything to the rest of the world outside.")) == 1)
check("sentences: a short one is left alone", video_beats.split_long("Routers forward packets.") ==
      ["Routers forward packets."])
long_beats = [beat("A router picks the most specific entry for an address and then it sends the packet on to the "
                   "next router along the path to its destination host.")]
check("sentences: a sentence over 20 words is sent back to be split",
      "at most 20" in video_beats.thin(lpm_s, long_beats + [beat("Short.", k) for k in range(5)], "quick"))
cut = video_beats.clean_beats(lpm_s, [beat("Routers pick the most specific entry.")] + [
    beat(f"The entry for link {k} is checked against the address, and the router keeps it when the first bits "
         f"are the same as the address bits.", k) for k in range(4)] + [beat("So it leaves by link 1.", 4)], "quick")
check("sentences: a long sentence becomes two beats, the step on the first",
      cut and len(cut) > 6 and all(len(b.sentence.split()) <= 22 for b in cut)
      and [b.step for b in cut].count(0) == 1)
intro3 = [beat("Routers pick the most specific entry."), beat("A prefix names a group of addresses."),
          beat("Several entries can match.")] + [beat(f"Entry {k} is checked.", k) for k in range(5)]
check("first second: at Quick a built picture gets one sentence before its steps (it waits empty meanwhile)",
      "before the first step" in video_beats.thin(lpm_s, intro3, "quick")
      and video_beats.before_steps(video_beats.clean_beats(lpm_s, intro3, "quick")) == 1)
check("first second: the prompt says so at Quick", "at most\n  ONE short sentence before step 0" in
      video_beats.beats_prompt("t", [lpm_s], "quick") and "ONE short sentence before step 0" not in
      video_beats.beats_prompt("t", [lpm_s], "detailed"))
frag_v = visual_kit.build("ip_fragmentation", [])
with visual_kit.bare():
    th0 = visual_kit.bare_theme()
    img0, d0 = visual_kit.canvas(frag_v["title"], th0)
    frag_v["draw"](d0, th0, -1)
check("first second: the fragment bars' places are drawn before their rows",
      len(set(img0.crop((200, 470, 1100, 510)).getdata())) > 1)
ip_v = visual_kit.build("ip_address", [])
check("IP address: six steps lit in turn, the whole picture from the start",
      ip_v["steps"] == 6 and ip_v.get("lit_steps") and "broadcast" in ip_v["step_texts"][4])
visual_kit._PARTS[0] = {}
with visual_kit.bare():
    img1, d1 = visual_kit.canvas(ip_v["title"], th0)
    ip_v["draw"](d1, th0, -1)
got_parts = dict(visual_kit._PARTS[0]); visual_kit._PARTS[0] = None
check(f"IP address: its parts can be pointed at ({sorted(got_parts)})", set(got_parts) == {
    "network bits", "host bits", "mask", "network address", "broadcast address", "host range"})
ip_s = scene(title="IP addressing", diagram_type="explainer", explainer_kind="ip_address")
check("IP address: built step by step at Quick too", video_beats.built_in_video(ip_s, "quick") == "anim_explainer")
part3 = {"part": 3, "sections": [{"title": "Switching fabrics"}, {"title": "Buffer management and packet scheduling"}]}
check("part titles: Gemini's 'Part N: ...' is kept", video_tools.part_title(part3, "Part 3: switching and scheduling")
      == "Part 3: Switching and scheduling")
check(f"part titles: else made from the part's topics ({video_tools.part_title(part3, 'Network Layer Data Plane')})",
      video_tools.part_title(part3, "Network Layer Data Plane") == "Part 3: Switching fabrics and packet scheduling")
import inspect  # noqa: E402
check("part titles: the chapter prompt asks for it",
      'Its title is "Part' in inspect.getsource(video_tools.write_chapter_storyboard))
big = [scene(title="intro")] + [scene(title=f"t{k}", diagram_type="packet_header",
                                      header_fields=list(video_check.STANDARD_HEADERS["IPv4"])) for k in range(6)] + \
      [scene(title="summary")]
fit = video_tools.part_budget(big, "quick", 110, lambda k: "")
check(f"length: a part's middle scenes share one budget ({sum(fit.values())} words)",
      set(fit) == set(range(1, 7)) and sum(fit.values()) <= max(video_tools.PART_WORDS + 6, sum(
          15 + 7 * len(video_beats.shown_parts(big[k])) + 8 for k in fit)))
mixed = [scene(title="intro")] + [scene(title=f"t{k}", bullets=["a", "b", "c"]) for k in range(5)] + [big[1]] + \
        [scene(title="summary")]
fit2 = video_tools.part_budget(mixed, "quick", 110, lambda k: "")
check(f"length: a usual part fits about 5 minutes ({sum(fit2.values())} words)",
      sum(fit2.values()) <= video_tools.PART_WORDS + 6 and fit2[6] > fit2[1])
check("length: never below a short sentence for each part",
      all(v >= 15 + 7 * len(video_beats.shown_parts(big[k])) for k, v in fit.items()))
check("length: a fitted budget is never raised again for the picture's parts",
      video_beats.room_for(big[1], fit[1]) == fit[1])
small = [scene(title="intro"), scene(title="a"), scene(title="summary")]
check("length: a short part keeps its scenes' own room", video_tools.part_budget(small, "quick", 110,
                                                                                 lambda k: "")[1] == 110)
merged = video_tools._overlay_items(
    scene(title="h", diagram_type="packet_header", header_fields=list(video_check.STANDARD_HEADERS["IPv4"])).model_copy(
        update={"beats": [beat("The version field says which IP is used.", -1, point_at="Version"),
                          beat("It is 4 here.", -1, point_at="Version")]}),
    [("a", 0.0, 2.0), ("b", 2.0, 3.0)], [], 4.0)
check("sentences: a sentence cut in two keeps one box on its part", len([i for i in merged if i["kind"] == "emphasis"])
      == 1)

ip_anim = ip_s.model_copy(update={"diagram_type": "anim_explainer"})
ip_info = video_beats.scene_steps(ip_anim, "quick")
check("IP address: at Quick each of its 6 lit parts is its own step (no extra result step)",
      len(ip_info["steps"]) == 6 and ip_info["frames"] == [0, 1, 2, 3, 4, 5])
twice = video_beats.clean_beats(ip_anim, [beat("An address has two parts.")] + [
    beat(f"Part {k} is lit now.", k) for k in range(3)] + [beat("Part 2 goes on here.", 2)] + [
    beat(f"Part {k} is lit now.", k) for k in range(3, 6)], "quick")
check("steps: a step number given twice in a row is taken as that step going on, not thrown away",
      twice is not None and [b.step for b in twice].count(2) == 1 and len(twice) == 8)

check("scenes: the number in the student's words wins ('an 8-scene video', '7 scenes')",
      video_tools.asked_scenes("Make an 8-scene video comparing ciphers") == 8
      and video_tools.asked_scenes("Make a 7-scene video. Multiply {57}") == 7
      and video_tools.asked_scenes("a video in six scenes") == 6 and video_tools.asked_scenes("explain RSA") == 0)

print("\nproblems: " + (", ".join(problems) if problems else "none"))
sys.exit(1 if problems else 0)
