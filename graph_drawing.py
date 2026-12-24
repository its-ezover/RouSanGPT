"""Network diagrams and flowcharts without Graphviz.

draw_topology (diagram_tools.py) gives its DOT code to the program Graphviz. A phone can't run that program, and not
every computer has it. Then this file reads the DOT code and draws the picture with matplotlib: a flowchart in layers,
like Graphviz does it, a network with every node near its neighbours, the same icons and colours, labels on the links.

    read(dot_code)          -> a Graph: its nodes, links and direction. ValueError says what can't be read
    places(graph)           -> {node: (layer, position in it)}, for a flowchart
    spread(graph)           -> {node: (x, y)}, for a network
    draw(dot_code, png)     -> {node or label: [x1, y1, x2, y2]} in pixels of the picture
"""
import re
import textwrap
from dataclasses import dataclass, field

import device_icons
import looks

_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|<(?:[^<>]|<[^<>]*>)*>|--|->|[A-Za-z0-9_.\x80-\uffff]+|[-+]?\d+(?:\.\d+)?|[{}\[\]=;,:]')
_WORDS = {"graph", "node", "edge"}


@dataclass
class Graph:
    directed: bool = False
    sideways: bool = False                           # rankdir=LR: the layers stand next to each other
    nodes: dict = field(default_factory=dict)        # name -> its attributes, in the order of the code
    links: list = field(default_factory=list)        # (from, to, attributes)


def _tokens(code):
    code = re.sub(r"/\*.*?\*/", " ", re.sub(r"(?m)(?<![:\w])//.*$|^\s*#.*$", " ", code), flags=re.S)
    if len(re.findall(r'(?<!\\)"', code)) % 2:
        raise ValueError('A " is missing.')
    return _TOKEN.findall(code)


def _value(token):
    if token.startswith('"'):
        return token[1:-1].replace('\\"', '"')
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", token[1:-1])).strip() if token.startswith("<") else token


def read(code):
    """The nodes and links of DOT code. Subgraphs are read, but not framed."""
    tokens, at = _tokens(code), 0
    kind = next((i for i, t in enumerate(tokens[:3]) if t.lower() in ("graph", "digraph")), None)
    if kind is None or "{" not in tokens:
        raise ValueError("The code must start with 'graph name {' or 'digraph name {'.")
    if tokens.count("{") != tokens.count("}"):
        raise ValueError("A { or } is missing.")
    graph = Graph(directed=tokens[kind].lower() == "digraph")
    at = tokens.index("{") + 1

    def attributes(at):
        found = {}
        while at < len(tokens) and tokens[at] == "[":
            at += 1
            while at < len(tokens) and tokens[at] != "]":
                if at + 2 < len(tokens) and tokens[at + 1] == "=":
                    found[tokens[at].lower()] = _value(tokens[at + 2])
                    at += 3
                else:
                    at += 1
            at += 1
        return found, at

    defaults = [({}, {})]                            # what "node [...]" and "edge [...]" say, for each open {
    while at < len(tokens):
        token = tokens[at]
        if token == "{":
            defaults.append((dict(defaults[-1][0]), dict(defaults[-1][1])))
            at += 1
        elif token == "}":
            defaults = defaults[:-1] or [({}, {})]
            at += 1
        elif token in ";," or token.lower() == "subgraph":
            at += 1 if token in ";," or tokens[at + 1:at + 2] == ["{"] else 2
        elif token.lower() in _WORDS and tokens[at + 1:at + 2] == ["["]:
            found, at = attributes(at + 1)
            if token.lower() == "graph":
                graph.sideways = graph.sideways or found.get("rankdir", "").upper() in ("LR", "RL")
            else:
                defaults[-1][token.lower() == "edge"].update(found)
        elif tokens[at + 1:at + 2] == ["="]:
            if token.lower() == "rankdir" and at + 2 < len(tokens):
                graph.sideways = _value(tokens[at + 2]).upper() in ("LR", "RL")
            at += 3
        elif token in ("--", "->", "=", "[", "]", ":"):
            raise ValueError(f"'{token}' stands in a wrong place.")
        else:                                        # a node, or a chain of links: A -- B -- C [label="4"]
            chain = [[]]
            while at < len(tokens):
                if tokens[at] == "{":                # A -> {B C}
                    end = tokens.index("}", at)
                    chain[-1] += [_value(t) for t in tokens[at + 1:end] if t not in ";,"]
                    at = end + 1
                else:
                    chain[-1].append(_value(tokens[at]))
                    at += 1
                    while tokens[at:at + 1] == [":"]:        # a port: R1:east
                        at += 2
                if tokens[at:at + 1] and tokens[at] in ("--", "->"):
                    chain.append([])
                    at += 1
                    if at >= len(tokens) or tokens[at] in (";", "}", "[", "--", "->"):
                        raise ValueError("A link has no end.")
                else:
                    break
            found, at = attributes(at)
            for name in (n for group in chain for n in group):
                graph.nodes.setdefault(name, dict(defaults[-1][0]))
            if len(chain) == 1:
                graph.nodes[chain[0][0]].update(found)
            for some, others in zip(chain, chain[1:]):
                graph.links += [(a, b, {**defaults[-1][1], **found}) for a in some for b in others]
    if not graph.nodes:
        raise ValueError("There are no nodes in it.")
    return graph


# ---------- where everything stands ----------

def _layers(graph):
    """{node: layer}: a link goes from one layer to a later one, as far as that is possible."""
    names, after, before = list(graph.nodes), {}, {}
    for a, b, _ in graph.links:
        if a != b:
            after.setdefault(a, []).append(b)
            before.setdefault(b, []).append(a)
    # links that would close a circle are looked at in the other direction
    seen, open_, forward = set(), set(), {n: [] for n in names}

    def visit(first):
        stack = [(first, iter(after.get(first, [])))]
        seen.add(first)
        open_.add(first)
        while stack:
            node, more = stack[-1]
            nxt = next(more, None)
            if nxt is None:
                open_.discard(node)
                stack.pop()
            elif nxt in open_:
                forward[nxt].append(node)
            else:
                forward[node].append(nxt)
                if nxt not in seen:
                    seen.add(nxt)
                    open_.add(nxt)
                    stack.append((nxt, iter(after.get(nxt, []))))
    for n in sorted(names, key=lambda n: (n in before, names.index(n))):
        if n not in seen:
            visit(n)
    layer, waits = dict.fromkeys(names, 0), dict.fromkeys(names, 0)
    for n in names:
        for m in forward[n]:
            waits[m] += 1
    ready = [n for n in names if not waits[n]]
    while ready:
        n = ready.pop(0)
        for m in forward[n]:
            layer[m] = max(layer[m], layer[n] + 1)
            waits[m] -= 1
            if not waits[m]:
                ready.append(m)
    back = {n: [] for n in names}
    for n in names:
        for m in forward[n]:
            back[m].append(n)
    for n in sorted(names, key=lambda n: -layer[n]):         # a start stands right before what it leads to
        if forward[n] and not back[n]:
            layer[n] = min(layer[m] for m in forward[n]) - 1
    low = min(layer.values())
    return {n: v - low for n, v in layer.items()}


def places(graph):
    """{node: (layer, position)}: the nodes of a layer stand near the ones that they are linked to, so few links cross."""
    layer = _layers(graph)
    rows = {}
    for n in graph.nodes:
        rows.setdefault(layer[n], []).append(n)
    near = {n: [] for n in graph.nodes}
    for a, b, _ in graph.links:
        if a != b:
            near[a].append(b)
            near[b].append(a)
    where = {n: i - (len(row) - 1) / 2 for row in rows.values() for i, n in enumerate(row)}

    def crossings():
        ends = [sorted([(layer[a], where[a]), (layer[b], where[b])]) for a, b, _ in graph.links if layer[a] != layer[b]]
        return sum(p[0][0] == q[0][0] and p[1][0] == q[1][0] and (p[0][1] - q[0][1]) * (p[1][1] - q[1][1]) < 0
                   for i, p in enumerate(ends) for q in ends[i + 1:])
    best, least = dict(where), crossings()
    for turn in range(12):
        for k in sorted(rows, reverse=bool(turn % 2)):
            side = [m for m in (k - 1, k + 1) if m in rows]
            pull = {}
            for n in rows[k]:
                some = [where[m] for m in near[n] if layer[m] in side] or [where[m] for m in near[n]] or [where[n]]
                pull[n] = sum(some) / len(some)
            rows[k].sort(key=lambda n: (pull[n], where[n]))
            where.update({n: i - (len(rows[k]) - 1) / 2 for i, n in enumerate(rows[k])})
        if (now := crossings()) < least:
            best, least = dict(where), now
    where = best
    for _ in range(8):                               # then every node moves towards its neighbours, as far as there is room
        for k in sorted(rows):
            row = sorted(rows[k], key=where.get)
            wish = [sum(where[m] for m in near[n]) / len(near[n]) if near[n] else where[n] for n in row]
            spots = []
            for i, w in enumerate(wish):
                spots.append(max(w, spots[-1] + 1) if i else w)
            shift = sum(w - s for w, s in zip(wish, spots)) / len(row)
            where.update({n: s + shift for n, s in zip(row, spots)})
    return {n: (layer[n], where[n]) for n in graph.nodes}


def spread(graph):
    """{node: (x, y)}: two nodes are as far apart as the number of links between them ("stress majorization"). From several
    starts, the picture with the fewest crossing links and with room between the nodes wins."""
    import numpy as np
    names = list(graph.nodes)
    n, index = len(names), {name: i for i, name in enumerate(names)}
    links = sorted({tuple(sorted((index[a], index[b]))) for a, b, _ in graph.links if a != b})
    if n == 1:
        return {names[0]: (0.0, 0.0)}
    far = np.full((n, n), np.inf)
    np.fill_diagonal(far, 0)
    for a, b in links:
        far[a, b] = far[b, a] = 1
    for k in range(n):
        far = np.minimum(far, far[:, k:k + 1] + far[k:k + 1])
    known = far[np.isfinite(far)].max()
    far[~np.isfinite(far)] = known + 1                               # parts without a link between them
    weight = np.divide(1, far ** 2, out=np.zeros_like(far), where=far > 0)
    inverse = np.linalg.pinv(np.diag(weight.sum(1)) - weight)
    rnd, best = np.random.default_rng(7), None

    def crossings(x):
        def side(p, q, r):
            return np.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]))
        return sum(side(x[a], x[b], x[c]) != side(x[a], x[b], x[d]) and side(x[c], x[d], x[a]) != side(x[c], x[d], x[b])
                   for i, (a, b) in enumerate(links) for c, d in links[i + 1:] if len({a, b, c, d}) == 4)

    def tight(x):
        """Nodes that nearly stand on a link they don't belong to."""
        found = 0
        for a, b in links:
            line = x[b] - x[a]
            for k in range(n):
                if k not in (a, b):
                    t = np.clip(((x[k] - x[a]) @ line) / (line @ line + 1e-9), 0, 1)
                    found += np.linalg.norm(x[a] + t * line - x[k]) < .3
        return found
    for start in range(14 if n <= 24 else 4):
        turn = np.arange(n) * 2 * np.pi / n
        x = np.c_[np.cos(turn), np.sin(turn)] * n / 5 if start == 0 else rnd.normal(size=(n, 2)) * n ** .5
        for _ in range(120):
            size = np.linalg.norm(x[:, None] - x[None], axis=2)
            pull = weight * np.divide(far, size, out=np.zeros_like(far), where=size > 1e-9)
            x = inverse @ (np.diag(pull.sum(1)) - pull) @ x
        size = np.linalg.norm(x[:, None] - x[None], axis=2)
        bad = (crossings(x) * 2 + tight(x), float((weight * (size - far) ** 2).sum()))
        if best is None or bad < best[0]:
            best = bad, x
    x = best[1] - best[1].mean(0)
    x = x @ np.linalg.svd(x, full_matrices=False)[2].T               # the long side lies flat, and the first node stands at the left
    x = x * [-1 if x[0, 0] > 0 else 1, 1]
    return {name: (float(x[i, 0]), float(x[i, 1])) for name, i in index.items()}


# ---------- the picture ----------

def _label(name, attributes):
    label = attributes.get("label", name)
    return re.sub(r"\\[nlr]", "\n", label).replace("\\N", name).strip() or name


def _looks_like(name, label, attributes, routing):
    """The icon of a node, or None for a box with words."""
    if "shape" in attributes and attributes["shape"] not in ("none", "plaintext", "plain") or len(label) > 24 or "\n" in label:
        return None
    words = label if "label" in attributes else re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[a-z]{2})(?=\d)", " ", name).replace("_", " ")
    return "router" if routing and len(name) <= 3 else device_icons.icon_kind(words, default=None)


def _label_room(graph):
    return max([len(line) for _, _, x in graph.links for line in re.split(r"\\n|\n", x.get("label", ""))], default=0)


def _layer_places(graph, size):
    """{node: (x, y)} in inches. One step along a layer, and from layer to layer, is as large as the largest nodes need."""
    spots, along, letters = places(graph), 0 if not graph.sideways else 1, _label_room(graph)
    step, deep = 2 * max(s[along] for s in size.values()) + .35, {}
    for n, (layer, _) in spots.items():
        deep[layer] = max(deep.get(layer, 0), size[n][1 - along])
    gap = .75 if not letters else min(.75 + letters * .09, 2.6) if graph.sideways else .95
    at, depth = {}, 0
    for layer in range(max(deep) + 1):
        depth += deep.get(layer, 0)
        at[layer] = depth
        depth += deep.get(layer, 0) + gap
    return {n: ((at[layer], -p * step) if graph.sideways else (p * step, -at[layer])) for n, (layer, p) in spots.items()}


def _network_places(graph, size):
    """{node: (x, y)} in inches: as large as the two nodes need that stand closest to each other, and the label on the shortest link."""
    spots = spread(graph)
    names, scale = list(spots), 1.0
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            wide, high = abs(spots[a][0] - spots[b][0]), abs(spots[a][1] - spots[b][1])
            scale = max(scale, min((size[a][0] + size[b][0] + .25) / max(wide, 1e-6), (size[a][1] + size[b][1] + .25) / max(high, 1e-6)))
    for a, b, more in graph.links:
        long = ((spots[a][0] - spots[b][0]) ** 2 + (spots[a][1] - spots[b][1]) ** 2) ** .5
        room = .5 + min(len(more.get("label", "")) * .1, 1.3)
        if a != b:
            scale = max(scale, min((max(size[a]) + max(size[b]) + room) / max(long, .3), 4))
    return {n: (x * scale, y * scale) for n, (x, y) in spots.items()}


def draw(code, png):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.offsetbox import AnnotationBbox, OffsetImage
    from matplotlib.patches import Ellipse, FancyArrowPatch, FancyBboxPatch, Polygon

    graph, c = read(code), looks.diagram()
    network = not graph.directed and (not graph.sideways or len(graph.links) >= len(graph.nodes))
    routing = any(re.fullmatch(r"\s*\d+(\.\d+)?\s*", x.get("label", "")) for _, _, x in graph.links)
    size, shown = {}, {}                             # in inches: half the width, half the height
    for name, more in graph.nodes.items():
        label = _label(name, more)
        kind = _looks_like(name, label, more, routing)
        text = label if "\n" in label else textwrap.fill(label, 18 if kind else 20)
        lines = text.split("\n")
        wide, high = max(map(len, lines)) * .088 / 2 + .14, len(lines) * .19 / 2 + .13
        if kind:
            wide, high = max(wide, .42), .36 + len(lines) * .1
        elif more.get("shape") == "diamond":
            wide, high = wide * 1.5 + .1, high * 1.7 + .1
        elif more.get("shape") in ("circle", "ellipse", "oval"):
            wide, high = max(wide * 1.25, .38), max(high * 1.25, .32)
        size[name], shown[name] = (max(wide, .36), max(high, .3)), (kind, text)
    xy = _network_places(graph, size) if network else _layer_places(graph, size)

    # how much each link bends: two links between the same nodes lie next to each other, and a link goes around the nodes in its way
    def points_of(a, b, bend):
        (x1, y1), (x2, y2) = xy[a], xy[b]
        cx, cy = (x1 + x2) / 2 + bend * (y2 - y1), (y1 + y2) / 2 - bend * (x2 - x1)
        return [((1 - t) ** 2 * x1 + 2 * t * (1 - t) * cx + t * t * x2, (1 - t) ** 2 * y1 + 2 * t * (1 - t) * cy + t * t * y2)
                for t in (i / 60 for i in range(1, 60))]

    def in_the_way(a, b, bend):
        way = points_of(a, b, bend)
        return sum(any(abs(x - xy[n][0]) < size[n][0] + .04 and abs(y - xy[n][1]) < size[n][1] + .04 for x, y in way)
                   for n in graph.nodes if n not in (a, b))
    pairs, count, bends = {}, {}, []
    for a, b, _ in graph.links:
        pairs[frozenset((a, b))] = pairs.get(frozenset((a, b)), 0) + 1
    for a, b, _ in graph.links:
        key = frozenset((a, b))
        k = count[key] = count.get(key, 0) + 1
        if a == b:
            bends.append(-1.4)
        elif pairs[key] > 1:
            bends.append((.28 if (k % 2) == (a < b) else -.28) * ((k + 1) // 2))
        else:
            bends.append(min((0, .25, -.25, .4, -.4, .6, -.6, .8, -.8, 1, -1, 1.3, -1.3, 1.6, -1.6), key=lambda bend: (in_the_way(a, b, bend), abs(bend))))

    way = [p for (a, b, _), bend in zip(graph.links, bends) if a != b for p in points_of(a, b, bend)]
    round_ = {a for a, b, _ in graph.links if a == b}                 # (a link to itself needs room at the top right)
    left = min([xy[n][0] - size[n][0] for n in xy] + [x - .15 for x, _ in way]) - .2
    right = max([xy[n][0] + size[n][0] + .6 * (n in round_) for n in xy] + [x + .15 for x, _ in way]) + .2
    low = min([xy[n][1] - size[n][1] for n in xy] + [y - .15 for _, y in way]) - .2
    high = max([xy[n][1] + size[n][1] + .6 * (n in round_) for n in xy] + [y + .15 for _, y in way]) + .2
    zoom = min(1.0, 15 / max(right - left, high - low))              # (a very large graph gets smaller, not cut)
    fig = plt.figure(figsize=((right - left) * zoom, (high - low) * zoom))
    fig.set_facecolor(c["bg"])
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(left, right)
    ax.set_ylim(low, high)
    ax.axis("off")
    points = 11 * zoom

    def edge_of(name, towards):
        """Where a line to this point leaves the node."""
        (x, y), (w, h) = xy[name], size[name]
        dx, dy = towards[0] - x, towards[1] - y
        t = min(w / abs(dx) if dx else 9e9, h / abs(dy) if dy else 9e9)
        if graph.nodes[name].get("shape") == "diamond":
            t = 1 / (abs(dx) / w + abs(dy) / h) if dx or dy else 0
        elif graph.nodes[name].get("shape") in ("circle", "ellipse", "oval"):
            t = 1 / ((dx / w) ** 2 + (dy / h) ** 2) ** .5 if dx or dy else 0
        return x + dx * min(t, .48), y + dy * min(t, .48)

    taken = [(xy[n][0] - size[n][0], xy[n][1] - size[n][1], xy[n][0] + size[n][0], xy[n][1] + size[n][1]) for n in graph.nodes]

    ways = [points_of(a, b, bend) if a != b else [] for (a, b, _), bend in zip(graph.links, bends)]

    def free_spot(text, start, over, end, own):
        """The place on the link, as near to its middle as possible, where the label covers no node, no other label and no other link."""
        others = [p for k, way in enumerate(ways) if k != own for p in way]
        lines = text.split("\n")
        wide, high = max(map(len, lines)) * .043 + .09, len(lines) * .085 + .06
        def at(t):
            x, y = ((1 - t) ** 2 * p + 2 * t * (1 - t) * q + t * t * r for p, q, r in zip(start, over, end))
            return x, y, .01 * sum(abs(x - p) < wide and abs(y - q) < high for p, q in others) + sum(max(0, min(x + wide, x2) - max(x - wide, x1)) * max(0, min(y + high, y2) - max(y - high, y1)) for x1, y1, x2, y2 in taken)
        x, y, _ = min((at(t) for t in (.5, .44, .56, .38, .62, .32, .68, .26, .74, .2, .8)), key=lambda spot: round(spot[2], 3))
        taken.append((x - wide, y - high, x + wide, y + high))
        return x, y

    for own, ((a, b, more), bend) in enumerate(zip(graph.links, bends)):
        text = re.sub(r"\\[nlr]", "\n", more.get("label", ""))
        style = "<|-|>" if more.get("dir") == "both" else "-" if more.get("dir") == "none" else "-|>" if graph.directed or more.get("dir") == "forward" else "-"
        dashes = {"dashed": (0, (5, 4)), "dotted": (0, (1, 3))}.get(more.get("style"), "-")
        if a == b:
            (x, y), (w, h) = xy[a], size[a]
            start, end, middle = (x + w * .4, y + h * .9), (x + w * .95, y + h * .3), (x + w + .25, y + h + .3)
        else:
            (x1, y1), (x2, y2) = xy[a], xy[b]
            over = ((x1 + x2) / 2 + bend * (y2 - y1), (y1 + y2) / 2 - bend * (x2 - x1))
            start, end = edge_of(a, over if bend else xy[b]), edge_of(b, over if bend else xy[a])
            middle = free_spot(text, start, over if bend else ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2), end, own) if text else None
            if bend:                                                  # the same curve, also between the edges of the nodes
                dx, dy = end[0] - start[0], end[1] - start[1]
                bend = ((over[0] - (start[0] + end[0]) / 2) * dy - (over[1] - (start[1] + end[1]) / 2) * dx) / (dx * dx + dy * dy or 1)
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle=style, mutation_scale=13 * zoom, lw=1.5 * zoom, color=c["arrow"], linestyle=dashes,
                                     shrinkA=0, shrinkB=0, connectionstyle=f"arc3,rad={bend}", zorder=1))
        if text:
            ax.text(*middle, text, ha="center", va="center", fontsize=points, color=c["text"], zorder=3,
                    bbox={"boxstyle": "round,pad=0.18", "fc": c["bg"], "ec": "none"})
    boxes = {}
    for name, (x, y) in xy.items():
        (kind, text), (w, h), shape = shown[name], size[name], graph.nodes[name].get("shape")
        if kind:
            rows = text.count("\n") + 1
            icon = device_icons.icon_image(kind, 128, c["icons"])
            ax.add_artist(AnnotationBbox(OffsetImage(icon, zoom=.58 * 72 / 128 * zoom), (x, y + rows * .1), frameon=False, pad=0, zorder=2))
            ax.text(x, y - h + rows * .1, text, ha="center", va="center", fontsize=points, color=c["text"], zorder=3)
        else:
            look = {"fc": c["box"], "ec": c["edge"], "lw": 1.4 * zoom, "zorder": 2}
            if shape == "diamond":
                ax.add_patch(Polygon([(x - w, y), (x, y + h), (x + w, y), (x, y - h)], closed=True, **look))
            elif shape in ("circle", "ellipse", "oval"):
                ax.add_patch(Ellipse((x, y), 2 * w, 2 * h, **look))
            else:
                ax.add_patch(FancyBboxPatch((x - w + .06, y - h + .06), 2 * w - .12, 2 * h - .12, boxstyle="round,pad=0.06,rounding_size=0.09", **look))
            ax.text(x, y, text, ha="center", va="center", fontsize=points, color=c["text"], zorder=3)
        dots = 150 * zoom
        box = [round(v, 1) for v in ((x - w - left) * dots, (high - y - h) * dots, (x + w - left) * dots, (high - y + h) * dots)]
        boxes[name] = box
        boxes.setdefault(text.replace("\n", " "), box)
    fig.savefig(png, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    return boxes
