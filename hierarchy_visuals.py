"""A figure for anything built in levels (the DNS servers, a chain of authorities, networks
inside networks): each level is a row of boxes under the one it belongs to, drawn and lit
while it is told. After the textbook's Figure 2.17, which is its own example.

It draws only what its inputs say, in the look chosen in Settings (visual_kit).
"""
import re

import device_icons
import rich_text as rich
import visual_kit as vk
from visual_kit import H, W, box, center, cross, left, visible

# (Kurose and Ross, Figure 2.17: a portion of the hierarchy of DNS servers)
EXAMPLE = ["not: one central DNS server",
           "Root: root DNS servers",
           "TLD: .com DNS servers | .org DNS servers | .edu DNS servers",
           "Authoritative: facebook.com < .com | amazon.com < .com | pbs.org < .org | nyu.edu < .edu | "
           "umass.edu < .edu",
           "beside: your host > local DNS server"]
LEVELS_MOST, ITEMS_MOST = 5, 6
TOP, BOTTOM, LEFT = 130, H - 50, 270         # the rows; the level names are left of LEFT


def _read(inputs):
    """{"not": text, "levels": [(name, [(item, parent index)])], "beside": [text, ...]}."""
    found = {"not": "", "levels": [], "beside": []}
    for line in inputs:
        name, colon, rest = line.partition(":")
        name, rest = name.strip(), rest.strip()
        if not colon or not name or not rest:
            raise ValueError(f"'{line[:60]}' is not written 'Level name: item | item'")
        if name.lower() == "not":
            found["not"] = rest
        elif name.lower() == "beside":
            found["beside"] = [x.strip() for x in rest.split(">") if x.strip()][:3]
        else:
            found["levels"].append((name, [x.strip() for x in rest.split("|") if x.strip()]))
    if not 2 <= len(found["levels"]) <= LEVELS_MOST:
        raise ValueError(f"give 2 to {LEVELS_MOST} levels, from the top down")
    levels, above = [], []
    for name, items in found["levels"]:
        if not 1 <= len(items) <= ITEMS_MOST:
            raise ValueError(f"level '{name}' needs 1 to {ITEMS_MOST} items")
        row = []
        for j, item in enumerate(items):
            text, _, parent = (x.strip() for x in item.partition("<"))
            at = next((k for k, a in enumerate(above) if parent and a.lower().startswith(parent.lower())), None)
            if parent and above and at is None:
                raise ValueError(f"'{parent}' is not in the level above '{name}'")
            row.append((text, (j * len(above) // len(items) if at is None else at) if above else None))
        levels.append((name, row))
        above = [text for text, _ in row]
    found["levels"] = levels
    return found


def _fit(d, text, size, width):
    while size > 14 and rich.width(d, text, size, False) > width:
        size -= 1
    return size


def _dashed(d, x1, x2, y, color):
    for x in range(int(x1), int(x2), 22):
        d.line([(x, y), (min(x + 12, x2), y)], fill=color, width=2)


def _hierarchy(inputs):
    data = _read(inputs or EXAMPLE)
    levels, instead, beside = data["levels"], data["not"], data["beside"]
    first = 1 if instead else 0                          # the step of the top level
    steps = first + len(levels) + (1 if beside else 0)
    row_h = (BOTTOM - TOP) / (len(levels) + (1 if beside else 0))
    box_h = min(66, row_h * 0.6)

    def places(k):
        """[(x, y, width)] of a level's boxes."""
        n = len(levels[k][1])
        slot = (W - 50 - LEFT) / n
        width = min(300, slot - 16)
        return [(LEFT + slot * (j + 0.5) - width / 2, TOP + row_h * k + (row_h - box_h) / 2, width) for j in range(n)]

    def draw(d, th, cur):
        theme = "dark" if th is vk.DARK else "light"
        if instead and cur is not None and cur <= 0:      # what it is instead of: one box, crossed out
            w, y = 460, H / 2 - 60
            box(d, W / 2 - w / 2, y, w, 120, th, th["mark"] if cur == 0 else None)
            center(d, W / 2, y + 60, instead, _fit(d, instead, 30, w - 100), th, th["text"], True)
            if cur == 0:
                cross(d, W / 2 + w / 2, y, th["bad"], 22, 7)
                vk.part(instead, (W / 2 - w / 2, y, W / 2 + w / 2, y + 120))
            return
        for k, (name, items) in enumerate(levels):
            if not visible(cur, first + k):
                continue
            now, here = cur == first + k, places(k)
            for (text, parent), (x, y, w) in zip(items, here):
                if parent is not None:
                    px, py, pw = places(k - 1)[parent]
                    d.line([(px + pw / 2, py + box_h), (x + w / 2, y)], fill=th["line"], width=3)
            left(d, 50, here[0][1] + box_h / 2, name, _fit(d, name, 28, LEFT - 70), th,
                 th["accent"] if now or cur is None else th["muted"], True)
            size = min(_fit(d, text, 26, w - 16) for (text, _), (_, _, w) in zip(items, here))
            for (text, _), (x, y, w) in zip(items, here):
                box(d, x, y, w, box_h, th, th["mark"] if now else None, th["accent"] if now else None)
                center(d, x + w / 2, y + box_h / 2, text, size, th)
            vk.part(name, (50, here[0][1], here[-1][0] + here[-1][2], here[0][1] + box_h))
        if beside and visible(cur, steps - 1):            # what works with the levels but is not one of them
            now, y0 = cur == steps - 1, TOP + row_h * len(levels)
            y = y0 + (row_h - box_h) / 2
            _dashed(d, 50, W - 50, y0 + 4, th["line"])
            slot = (W - 100 - LEFT) / len(beside)
            for j, text in enumerate(beside):
                w, x = min(340, slot - 60), LEFT + slot * j
                if j:
                    vk.arrow(d, x - slot + w + 8, y + box_h / 2, x - 8, y + box_h / 2, th["accent"], 4)
                box(d, x, y, w, box_h, th, th["mark"] if now else None, th["accent"] if now else None)
                kind = device_icons.icon_kind(text, default=None)
                if kind:
                    device_icons.paste_icon(d, kind, x + 32, y + box_h / 2, 40, theme)
                center(d, x + w / 2 + (18 if kind else 0), y + box_h / 2, text, _fit(d, text, 26, w - 80), th)
            vk.part(beside[-1], (LEFT, y, LEFT + slot * (len(beside) - 1) + min(340, slot - 60), y + box_h))

    def said(items):
        names = [text for text, _ in items]
        return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    texts = ([f"instead of {instead}, the work is split into {len(levels)} levels"] if instead else []) + \
        [("at the top, " if k == 0 else "below it, ") + f"the {name} level: {said(items)}"
         for k, (name, items) in enumerate(levels)] + \
        ([f"beside the levels: {', then '.join(beside)}"] if beside else [])
    order = ", then ".join(name for name, _ in levels)
    board = [f"{len(levels)} levels, from the top down", "each level is split into the one below it"] + \
        [n for n in (name for name, _ in levels) if len(n) <= 60]
    return dict(title="Levels: " + re.sub(r"\s+", " ", order)[:60], steps=steps, per_step=1.8, draw=draw, lit_steps=True,
                result=f"from the top: {order}", step_texts=texts,
                lesson={"why": "splitting the work into levels means no single place has to know or do everything",
                        "terms": [f"{name}: {said(items)}" for name, items in levels], "board": board})


vk.register("hierarchy", "networks", "Anything built in levels, as a tree told from the top down (the DNS servers: root, "
            "TLD, authoritative).", "one text a level, 'Level name: item | item'; 'child < parent' says which box above an "
            "item belongs to; optional 'not: what it replaces' first and 'beside: a > b' last. [] shows the DNS servers "
            "of the textbook's Figure 2.17", _hierarchy)
