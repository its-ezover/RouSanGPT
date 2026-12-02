"""Checks the graph of a slide before it is drawn or solved.

Most graphs are read from the PowerPoint file itself (slide_graph.py): then the AI gets
these exact links, and a tool call with other links is corrected. The rest of this text
is about the other graphs, which the AI reads from the picture.

A PowerPoint figure keeps its node names and link costs as text boxes in one group. That
does not say which link a cost belongs to, but the costs must be the same ones: a missing
or misread cost is always noticed. When the slide also has Dijkstra's table ("7,u"), the
table must come out the same, which also catches most swapped costs. A swap that changes
nothing in the table (or on a slide without a table) cannot be noticed.
"""
import contextvars
import functools
import inspect
import re
from collections import Counter
from pathlib import Path

import slide_graph
import slide_images
from more_tools import _read_edge

MAX_TRIES = 3
_cache = {}
_expected = contextvars.ContextVar("expected_graph", default=None)


def _texts(shapes):
    for shape in shapes:
        if hasattr(shape, "shapes"):
            yield from _texts(shape.shapes)
        elif shape.has_text_frame:
            yield shape.text_frame.text.strip()


def read_slide(name, number):
    """(figures, table) of a slide. figures: [(node names, Counter of costs)];
    table: the entries of Dijkstra's table in reading order, [(7, 'u'), ...]."""
    path = slide_images.MATERIALS / Path(name).name
    if path.suffix.lower() != ".pptx" or not path.is_file():
        return [], []
    info = path.stat()
    key = (path.name, info.st_mtime_ns, info.st_size, number)
    if key not in _cache:
        from pptx import Presentation
        slides = Presentation(path).slides
        figures, table = [], []
        if 1 <= number <= len(slides):
            slide = slides[number - 1]
            for group in (s for s in slide.shapes if hasattr(s, "shapes")):
                texts = list(_texts(group.shapes))
                nodes = {t.lower() for t in texts if re.fullmatch(r"[A-Za-z]", t)}
                costs = Counter(float(t) for t in texts if re.fullmatch(r"\d+", t))
                if len(nodes) >= 3 and sum(costs.values()) >= len(nodes) - 1:
                    figures.append((nodes, costs))
            for text in _texts(slide.shapes):
                table += [(float(d), p.lower()) for d, p in re.findall(r"(?<![\w.])(\d+)\s*,\s*([A-Za-z])(?!\w)", text)]
        _cache[key] = (figures, table)
    return _cache[key]


_links = {}


def read_links(name, number):
    """The exact links of a slide's only graph, read from its shapes, or None when that
    is not clear, or does not fit the slide's own table."""
    path = slide_images.MATERIALS / Path(name).name
    if path.suffix.lower() != ".pptx" or not path.is_file():
        return None
    info = path.stat()
    key = (path.name, info.st_mtime_ns, info.st_size, number)
    if key not in _links:
        _links[key] = None
        figures, table = read_slide(name, number)
        if len(figures) == 1:
            from pptx import Presentation
            slide = Presentation(path).slides[number - 1]
            found = [slide_graph.read_group(g)[0] for g in slide.shapes if hasattr(g, "shapes")]
            found = [links for links in found if links]
            if len(found) == 1 and problem(found[0], table[0][1] if table else "",
                                           [(number, *figures[0], table)]) is None:
                _links[key] = found[0]
    return _links[key]


def describe(slides):
    """The exact graphs of these slides, as text for the AI ("" when there are none)."""
    lines = []
    for source, number in slides:
        try:
            links = read_links(source, number)
        except Exception as e:
            print("  (could not read the slide's shapes:", str(e)[:120], ")")
            continue
        if links:
            lines.append(f"[GRAPH of slide {number}, read by the app from the PowerPoint file. These links are "
                         f"exact: use them, not the picture: {', '.join(links)}]")
    return "\n".join(lines)


def expect(slides):
    """Check the graphs of this answer against these slides ([] or None: no check)."""
    found, exact = [], []
    for source, number in slides or []:
        try:
            figures, table = read_slide(source, number)
            exact.append(read_links(source, number))
        except Exception as e:                   # a check is a bonus: never break the answer
            print("  (could not read the slide's graph:", str(e)[:120], ")")
            continue
        found += [(number, nodes, costs, table if len(figures) == 1 else []) for nodes, costs in figures]
    _expected.set({"figures": found, "failed": 0, "right": None,
                   "exact": exact[0] if exact and all(e == exact[0] for e in exact) else None,
                   "source": next((t[0][1] for _, _, _, t in found if t), "")} if found else None)


def new_model():
    """Another model takes over this answer: the wrong tries of the last one do not count."""
    if _expected.get():
        _expected.get().update(failed=0, right=None)


def _tables(links, source, limit=5000):
    """Every right version of Dijkstra's table, as sets of (distance, node before): when
    nodes tie, either can be next, and an equal path may or may not replace the old one.
    None when there are too many."""
    graph = {}
    for a, b, cost in links:
        graph.setdefault(a, {})[b] = cost
        graph.setdefault(b, {})[a] = cost
    tables, seen = set(), set()
    todo = [({source: (0, "")}, frozenset(), frozenset())]
    while todo:
        best, done, entries = todo.pop()
        state = (frozenset(best.items()), done, entries)
        if state in seen:
            continue
        seen.add(state)
        if len(seen) > limit:
            return None
        open_nodes = [n for n in best if n not in done]
        if not open_nodes:
            tables.add(entries)
            continue
        low = min(best[n][0] for n in open_nodes)
        for node in (n for n in open_nodes if best[n][0] == low):
            versions = [(dict(best), entries)]
            for other, cost in graph.get(node, {}).items():
                if other in done or other == node:
                    continue
                new, old = (low + cost, node), best.get(other)
                if old is None or new[0] < old[0]:
                    versions = [({**b, other: new}, e | {new}) for b, e in versions]
                elif new[0] == old[0]:
                    versions += [({**b, other: new}, e | {new}) for b, e in versions]
            todo += [(b, done | {node}, e) for b, e in versions]
    return tables


def _list(costs):
    return ", ".join(f"{c:g}" for c in sorted(costs.elements()))


def problem(edges, source, figures):
    """What is wrong with these links, or None. A graph with other node names is the
    student's own and is not checked."""
    try:
        links = [_read_edge(e) for e in edges]
    except Exception:
        return None                              # the tool itself explains a bad link
    links = [(a.lower(), b.lower(), float(c)) for a, b, c in links]
    nodes, costs = {n for a, b, _ in links for n in (a, b)}, Counter(c for _, _, c in links)
    same = [f for f in figures if 2 * len(nodes & f[1]) >= len(f[1])]
    if not same:
        return None
    reasons = []
    for number, want_nodes, want_costs, table in same:
        pairs = Counter(frozenset((a, b)) for a, b, _ in links)
        if max(pairs.values()) > 1:
            reason = "The same link is listed twice."
        elif nodes != want_nodes:
            reason = f"The figure's nodes are {', '.join(sorted(want_nodes))}."
        elif costs != want_costs:
            reason = (f"The figure has {sum(want_costs.values())} links with the costs {_list(want_costs)}. "
                      f"You gave {len(links)} links. Missing costs: {_list(want_costs - costs) or 'none'}. "
                      f"Costs that are not there: {_list(costs - want_costs) or 'none'}.")
        else:
            reason = _table_problem(links, (source or "").strip().lower(), table)
        if reason is None:
            return None
        reasons.append(f"Slide {number}: {reason}")
    return " ".join(dict.fromkeys(reasons))


def _table_problem(links, source, table):
    if len(table) < 4 or source != table[0][1]:
        return None                              # no table, or it starts from another node
    direct = {c for a, b, c in links if source in (a, b)}
    if direct != {d for d, p in table if p == source}:
        return f"In the slide's table the links of {source} do not cost what you gave."
    possible = _tables(links, source)
    if possible is not None and frozenset(table) not in possible:
        return ("The costs are right, but the slide's table comes out differently, so some costs are on "
                "the wrong links.")
    return None


def _graph_of(tool, args):
    """(links, source) of a tool call, or None when it draws no Dijkstra graph."""
    if "edges" in args:
        return list(args["edges"] or []), args.get("source", "")
    if tool in ("draw_explainer", "animate_explainer") and args.get("kind") == "dijkstra_table":
        inputs = list(args.get("inputs") or [])
        return (inputs[1:], inputs[0]) if inputs else (None, "")
    return None


def _pairs(links):
    return {(frozenset((a.lower(), b.lower())), float(c)) for a, b, c in map(_read_edge, links)}


def _other_links(links, exact):
    """Are these links of the slide's graph, but not the exact ones? (A graph with other
    node names is the student's own.)"""
    if links is None:
        return True
    try:
        mine, right = _pairs(links), _pairs(exact)
    except Exception:
        return True                              # links that cannot be read
    names, want = ({n for pair, _ in p for n in pair} for p in (mine, right))
    return 2 * len(names & want) >= len(want) and (mine != right or len(links) != len(exact))


def _with_links(arguments, links, source, usual):
    """The tool's arguments with these links, and a source that is in the graph."""
    names = sorted({n for link in links for n in link.split(":")[0].split("-")})
    by_name = {n.lower(): n for n in names}
    source = by_name.get((source or "").strip().lower()) or by_name.get(usual) or names[0]
    new = dict(arguments)
    if "edges" in new:
        new.update(edges=list(links), source=source)
    else:
        new["inputs"] = [source, *links]
    return new


def checked(func):
    """Wrap a tool: links that do not match the slide being discussed are refused, and
    the AI is told what does not fit, so that it looks at the picture again."""
    signature = inspect.signature(func)

    @functools.wraps(func)
    def tool(*args, **kwargs):
        expected = _expected.get()
        if not expected:
            return func(*args, **kwargs)
        bound = signature.bind(*args, **kwargs)
        graph = _graph_of(func.__name__, bound.arguments)
        if graph is None:
            return func(*args, **kwargs)
        links, source = graph
        if expected["exact"] and _other_links(links, expected["exact"]):
            print("  (graph check: using the exact links of the slide)", flush=True)
            return func(**_with_links(bound.arguments, expected["exact"], source, expected["source"]))
        wrong = "Write out the slide's own links; [] is another example." if links is None \
            else problem(links, source, expected["figures"])
        if not wrong:
            expected["failed"] = 0
            # (the first accepted links stay, so that one answer never shows two graphs)
            expected["right"] = expected["right"] or list(links)
            return func(*args, **kwargs)
        if expected["right"]:
            # After a graph was accepted, an error made the AI say that it was unsure about
            # it. So a wrong extra call gets the links that were accepted in this answer.
            print(f"  (graph check: {wrong} Using the links accepted before.)", flush=True)
            return func(**_with_links(bound.arguments, expected["right"], source, expected["source"]))
        expected["failed"] += 1
        print(f"  (graph check: {wrong})", flush=True)
        if expected["failed"] >= MAX_TRIES:
            return {"error": f"Nothing was made. {wrong} Do not try again: tell the student that you could not "
                             "read the figure's links for sure, list the links you read, and ask for the right ones."}
        return {"error": f"Nothing was made. {wrong} Look at the picture again, follow every line from end to "
                         "end, and call the tool again with all the links."}
    return tool
