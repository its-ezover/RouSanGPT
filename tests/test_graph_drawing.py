"""Checks of the diagrams that are drawn without Graphviz (graph_drawing.py): on the phone, and on a computer without it.

    python tests/test_graph_drawing.py
"""
import atexit
import os
import random
import shutil
import sys
import tempfile
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-graphs-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.chdir(DATA)

from PIL import Image  # noqa: E402

import binaries  # noqa: E402
import diagram_tools  # noqa: E402
import graph_drawing  # noqa: E402

problems = []


def check(what, ok, found=""):
    print(("PASS  " if ok else "FAIL  ") + what + ("" if ok else f"   {found}"), flush=True)
    if not ok:
        problems.append(what)


ROUTING = 'graph g { u -- v [label="2"]; u -- w [label=5]; u -- x [label="1"]; v -- x [label=2]; v -- w [label=3]; x -- w [label=3]; x -- y [label=1]; w -- y [label=1]; w -- z [label=5]; y -- z [label=2]; }'
g = graph_drawing.read(ROUTING)
check("read: nodes, links and costs", (list(g.nodes), len(g.links), g.directed, g.links[1]) == (list("uvwxyz"), 10, False, ("u", "w", {"label": "5"})), g)
g = graph_drawing.read('digraph f { rankdir=LR; node [shape=box]; a [label="Is it\\nthere?", shape=diamond]; a -> {b c} [label="x"]; b -> c -> "last one"; subgraph cluster_1 { d; e } // the end\n }')
check("read: chains, groups, defaults, comments", (g.sideways, g.nodes["a"]["shape"], g.nodes["b"]["shape"], len(g.links), "last one" in g.nodes, "e" in g.nodes) == (True, "diamond", "box", 4, True, True), g)
check("read: a web address in a name is no comment", "http://x.jo" in graph_drawing.read('graph { "http://x.jo" -- b }').nodes)
for wrong in ("hello", "graph { a -- }", "graph { a -- b", "graph { }", "digraph { a -> -> b }", 'graph { a -- b [label="x ] }'):
    try:
        graph_drawing.read(wrong)
        check(f"read: refuses {wrong!r}", False)
    except ValueError:
        check(f"read: refuses {wrong!r}", True)

layer = graph_drawing._layers(graph_drawing.read("digraph { a -> b -> c -> d; a -> c; d -> a }"))
check("layers: every step comes after the one before it, also in a circle", layer == {"a": 0, "b": 1, "c": 2, "d": 3}, layer)


def apart(boxes, names):
    """No two nodes cover each other."""
    some = [boxes[n] for n in names]
    return all(a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1] for i, a in enumerate(some) for b in some[i + 1:])


rnd, bad = random.Random(3), []
for k in range(40):
    n, directed = rnd.randint(1, 14), rnd.random() < .5
    names = [rnd.choice(["R", "PC", "Web server ", "Step number ", "n"]) + str(i) for i in range(n)]
    links = [f'"{rnd.choice(names)}" {"->" if directed else "--"} "{rnd.choice(names)}" [label="{rnd.randint(1, 99)}"]' for _ in range(rnd.randint(0, n + 4))]
    code = f'{"digraph" if directed else "graph"} x {{ {rnd.choice(["", "rankdir=LR;"])} ' + "; ".join([f'"{a}"' for a in names] + links) + " }"
    boxes = graph_drawing.draw(code, "x.png")
    size = Image.open("x.png").size
    if not apart(boxes, names) or any(b[0] < -1 or b[1] < -1 or b[2] > size[0] + 1 or b[3] > size[1] + 1 for b in boxes.values()):
        bad.append(code)
check("draw: in 40 random graphs, no node covers another one or leaves the picture", not bad, bad[:1])

binaries.find_tool = lambda name: None                       # like on a phone
shown = []
diagram_tools._open_image = lambda path: shown.append(str(path))
made = diagram_tools.draw_topology(ROUTING, "routing")
check("tool: draws without Graphviz, and says where every node is", Path(made["saved_to"]).is_file() and set("uvwxyz") <= set(made["anchors"]) and len(shown) == 1, made)
check("tool: tells the AI what is wrong with its code", "error" in diagram_tools.draw_topology("graph { a -- ", "broken"))

print("\nproblems:", ", ".join(problems) or "none")
sys.exit(bool(problems))
