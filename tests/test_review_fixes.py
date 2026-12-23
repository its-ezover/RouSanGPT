"""Checks of the fixes found by reviewing 16 test videos (crypto chapters 1-5, three
worked-example videos, networks chapters 1-6): GF values read as hexadecimal, the
right picture with the student's numbers, pictures for every chapter, new crypto
drawings, long step runs shown quickly, captions and summary slides.

    python tests/test_review_fixes.py

No Gemini and no internet. Exit code 0 means every check passed.
"""
import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-review-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

import binaries  # noqa: E402
import diagram_tools  # noqa: E402
import explainers  # noqa: E402,F401  (registers the figure kinds)
import fact_check  # noqa: E402
import finite_field_tools as ff  # noqa: E402
import settings  # noqa: E402
import video_beats  # noqa: E402
import video_rules  # noqa: E402
import video_tools  # noqa: E402
import visual_kit  # noqa: E402

diagram_tools._open_image = lambda path: None
video_tools._open_file = lambda path: None
video_tools._ask_json = lambda prompt, schema, what, **_: None     # never asks Gemini
settings.save({"mascot": False, "ask_before_video": False})
failed = 0


def check(name, got, want=True):
    global failed
    if got != want:
        failed += 1
        print(f"FAIL {name}\n  got:  {got!r}\n  want: {want!r}")
    else:
        print(f"ok   {name}")


BLANK = dict(video_tools._BLANK_SCENE)


def scene(title, narration="We look at it.", **fields):
    return video_tools.Scene.model_validate({**BLANK, "title": title, "bullets": ["a point"], "narration": narration,
                                             "diagram_type": "none", **fields})


# ---- A1: GF values are hexadecimal; a bare number is refused, never read as 57 mod 2 = 1 ----
AES = "x^8 + x^4 + x^3 + x + 1"
for written in ("{57}", "0x57", "57h", "01010111", "x^6 + x^4 + x^2 + x + 1"):
    check(f"GF: {written} times {{83}} is {{C1}}",
          ff.gf2n_arithmetic(written, "{83}", "multiply", AES).get("result", {}).get("hex"), "0xC1")
check("GF: a bare 57 is refused (it would be read as 1)", "error" in ff.gf2n_arithmetic("57", "83", "multiply", AES))
check("GF: the inverse of {95} is {8A}", ff.gf2n_arithmetic("{95}", "", "inverse", AES)["inverse"]["hex"], "0x8A")
check("GF picture: multiply shows {C1}", "{C1}" in visual_kit.build("gf2n_multiply", ["0x57", "0x83"])["result"])
check("GF picture: inverse shows {8A}", "{8A}" in visual_kit.build("gf2n_inverse", ["{95}"])["result"])
try:
    visual_kit.build("caesar", ["meet me"])
    check("cipher: a text without its key is refused (no silent default key)", False)
except ValueError:
    check("cipher: a text without its key is refused (no silent default key)", True)

# ---- A2, A3: the right picture, with the student's numbers ----
REQUEST = ("Make a 7-scene video. Multiply {57} and {83} in GF(2^8) with the AES polynomial x^8 + x^4 + x^3 + x + 1 "
           "using repeated multiply-by-x. Find the inverse of {95} in GF(2^8). Then show RSA with p = 5, q = 11 and "
           "e = 3 as a flowchart of key generation, encryption and decryption, compute d, encrypt the message 9 and "
           "decrypt it with square-and-multiply.")
check("RSA numbers from the request: d = 27, c = 14",
      {k: video_rules.rsa_numbers(REQUEST)[k] for k in ("n", "d", "c")}, {"n": 55, "d": 27, "c": 14})
bad = {
    "multiply with 57 and 83 read as decimals": scene("Galois Field Multiplication", diagram_type="explainer",
                                                      explainer_kind="gf2n_multiply", explainer_inputs=["57", "83"]),
    "GF inverse drawn as an integer inverse": scene("Finding Multiplicative Inverses", diagram_type="anim_explainer",
                                                    explainer_kind="modular_inverse", explainer_inputs=["95", "256"]),
    "RSA encryption drawn as gcd": scene("Encrypting Data with Public Keys", diagram_type="anim_explainer",
                                         explainer_kind="gcd", explainer_inputs=["729", "55"]),
    "RSA decryption as a message diagram": scene("Efficient Decryption Techniques",
                                                 diagram_type="anim_message_exchange",
                                                 sequence_participants=["Alice", "Bob"],
                                                 sequence_messages=["Alice -> Bob: 14"]),
    "RSA decryption with a shortened exponent": scene("RSA Decryption", diagram_type="anim_explainer",
                                                      explainer_kind="modular_power",
                                                      explainer_inputs=["14", "7", "55"]),
}
want = {"multiply with 57 and 83 read as decimals": ("gf2n_multiply", ["0x57", "0x83"]),
        "GF inverse drawn as an integer inverse": ("gf2n_inverse", ["0x95"]),
        "RSA encryption drawn as gcd": ("modular_power", ["9", "3", "55"]),
        "RSA decryption as a message diagram": ("modular_power", ["14", "27", "55"]),
        "RSA decryption with a shortened exponent": ("modular_power", ["14", "27", "55"])}
for name, sc in bad.items():
    fixed = video_rules.fitting_fix(sc, REQUEST)
    check(f"wrong picture found and fixed: {name}",
          (bool(video_rules.wrong_picture(sc, REQUEST)), fixed and (fixed.explainer_kind, fixed.explainer_inputs)),
          (True, want[name]))
good = scene("Square and Multiply", diagram_type="anim_explainer", explainer_kind="modular_power",
             explainer_inputs=["88", "7", "187"])
check("the student's own numbers pass", video_rules.wrong_picture(good, "Calculate 88^7 mod 187 with square-and-multiply."),
      [])
defaults = scene("Square and Multiply", diagram_type="anim_explainer", explainer_kind="modular_power",
                 explainer_inputs=[])
check("the slides' example instead of the student's numbers is a problem",
      bool(video_rules.wrong_picture(defaults, "Calculate 88^7 mod 187 with square-and-multiply.")))
arp = scene("IPv4 addressing and ARP", diagram_type="anim_explainer", explainer_kind="ip_address")
fixed = video_rules.fitting_fix(arp)
check("ARP shown as the IP address picture becomes the broadcast request and unicast reply",
      (fixed.diagram_type, any("FF-FF-FF-FF-FF-FF" in m for m in fixed.sequence_messages)),
      ("anim_message_exchange", True))
poly = scene("Polynomial Arithmetic Basics", diagram_type="anim_explainer", explainer_kind="gcd",
             explainer_inputs=["710", "310"])
check("polynomial arithmetic with the integer gcd table is a problem",
      video_rules.fitting_fix(poly).explainer_kind, "gf2n_multiply")
problems = video_rules.check_storyboard(video_tools.Storyboard(video_title="t", scenes=[
    scene("Intro"), bad["GF inverse drawn as an integer inverse"], scene("Summary")]), REQUEST)
check("check_storyboard reports the wrong picture", any(k == video_rules.PICTURE and i == 2 for i, k, _ in problems))
safe = video_rules.make_safe(video_tools.Storyboard(video_title="t", scenes=[
    scene("Intro"), bad["GF inverse drawn as an integer inverse"], scene("Summary")]), problems, REQUEST)
check("make_safe uses the known fix, not bullets", (safe.scenes[1].explainer_kind, safe.scenes[1].explainer_inputs),
      ("gf2n_inverse", ["0x95"]))

# ---- B5, B7: pictures for every chapter, and the new drawings ----
for heading, picture in (("Slotted ALOHA", "explainer:aloha"), ("ARP: address resolution protocol", "sequence:arp"),
                         ("Addressing: routing to another subnet", None),
                         ("DNS name resolution: iterated and recursive queries", "sequence:dns"),
                         ("TCP connection management: the 3-way handshake", "sequence:handshake"),
                         ("Performance of rdt3.0 (stop-and-wait)", "explainer:stop_and_wait"),
                         ("TCP round-trip time and timeout", "explainer:tcp_rtt"),
                         ("The four sources of packet delay", "explainer:end_to_end_delay"),
                         ("Packet switching versus circuit switching", "explainer:packet_vs_circuit"),
                         ("HTTP connections: non-persistent and persistent", "explainer:http_response_time"),
                         ("Ethernet switches", "explainer:switch_learning"),
                         ("Polynomial GCD", "explainer:gf2n_inverse"),
                         ("Worked example: a GF(2^8) multiplication (AES polynomial)", "explainer:gf2n_multiply"),
                         ("Security objectives: the CIA triad (FIPS 199)", "explainer:cia_triad"),
                         ("Security attacks: passive and active", "explainer:security_attacks"),
                         ("The Feistel cipher structure", "explainer:feistel"),
                         ("Stream ciphers", "explainer:stream_cipher")):
    check(f"chapter picture for '{heading}'", (video_tools._pictures_in(heading) or [None])[0], picture)
for kind in ("cia_triad", "security_attacks", "feistel", "stream_cipher"):
    visual = visual_kit.build(kind, [])
    saved = visual_kit.save_still(visual, kind)
    check(f"new drawing {kind}: drawn, with its parts and a lesson",
          (Path(saved["saved_to"]).exists(), bool(saved.get("anchors")), bool(visual.get("lesson"))), (True, True, True))
check("stream cipher: 10110010 XOR 01101100", visual_kit.build("stream_cipher", [])["result"],
      "10110010 XOR 01101100 = 11011110")
for name in ("arp", "dns", "handshake"):
    _, _, parties, messages, _ = video_tools.SEQUENCES[name]
    sc = scene(name, diagram_type="sequence", sequence_participants=parties, sequence_messages=messages)
    check(f"the {name} message exchange can be drawn", video_rules.picture_problems(sc), [])

# ---- B6: the offer of the next part ----
part1 = video_tools.Storyboard(video_title="t", scenes=[scene("a")], chapter="Networks chapter 6: Link Layer",
                               part=1, parts=2, next_part="Part 2 covers: CRC.")
check("a series offers its next part at once", "Shall I make Part 2 now?" in video_tools.series_offer(part1))

# ---- C8: a long run of steps: the first 3 told, the rest quick, then the result ----
gcd = scene("Euclidean algorithm", diagram_type="anim_explainer", explainer_kind="gcd",
            explainer_inputs=["1970", "1066"])
info = video_beats.scene_steps(gcd, "detailed")
check("quick steps: 3 told steps and the result", (len(info["steps"]), info["frames"], len(info["fast"])),
      (4, [0, 1, 2, 11], 8))
check("quick steps: their captions are the table's rows, short", info["fast"][0][1], "a = 162, b = 94, q = 1, r = 68")


def timed_voice(text, out_path):
    """Silence as long as the text, each word 0.25 s, 0.5 s between sentences."""
    words, t = [], 0.1
    for sentence in video_beats.split_sentences(text):
        for w in sentence.split():
            words.append((w.strip(".,!?"), round(t, 3), round(t + 0.22, 3)))
            t += 0.25
        t += 0.5
    binaries.run_ffmpeg(["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{t:.2f}",
                         "-c:a", "libmp3lame", "-q:a", "9", str(out_path)])
    return words


Beat = video_tools.Beat
beats = [Beat(sentence="1066 goes into 1970 once, with 904 left over.", step=0, mood="calm", point_at="",
              on_word="", effect=""),
         Beat(sentence="904 goes into 1066 once, with 162 left over.", step=1, mood="calm", point_at="",
              on_word="", effect=""),
         Beat(sentence="162 goes into 904 5 times, with 94 left over.", step=2, mood="calm", point_at="",
              on_word="", effect=""),
         Beat(sentence="So the gcd of 1970 and 1066 is 2.", step=3, mood="proud", point_at="", on_word="",
              effect="")]
timed = gcd.model_copy(update={"beats": beats, "narration": " ".join(b.sentence for b in beats),
                               "step_frames": info["frames"], "fast_frames": [f for f, _ in info["fast"]],
                               "fast_steps": [c for _, c in info["fast"]]})
video_tools.text_to_speech = timed_voice
tmp = Path(tempfile.mkdtemp(dir=DATA))
spoken = sum(len(s.split()) * 0.25 + 0.5 for s in video_beats.split_sentences(timed.narration)) + 0.1
clip = video_tools._make_clip(1, timed, video_tools.make_scene_animation(timed, 1, 1), None, 1, tmp)
seconds = binaries.media_seconds(clip, default=0)
check(f"quick steps: the clip is longer by about 8 x 1 s of silence ({seconds:.1f} s for {spoken:.1f} s of words)",
      7.0 < seconds - spoken < 10.5)
kept = json.loads(clip.with_suffix(".timing.json").read_text(encoding="utf-8"))
check("quick steps: 8 captions in the silence, one second each",
      (len(kept["fast"]), round(kept["fast"][1][1] - kept["fast"][0][1], 2)), (8, 1.0))
captions = video_tools.scene_captions(timed, clip)
check("quick steps: the captions have the quick rows between the spoken sentences",
      [c[0][:8] for c in captions][2:5], ["162 goes", "a = 162,", "a = 94, "])
check("quick steps: the result is said after the silence",
      captions[-1][0].startswith("So the gcd") and captions[-1][1] >= kept["fast"][-1][2] - 0.01)

# ---- D9: a caption never starts with a step's number ----
check("caption without its step number", video_tools.clean_caption("0 729 divided by 55 is 13."),
      "729 divided by 55 is 13.")
check("beats drop a step number before the sentence", video_beats._NUMBERED.sub("", "2 14 divided by 13 is 1."),
      "14 divided by 13 is 1.")
check("a count of things stays", video_tools.clean_caption("10 packets are sent."), "10 packets are sent.")
said = video_beats.clean_beats(gcd, [Beat(sentence=f"{k} starts with the next row of the table, step {k}.", step=k,
                                          mood="calm", point_at="", on_word="", effect="") for k in range(4)],
                               "detailed")
check("beats: '0 starts the process' loses its step number", said and said[0].sentence.startswith("Starts with"))
kept = video_beats.clean_beats(gcd, [Beat(sentence=f"{k} goes into {k + 7} once, step {k}.", step=k, mood="calm",
                                          point_at="", on_word="", effect="") for k in range(1, 5)], "detailed")
check("beats: '1 goes into 3' keeps its number", kept and kept[0].sentence.startswith("1 goes into 8"))
import spoken  # noqa: E402
check("voice: GF values are said as hex digits", spoken.speech("0x57 times {8A}"), "hex five seven times hex eight A")
check("chapter: GF(p) gets the inverse figure with a prime modulus",
      (video_tools._pictures_in("Finite fields of the form GF(p)"), video_tools.CHAPTER_INPUTS["modular_inverse"]),
      (["explainer:modular_inverse"], ["3", "7"]))

# ---- D10: summary bullets never reach the caption strip ----
settings.save({"captions": True})
long = ["Link layer services: framing, link access, reliable delivery and error detection between neighbours",
        "CRC: the sender appends r bits so the data is divisible by the generator G, detecting burst errors",
        "Random access: slotted ALOHA reaches at most 37 percent efficiency, pure ALOHA only 18 percent",
        "ARP: a broadcast request to FF-FF-FF-FF-FF-FF finds the MAC address that matches an IP address",
        "Switches learn which MAC address is on which interface and forward frames only where needed"]
for look in ("classic", "aero", "minimal"):
    settings.save({"look": look})
    settings._look_cache[0] = 0.0
    _, layout = video_tools.draw_slide("Summary of the link layer", long, 8, 8, None)
    lowest = max(box[3] for name, box in layout.items() if name.startswith("bullet"))
    check(f"summary bullets end above the caption strip ({look}: {lowest} <= {video_tools.bottom()})",
          lowest <= video_tools.bottom())
crowded = long + ["A sixth bullet that cannot fit"] * 3
_, layout = video_tools.draw_slide("Summary", [b + " " + b for b in long], 8, 8, None)
check("too many long bullets: fewer bullets, never over the captions",
      max(box[3] for name, box in layout.items() if name.startswith("bullet")) <= video_tools.bottom())

# ---- D11, D12, D13: flowchart narration, Euclid wording, fact rules ----
check("generic flowchart narration is refused", (video_beats.is_reading("Diamonds show a decision."),
                                                video_beats.is_reading("The oval ends the flow.")), (True, True))
check("a flowchart's own decision is fine", video_beats.is_reading("The diamond asks whether the remainder is 0."),
      False)
steps = visual_kit.build("gcd", ["1759", "550"])["step_texts"]
check("Euclid: '550 goes into 1759 3 times'", steps[0].startswith("550 goes into 1759 3 times"))
check("Euclid: the reverse is a mistake", bool(fact_check.mistakes("1759 goes into 550 three times.")))
for wrong in ("rdt2.0 adds sequence numbers to every packet.",
              "Queueing delay only grows when the traffic intensity is above 1.",
              "GF(2^8) has 8 elements."):
    check(f"fact rule: '{wrong}'", bool(fact_check.mistakes(wrong)))
for right in ("rdt2.1 adds sequence numbers.", "Queueing delay grows quickly as La/R approaches 1.",
              "GF(2^8) has 256 elements, and each fits in 8 bits."):
    check(f"fact rule leaves alone: '{right}'", fact_check.mistakes(right), [])
rules = video_tools._script_rules("RSA")
check("the script prompt has the fact and picture rules",
      all(w in rules for w in ("rdt2.1", "APPROACHES 1", "gf2n_inverse", "FF-FF-FF-FF-FF-FF", "11011")))

print("\nall passed" if not failed else f"\n{failed} failed")
sys.exit(1 if failed else 0)
