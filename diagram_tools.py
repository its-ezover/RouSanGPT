import html
import re
import subprocess
import textwrap
from pathlib import Path

import binaries
import device_icons
import looks
import recipes


def _clean_name(name):
    safe = "".join(c for c in name if c.isalnum() or c in "-_")
    return safe or "diagram"


def _matplotlib_boxes(fig, ax, boxes, dpi=150, pad=0.1):
    """Boxes given in data coordinates -> pixel boxes (x1, y1, x2, y2) in the PNG that
    fig.savefig(..., dpi=dpi, bbox_inches="tight") writes. The videos point at them."""
    fig.canvas.draw()
    tight = fig.get_tightbbox(fig.canvas.get_renderer())          # in inches
    left, top = tight.x0 - pad, tight.y1 + pad
    out = {}
    for name, (x1, y1, x2, y2) in boxes.items():
        (a, b), (c, d) = ax.transData.transform([(x1, y1), (x2, y2)]) / fig.dpi
        xs, ys = sorted([(a - left) * dpi, (c - left) * dpi]), sorted([(top - b) * dpi, (top - d) * dpi])
        out[name] = [round(xs[0], 1), round(ys[0], 1), round(xs[1], 1), round(ys[1], 1)]
    return out


def _graphviz_boxes(plain_file, png_file):
    """The node boxes of a Graphviz picture, in pixels of its PNG, by node name (and by
    its label when that is plain text)."""
    import shlex

    from PIL import Image
    pad = 4 / 72                                     # Graphviz's default margin, in inches
    lines = Path(plain_file).read_text(encoding="utf-8", errors="replace").splitlines()
    graph = lines[0].split() if lines else []
    if len(graph) < 4 or graph[0] != "graph":
        return {}
    width, height = float(graph[2]), float(graph[3])
    png_w, _ = Image.open(png_file).size
    dpi = png_w / (width + 2 * pad)
    boxes = {}
    for line in lines[1:]:
        if not line.startswith("node "):
            continue
        try:
            parts = shlex.split(line)
        except ValueError:
            continue
        name, x, y, w, h = parts[1], *map(float, parts[2:6])
        label = parts[6] if len(parts) > 6 else ""
        if label.startswith("<<"):                 # an HTML label is written with spaces: put it together
            end = next((k for k in range(6, len(parts)) if parts[k].endswith(">>")), len(parts) - 1)
            label = " ".join(parts[6:end + 1])
        box = [round((x - w / 2 + pad) * dpi, 1), round((height - y - h / 2 + pad) * dpi, 1),
               round((x + w / 2 + pad) * dpi, 1), round((height - y + h / 2 + pad) * dpi, 1)]
        boxes[name] = box
        if label.startswith("<"):                  # an icon's table: the text under the icon
            label = html.unescape(re.sub(r"<[^>]*>", " ", label))
            label = " ".join(label.split()).strip("<> ")
        if label and label != name:
            boxes.setdefault(label.replace("\\n", " "), box)
    return boxes


def _open_image(path):
    """Open the picture in the computer's default image viewer."""
    binaries.open_file(path)


_DOT_WORDS = {"graph", "digraph", "subgraph", "node", "edge", "strict"}
_ID = r'"(?:[^"\\]|\\.)*"|[A-Za-z_\x80-\uffff][\w.\x80-\uffff]*|-?\d+(?:\.\d+)?'


def _with_icons(dot_code):
    """The same DOT code with a device icon (and the name under it) for every node
    whose name looks like a device: PC1, R1, Switch, Internet, DNS server... In a
    routing graph (links with costs), short names such as u or A become routers.
    Flowchart nodes (with their own shape, or long text) are left as they are."""
    if re.search(r"\bnode\s*\[[^\]]*\bshape\s*=", dot_code):
        return dot_code                                # every node has a shape: a flowchart
    attrs, names = {}, []
    for stmt in re.split(r"[;\n{}]", dot_code):
        bare = re.sub(r"\[[^\]]*\]", "", stmt)
        parts = re.split(r"--|->", bare)
        if len(parts) > 1:                             # an edge: its [label=...] belongs to the link
            names += [p.strip() for p in parts]
            continue
        m = re.fullmatch(r"\s*(" + _ID + r")\s*(?:\[([^\]]*)\])?\s*", stmt)
        if m and "=" not in bare:                      # a node statement: name [attributes]
            names.append(m.group(1))
            key = m.group(1).strip('"')
            attrs[key] = attrs.get(key, "") + " " + (m.group(2) or "")
    routing = re.search(r'label\s*=\s*"?\s*\d+(\.\d+)?\s*"?', dot_code) is not None
    lines = []
    for raw in dict.fromkeys(n for n in names if n):
        name = raw.strip('"')
        if not re.fullmatch(_ID, raw) or name.lower() in _DOT_WORDS:
            continue
        a = attrs.get(name, "")
        if re.search(r"\bshape\s*=", a):
            continue                                   # a flowchart box keeps its shape
        m = re.search(r'label\s*=\s*"((?:[^"\\]|\\.)*)"', a)
        if m:
            label = m.group(1).replace("\\n", " ")
        else:                                          # HomeRouter -> Home Router, ISPRouter1 -> ISP Router 1
            label = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z]{2})|(?<=[a-z]{2})(?=\d)", " ", name)
            label = label.replace("_", " ")
        if len(label) > 24:
            continue
        kind = device_icons.icon_kind(label, default=None)
        if routing and len(name) <= 3:
            kind = "router"
        if kind is None:
            continue
        icon = str(device_icons.icon_file(kind, looks.diagram()["icons"], 64)).replace('"', "")
        lines.append(f'"{name}" [shape=plaintext, label=<<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0">'
                     f'<TR><TD><IMG SRC="{icon}"/></TD></TR><TR><TD>{html.escape(label)}</TD></TR></TABLE>>];')
    if not lines:
        return dot_code
    end = dot_code.rstrip().rfind("}")
    return dot_code[:end] + "\n" + "\n".join(lines) + "\n" + dot_code[end:] if end != -1 else dot_code


def draw_topology(dot_code: str, name: str) -> dict:
    """Draw a network topology or graph (computers, switches, routers, links,
    routing graphs with link costs) from Graphviz DOT code.
    dot_code: complete DOT source. Use 'graph' with '--' for undirected links, or
    'digraph' with '->' for directed ones. Give links a label for costs, for example
    A -- B [label="4"]. Tip: start with 'rankdir=LR;' for a left-to-right layout.
    name: short file name without spaces, for example 'lan_topology'.
    Devices get icons automatically from their names (PC1, R1, Switch, Internet,
    DNS server, Alice...), so name the nodes after the devices. Flowcharts work too:
    use 'digraph' with node [shape=box] (and shape=diamond for a question).
    The picture is saved and shown to the student. If the result contains an
    'error', fix the DOT code and call this tool again."""
    Path("diagrams").mkdir(exist_ok=True)
    safe = recipes.file_name("diagrams", _clean_name(name), ".png")
    dot_file = Path("diagrams") / f"{safe}.dot"
    png_file = Path("diagrams") / f"{safe}.png"
    plain_file = Path("diagrams") / f"{safe}.plain"
    dot = binaries.find_tool("dot")
    if dot is None:                                      # a phone, or a computer without Graphviz: the app draws it itself
        import graph_drawing
        try:
            anchors = graph_drawing.draw(dot_code, png_file)
        except ValueError as e:
            return {"error": f"This DOT code could not be drawn: {e}"}
        _open_image(png_file)
        return {"saved_to": str(png_file), "message": "Diagram drawn and shown to the student.", "anchors": anchors}
    try:
        with_icons = _with_icons(dot_code)
    except Exception:
        with_icons = dot_code
    result = None
    for code in dict.fromkeys([with_icons, dot_code]):   # with icons, else exactly as written
        dot_file.write_text(code, encoding="utf-8")
        try:
            result = subprocess.run(
                [dot, "-Tpng", *looks.graphviz_args(), str(dot_file), "-o", str(png_file),
                 "-Tplain", "-o", str(plain_file)],
                capture_output=True, text=True, timeout=30, **binaries.NO_WINDOW,
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            return {"error": f"Graphviz could not run: {e}"}
        if result.returncode == 0:
            break
    if result.returncode != 0:
        return {"error": "Graphviz could not draw this DOT code: " + result.stderr[:300]}
    _open_image(png_file)
    try:
        anchors = _graphviz_boxes(plain_file, png_file)
    except Exception:
        anchors = {}
    finally:
        plain_file.unlink(missing_ok=True)
    return {"saved_to": str(png_file), "message": "Diagram drawn and shown to the student.",
            "anchors": anchors}


def draw_sequence_diagram(title: str, participants: list[str],
                          messages: list[str], name: str) -> dict:
    """Draw a message-sequence diagram, for example a TCP three-way handshake,
    a DNS lookup, an HTTP request, DHCP or ARP.
    title: the diagram title.
    participants: the parties from left to right, for example ["Client", "Server"].
    messages: the steps in time order, each written exactly as
    'Sender -> Receiver: label', for example 'Client -> Server: SYN (seq=x)'.
    Sender and Receiver must be names from participants.
    name: short file name without spaces, for example 'tcp_handshake'.
    The picture is saved and shown to the student. If the result contains an
    'error', fix the input and call this tool again."""
    return sequence_picture(title, participants, messages, name)


def sequence_picture(title, participants, messages, name, big=False, label_points=None):
    """draw_sequence_diagram's picture. big: for a video card (no title, shaped like the
    card, the parties spread across it and the arrows over its whole height, labels big
    enough to read at 720p), so it fills the card instead of sitting small in it."""
    xs = {p: i for i, p in enumerate(participants)}
    steps = []
    for msg in messages:
        try:
            route, label = msg.split(":", 1)
            sender, receiver = [s.strip() for s in route.split("->")]
            steps.append((xs[sender], xs[receiver], label.strip()))
        except (ValueError, KeyError):
            return {"error": f"Bad message format: '{msg}'. Use 'Sender -> Receiver: label' "
                             f"with names taken from participants {participants}."}

    import matplotlib
    matplotlib.use("Agg")  # draw to a file, no window needed
    import matplotlib.pyplot as plt

    n = len(steps)
    c = looks.diagram()                                  # the colours of the chosen look
    fig, ax = plt.subplots(figsize=(11, 5.3) if big else (3 + 2.5 * len(participants), 1.8 + 0.8 * n))
    fig.set_facecolor(c["bg"])
    bottom = -(n + 0.6) if big else -(n + 1)
    names, labels, zoom, lw = (17, 15, 0.62, 2.2) if big else (12, 10, 0.5, 1.5)
    labels = label_points or labels
    from matplotlib.offsetbox import AnnotationBbox, OffsetImage
    for p, x in xs.items():
        ax.text(x, 0.15, p, ha="center", va="bottom", fontsize=names, fontweight="bold", color=c["text"])
        icon = device_icons.icon_image(device_icons.icon_kind(p), 96, c["icons"])
        ax.add_artist(AnnotationBbox(OffsetImage(icon, zoom=zoom), (x, 1.3 if big else 0.95), frameon=False))
        ax.plot([x, x], [0, bottom], color=c["line"], linestyle="--", linewidth=1)
    for i, (x1, x2, label) in enumerate(steps, start=1):
        y = -i
        ax.annotate("", xy=(x2, y), xytext=(x1, y),
                    arrowprops=dict(arrowstyle="->", lw=lw, color=c["arrow"]))
        ax.text((x1 + x2) / 2, y + 0.12, f"{i}. {label}", ha="center",
                va="bottom", fontsize=labels, color=c["text"])
    if not big:                              # in a video the scene shows the title
        ax.set_title(title, color=c["text"])
    ax.axis("off")
    ax.set_xlim(-0.35, len(participants) - 0.65) if big else ax.set_xlim(-0.6, len(participants) - 0.4)
    ax.set_ylim(bottom - 0.1, 2.0 if big else 1.5)
    boxes = {p: (x - 0.35, 0.1, x + 0.35, 1.35) for p, x in xs.items()}
    boxes.update({f"message {i}": (min(x1, x2), -i - 0.15, max(x1, x2), -i + 0.45)
                  for i, (x1, x2, _) in enumerate(steps, start=1)})
    anchors = _matplotlib_boxes(fig, ax, boxes)

    Path("diagrams").mkdir(exist_ok=True)
    png_file = Path("diagrams") / f"{recipes.file_name('diagrams', _clean_name(name), '.png')}.png"
    fig.savefig(png_file, dpi=150, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    _open_image(png_file)
    return {"saved_to": str(png_file), "message": "Diagram drawn and shown to the student.",
            "anchors": anchors, "label_points": labels}


def draw_packet_header(title: str, fields: list[str], name: str) -> dict:
    """Draw a protocol header (TCP, UDP, IP, ...) as rows of 32 bits, the way
    textbooks show them.
    title: the diagram title, for example 'TCP segment structure'.
    fields: the header fields in order, each written as 'Field name:bits', for
    example ['Source port:16', 'Destination port:16', 'Sequence number:32'].
    Fields are packed into rows of 32 bits. A field bigger than 32 bits, such as
    'Data:64', takes several full rows. Use the correct field sizes from the course
    materials. name: short file name without spaces, for example 'tcp_header'.
    The picture is saved and shown to the student. If the result contains an
    'error', fix the input and call this tool again."""
    return header_picture(title, fields, name)


def header_picture(title, fields, name, big=False):
    """draw_packet_header's picture. big: for a video card (no title, shaped like the
    card, labels big enough to read at 720p: about 19 px once fitted in)."""
    parsed = []
    for f in fields:
        try:
            label, bits = f.rsplit(":", 1)
            bits = int(bits)
            if bits <= 0:
                raise ValueError
        except ValueError:
            return {"error": f"Bad field '{f}'. Use 'Field name:bits', for example 'Checksum:16'."}
        parsed.append((label.strip(), bits))

    # work out where each field goes: (label, start_bit, width, row, height_in_rows)
    items = []
    row, used = 0, 0
    for label, bits in parsed:
        if bits > 32:
            if used > 0:
                row, used = row + 1, 0
            height = -(-bits // 32)
            items.append((label, 0, 32, row, height))
            row += height
        else:
            if used + bits > 32:
                row, used = row + 1, 0
            items.append((label, used, bits, row, 1))
            used += bits
            if used == 32:
                row, used = row + 1, 0
    total_rows = row + (1 if used > 0 else 0)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    c = looks.diagram()                                  # the colours of the chosen look
    size = 16 if big else 8
    fig, ax = plt.subplots(figsize=(11, 5.3) if big else (11, 1.4 + 0.75 * total_rows))
    fig.set_facecolor(c["bg"])
    for i in ((0, 8, 16, 24, 31) if big else range(32)):     # the bit ruler on top
        ax.text(i + 0.5, 0.12, str(i), ha="center", va="bottom", fontsize=size if big else 6, color=c["text"])
    for label, x, w, r, h in items:
        ax.add_patch(Rectangle((x, -(r + h)), w, h, fc=c["box"], ec=c["edge"], lw=1.6 if big else 1.2))
        ax.text(x + w / 2, -(r + h / 2), textwrap.fill(label, width=max(3, int(w * 2.1)) if big else max(5, w)),
                ha="center", va="center", fontsize=size, color=c["text"], linespacing=1.05)
    ax.set_xlim(-0.2, 32.2)
    ax.set_ylim(-total_rows - 0.2, 1.1 if big else 1.0)
    ax.axis("off")
    if not big:                              # in a video the scene shows the title
        ax.set_title(title, color=c["text"])
    anchors = _matplotlib_boxes(fig, ax, {label: (x, -(r + h), x + w, -r) for label, x, w, r, h in items})

    Path("diagrams").mkdir(exist_ok=True)
    png_file = Path("diagrams") / f"{recipes.file_name('diagrams', _clean_name(name), '.png')}.png"
    fig.savefig(png_file, dpi=150, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    _open_image(png_file)
    return {"saved_to": str(png_file), "message": "Header diagram drawn and shown to the student.",
            "anchors": anchors}


# The list we give to the AI
DIAGRAM_TOOLS = [draw_topology, draw_sequence_diagram, draw_packet_header]


# Quick self-test: run `python diagram_tools.py`
if __name__ == "__main__":
    print(draw_sequence_diagram(
        "TCP three-way handshake",
        ["Client", "Server"],
        ["Client -> Server: SYN (seq=x)",
         "Server -> Client: SYN-ACK (seq=y, ack=x+1)",
         "Client -> Server: ACK (ack=y+1)"],
        "test_handshake",
    ))
    print(draw_topology(
        'graph { rankdir=LR; PC1 -- Switch; PC2 -- Switch; Switch -- Router; Router -- Internet; }',
        "test_topology",
    ))
    print(draw_packet_header(
        "TCP segment structure",
        ["Source port:16", "Destination port:16", "Sequence number:32",
         "Acknowledgment number:32", "Header length:4", "Reserved:6", "Flags:6",
         "Receive window:16", "Checksum:16", "Urgent pointer:16",
         "Options:32", "Data:64"],
        "test_tcp_header",
    ))