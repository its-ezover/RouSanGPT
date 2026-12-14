"""Checks of the lecture slide and fact fixes (from the "Understanding Web Caching"
video): a slide's text lines, its numbers, the camera that zooms in on each line, boxes
only around lines (no arrows), the intro, the summary, no sentence said twice, the web
caching facts worked out by code, and the known caching mistakes.

    python tests/test_slide_videos.py

No Gemini and no internet. Exit code 0 means every check passed.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-slides-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

import course_facts  # noqa: E402
import fact_check  # noqa: E402
import slide_lines  # noqa: E402
import video_beats  # noqa: E402
import video_tools  # noqa: E402

failed = 0


def check(name, ok):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name)
    failed += 0 if ok else 1


def B(sentence, step=-1, point_at=""):
    return video_tools.Beat(sentence=sentence, step=step, mood="calm", point_at=point_at, on_word="", effect="")


def scene(**kw):
    base = dict(title="t", bullets=[], narration="", diagram_type="none", explainer_kind="", explainer_inputs=[],
                sequence_participants=[], sequence_messages=[], header_fields=[], topology_dot="", flow_nodes=[],
                flow_packets=0, window_total=0, window_size=0, graph_edges=[], graph_source="", slide_file="",
                slide_number=0, slide_zoom=[])
    base.update(kw)
    return video_tools.Scene(**base)


# ---------- a slide's lines ----------
def chars(text, x, y, h=20, w=10):
    return [(ch, (x + k * w, y, x + (k + 1) * w, y + h)) for k, ch in enumerate(text)]


rows = slide_lines._rows(chars("", 10, 100) + chars("a=avg request rate from", 60, 100)
                         + chars("browsers to origin", 60, 124)
                         + chars("", 10, 160) + chars("access link rate", 60, 160)
                         + chars("assumptions:", 10, 40, h=30) + chars("avg size", 10, 74))
texts = [t for t, _, _ in rows]
check("lines: a wrapped bullet is one line", "a=avg request rate from browsers to origin" in texts)
check("lines: the next bullet is its own line", "access link rate" in texts)
check("lines: a heading is not joined to the row under it", "assumptions:" in texts)
check("lines: bullet signs are left out", not any("" in t for t in texts))
joined = [t for t, _, _ in slide_lines._rows(chars("utilization=1.50/1.54=", 10, 10) + chars("97.4%", 240, 10))]
check("lines: a coloured end of a row joins its row", len(joined) == 1 and joined[0].endswith("97.4%"))
check("lines: two copies on top of each other keep one",
      len(slide_lines._no_overlaps([{"text": "a b", "box": [0.1, 0.1, 0.5, 0.2]},
                                    {"text": "a", "box": [0.12, 0.11, 0.4, 0.19]}])) == 1)

# ---------- its numbers ----------
shown = slide_lines.numbers_in("access link utilization=1.50/1.54= 97.4% | L=100K bits | 15/sec | utilization = .58")
check("numbers: read from the slide", {1.5, 1.54, 97.4, 100.0, 15.0, 0.58} <= set(shown))
check("numbers: 97.4% may be said rounded, as 97 percent or 0.97",
      slide_lines.unsupported("It's 97 percent, or 0.97.", shown) == [])
check("numbers: .58 may be said as 58 percent", slide_lines.unsupported("Only 58 percent is used.", shown) == [])
check("numbers: 100 percent utilization is not on this slide... but 100K is, so 100 passes",
      slide_lines.unsupported("The link is 100 percent full.", shown) == [])
check("numbers: a number the slide does not show is caught",
      slide_lines.unsupported("The delay is 3.7 seconds.", shown) == ["3.7"])
check("numbers: small counts are always fine", slide_lines.unsupported("There are 2 paths and 3 steps.", shown) == [])

for said, want in [("Multiplying them gives 1.50 Mbps in line 12.", "Multiplying them gives 1.50 Mbps."),
                   ("Look at line 5, where the hit rate is 0.4.", "Look here, where the hit rate is 0.4."),
                   ("The data rate (line 12) is 1.50 Mbps.", "The data rate is 1.50 Mbps."),
                   ("A line 2 meters long.", "A line 2 meters long.")]:
    check(f"line numbers are never said: {said}", video_beats.unlined(said) == want)

# ---------- the camera: only the card zooms ----------
card = (80, 132, 1037, 600)
box = (300.0, 400.0, 700.0, 412.0)                 # a line of a slide whose rows are 12 px tall
cam = video_tools.line_camera(box, 12.0, card)
shown_box = video_tools._zoom_box(box, cam)
height = 12.0 * cam[2]
check("camera: the line's text is 18 to 28 px when zoomed in", 18 <= height <= 28)
check("camera: the whole line and a 40 px margin are inside the card",
      shown_box[0] >= card[0] + 39 and shown_box[2] <= card[2] - 39 and shown_box[1] >= card[1] and
      shown_box[3] <= card[3])
check("camera: the view never leaves the card (title, captions and mascot stay)",
      cam[0] >= card[0] and cam[1] >= card[1] and cam[0] + (card[2] - card[0]) / cam[2] <= card[2] + 1e-6 and
      cam[1] + (card[3] - card[1]) / cam[2] <= card[3] + 1e-6)
big = video_tools.line_camera((100.0, 300.0, 400.0, 340.0), 40.0, card)
check("camera: text already big is not zoomed in further", big == video_tools.card_out(card))
wide = video_tools.line_camera((90.0, 300.0, 1030.0, 312.0), 12.0, card)
check("camera: a line as wide as the card is not zoomed in (it would be cut)", wide == video_tools.card_out(card))
times = [("a", 0.0, 2.0), ("b", 3.0, 5.0), ("c", 6.0, 8.0)]
moving = video_tools.slide_camera([B("a"), B("b", point_at="line 1"), B("c", point_at="line 2")], times,
                                  {"line 1": (200, 200, 500, 215), "line 2": (200, 400, 500, 415)},
                                  {"line 1": 15, "line 2": 15}, 9.0, card)
camera, arrival, out_at = moving
check("camera: starts on the whole card", camera(0.0) == video_tools.card_out(card))
check("camera: is on the line when its sentence has started",
      camera(3.2)[2] > 1.2 and arrival(3.2) <= 3.0 + video_tools.CAMERA_MOVE * 0.5)
check("camera: zooms back out at the end", camera(8.95) == video_tools.card_out(card))
check("camera: moves smoothly (no jump between frames)",
      all(abs(camera(t / 30)[2] - camera((t + 1) / 30)[2]) < 0.15 for t in range(0, 270)))
check("camera: never leaves the card while it moves",
      all(camera(t / 30)[0] >= card[0] - 1e-6 and camera(t / 30)[1] >= card[1] - 1e-6 for t in range(0, 270)))
check("camera: none when no sentence names a line",
      video_tools.slide_camera([B("a")], times[:1], {}, {}, 3.0, card) is None)

lecture = scene(title="Caching", diagram_type="course_slide", slide_file="x.pptx", slide_number=3, beats=[
    B("Look here, at the access link.", point_at="picture"), B("Look at this line.", point_at="line 2")])
items = video_tools._overlay_items(lecture, [("a", 0, 2, ), ("b", 3, 5)], [], 6.0)
check("slide: no arrow, and nothing around the whole slide",
      all(i["kind"] == "emphasis" and i["target"].startswith("line ") for i in items) and len(items) == 1)
check("slide: the line gets a box", items[0]["effect"] == "box")

# ---------- intro, summary, said once ----------
intro = video_beats.short_intro([B("Have you ever wondered why some pages load instantly?"),
                                 B("Caching keeps copies close.", 0), B("A proxy is a server to your browser.", 0),
                                 B("It keeps copies on its own disk.", 1), B("More about it.")],
                                ["Proxy acts as client and server", "Keeps copies on disk"])
check("intro: one opening question, then one sentence a bullet",
      [b.sentence for b in intro] == ["Have you ever wondered why some pages load instantly?",
                                      "Caching keeps copies close.", "It keeps copies on its own disk."])
summary = video_beats.short_summary(
    [B("To wrap things up, caching helps."), B("Proxies keep copies.", 0), B("They keep popular files near you."),
     B("Hits cut traffic.", 1), B("Fewer packets cross the link."), B("Caches are cheap.", 2),
     B("They help busy websites."), B("Now you know why caching matters for every user.")],
    ["Proxies keep copies", "Hits cut traffic", "Caches are cheap"])
check("summary: a sentence a bullet and one closing sentence (never closing filler like 'Now you know why...')",
      [b.sentence for b in summary] == ["Proxies keep copies.", "Hits cut traffic.", "Caches are cheap.",
                                        "They help busy websites."])
later = video_beats.not_said_before(
    [B("Have you ever wondered why some sites load instantly while others crawl?"),
     B("Web caching stores popular content closer to you for faster access."), B("The cache sits near the user.", 0)],
    ["Have you ever wondered why some websites load instantly while others take long?",
     "Web caching stores popular content closer to you for much faster access."])
check("said once: a later scene never asks the opening question again or repeats a sentence",
      [b.sentence for b in later] == ["The cache sits near the user."])

# ---------- facts from code, and known mistakes ----------
facts = course_facts.facts_for("Understanding Web Caching")
check("facts: utilization without a cache is 0.97 (97%)", "0.97 (97%" in facts["access link utilization without cache"])
check("facts: the access delay grows to minutes", "minutes" in facts["access delay without cache"])
check("facts: the 154 Mbps link gives about 2 seconds", "about 2 seconds" in facts["total delay with a 154 Mbps link"])
check("facts: with a cache 0.9 Mbps, 0.58, about 1.2 s",
      "0.9 Mbps" in facts["access link traffic with cache"] and "0.58" in facts["access link utilization with cache"]
      and "about 1.2 s" in facts["total delay with cache"])
check("facts: none for another topic", course_facts.facts_for("RSA encryption") == {})
check("facts: they go into the script rules", "0.97 (97%" in video_tools._script_rules("web caching"))
for wrong in ["This creates a bottleneck where utilization hits 100 percent.",
              "The 1.50 megabits demand fills the link entirely.",
              "Even after upgrading to 154 Mbps, wait times do not improve."]:
    check(f"mistake caught: {wrong}", bool(fact_check.mistakes(wrong)))
for right in ["The utilization is 0.97, so the delay grows to minutes.",
              "Upgrading to 154 Mbps cuts the delay to about 2 seconds, but it is expensive."]:
    check(f"right fact passes: {right}", not fact_check.mistakes(right))

# ---------- never how the video is made ----------
for bad in ["The rate is 15 per second in line 9.", "Look at the highlighted box.", "We are zooming in on the delay.",
            "Row 3 has the answer."]:
    check(f"internal words caught: {bad}", bool(video_beats.internal_talk(bad)))
check("internal words: 'this line shows' is about the slide", bool(video_beats.internal_talk("This line shows the load.")))
check("reading the picture: 'A box is something done' is caught", video_beats.is_reading("A box is something done."))
check("mistake caught: the access link's traffic is not its 1.54 Mbps capacity",
      bool(fact_check.mistakes("The data rate over the access link is 1.54 Mbps.")))
import video_check  # noqa: E402
last_flow = video_tools.Storyboard(video_title="v", scenes=[scene(title="a"), scene(title="b"),
                                                            scene(title="c", diagram_type="flowchart")])
check("summary: a video whose last scene is a picture is sent back",
      any("SUMMARY" in why for i, _, why in video_check.check_storyboard(last_flow, "web caching") if i == 3))
check("internal words: a line of text is fine", not video_beats.internal_talk("A line of people waits at a router."))

# ---------- a worked example ends with what it means ----------
check("meaning: 'So ...' ends it", video_beats.ends_with_meaning([B("0.6 x 2.01 is 1.2."),
                                                                  B("So the cache is faster and cheaper.")]))
check("meaning: a plain result does not", not video_beats.ends_with_meaning([B("The delay is 1.2 seconds.")]))

# ---------- key facts must be SAID ----------
def middle_scene(title, narration):
    return scene(title=title, narration=narration, diagram_type="none", bullets=[])


scenes = [middle_scene("What is a web cache", "Why are pages slow?"),
          middle_scene("The problem without a cache", "Browsers send 15 requests a second."),
          middle_scene("A faster 154 Mbps link", "A 154 Mbps link helps."),
          middle_scene("Installing a local cache", "The hit rate is 0.4."),
          middle_scene("Summary", "Caches help.")]
missing = course_facts.missing_facts("explain web caching", scenes)
check("key facts: the missing ones are found, each in its own scene",
      len(missing) == 8 and dict((f["name"], k) for f, k in missing)["the utilization without a cache (97%)"] == 1
      and dict((f["name"], k) for f, k in missing)["the cache: total delay about 1.2 s"] == 3)
real_ask = video_tools._ask_json
video_tools._ask_json = lambda *a, **k: None          # Gemini cannot add them: the app puts them in
for k in (1, 2, 3):
    beats = [B(s) for s in video_beats.split_sentences(scenes[k].narration)]
    beats = video_tools.required_beats("explain web caching", scenes, k, beats)
    scenes[k] = scenes[k].model_copy(update={"beats": beats, "narration": " ".join(b.sentence for b in beats)})
video_tools._ask_json = real_ask
check("key facts: all said after the check", course_facts.missing_facts("explain web caching", scenes) == [])
problem = scenes[1].narration
check("key facts: the problem scene says 1.50 Mbps, 97 percent and minutes, in that order",
      problem.index("1.50 Mbps") < problem.index("97 percent") < problem.index("minutes"))
check("key facts: the cache scene ends with the 'cheaper and faster' meaning",
      scenes[3].beats[-1].sentence.startswith("So the cache is faster") and "cheaper" in scenes[3].beats[-1].sentence)
check("key facts: the faster link says about 2 seconds and expensive",
      "about 2 seconds" in scenes[2].narration and "expensive" in scenes[2].narration)
check("key facts: none for another topic", course_facts.missing_facts("RSA", scenes) == [])

# ---------- the prediction before the result ----------
board = video_tools.Storyboard(video_title="Web caching", scenes=[    # the middle scenes are pictures, as in a video
    s.model_copy(update={"diagram_type": "explainer"}) if 0 < k < len(scenes) - 1 else s for k, s in enumerate(scenes)])
predicted = video_tools.with_prediction("explain web caching", board)
check("prediction: asked before the cache scene",
      predicted.predict_question == "Will the cache be faster or slower than the 154 Mbps link?"
      and predicted.predict_before == 4)
check("prediction: the card goes in the video", video_tools._extras(predicted)["predict"][2] == 4)
check("prediction: never before a scene without a picture (the card shows the scene's picture)",
      video_tools.course_facts.prediction("explain web caching", scenes) is None)
_saved_lines_fn = video_tools.slide_lines.lines
video_tools.slide_lines.lines = lambda name, number, read_pictures=False: [
    {"text": "DHCP: more than IP"}, {"text": "DHCP can return more than just allocated IP addresses"},
    {"text": "Subnet Mask . . . : 255.255.255.0"}, {"text": "Default Gateway . . : 192.168.1.1"},
    {"text": "IPv4 Address . . . : 192.168.1.27"}]
check("slides: no match when the slide's title shares no word with the scene",
      video_tools.slide_match(scene(title="Subnet Calculation Example",
                                    narration="The mask 255.255.255.0 and gateway 192.168.1.1 for 192.168.1.27."),
                              "c4.pptx", 56) == 0.0)
video_tools.slide_lines.lines = _saved_lines_fn

# ---------- the same idea twice in a scene ----------
said = ["Adding the 2 second RTT gives about 2 seconds of total delay.",
        "Faster links cut total delay to 2 seconds by removing queue wait times.",
        "That faster link solves the delay problem, turning minutes into 2 seconds.",
        "Upgrading to a 154 Mbps link is expensive, so campuses want a cheaper fix.",
        "Suppose the cache hit rate is 0.4.", "That means 40 percent of requests finish at the cache."]
check("repeats: the same claim with the same numbers is said once",
      video_beats.once_each(said) == [said[0], said[3], said[4], said[5]])
check("repeats: a step's own sentence is never left out",
      len(video_beats.ideas_once([B(said[0], 0), B(said[1], 1)])) == 2)
twice = ["The total delay drops to about 2 seconds total.",
         "A 154 Mbps link cuts the total delay to about 2 seconds, but it is expensive."]
check("repeats: a short claim said again with more is said once, with the key fact kept",
      video_beats.once_each(twice) == [twice[1]])
answers = ["If the object has not changed, the server answers with 304 Not Modified.",
           "If the object changed, the server replies with 200 OK and sends the new data."]
check("repeats: two answers with other numbers (304, 200 OK) are both kept",
      video_beats.once_each(answers) == answers)

# ---------- the part being talked about is lit ----------
net = scene(diagram_type="topology", topology_dot='graph { B [label="Browsers: 15 req/s"]; L [label="1.54 Mbps Link: 97% used"]; '
                                                  'B -- L; }')
check("lit part: '97 percent' lights the link that shows 97%",
      video_beats.part_said(net, "That is 97 percent utilization.") == "1.54 Mbps Link: 97% used")
lit = video_beats.parts_said(net, [B("Browsers send 15 requests a second."), B("Nothing to light here.")])
check("lit part: set on the sentence, none when no number matches",
      lit[0].point_at == "Browsers: 15 req/s, 100K bits".split(",")[0] or lit[0].point_at.startswith("Browsers")
      and lit[1].point_at == "")
net_items = video_tools._overlay_items(net.model_copy(update={"beats": [B("Look at the whole picture.", point_at="picture"),
                                                                      B("97 percent.", point_at="1.54 Mbps Link: 97% used")]}),
                                       [("a", 0, 2), ("b", 3, 5)], [], 6.0)
check("network: a box on its part, never an arrow or a box around the whole picture",
      [(i["kind"], i["target"]) for i in net_items] == [("emphasis", "1.54 Mbps Link: 97% used")])

# ---------- an IP address on the picture: read out, and its part is lit ----------
ipnet = scene(diagram_type="topology", topology_dot='graph { H [label="Host 223.1.1.1"]; R [label="Router 223.1.1.4"]; '
                                                    'N [label="Subnet 223.1.3.0/24"]; H -- R; R -- N; }')
said, part = video_beats.this_address(ipnet, "The host has the IP address 223.1.1.1 on its interface.")
check("ip: the address is read, never replaced by 'this IP'",
      said == "The host has the IP address 223.1.1.1 on its interface.")
check("ip: the part that shows it is lit", part == "Host 223.1.1.1")
said, part = video_beats.this_address(ipnet, "Packets go from 223.1.1.1 to 223.1.1.4.")
check("ip: two addresses are both said, the first one lit", part == "Host 223.1.1.1")
said, part = video_beats.this_address(ipnet, "Another host uses 10.0.0.7 at home.")
check("ip: an address not on the picture is said, nothing lit", part == "")
lit = video_beats.parts_said(ipnet, [B("Look at the router address 223.1.1.4 now.")])
check("ip: set on the beat (its part lit, the sentence kept)",
      lit[0].sentence == "Look at the router address 223.1.1.4 now." and lit[0].point_at == "Router 223.1.1.4")
lit = video_beats.parts_said(ipnet, [B("Organization 1 gets this block.", point_at="Subnet 223.1.3.0/24")])
check("values: 'this block' on a lit line with an address says the address",
      lit[0].sentence == "Organization 1 gets the block 223.1.3.0/24.")
lit = video_beats.parts_said(ipnet, [B("This address belongs to the host.", point_at="Host 223.1.1.1")])
check("values: at the start, with a capital", lit[0].sentence == "The address 223.1.1.1 belongs to the host.")
check("values: a sentence with the value is not vague",
      not video_beats.vague_value("Organization 1 gets 200.23.18.0/23.", "Organization 1 200.23.18.0/23"))
check("values: a lit line without numbers is not asked for values",
      not video_beats.vague_value("This block is ours.", "Organizations"))
check("ip: a bullet slide is left alone",
      video_beats.parts_said(scene(), [B("Use 223.1.1.1.")])[0].sentence == "Use 223.1.1.1.")

# ---------- a drawn network fills the card ----------
import diagram_tools  # noqa: E402
diagram_tools._open_image = lambda path: None
chain = scene(title="The Access Link Bottleneck", diagram_type="topology",
              topology_dot='graph { rankdir=LR; Browsers [label="Browsers: 15 req/s, 100K bits"]; '
                           'LAN [label="1 Gbps LAN: 0.15% used"]; Router [label="Campus Router"]; '
                           'Link [label="1.54 Mbps Link: 97% used"]; Internet [label="Internet: 2 sec RTT"]; '
                           'Origin [label="Origin Servers"]; Browsers -- LAN -- Router -- Link -- Internet -- Origin; }')
drawn = video_tools.topology_for_card(chain, "chain_test")
if "error" in drawn:
    check(f"network: a long chain is drawn ({drawn['error']})", False)
else:
    scale, use = video_tools.card_fit(drawn["saved_to"], chain.title)
    check(f"network: a long chain fills the card ({use:.0%}) with labels of 18 px or more "
          f"({max(f for f in (18, 22, 26, 30, 34) if f'_{f}.png' in drawn['saved_to']) * video_tools.GRAPHVIZ_PX * scale:.0f})",
          use >= 0.4 and any(f * video_tools.GRAPHVIZ_PX * scale >= 18 for f in (18, 22, 26, 30, 34)
                             if drawn["saved_to"].endswith(f"_{f}.png")))
    check("network: its labels can be pointed at", "1.54 Mbps Link: 97% used" in drawn["anchors"])

# ---------- the zoom never cuts a line ----------
card = (80, 132, 1037, 600)
target = (400.0, 300.0, 600.0, 315.0)
beside = (120.0, 300.0, 380.0, 315.0)                 # a line to its left on the same row
cam = video_tools.line_camera(target, 12.0, card, [beside])
x0, y0, z = cam[:3]
window = (x0, y0, x0 + (card[2] - card[0]) / z, y0 + (card[3] - card[1]) / z)
check("zoom: a line next to the target is never cut (it is taken in whole)", not video_tools._cuts(window, beside))
check("zoom: the target is still zoomed in when it can be", z > 1.0)

# ---------- must-cover sub-topics ----------
cover = [scene(title="Intro", narration="Why are pages slow?"), scene(title="Caches", narration="A cache keeps copies."),
         scene(title="Summary", narration="Caches help.")]
check("must cover: the conditional GET is missing",
      [m["name"] for m in course_facts.missing_topics("web caching", cover)] == ["the conditional GET"])
cover[1] = cover[1].model_copy(update={"narration": "The cache sends a conditional GET with If-Modified-Since. "
                                                    "The server answers 304 Not Modified, or 200 OK with the new object."})
check("must cover: a scene that teaches it is enough", course_facts.missing_topics("web caching", cover) == [])


# ---------- a slow model never holds the script: the next one is asked too ----------
import threading as _th  # noqa: E402
import time as _time  # noqa: E402
from types import SimpleNamespace as _NS  # noqa: E402


class _Tiny(video_tools.BaseModel):
    word: str


_asked, _release = [], _th.Event()


def _generate(model, contents, config=None):
    _asked.append(model)
    if model == "hangs":
        _release.wait(5)
        raise RuntimeError("504 DEADLINE_EXCEEDED")
    if model == "fails":
        raise RuntimeError("503 UNAVAILABLE")
    return _NS(text='{"word": "ready"}')


_saved = (video_tools.client, video_tools.gemini_models.order, video_tools.gemini_models.failed,
          video_tools.HEDGE_AFTER)
video_tools.client = _NS(models=_NS(generate_content=_generate))
video_tools.gemini_models.failed = lambda model, e: None
video_tools.HEDGE_AFTER = 0.3
video_tools.gemini_models.order = lambda light=False: ["hangs", "fails", "works"]
_t = _time.time()
_got = video_tools._ask_gemini_json("hi", _Tiny, "test")
_took = _time.time() - _t
_release.set()
check("slow model: the next ones are asked and the first good answer is used",
      _got is not None and _got.word == "ready" and _asked[:3] == ["hangs", "fails", "works"])
check(f"slow model: no wait for the hanging one ({_took:.1f} s)", _took < 2)
_asked.clear()
video_tools.gemini_models.order = lambda light=False: ["fails", "fails", "fails"]
check("all fail: None, each asked once", video_tools._ask_gemini_json("hi", _Tiny, "test") is None and len(_asked) == 3)
(video_tools.client, video_tools.gemini_models.order, video_tools.gemini_models.failed,
 video_tools.HEDGE_AFTER) = _saved


# ---------- the Predict card never asks about a picture it comes before ----------
for q, bad in [("How many distinct subnets exist within this network diagram?", True),
               ("Look at the slide: which link is busiest?", True),
               ("How many subnets are in this network?", True),
               ("Will the cache be faster or slower than the 154 Mbps link?", False),
               ("How many subnets do 3 routers with 2 hosts each create?", False)]:
    check(f"predict: {'caught' if bad else 'kept'}: {q}", video_tools.needs_picture(q) == bad)

_sub_scenes = [scene(title="Intro"), scene(title="Finding subnets", narration="There are 6 subnets."),
               scene(title="Summary")]
_sub = video_tools.Storyboard(video_title="Understanding IP Subnetting", scenes=_sub_scenes,
                              predict_question="How many distinct subnets exist within this network diagram?",
                              predict_answer="There are 6 subnets.", predict_before=2)
_saved_ask, _saved_worked = video_tools._ask_json, video_tools.video_beats.worked_example
video_tools.video_beats.worked_example = lambda sc: sc.title == "Finding subnets"
_replies = []
video_tools._ask_json = lambda prompt, schema, what, fast=False: _replies.pop(0)
_replies.append(video_tools.Prediction(question="With 3 routers joined in a triangle, how many subnets: 3 or 6?",
                                       answer="6 subnets."))
_fixed = video_tools.with_prediction("subnetting", _sub)
check("predict: a script question about a picture is asked again, standing on its own",
      _fixed.predict_question.startswith("With 3 routers") and _fixed.predict_before == 2)
_replies.append(video_tools.Prediction(question="How many subnets are shown in the figure?", answer="6."))
_none = video_tools.with_prediction("subnetting", _sub)
check("predict: still about a picture: no Predict card", _none.predict_question == "" and _none.predict_before == 0)
video_tools._ask_json, video_tools.video_beats.worked_example = _saved_ask, _saved_worked


# ---------- general rules from "Understanding IP Subnetting" ----------
import course_facts as _cf  # noqa: E402
import video_cards as _vc  # noqa: E402
from PIL import Image as _Img  # noqa: E402

# a question written on the slide is answered while it is lit
_q_scene = scene(diagram_type="course_slide", slide_file="x.pptx", slide_number=64)
_q_lines = ["IP addresses: how to get", "one?", "Q: how does network get subnet part of IP", "addr?",
            "A: gets allocated portion of its provider ISP's address space", "Why 3 bits??", "ISP's block"]
_saved_lines = video_beats.slide_text_lines
video_beats.slide_text_lines = lambda sc: [{"text": t} for t in _q_lines] if sc.diagram_type == "course_slide" else []
check("slide question: only the real call-out ('Why 3 bits??'), not the title or a Q:/A: pair",
      video_beats.slide_questions(_q_scene) == [("line 6", "Why 3 bits??")])
check("slide question: unanswered when no sentence points at it",
      video_beats.unanswered_questions(_q_scene, [B("The ISP owns a big block.")]) == [("line 6", "Why 3 bits??")])
check("slide question: answered while lit",
      not video_beats.unanswered_questions(_q_scene, [B("Why 3 bits?", point_at="line 6"),
                                                      B("Because 3 borrowed bits give 2^3 = 8 organizations.")]))
video_beats.slide_text_lines = _saved_lines

# a topic with calculations gets a worked example with its explainer
check("worked: subnetting is worked out by the ip_address explainer", _cf.worked_kind("IP subnetting") == "ip_address")
check("worked: CRC by crc, Dijkstra by dijkstra_table",
      _cf.worked_kind("CRC error detection") == "crc" and _cf.worked_kind("Dijkstra's algorithm") == "dijkstra_table")
check("worked: no calculation, no explainer", _cf.worked_kind("the history of the internet") == "")
_plain = [scene(title="Intro"), scene(title="What CRC is", narration="CRC finds errors."), scene(title="Summary")]
_need = _cf.missing_topics("CRC error detection", _plain, lambda sc: False)
check("worked: a calculation topic that works out nothing gets a worked example with its explainer",
      any(n.get("picture") == {"kind": "crc", "inputs": []} for n in _need))
check("worked: none when a scene already works something out",
      not _cf.missing_topics("CRC error detection", _plain, lambda sc: sc.title == "What CRC is"))
_ip_needs = _cf.missing_topics("IP subnetting", _plain, lambda sc: False)
check("subnetting: foundations, CIDR, the /23 worked example (with ip_address) and the ISP /20 split",
      [n["name"][:12] for n in _ip_needs] == ["foundations:", "CIDR a.b.c.d", "a worked exa", "finding the ",
                                              "the ISP exam"]
      and _ip_needs[2]["picture"] == {"kind": "ip_address", "inputs": ["200.23.16.42/23"]}
      and _ip_needs[0].get("place") == "start")
_taught = scene(title="A worked example", diagram_type="explainer", explainer_kind="ip_address",
                explainer_inputs=["200.23.16.42/23"],
                narration="The network is 200.23.16.0 and the broadcast is 200.23.17.255. The mask is 255.255.254.0. "
                          "That leaves 2^9 - 2 = 510 usable hosts.")
check("subnetting: the worked example is covered only when drawn with the explainer",
      not any(n["name"].startswith("a worked") for n in _cf.missing_topics("IP subnetting", [_plain[0], _taught,
                                                                                             _plain[2]], lambda sc: True))
      and any(n["name"].startswith("a worked") for n in _cf.missing_topics(
          "IP subnetting", [_plain[0], _taught.model_copy(update={"diagram_type": "none"}), _plain[2]], lambda sc: True)))

# "Pause and think" with numbers, worked out by code
_tq = _cf.think_question("IP subnetting", 0)
check(f"think: a numeric question worked out by code ({_tq[0]} -> {_tq[1][:20]})",
      _tq[0] == "How many usable hosts are in a /26 subnet?" and _tq[1].startswith("62 hosts"))
check("think: never the video's own /23", all("/23" not in _cf.think_question("subnetting", k)[0] for k in range(7)))
check("think: none for a topic without a calculator", _cf.think_question("web caching") is None)

# an idea at most twice in a video, and no closing filler
_said = ["The ISP owns the address block 200.23.16.0/20.", "The ISP holds the address block 200.23.16.0/20.",
         "The ISP owns one big address block, 200.23.16.0/20."]
check("ideas: a third time is too often", video_beats.said_too_often(_said[2], _said[:2]))
check("ideas: a second time is fine", not video_beats.said_too_often(_said[1], _said[:1]))
check("filler: grand closing words are caught", video_beats.is_filler(
    "You now understand how IP organizes communication across the entire globe."))
check("filler: a real fact is not", not video_beats.is_filler("So 3 borrowed bits give 8 organizations."))
_rep = video_tools.Storyboard(video_title="v", scenes=[
    scene(title="a", narration="The ISP owns the address block 200.23.16.0/20. It is split in 8."),
    scene(title="b", narration="The ISP holds the address block 200.23.16.0/20. Each piece is a /23."),
    scene(title="c", narration="The ISP owns one big address block, 200.23.16.0/20. Organization 1 gets "
                               "200.23.18.0/23. You now understand how IP organizes the entire globe."),
    scene(title="Summary", narration="The ISP owns one big address block, 200.23.16.0/20. Subnets split it.")])
_out = video_tools.without_repeats(_rep)
check("ideas: the third scene drops the idea said twice already, and its filler",
      _out.scenes[2].narration == "Organization 1 gets 200.23.18.0/23.")
check("ideas: the summary may recap it", _out.scenes[3].narration.startswith("The ISP owns one big"))

# a sentence about a figure is said where the figure is
_fig = [scene(title="Intro", narration="Subnets matter. There are 3 routers interconnecting 6 subnets."),
        scene(title="Finding subnets", diagram_type="topology",
              topology_dot='graph { A [label="3 routers"]; B [label="6 subnets"]; A -- B; }',
              narration="Count the subnets. So there are 6 of them."),
        scene(title="Summary", narration="Done.")]
check("figure: the sentence about '3 routers ... 6 subnets' belongs to the scene that shows them",
      video_beats.misplaced(_fig) == [("There are 3 routers interconnecting 6 subnets.", 0, 1)])
_moved = video_tools.to_their_pictures(video_tools.Storyboard(video_title="v", scenes=_fig))
check("figure: moved there, before its closing 'So' sentence",
      _moved.scenes[0].narration == "Subnets matter." and
      _moved.scenes[1].narration == "Count the subnets. There are 3 routers interconnecting 6 subnets. "
                                    "So there are 6 of them.")

# the Predict card shows the picture it asks about
_frame = _vc.think_frames("How many subnets are in this network?", "6 subnets.", 2.0, "minimal", "Predict",
                          _Img.new("RGB", (400, 300), (200, 30, 30)))(0.5)
_px = _frame.getpixel(((_vc.PICTURE_BOX[0] + _vc.PICTURE_BOX[2]) // 2, (_vc.PICTURE_BOX[1] + _vc.PICTURE_BOX[3]) // 2))
check("predict card: the scene's picture is on it", _px == (200, 30, 30))
_net = scene(title="Finding subnets", diagram_type="topology", topology_dot="graph { A -- B; }")
_pb = video_tools.Storyboard(video_title="v", scenes=[scene(title="Intro"), _net, scene(title="Summary")],
                             predict_question="How many subnets are in this network?", predict_answer="6.",
                             predict_before=2)
check("predict: a question about the scene's own picture is kept (the card shows it)",
      video_tools.with_prediction("subnetting", _pb).predict_question == "How many subnets are in this network?")

# Full details: no limits, and no prompt asks for anything short
video_tools.full_scale(True)
_txt = video_tools._full_text("You write short educational video scripts. A short summary. Use short sentences.")
check("full: prompts say full-scale, never short", "short" not in _txt.lower() and "full-scale" in _txt
      and "no time limit" in _txt)
video_tools.full_scale(False)
check("full: other videos keep their prompts", video_tools._full_text("a short video") == "a short video")
check("full: no word limit for a scene", video_tools._words("full", None, "full")[1] is None)
check("full: a whole chapter is one video", (video_tools.full_scale(True) or video_tools._sections_most()) > 1000)
video_tools.full_scale(False)
check("full: steps are never grouped", video_beats.DETAILS["full"]["max_steps"] >= 10 ** 6)
check("full: a 'Full details' choice in Settings", "full" in video_tools.settings.VIDEO_DETAILS)

check("footer: a slide's footer is never a part to explain",
      bool(video_beats.FOOTER.match("Network Layer: Data Plane 4-48"))
      and not video_beats.FOOTER.match("Organization 7 200.23.30.0/23"))
_saved_lines = video_beats.slide_text_lines
video_beats.slide_text_lines = lambda sc: [{"text": t} for t in _q_lines] if sc.diagram_type == "course_slide" else []
check("room: a scene whose slide asks a question gets the words to answer it",
      video_beats.room_for(_q_scene, 96) >= 96 + video_beats.QUESTION_WORDS)
video_beats.slide_text_lines = _saved_lines
check("subnetting: the prediction is about the network (3 subnets)",
      _cf.key_facts("IP subnetting")["prediction"]["question"] == "How many subnets does this network have?")

# pacing for a beginner: time to think after the maths, one octet at a time
check("pause: after bits", video_beats.thinking_pause("200 is 128 plus 64 plus 8, so 11001000.") ==
      video_beats.PAUSE_BINARY)
check("pause: after a calculation", video_beats.thinking_pause("2^9 - 2 = 510 usable hosts.") == video_beats.PAUSE_MATH)
check("pause: after what it means", video_beats.thinking_pause("So the cache is cheaper.") == video_beats.PAUSE_MEANING)
check("pause: none after a plain sentence", video_beats.thinking_pause("A host has an interface.") == 0.0)
check("pace: several octets in one sentence are sent back",
      "ONE octet" in video_beats.thin(scene(), [B("The address is 11001000 00010111 00010000 00000000.")]))
check("foundations: the script rules say to teach the basics first",
      "FOUNDATIONS FIRST" in video_tools._script_rules("IP subnetting"))
check("voice: slower than before (-10%)", video_tools.VOICE_RATE == "-10%")

# required scenes are kept as made: their explainer inputs, even when the check renames them
_saved = (video_tools._ask_json, video_tools.check_and_fix, video_tools.course_slides, video_tools._course_excerpts,
          video_tools.REQUEST.get())
video_tools.course_slides = lambda topic, n=8: []
video_tools._course_excerpts = lambda topic: ""
video_tools.REQUEST.set("explain IP subnetting")


def _one_scene(prompt, schema, what, fast=False):
    import re as _re
    about = prompt.split("must cover:", 1)[1][:400]
    text = {"foundations": "An IP address is 32 bits in 4 octets of 8 bits, each 0 to 255. The place values start at "
                           "128. Each interface gets one.",
            "CIDR": "CIDR writes a.b.c.d/x where x is the number of bits in the subnet part. The mask is x ones.",
            "worked": "The network is 200.23.16.0 and the broadcast is 200.23.17.255. The mask is 255.255.254.0. "
                      "So 2^9 - 2 = 510 hosts.",
            "ISP": "The ISP block 200.23.16.0/20 gives Organization 1 200.23.18.0/23 and Organization 7 200.23.30.0/23. "
                   "3 bits give 2^3 = 8 organizations.",
            "subnets of": "Detach each interface: the isolated islands are 3 subnets, 223.1.1.0/24, 223.1.2.0/24 and "
                          "223.1.3.0/24."}
    key = next(k for k in text if _re.search(k, about, _re.I) or (k == "worked" and "worked example" in about))
    return video_tools.OneScene(scene=video_tools.SceneDraft(**{**scene(title=key).model_dump(
        include=set(video_tools.SceneDraft.model_fields)), "narration": text[key], "diagram_type": "course_slide"}))


def _renaming_check(topic, board, on_status=None):     # renames every scene and changes an explainer's inputs
    return board.model_copy(update={"scenes": [s.model_copy(update={"title": s.title + "!", "explainer_inputs":
                                                                     ["192.168.1.0/26"] if s.explainer_inputs else []})
                                               for s in board.scenes]})


video_tools._ask_json, video_tools.check_and_fix = _one_scene, _renaming_check
_five = video_tools.Storyboard(video_title="v", scenes=[scene(title=f"s{k}") for k in range(5)])
_grown = video_tools.with_must_cover("IP subnetting", _five)
_ex = [s for s in _grown.scenes if s.diagram_type == "explainer"]
check("must cover: a video may grow past 8 scenes so every required part has its scene (10 here)",
      len(_grown.scenes) == 10)
check("must cover: the foundations come right after the intro", _grown.scenes[1].title.startswith("foundations"))
check("must cover: the worked example keeps its explainer and its /23 inputs, even after the check",
      len(_ex) == 1 and _ex[0].explainer_kind == "ip_address" and _ex[0].explainer_inputs == ["200.23.16.42/23"])
# a fix that loses what a required scene teaches: the scene comes back as it was made
video_tools._ask_json = _one_scene
video_tools.check_and_fix = lambda topic, board, on_status=None: board.model_copy(update={"scenes": [
    sc.model_copy(update={"narration": "DHCP hands out addresses."}) for sc in board.scenes]})
_back = video_tools.with_must_cover("IP subnetting", _five)
check("must cover: a required scene rewritten away from its subject is put back as made",
      any("200.23.18.0/23" in sc.narration for sc in _back.scenes)
      and any("200.23.17.255" in sc.narration for sc in _back.scenes))
_saved_lines_fn = video_tools.slide_lines.lines
video_tools.slide_lines.lines = lambda name, number, read_pictures=False: [
    {"text": "DHCP: more than IP"}, {"text": "DHCP can return more than just allocated IP addresses"}]
check("must cover: a slide about another subject is not used for it",
      not video_tools.slide_about(scene(diagram_type="course_slide", slide_file="c4", slide_number=56),
                                  {"name": "the ISP example", "said": [r"200\.23\.16\.0/20", r"\b3 bits"]}))
video_tools.slide_lines.lines = lambda name, number, read_pictures=False: [
    {"text": "IP addresses: how to get"}, {"text": "one?"}, {"text": "Why 3 bits??"}, {"text": "ISP's block 200.23.16.0/20"}]
check("must cover: the right slide is used (it shows what the subject must say)",
      video_tools.slide_about(scene(diagram_type="course_slide", slide_file="c4", slide_number=64),
                              {"name": "the ISP example", "said": [r"200\.23\.16\.0/20", r"\b3 bits"]}))
video_tools.slide_lines.lines = _saved_lines_fn
(video_tools._ask_json, video_tools.check_and_fix, video_tools.course_slides, video_tools._course_excerpts) = _saved[:4]
video_tools.REQUEST.set(_saved[4])

# the numeric question never repeats a prefix the video already uses
_used = video_tools.Storyboard(video_title="v", scenes=[scene(narration="A /26 leaves 62 hosts.")],
                               predict_question="How many usable hosts will a /26 leave?")
_tq = video_tools.with_numeric_think("IP subnetting", _used).think_question
check(f"think: not the /26 the video already uses ({_tq})", "/26" not in _tq and _tq.startswith("How many usable"))

# a slide's footer is never read aloud
_saved_lines = video_beats.slide_text_lines
video_beats.slide_text_lines = lambda sc: [{"text": "IP addressing: CIDR"}, {"text": "Network Layer: Data Plane 4-50"}] \
    if sc.diagram_type == "course_slide" else []
_fs = scene(diagram_type="course_slide", slide_file="c4", slide_number=50)
check("footer: 'This topic sits inside Network Layer Data Plane 4-50' is sent back",
      "footer" in video_beats.thin(_fs, [B("This topic sits inside Network Layer Data Plane 4-50.", point_at="line 1")]))
check("footer: a sentence about the network layer itself is fine",
      "footer" not in video_beats.thin(_fs, [B("The network layer forwards each packet hop by hop.", point_at="line 1")]))
video_beats.slide_text_lines = _saved_lines

# a required subject whose slide a scene already shows: that scene teaches it (never the same slide twice)
import video_script  # noqa: E402
_saved = (video_tools._ask_json, video_tools.check_and_fix, video_tools.course_slides, video_tools._course_excerpts,
          video_script.slide_about, video_tools.REQUEST.get())
video_tools.course_slides = lambda topic, n=8: []
video_tools._course_excerpts = lambda topic: ""
video_tools.REQUEST.set("explain IP subnetting")
video_tools._ask_json = _one_scene
video_tools.check_and_fix = lambda topic, board, on_status=None: board
video_script.slide_about = lambda sc, need: sc.slide_number == 64 and "ISP" in need["name"]
_with64 = video_tools.Storyboard(video_title="v", scenes=[scene(title="s0"), scene(title="s1"),
    scene(title="Getting addresses", diagram_type="course_slide", slide_file="c4", slide_number=64), scene(title="s3")])
_g = video_tools.with_must_cover("IP subnetting", _with64)
check("must cover: the ISP example is taught on the scene that already shows slide 64, not added again",
      sum(1 for sc in _g.scenes if sc.slide_number == 64) == 1
      and any(sc.slide_number == 64 and "200.23.18.0/23" in sc.narration for sc in _g.scenes))
(video_tools._ask_json, video_tools.check_and_fix, video_tools.course_slides, video_tools._course_excerpts,
 video_script.slide_about) = _saved[:5]
video_tools.REQUEST.set(_saved[5])

# when every rewrite failed: never a footer read aloud or an empty "Look at host."
_saved_lines = video_beats.slide_text_lines
video_beats.slide_text_lines = lambda sc: [{"text": "IP addressing: CIDR"}, {"text": "Network Layer: Data Plane 4-50"}] \
    if sc.diagram_type == "course_slide" else []
_fs = scene(diagram_type="course_slide", slide_file="c4", slide_number=50)
_left = video_beats.without_empty_talk(_fs, [B("CIDR means Classless InterDomain Routing."), B("Look at host."),
                                             B("Examine part."), B("This falls under Network Layer Data Plane 4-50."),
                                             B("The mask has x ones followed by zeros.")])
check("empty talk: the footer and the label-only pointers are left out",
      [b.sentence for b in _left] == ["CIDR means Classless InterDomain Routing.",
                                      "The mask has x ones followed by zeros."])
video_beats.slide_text_lines = _saved_lines
check("retry: what a required scene still misses is told in words",
      video_tools._readable(r"\b32 bits|\b32-bit") == "32 bits or 32-bit")

# any subject: the basics it builds on are taught first
_saved = (video_tools._ask_json, video_tools.REQUEST.get())
video_tools.REQUEST.set("")
_three = video_tools.Storyboard(video_title="v", scenes=[scene(title="Intro"), scene(title="CRC"), scene(title="Sum")])
video_tools._ask_json = lambda prompt, schema, what, fast=False: video_tools.Foundations(concepts=[
    video_tools.Basic(concept="what a bit is", key_word="bit"),
    video_tools.Basic(concept="binary division", key_word="division"),
    video_tools.Basic(concept="what a transmission error is", key_word="error")])
_fn = video_tools.foundations_needed("CRC error detection", _three)
check("foundations (any subject): a CRC video gets its basics first", _fn and _fn["place"] == "start"
      and "binary division" in _fn["about"])
_taught3 = video_tools.Storyboard(video_title="v", scenes=[scene(title="Intro", narration="A bit is a 0 or a 1."),
                                                             scene(title="CRC"), scene(title="Sum")])
video_tools._ask_json = lambda prompt, schema, what, fast=False: video_tools.Foundations(concepts=[
    video_tools.Basic(concept="what a bit is", key_word="bit")])
check("foundations: none when the opening scenes say them (checked in code)",
      video_tools.foundations_needed("CRC", _taught3) is None)
check("foundations: the AI saying nothing is missing is not trusted: the code looks for the key words",
      video_tools.foundations_needed("CRC", _three) is not None)
check("foundations: a topic with its own (subnetting) keeps those",
      video_tools.foundations_needed("IP subnetting", _three) is None)
video_tools._ask_json = _saved[0]
video_tools.REQUEST.set(_saved[1])

# a figure from the other course is never used (a GF(2^n) figure in a CRC video)
_mix = video_tools.Storyboard(video_title="v", scenes=[scene(title="i"), scene(title="Polynomials", diagram_type=
    "anim_explainer", explainer_kind="gf2n_multiply"), scene(title="CRC", diagram_type="explainer",
    explainer_kind="crc"), scene(title="s")])
_same = video_tools.same_course_pictures("CRC error detection", _mix)
check("course: the cryptography figure leaves a CRC video, the CRC figure stays",
      _same.scenes[1].diagram_type == "none" and _same.scenes[2].explainer_kind == "crc")
# a step's first sentence said a third time: left out, its step moves to the next sentence
_rep_beats = video_beats.not_said_before(
    [B("Noise and attenuation can cause bits to flip on physical links.", 0), B("A bit is a 0 or a 1.")],
    ["Noise and attenuation flip bits as data travels across physical links.",
     "Noise and attenuation can cause bits to flip as data travels across physical links."])
check("repeats: a step's first sentence said a third time goes, the step moves on",
      [(b.sentence, b.step) for b in _rep_beats] == [("A bit is a 0 or a 1.", 0)])

# any subject: the Pause-and-think answer is worked out by the topic's explainer, never by the AI
_saved_ask = video_tools._ask_json
video_tools._ask_json = lambda prompt, schema, what, fast=False: video_tools.ThinkInputs(
    question="Data 110101, generator 101: what remainder R is sent?", inputs=["110101", "101"])
_ct = video_tools.computed_think("CRC", "crc")
_real = str(video_tools.visual_kit.build("crc", ["110101", "101"])["result"])
check(f"think (any subject): the answer is the explainer's own result ({_ct and _ct[1]})",
      _ct is not None and _ct[1].rstrip(".").lower() == _real.rstrip(".").lower())
video_tools._ask_json = lambda prompt, schema, what, fast=False: video_tools.ThinkInputs(
    question="Data 12, generator 3: what is R?", inputs=["12", "zz"])
check("think: inputs that cannot be worked out are never used", video_tools.computed_think("CRC", "crc") is None)
video_tools._ask_json = _saved_ask

# no term is used before it is explained (any subject)
_tb = video_tools.Storyboard(video_title="v", scenes=[
    scene(title="Intro", narration="Subnets split networks. Each subnet has a prefix like /24."),
    scene(title="More", narration="The broadcast address reaches every host. A router joins subnets."),
    scene(title="Sum", narration="Done.")])
_saved_ask = video_tools._ask_json
video_tools._ask_json = lambda prompt, schema, what, fast=False: video_tools.Terms(terms=[
    video_tools.Term(scene=1, term="prefix", explanation="the first bits of an address, shared by every device on it"),
    video_tools.Term(scene=2, term="broadcast", explanation="a message sent to every device on the subnet at once"),
    video_tools.Term(scene=2, term="flux capacitor", explanation="a thing that is not in the narration at all"),
    video_tools.Term(scene=1, term="prefix", explanation="said twice: only the first is used")])
_te = video_tools.explain_terms("subnetting", _tb)
check("terms: each is explained right after the sentence that first uses it",
      _te.scenes[0].narration == "Subnets split networks. Each subnet has a prefix like /24. The first bits of an "
                                 "address, shared by every device on it." and
      _te.scenes[1].narration.startswith("The broadcast address reaches every host. A message sent to every device"))
check("terms: a term not in the narration is never explained, and each only once", len(_te.glossary) == 2)
video_tools._ask_json = _saved_ask
_kept = video_beats.keep_terms([B("Each subnet has a prefix like /24.", 0), B("Next comes the mask.")],
                               [["prefix", "The first bits of an address, shared by every device on it."]])
check("terms: an explanation the beats dropped is put back after the first use",
      [b.sentence for b in _kept] == ["Each subnet has a prefix like /24.",
                                      "The first bits of an address, shared by every device on it.",
                                      "Next comes the mask."])
check("terms: none added twice", len(video_beats.keep_terms(_kept, [["prefix", _kept[1].sentence]])) == 3)

# video narration a child can follow
check("plain: a scene in dense jargon is sent back", "too hard for a beginner" in video_beats.thin(scene(), [
    B("Classless Inter-Domain Routing facilitates hierarchical aggregation of contiguous address blocks."),
    B("Utilization of variable-length subnet masking enables administrators to allocate commensurate space.")]))
import teaching_style  # noqa: E402
check("plain: the script rules start with the shared teaching style",
      video_tools._script_rules("IP subnetting").startswith(teaching_style.BEGINNER))

# a must-cover sub-topic's content survives the rewrite into beats
_isp_said = ["200\\.23\\.16\\.0\\s*/\\s*20", "200\\.23\\.18\\.0"]
_kb = video_beats.keep_said([B("The ISP owns 200.23.16.0/20.", 0), B("So each organization gets a slice.")],
                            "The ISP owns 200.23.16.0/20. Organization 1 gets 200.23.18.0/23. So each gets a slice.",
                            _isp_said)
check("must cover in beats: Organization 1's block, dropped by the rewrite, is put back before 'So'",
      [b.sentence for b in _kb] == ["The ISP owns 200.23.16.0/20.", "Organization 1 gets 200.23.18.0/23.",
                                    "So each organization gets a slice."])
check("must cover in beats: nothing added when the beats say it",
      len(video_beats.keep_said(_kb, "Organization 1 gets 200.23.18.0/23.", _isp_said)) == 3)

# a must-cover part dropped by a later pass is put back where the rest of its sub-topic is
_ml = video_tools.Storyboard(video_title="v", must_lines=[
    "the ISP example\t200\\.23\\.16\\.0\\s*/\\s*20\tThe ISP owns 200.23.16.0/20.",
    "the ISP example\t200\\.23\\.18\\.0\tOrganization 1 gets 200.23.18.0/23."], scenes=[
    scene(title="Intro", narration="Hi."),
    scene(title="Other", narration="Bits are 0 or 1."),
    scene(title="ISP", narration="The ISP owns 200.23.16.0/20. Organization 0 gets 200.23.16.0/23. So each gets a slice."),
    scene(title="Sum", narration="Done.")])
_back = video_tools.keep_must_lines(_ml)
check("must cover: a part a later pass dropped comes back, in its sub-topic's scene, before 'So'",
      _back.scenes[2].narration == "The ISP owns 200.23.16.0/20. Organization 0 gets 200.23.16.0/23. "
                                   "Organization 1 gets 200.23.18.0/23. So each gets a slice."
      and _back.scenes[1].narration == "Bits are 0 or 1.")
check("must cover: nothing changes when every part is said", video_tools.keep_must_lines(_back) == _back)

print("all passed" if not failed else f"{failed} failed")
sys.exit(1 if failed else 0)
