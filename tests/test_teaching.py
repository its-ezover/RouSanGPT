"""Checks of how the app teaches: the quick check that ends a chat explanation, pauses that
fall where a student needs them, a comparison before a hard new term, and no wrong number in
a video.

    python tests/test_teaching.py

No Gemini and no internet: the AI answers are fakes. Exit code 0 means every check passed.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-teaching-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

import agent  # noqa: E402
import lesson_plans  # noqa: E402
import plan_router  # noqa: E402
import teaching_style  # noqa: E402
import video_beats  # noqa: E402
import video_rules  # noqa: E402
import video_tools  # noqa: E402

failed = 0


def check(name, ok):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name)
    failed += 0 if ok else 1


# ---- pauses ----
pause = video_beats.thinking_pause
for sentence in ("DNS queries and replies travel over UDP, to port 53.", "The network has 2 routers and a switch.",
                 "This means the packet is dropped.", "udt send is called by rdt to push a packet across.",
                 "The router forwards the message.", "A subnet is like a street with its own name."):
    check(f"no pause: {sentence}", pause(sentence) == 0.0)
for sentence in ("HTTP is the protocol that moves pages between browsers and servers.",
                 "A subnet is a set of device interfaces with the same subnet part in their IP addresses.",
                 "An interface is the connection between a host or router and a physical link.",
                 "TTL stands for time to live."):
    check(f"a definition pauses: {sentence}", pause(sentence) == video_rules.PAUSE_TERM)
check("a question pauses", pause("Why does TCP need a third segment?") == video_rules.PAUSE_THINK)
check("maths still pauses", pause("2 to the power 9, minus 2, leaves 510.") == video_rules.PAUSE_MATH)
check("the operation AND still pauses", pause("1 AND 0 gives a 0 bit.") == video_rules.PAUSE_MATH)

# ---- the quick check: chat only, not while a quiz is open, not for a video ----
prompts = []


def ask(question, quiz=None):
    session = agent.Session(state={"quiz": quiz} if quiz else None)
    session._answer = lambda prompt, backend, slides=(): (prompts.append(prompt), ("Fine.", [], [], "local: fake"))[1]
    prompts.clear()
    session.ask(question, backend="local")
    return agent.QUICK_CHECK_NOTE in prompts[0]


QUIZ = {"questions": [{"type": "multiple_choice", "question": "Which layer?", "packet_capture": "",
                       "options": ["A1", "B1", "C1", "D1"], "correct_answer": "A1", "explanation": "x"}], "answered": {}}
check("an explanation gets a quick check", ask("explain subnetting"))
check("a comparison question gets one too", ask("what is the difference between TCP and UDP?"))
check("not while a quiz question is open", not ask("explain subnetting", QUIZ))
check("not for a video request", not ask("make a video that explains subnetting"))
check("not for thanks", not ask("thanks a lot"))
check("the video prompts never have it", "check question" not in teaching_style.BEGINNER.lower())

# ---- a comparison before the hard term, all the way to the spoken sentences ----
video_tools._ask_json = lambda *a, **k: None               # (no AI: the written words must still be said)
COMPARISONS = {"dns": "contacts on your phone", "ip_subnetting": "like a street", "rsa": "open padlock",
               "tcp_3_way_handshake": "like a phone call", "web_caching": "shop near your home"}
for name, words in COMPARISONS.items():
    plan = plan_router.concrete(lesson_plans.load(lesson_plans.PLANS_DIR / f"{name}.json"))
    board = lesson_plans.write_board(plan, plan.topic, "", "normal")
    board = board.model_copy(update={"lesson_plan": lesson_plans.remember(plan)})
    board = video_tools.add_beats(plan.topic, video_tools.built_step_by_step(board))
    said = [b.sentence for s in board.scenes for b in s.beats]
    check(f"{name}: its comparison is spoken once", sum(words in x for x in said) == 1)
    found = video_rules.check_video(board, plan, "", plan.topic)
    check(f"{name}: the video check accepts it", not [f for f in found if "analog" in f[1] or f[1] == "plan"])
    same, left = video_tools.without_wrong_numbers(board, plan, "", plan.topic)
    check(f"{name}: reviewed words are never changed", same.scenes == board.scenes and not left)
    if plan.scenes[0].points or plan.scenes[1].points:
        beat = next(b for s in board.scenes for b in s.beats if words in b.sentence)
        check(f"{name}: nothing is pointed at during the comparison", not beat.point_at)

# ---- a wrong number never reaches a video ----
BLANK = dict(video_tools._BLANK_SCENE)


def beat(sentence, step=-1):
    return video_tools.Beat(sentence=sentence, step=step, mood="calm", point_at="", on_word="", effect="")


def scene(title, bullets, beats):
    return video_tools.Scene.model_validate({**BLANK, "title": title, "bullets": bullets, "diagram_type": "none",
                                             "narration": " ".join(b.sentence for b in beats),
                                             "beats": [b.model_dump() for b in beats]})


REQUEST = "the page takes 3208 milliseconds"
good = beat("The page takes 3208 milliseconds.")
board = video_tools.Storyboard(video_title="Download time", scenes=[scene("Times", [], [good]), scene(
    "Summary", ["Serial downloads add up"], [beat("Serial downloads take 3000 milliseconds.", 0), good,
                                              beat("That is 3000 milliseconds in all.")])],
    predict_question="How long does it take?", predict_answer="It takes 3000 milliseconds.", predict_before=2)
fixed, left = video_tools.without_wrong_numbers(board, None, REQUEST, "download time")
said = " ".join(b.sentence for s in fixed.scenes for b in s.beats)
check("the wrong number is gone", "3000" not in said and "3000" not in fixed.scenes[1].narration and not left)
check("the right number stays", said.count("3208") == 2)
check("the step keeps a sentence", [b.step for b in fixed.scenes[1].beats][0] == 0)
check("a Predict card with a wrong number is left out", fixed.predict_question == "" and fixed.predict_before == 0)
check("the voice text matches the sentences", all(s.narration == " ".join(b.sentence for b in s.beats)
                                                  for s in fixed.scenes))
sums = video_tools.Storyboard(video_title="Hosts", scenes=[scene("Hosts", [], [
    beat("With 9 host bits there are 2 to the power 9, which is 512 addresses."), beat("Minus 2, that leaves 510 hosts."),
    beat("That makes 777 hosts.")])])
kept = " ".join(b.sentence for b in video_tools.without_wrong_numbers(sums, None, "", "hosts")[0].scenes[0].beats)
check("arithmetic that works out is kept", "512" in kept and "510" in kept)
check("arithmetic that does not is left out", "777" not in kept)
only = video_tools.Storyboard(video_title="Download time", scenes=[scene("Times", [], [beat("It takes 3000 ms.")])])
check("a scene that cannot be repaired is reported", video_tools.without_wrong_numbers(only, None, REQUEST)[1] == ["3000"])
rendered = []
video_tools._render = lambda *a, **k: rendered.append(1) or {}
result = video_tools._make_from_board("download time", only, prepared=only)
check("and no video is made of it", "3000" in result.get("error", "") and not rendered)

sys.exit(1 if failed else 0)
