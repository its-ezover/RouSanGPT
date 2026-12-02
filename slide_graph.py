"""Reads the graph of a PowerPoint figure from its shapes, without an AI.

The file has the place of every node name, cost and line (also curves). Each end of a
line belongs to the nearest node, and the costs are matched to the lines so that all of
them together are as close as possible. The answer is only given when it is clear:
every line end is much nearer to one node than to the others, there are as many costs
as links, all nodes are connected, and no other way to match different costs is nearly
as good. Otherwise the answer is None and the reason, never a guess.
"""
import math
import re

_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
MAX_LINKS = 14
CLEAR_END = 0.7              # the nearest node must be this much nearer than the second
CLEAR_COSTS = 0.12           # how much worse another matching must be (in node distances)


def _number(element, name, default=0.0):
    return float(element.get(name, default)) if element is not None else default


class _Map:
    """Where a group puts its children: scale and move, then flip and turn."""

    def __init__(self, parent=None, xfrm=None):
        self.parent, self.xfrm = parent, xfrm

    def __call__(self, x, y):
        if self.xfrm is not None:
            off, ext, ch_off, ch_ext = (self.xfrm.find(_A + t) for t in ("off", "ext", "chOff", "chExt"))
            if ch_off is not None and ch_ext is not None:
                w, h = _number(ext, "cx"), _number(ext, "cy")
                x = _number(off, "x") + (x - _number(ch_off, "x")) * w / (_number(ch_ext, "cx") or 1)
                y = _number(off, "y") + (y - _number(ch_off, "y")) * h / (_number(ch_ext, "cy") or 1)
                x, y = _turn(self.xfrm, x, y)
        return self.parent(x, y) if self.parent else (x, y)


def _turn(xfrm, x, y):
    """Flip and rotate a point of a shape (or group) around its middle."""
    off, ext = xfrm.find(_A + "off"), xfrm.find(_A + "ext")
    cx, cy = _number(off, "x") + _number(ext, "cx") / 2, _number(off, "y") + _number(ext, "cy") / 2
    if xfrm.get("flipH") in ("1", "true"):
        x = 2 * cx - x
    if xfrm.get("flipV") in ("1", "true"):
        y = 2 * cy - y
    angle = math.radians(float(xfrm.get("rot", 0)) / 60000)
    if angle:
        dx, dy = x - cx, y - cy
        x, y = cx + dx * math.cos(angle) - dy * math.sin(angle), cy + dx * math.sin(angle) + dy * math.cos(angle)
    return x, y


def _curve(points, steps=12):
    """Points on a Bezier curve (any degree) after its start."""
    result = []
    for i in range(1, steps + 1):
        t, level = i / steps, points
        while len(level) > 1:
            level = [((1 - t) * a[0] + t * b[0], (1 - t) * a[1] + t * b[1]) for a, b in zip(level, level[1:])]
        result.append(level[0])
    return result


def _line_points(shape):
    """The points of a line, connector or open freeform in its group's coordinates, or
    None (a filled or closed shape, a text box...)."""
    element = shape._element
    properties = element.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}spPr")
    if properties is None:
        return None
    xfrm = properties.find(_A + "xfrm")
    if xfrm is None:
        return None
    off, ext = xfrm.find(_A + "off"), xfrm.find(_A + "ext")
    x, y, w, h = _number(off, "x"), _number(off, "y"), _number(ext, "cx"), _number(ext, "cy")
    preset, custom = properties.find(_A + "prstGeom"), properties.find(_A + "custGeom")
    if preset is not None:
        if preset.get("prst") not in ("line", "straightConnector1"):
            return None
        points = [(x, y), (x + w, y + h)]
    elif custom is not None:
        paths = custom.findall(f"{_A}pathLst/{_A}path")
        if len(paths) != 1:
            return None
        pw, ph = _number(paths[0], "w") or w or 1, _number(paths[0], "h") or h or 1
        raw = []
        for step in paths[0]:
            kind = step.tag.split("}")[-1]
            try:
                new = [(float(p.get("x")), float(p.get("y"))) for p in step.findall(_A + "pt")]
            except (TypeError, ValueError):
                return None                      # a formula instead of a number
            if kind == "moveTo":
                if raw:
                    return None                  # more than one piece
                raw += new
            elif kind == "lnTo":
                raw += new
            elif kind in ("cubicBezTo", "quadBezTo") and raw:
                raw += _curve([raw[-1], *new])
            else:
                return None                      # close, arcTo
        points = [(x + px * w / pw, y + py * h / ph) for px, py in raw]
    else:
        return None
    return [_turn(xfrm, *p) for p in points] if len(points) >= 2 else None


def _collect(shapes, place, nodes, costs, lines):
    for shape in shapes:
        if hasattr(shape, "shapes"):
            xfrm = shape._element.grpSpPr.find(_A + "xfrm")
            _collect(shape.shapes, _Map(place, xfrm), nodes, costs, lines)
            continue
        text = shape.text_frame.text.strip() if shape.has_text_frame else ""
        if re.fullmatch(r"[A-Za-z]|\d+", text):
            middle = place(shape.left + shape.width / 2, shape.top + shape.height / 2)
            (costs if text.isdigit() else nodes).append((text, middle))
        elif not text:
            points = _line_points(shape)
            if points:
                lines.append([place(*p) for p in points])


def _to_line(point, line):
    """The distance from a point to a line of several pieces."""
    best = math.inf
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        dx, dy = bx - ax, by - ay
        size = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((point[0] - ax) * dx + (point[1] - ay) * dy) / size)) if size else 0.0
        best = min(best, math.dist(point, (ax + t * dx, ay + t * dy)))
    return best


def _match(distances, banned=()):
    """The cheapest way to give every cost its own link: (total, [link of each cost])."""
    n = len(distances)
    best = {0: (0.0, [])}
    for i in range(n):
        following = {}
        for used, (total, chosen) in best.items():
            for j in range(n):
                if used >> j & 1 or (i, j) in banned:
                    continue
                new = (total + distances[i][j], chosen + [j])
                key = used | 1 << j
                if key not in following or new[0] < following[key][0]:
                    following[key] = new
        best = following
    return best.get((1 << n) - 1, (math.inf, []))


def read_group(group):
    """(links ['u-v:7', ...], "") of one figure, or (None, why it is not clear)."""
    nodes, costs, lines = [], [], []
    _collect([group], None, nodes, costs, lines)
    names = [name.lower() for name, _ in nodes]
    if len(nodes) < 3 or not costs:
        return None, "not a graph"
    if len(set(names)) != len(names):
        return None, "two nodes have the same name"
    spread = min(math.dist(a[1], b[1]) for i, a in enumerate(nodes) for b in nodes[:i])
    if not spread:
        return None, "two nodes are in the same place"
    links, shapes = [], []
    for line in lines:
        if sum(math.dist(a, b) for a, b in zip(line, line[1:])) < 0.25 * spread:
            continue                             # a part of an icon
        ends = []
        for end in (line[0], line[-1]):
            near = sorted((math.dist(end, middle), name.lower()) for name, middle in nodes)
            ends.append((near[0][1], near[0][0] <= CLEAR_END * near[1][0]))
        if ends[0][0] == ends[1][0]:
            continue                             # it starts and ends at the same node
        if not (ends[0][1] and ends[1][1]):
            return None, f"a line end is between two nodes (near {ends[0][0]} and {ends[1][0]})"
        link = frozenset((ends[0][0], ends[1][0]))
        if link in links:
            return None, "two lines between the same nodes: " + "-".join(sorted(link))
        links.append(link)
        shapes.append(line)
    if len(links) != len(costs):
        return None, f"{len(links)} links but {len(costs)} costs"
    if len(links) > MAX_LINKS:
        return None, "too many links"
    reached, size = {names[0]}, 0
    while size != len(reached):
        size = len(reached)
        for link in links:
            if link & reached:
                reached |= link
    if reached != set(names):
        return None, "not all nodes are connected"

    distances = [[_to_line(middle, line) / spread for line in shapes] for _, middle in costs]
    total, chosen = _match(distances)
    if max(distances[i][j] for i, j in enumerate(chosen)) > 0.6:
        return None, "a cost is far from its line"
    for i, j in enumerate(chosen):
        # the best matching in which this link gets another VALUE
        banned = {(k, j) for k, (value, _) in enumerate(costs) if int(value) == int(costs[i][0])}
        other = _match(distances, banned)[0]
        if other - total < CLEAR_COSTS:
            return None, f"cost {costs[i][0]} could belong to another line (difference {other - total:.2f})"
    return sorted(f"{'-'.join(sorted(links[j]))}:{int(costs[i][0])}" for i, j in enumerate(chosen)), ""
