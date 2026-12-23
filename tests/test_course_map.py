"""The course map, one pipeline for every video request (plan_router.py) and the
cryptography step tools of chapters 6 to 9 (cipher_steps.py). Offline: no AI is asked
(a topic with no plan is checked by tests/video_regression.py --requests)."""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ROUSANGPT_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(ROOT))
os.chdir(os.environ["ROUSANGPT_DATA_DIR"])

import cipher_steps as cs  # noqa: E402
import course_facts  # noqa: E402
import course_map  # noqa: E402
import explainers  # noqa: E402,F401
import lesson_plans as L  # noqa: E402
import notebook  # noqa: E402
import plan_router as R  # noqa: E402
import visual_kit  # noqa: E402

failed = 0


def check(name, ok):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name, flush=True)
    if not ok:
        failed += 1


# ---------- the map ----------
data = json.loads((ROOT / "course_map.json").read_text())
topics = data["topics"]
ids = [t["id"] for t in topics]
HANDS_ON = course_map.HANDS_ON                                      # the practical part has no slides
check("map: every topic has an id, title, chapter and section, and sources if it is from the slides",
      all(t["id"] and t["title"] and t["chapter"] and "section" in t and (t["sources"] or t["chapter"] >= HANDS_ON or t["id"] in ("authenticated_encryption", "access_control") or t["course"] in course_map.LABS) for t in topics))
check("map: ids are unique", len(ids) == len(set(ids)))
check("map: the chapters of the two courses, and the crypto tools",
      {t["chapter"] for t in topics if t["course"] == "networks"} == {*range(1, 7)} and
      {t["chapter"] for t in topics if t["course"] == "crypto"} == {*range(1, 10), 11, 12, 13, HANDS_ON})
check("map: every lab is a course of its own, with chapters from 1 on",
      {lab: sorted({t["chapter"] for t in topics if t["course"] == lab}) for lab in course_map.LABS} == {"netlab": [1, 2, 3, 4, 5], "infolab": [1, 2, 3, 4]})
WEEKS = {"netlab": ["packet_tracer_simulation", "packet_tracer_static", "packet_tracer_dynamic", "packet_tracer_bgp", "packet_tracer_dhcp_ftp", "packet_tracer_nat", "packet_tracer_ipv6", "wireshark_web", "wireshark_tcp", "wireshark_udp", "wireshark_lan",
                    "network_cables", "router_inside", "routing_table", "dhcp_details", "ftp_rights", "nat_lab", "ipv6_ospf", "trunk_rules", "acl_standard",
                    "real_routers", "packet_tracer_vlans", "packet_tracer_intervlan", "packet_tracer_faults"],
         "infolab": ["openssl_modes", "hash_collisions", "rsa_lab", "setuid_programs", "linux_permissions", "buffer_overflow", "race_conditions", "sql_injection", "xss_lab", "shellshock"]}
check("map: everything from the official syllabi of the labs (NES 413, 455) is in", all(course_map.by_id(t)["course"] == lab for lab, names in WEEKS.items() for t in names))
check("map: where to read about a topic", course_map.place(course_map.by_id("packet_tracer_bgp")) == "Week 3 of the Computer Networks Lab" and course_map.place(course_map.by_id("lab_setup")) == "Information Security Lab"
      and course_map.place(course_map.by_id("nat")) == "Textbook section 4.3")
check("map: a practical part is never called \"Chapter 40\"", all(("Chapter" in course_map.chapter_name(t)) == (t["chapter"] < course_map.HANDS_ON) for t in topics))
check("map: a chapter that is named gets the right course", course_map.chapter_asked("explain chapter 17") is None and course_map.chapter_asked("chapter 1 of network security") == "ask" and
      course_map.chapter_asked("crypto chapter 6") == ("crypto", 6) and course_map.chapter_asked("chapter 4") == "ask" and course_map.chapter_asked("networks chapter 4") == ("networks", 4) and
      course_map.chapter_asked("chapter 2 of the networks lab") == ("netlab", 2) and course_map.chapter_asked("chapter 3 of the information security lab") == ("infolab", 3))
parked = json.loads((ROOT / "later" / "course_map.json").read_text(encoding="utf-8"))["topics"]
check("map: Network Security and its lab wait in later/, and nothing of them is left in the app", {t["course"] for t in parked} == {"security", "seclab"} and not {t["id"] for t in parked} & set(ids)
      and not any((ROOT / "lesson_plans" / "drafts" / f"{t['id']}.json").exists() for t in parked) and all((ROOT / "later" / "lesson_plans" / "drafts" / f"{t['id']}.json").exists() for t in parked))
check("map: the five reviewed plans are in it", {"web_caching", "ip_subnetting", "dns", "tcp_3_way_handshake",
                                                 "rsa"} <= set(ids))
check("map: sections the slides skip cite the textbook pages (DNS: Kurose 7th ed.)",
      any(s.get("pages") and "Kurose" in s["file"] for s in course_map.by_id("dns")["sources"]))
DECKS = {1: "Ch01-Introduction", 2: "Ch02-Number Theory", 3: "Ch03-Classical Cryptosystems", 4: "Ch04-Block Cipher Concepts", 5: "Ch05-Finite Fields", 6: "Ch06-AES", 7: "Ch07-Modes of Operation", 8: "Ch08-Stream Ciphers and PRNGs",
         9: "Ch09-Public-Key Cryptography and RSA", 11: "Ch11-Cryptographic Hash Functions", 12: "Ch12-Message Authentication Codes", 13: "Ch13_AccessControlmodified"}
EXTRA = {"network_security_model", "chinese_remainder", "discrete_logarithms", "des", "avalanche_and_strength", "authenticated_encryption", "access_control"}      # in the book or the syllabus, but not on the slides
crypto = [t for t in topics if t["course"] == "crypto" and t["chapter"] < HANDS_ON]
check("map: every topic of the cryptography lectures names its slides, except the few extras", all((t["id"] in EXTRA) != any(s.get("file", "").startswith(DECKS[t["chapter"]]) for s in t["sources"]) for t in crypto))
PRINTS = json.loads((ROOT / "assets" / "slide_prints.json").read_text(encoding="utf-8"))


def slides_of(t):
    plan = L.load(next(p for p in (ROOT / "lesson_plans" / f"{t['id']}.json", ROOT / "lesson_plans" / "drafts" / f"{t['id']}.json") if p.exists()))
    return {(Path(r.rpartition("#")[0]).stem, int(r.rpartition("#")[2])) for s in plan.scenes for r in s.slides}


used = {x for t in topics if t["course"] in ("crypto", "networks") for x in slides_of(t)}
check("map: no lesson names a slide that doesn't exist", not [x for x in used if x[0] in PRINTS and not 1 <= x[1] <= len(PRINTS[x[0]])] and {x[0] for x in used} <= set(PRINTS))
left = {d: [n for n in range(2, len(PRINTS[d]) + 1) if (d, n) not in used] for d in DECKS.values()}      # (slide 1 is the title)
check("map: every slide of the cryptography lectures has its lesson (only summaries, dividers and hidden slides have none)", all(len(v) <= 3 for v in left.values()) or print(left))
check("map: the unrelated 'Chapter 6.pdf' (computer organization notes) is not a course source",
      not any(s.get("file") == "Chapter 6.pdf" for t in topics for s in t["sources"]))
statuses = {t["id"]: t["status"] for t in course_map.refresh()}
check("map: status from the plan files", all(statuses[i] == "reviewed" for i in
                                             ("web_caching", "ip_subnetting", "dns", "tcp_3_way_handshake", "rsa")))
text = L.plans_text()
check("/plans: per chapter counts and the coverage", "| Computer Networks | 4. Network Layer: Data Plane |" in text
      and "Coverage:" in text and "reviewed" in text)

# ---------- choosing the plan ----------
r = R.route("IP subnetting", "make a video: subnet 10.0.5.77/26")
said = " ".join(s.narration for s in r["plan"].scenes)
check("b) the student's numbers: 10.0.5.77/26 -> network 10.0.5.64, broadcast 10.0.5.127, 62 hosts",
      all(x in said for x in ("10.0.5.64", "10.0.5.127", "62 usable hosts")))
check("b) ... and the must_say checks use the new numbers", not L.problems(r["plan"], _board := L.assemble(
    r["plan"], L.written_script(r["plan"]))))
r = R.route("RSA", "RSA with p=7, q=13, e=5")
check("b) RSA with p=7, q=13, e=5: n = 91, d = 29", "7 times 13 = 91" in
      " ".join(s.narration for s in r["plan"].scenes) and "d = 29" in " ".join(s.narration for s in r["plan"].scenes))
r = R.route("RSA", "RSA with p=15, q=11, e=3")
check("b) p not prime: the chat asks for new numbers, no video", "message" in r and "not a prime" in r["message"]
      and "new numbers" in r["message"])
r = R.route("RSA", "RSA with p=5, q=11, e=4")
check("b) e not coprime with phi(n): said", "message" in r and "shares the factor" in r["message"])
r = R.route("explain the conditional GET", "explain the conditional GET")
check("d) a narrow question: only its scene, with an intro and a summary",
      [s.title for s in r["plan"].scenes][1:] == ["Conditional GET", "Summary: Conditional GET"])
r = R.route("TCP states", "TCP states")
check("d) a scene title the request names ('TCP states' -> the states on each side)",
      "plan" in r and r["plan"].scenes[1].title == "The states on each side")
r = R.route("web caching", "web caching with a hit rate of 0.6")
check("a) numbers in the request: the whole topic, with them", len(r["plan"].scenes) == 7 and
      "0.39" in " ".join(s.narration for s in r["plan"].scenes))
check("a) 'how does a web cache work' is the whole topic",
      len(R.route("how does a web cache work", "")["plan"].scenes) == 7)
r = R.route("explain networks chapter 4", "explain networks chapter 4")
check("c) a chapter: its plans joined after an intro; every topic has a plan, so none is said missing",
      r["plan"].scenes[0].title.startswith("Computer Networks chapter 4") and
      "Not in this video yet" not in r["note"] and r["series"]["chapter"].startswith("Computer Networks chapter 4"))
check("c) 'chapter 4' alone: which course?", "Computer Networks or Cryptography" in
      R.route("explain chapter 4", "")["message"])
plans4 = [L.LessonPlan(topic=f"t{k}", scenes=[L.PlanScene(title="a", narration="word " * 600)]) for k in range(4)]
check("c) a long chapter is cut into parts of whole topics", [len(p) for p in R.parts_of(plans4)] == [2, 2])
r = R.route("explain quantum entanglement", "explain quantum entanglement")
check("f) not in the course: no video, a clear message", "not in the course material" in r.get("message", ""))
check("f) a topic of the parked course Network Security gets the same clear message", "not in the course material" in R.route("Diffie-Hellman key exchange", "").get("message", ""))
key = L.remember(R.route("RSA", "RSA with p=7, q=13, e=5")["plan"])
check("remember: a plan made for one request is found again by its key", L.made(key) is not None and
      L.made(key).reviewed and "91" in " ".join(s.narration for s in L.made(key).scenes))
check("inputs: the reviewed plans list their template inputs",
      all(p.inputs for _, p, s in L.all_plans(False) if p.calculator))
check("inputs: hit rate 60% is read from the request", course_facts.asked_inputs(
    "web_caching", "a hit rate of 60%")["hit_rate"] == 0.6)

# ---------- the cryptography step tools (chapters 6 to 9) ----------
check("AES S-box: 00 -> 63, 53 -> ED (the slide's table)", cs.SBOX[0] == 0x63 and cs.SBOX[0x53] == 0xED)
check("AES MixColumns: 87 6E 46 A6 -> 47 37 94 ED (the slides' example)",
      cs.aes_mixcolumn()["result"] == ["47", "37", "94", "ED"])
check("AES ShiftRows: the slide's state", cs.aes_shiftrows()["after"][3] == "39 A8 8D 2A")
check("AES key expansion: w[4] = DC9037B0 (Stallings' key)", cs.aes_key_expansion(words=5)["words"][4] == "DC9037B0")
check("RC4 8 x 3-bit example: S = [2 3 7 4 6 0 1 5], C = [4 3 2 3]",
      cs.rc4()["S_after_init"] == [2, 3, 7, 4, 6, 0, 1, 5] and cs.rc4()["ciphertext"] == [4, 3, 2, 3])
check("LFSR b4 = b1 xor b0, seed 0001: 100010011010111, period 15",
      cs.lfsr()["key_stream"].startswith("100010011010111") and cs.lfsr()["period"] == 15)
check("BBS: Stallings' bits 1100111000", cs.bbs()["bits"] == "1100111000")
check("RSA keygen: 17, 11, 7, 88 -> n 187, d 23, C 11", (lambda r: (r["n"], r["d"], r["ciphertext"]))(
    cs.rsa_keygen()) == (187, 23, 11))
check("modes: every mode decrypts back", all(cs.block_mode(m, cs.block_mode(m)["result"], decrypt=True)["result"]
                                             == "00000001 00000010 00000011" for m in ("ECB", "CBC", "CFB", "OFB",
                                                                                         "CTR")))
check("RSA's inverse said in words: 40 = 13 times 3 plus 1, ... minus 13 plus 40 = 27",
      course_facts.inverse_story(3, 40).endswith("minus 13 plus 40 = 27"))
new = ["aes_subbytes", "aes_shiftrows", "aes_mixcolumns", "aes_key_expansion", "block_modes", "lfsr", "lcg", "bbs",
       "rc4_init", "rc4_stream", "rsa_keygen"]
check("figures: the new kinds are drawn with a lesson and spoken steps",
      all((lambda v: v.get("lesson") and len(v.get("step_texts") or []) == v["steps"])(visual_kit.build(k, []))
          for k in new))
check("notebook: the inverse's working is three lines, with a negative number",
      notebook.lines_of("40 = 13 times 3 plus 1, so 3 times minus 13 leaves a remainder of 1, and minus 13 plus 40 "
                        "= 27.") == ["40 = 13 × 3 + 1", "3 × −13 ≡ 1", "−13 + 40 = 27"])

# ---------- topics added at runtime go to a data-dir overlay; the shipped map stays as shipped ----------
import threading

_shipped = (ROOT / "course_map.json").read_bytes()
_a = {"id": "test_added_a", "title": "Overlay topic A", "course": "networks", "chapter": 1,
      "section": "1.9", "sources": [{"file": "Ch1_suggested-questions.pdf"}], "status": "auto"}
_b = {"id": "test_added_b", "title": "Overlay topic B", "course": "crypto", "chapter": 2,
      "section": "2.3", "sources": [{"file": "Ch2_streams.pdf"}], "status": "auto"}
_threads = [threading.Thread(target=course_map.add_topic, args=(e,)) for e in (_a, _b)]
for _t in _threads:
    _t.start()
for _t in _threads:
    _t.join()

_overlay = Path(os.environ["ROUSANGPT_DATA_DIR"]) / "course_map_overlay.json"
check("overlay: two additions at the same time are both kept",
      _overlay.is_file() and {t["id"] for t in json.loads(_overlay.read_text(encoding="utf-8"))["topics"]}
      == {"test_added_a", "test_added_b"})
_merged = course_map.topics()
check("overlay: merged into the map, orders renumbered without gaps",
      any(t["id"] == "test_added_a" for t in _merged) and any(t["id"] == "test_added_b" for t in _merged) and
      [t["order"] for t in _merged] == list(range(1, len(_merged) + 1)))
check("overlay: an added topic keeps its course order (after the last topic of its chapter)",
      min(i for i, t in enumerate(_merged) if t["id"] == "test_added_a") >
      max(i for i, t in enumerate(_merged) if t["course"] == "networks" and t["chapter"] == 1
          and t["id"] != "test_added_a"))
check("map: the shipped course_map.json is untouched after runtime additions",
      (ROOT / "course_map.json").read_bytes() == _shipped)
course_map.refresh()
check("map: refresh computes statuses but never writes the shipped file, and sees the reviewed plan",
      (ROOT / "course_map.json").read_bytes() == _shipped and
      {t["id"]: t["status"] for t in course_map.topics()}["dns"] == "reviewed")

print("\nall passed" if not failed else f"\n{failed} failed")
sys.exit(1 if failed else 0)
