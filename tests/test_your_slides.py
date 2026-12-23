"""The student's own slides in the course guide (your_slides.py): the right slide for a topic, no answer keys, pictures.

    python tests/test_your_slides.py
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(tempfile.mkdtemp(prefix="rousangpt-yours-"))
os.environ["ROUSANGPT_DATA_DIR"] = str(DATA)
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from pptx import Presentation  # noqa: E402

import ingest_lib  # noqa: E402
import server  # noqa: E402
import your_slides  # noqa: E402

failed = 0


def check(name, ok, got=None):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or got is None else f"\n        got: {got}"), flush=True)
    failed += not ok


def deck(name, slides):
    p = Presentation()
    for title, *lines in slides:
        s = p.slides.add_slide(p.slide_layouts[1])
        s.shapes.title.text, s.placeholders[1].text = title, "\n".join(lines)
    p.save(DATA / "materials" / name)


app = TestClient(server.app, base_url="http://127.0.0.1:8765")
(DATA / "materials").mkdir(exist_ok=True)
empty = app.get("/api/guide/nat/yours").json()
check("without files, the page says how to add them", empty == {"have": False, "found": [], "exam": empty["exam"]} and empty["exam"]["of"] == 1, empty)

deck("Chapter_4_v8.0.pptx", [("Network layer: data plane", "chapter 4 outline", "NAT", "DHCP"), ("IP addressing: introduction", "interface: connection between host and router"),
                             ("DHCP: Dynamic Host Configuration Protocol", "host gets its address when it joins the network", "discover, offer, request, ack"),
                             ("NAT: network address translation", "all devices in the local network share just one IPv4 address", "the NAT translation table remembers every pair"),
                             ("NAT: network address translation", "implementation: the router must replace the source address and port"), ("Tunneling", "IPv6 packet carried as payload in IPv4 packet")])
deck("Ch09-RSA.pptx", [("The RSA algorithm", "choose two primes p and q, then n, the totient, e and d"), ("Trapdoor one-way functions", "easy in one direction, hard in the other")])
deck("NAT solutions.pptx", [("NAT: network address translation", "the answers of the exam")])
page = Image.new("RGB", (900, 700), "white")
ImageDraw.Draw(page).text((60, 60), "Lab sheet", fill="black")
page.save(DATA / "materials" / "Lab 9.pdf")
for f in sorted((DATA / "materials").glob("*.pptx")):
    ingest_lib.add_file(f)
import knowledge  # noqa: E402
knowledge.refresh_sources()

nat = your_slides.about("nat")
check("NAT finds its two slides, and not the outline", [(x["file"], x["number"]) for x in nat["found"]] == [("Chapter_4_v8.0.pptx", 4), ("Chapter_4_v8.0.pptx", 5)], nat)
check("the question to the tutor names the chapter and the slide", nat["found"][0]["ask"] == "Explain chapter 4 slide 4.", nat["found"][0])
check("an answer key is never shown", all("solutions" not in x["file"] for t in ("nat", "dhcp", "packet_tracer_nat") for x in your_slides.about(t)["found"]) and your_slides.png("NAT solutions.pptx", 1) is None)
dh = your_slides.about("rsa")["found"]
check("a topic of another course finds its own file", dh and dh[0]["file"] == "Ch09-RSA.pptx" and dh[0]["number"] == 1, dh)
check("a topic that the files don't have finds nothing", your_slides.about("sql_injection") == {"have": True, "found": []}, your_slides.about("sql_injection"))
check("an unknown topic is no topic", your_slides.about("no_such_topic") is None and app.get("/api/guide/no_such_topic/yours").status_code == 404)
check("the page gets them", {k: v for k, v in app.get("/api/guide/nat/yours").json().items() if k != "exam"} == nat and app.get("/api/guide/nat/yours").json()["exam"]["of"] == 1)
check("only files of the materials can be opened", app.get("/api/material-page", params={"file": "../../etc/passwd", "number": 1}).status_code == 404)

print(f"\n{failed} failed" if failed else "\nall passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
