"""Animations that the tutor makes while it answers, and that play inside the chat.

They are drawn by the page itself (web/player), like the animations of the lessons: in the student's look, sharp on
every screen, with a play button and single steps. No video file is made, so there is nothing to wait for.

Each function gives {"film": ...} in the format of guide_films.py, or {"error": what to repair}. agent.py puts the film
at the place of its marker in the answer.
"""
import math
import re
from itertools import combinations, permutations

import guide_films
import own_lessons


def _film(title, stage, setup, beats, tail=2):
    return {"title": "", "scenes": [{"title": str(title).strip()[:60], "stage": stage, "setup": setup, "beats": beats, "tail": tail}]}


def _beat(say, do, pause=.8):
    return {"say": say, "do": do, "pause": pause}


def message_exchange(title, participants, messages):
    """Who says what to whom, with time going down."""
    if not 2 <= len(participants) <= 5 or not 1 <= len(messages) <= 10:
        return {"error": "Use 2 to 5 participants and 1 to 10 messages."}
    place, beats, last = {str(p).strip(): i for i, p in enumerate(participants)}, [], None
    for m in messages:
        found = re.match(r"^\s*(.+?)\s*->\s*(.+?)\s*:\s*(.+)$", str(m), re.S)
        if not found or found[1] not in place or found[2] not in place or found[1] == found[2]:
            return {"error": f"Bad message format: '{m}'. Use 'Sender -> Receiver: label' with names taken from {participants}."}
        a, b, label = place[found[1]], place[found[2]], " ".join(found[3].split())
        beats.append(_beat(f"{found[1]} → {found[2]}: {guide_films._clean(label)}",
                           [["light", a], *([["gap", 1]] if last not in (None, a) else []),
                            ["send", guide_films._short(label, len(place), abs(b - a)), {"from": a, "to": b, "kind": "" if b > a else "ack"}]], .9))
        last = b
    return {"film": _film(title, "timeline", {"hosts": [[guide_films._icon(p), p[:22]] for p in place], "slope": 70, "gap": 40}, beats)}


def packet_flow(title, nodes, num_packets=4):
    """Packets on their way through routers, one link after the other: store and forward."""
    nodes, count = [str(n).strip() for n in nodes], max(1, min(int(num_packets), 6))
    if not 2 <= len(nodes) <= 6:
        return {"error": "Use 2 to 6 nodes."}
    hops, ids = len(nodes) - 1, [f"n{i}" for i in range(len(nodes))]
    setup = {"nodes": [{"id": i, "icon": guide_films._icon(n) if guide_films._icon(n) != "host" else "laptop", "x": round(k / hops, 3), "y": .45, "label": n[:20]} for k, (i, n) in enumerate(zip(ids, nodes))],
             "links": [[a, b, ""] for a, b in zip(ids, ids[1:])], "area": [150, 250, 1560, 555]}
    beats = []
    for t in range(count + hops - 1):
        on = [(p, t - p) for p in range(count) if 0 <= t - p < hops]
        first, last = on[0], on[-1]
        if t == 0:
            say = f"Packet 1 goes over the first link. {nodes[1]} must have all of it before it sends it on."
        elif len(on) > 1:
            say = f"Now {len(on)} packets are on their way at the same time: packet {first[0] + 1} on link {first[1] + 1}, and packet {last[0] + 1} on link {last[1] + 1}."
        else:
            say = f"Packet {first[0] + 1} is on link {first[1] + 1}."
        if t >= hops:
            say += f" Packet {t - hops + 1} has arrived."
        beats.append(_beat(say, [["send", ids[k], ids[k + 1], f"P{p + 1}"] for p, k in on]))
    beats.append(_beat(f"All {count} packets are there." if count > 1 else "The packet is there.", [["note", ids[-1], f"{count} of {count}", "good"]]))
    return {"film": _film(title, "network", setup, beats)}


def sliding_window(total_packets=10, window_size=4):
    """The window moves on with every ACK."""
    total = max(3, min(int(total_packets), 12))
    size = max(1, min(int(window_size), 6, total))
    near = [["send", str(k), {"seq": k, **({"near": True} if k else {})}] for k in range(size)]
    beats = [_beat(f"The window has {size} place{'s' if size > 1 else ''}. So {'packets 0 to ' + str(size - 1) + ' go' if size > 1 else 'packet 0 goes'} out, one after the other.", near),
             _beat("Now the window is full. The sender has to wait for an ACK.", [["note", 0, "window full", "bad"], *[["got", k, f"+{.25 * k:.2f}"] for k in range(size) if total <= 6]])]
    for k in range(total - size):
        beats.append(_beat(f"ACK {k} comes back. The window moves on by one, and packet {k + size} may go out.",
                           [["ack", f"ACK {k}"], ["window", k + 1, "@moves"], ["send", str(k + size), {"seq": k + size}, "@may"], *([["got", k + size, "@out"]] if total <= 6 else [])]))
    beats.append(_beat(f"All {total} packets have been sent.", [["mood", "happy"]]))
    return {"film": _film(f"A sliding window of {size}", "timeline", {"hosts": [["laptop", "sender"], ["server", "receiver"]], "window": {"size": size, "count": total}, "got": total <= 6}, beats)}


def _ring(names, links):
    """The order of the nodes around a ring in which the fewest links cross. The first one stays the first."""
    def crossings(order):
        at = {n: i for i, n in enumerate(order)}
        spans = [tuple(sorted((at[a], at[b]))) for a, b in links]
        return sum(a < c < b < d or c < a < d < b for (a, b), (c, d) in combinations(spans, 2))
    return min(([names[0], *rest] for rest in permutations(names[1:])), key=crossings) if 3 < len(names) <= 8 else names


def dijkstra(edges, source):
    """Dijkstra's algorithm on the student's own graph. The numbers come from the exact tool."""
    from animation_tools import _read_edge, _what_changes
    from more_tools import dijkstra_shortest_paths
    result = dijkstra_shortest_paths(edges, source)
    if "error" in result:
        return result
    names, source, steps = list(result["shortest_distances"]), str(source).strip(), result["steps"]
    if len(names) > 8:
        return {"error": "Use at most 8 nodes."}
    names.sort(key=lambda n: (n != source, n))            # the source stands on the left
    ids, cost, links = {n: f"n{i}" for i, n in enumerate(names)}, {}, []
    ring = _ring(names, list({tuple(sorted(_read_edge(e)[:2])) for e in edges}))
    for e in edges:
        a, b, c = _read_edge(e)
        c = int(c) if c.is_integer() else round(c, 2)
        cost[a, b] = cost[b, a] = c
        links.append([ids[a], ids[b], str(c)])
    where = {n: (round(.5 - .48 * math.cos(2 * math.pi * k / len(names)), 3), round(.5 - .47 * math.sin(2 * math.pi * k / len(names)), 3)) for k, n in enumerate(ring)}
    setup = {"nodes": [{"id": ids[n], "icon": "router", "x": where[n][0], "y": where[n][1], "label": n[:12]} for n in names], "links": links, "area": [210, 230, 1440, 560]}
    before, done, tree, beats = {n: "infinity" for n in names}, [], [], []
    before[source] = 0
    paths = {n: p.split(" -> ") for n, p in result["shortest_paths"].items() if p != "unreachable"}
    for step in steps:
        now, at = step["distances"], step["node_finalised"]
        done.append(at)
        if len(paths.get(at, [])) > 1:
            tree.append(f"{ids[paths[at][-2]]}-{ids[at]}")
        new = [n for n in names if now[n] != before[n] and n != at]
        say = f"Start at {at}: it costs 0 to be here." if len(done) == 1 else f"{at} is the closest of the rest, so it is finished: {now[at]}."
        if new:
            say += (" Its neighbours: " if len(done) == 1 else f" Through {at}: ") + ", ".join(
                f"{n} costs {now[n]}" if len(done) == 1 else f"{n} costs {now[at]} + {cost.get((at, n), '?')} = {now[n]}" + (f", better than {before[n]}" if before[n] != "infinity" else "") for n in new) + "."
        elif len(done) > 1 and len(done) < len(steps):
            say += " No way through it is shorter."
        beats.append(_beat(say, [["light", *[ids[d] for d in done], *tree], ["note", ids[at], str(now[at]), "good"], *[["note", ids[n], str(now[n]), "", f"+{.6 + .3 * k:.1f}"] for k, n in enumerate(new)]], 1))
        before = dict(now)
    far = max(paths, key=lambda n: len(paths[n]))
    beats.append(_beat(f"Finished. The cheapest way to {far} is {' → '.join(paths[far])}, and it costs {result['shortest_distances'][far]}.",
                       [["light", *[ids[n] for n in paths[far]], *[f"{ids[a]}-{ids[b]}" for a, b in zip(paths[far], paths[far][1:])]]]))
    return {"film": _film(f"Dijkstra from {source}", "network", setup, beats), "calculated": {k: result[k] for k in ("shortest_distances", "shortest_paths")},
            "step_by_step": _what_changes(steps), "explain": "Explain the animation by repeating every line of step_by_step, with all its changes. Do not add, skip or change any."}


def show_animation(title: str, stage: str, things: list[str], steps: list[str], links: list[str] = []) -> dict:
    """Make a small animation that plays inside the chat, for a process, a structure or an example that no other tool and
    no ready picture shows. Use the student's own names and numbers. At most one in an answer.
    title: at most 6 words. stage: network, timeline, board or table.
    network: things are devices, 'id | icon | name' with an icon of laptop, phone, server, router, switch, cloud. links: 'id id'.
      Actions: send a b "label", note a "text" good, light a b, drop b "label", cut a b.
    timeline: things are 2 or 3 computers, 'icon | name'; the first has number 0. Actions: send "label" {"from": 0, "to": 1}, note 1 "text" good.
    board: things are boxes, 'id | text | small text', in reading order; '---' begins a new row. Actions: arrow a b "label", light a, show a, note a "text" warn.
    table: things are first the names of the columns, then the lines, cells separated by |. Actions: row 1, cell 1 2, mark 1 2 good, calc "3 + 4 = 7".
    steps: 3 to 6 strings, each 'a short sentence => action ; action'. The kinds are good, bad and warn. Labels have at most 18 letters.
    Example for board: 'The state is XORed with the key. => arrow s x ; arrow k x'. If the result has an 'error', repair it and call again."""
    parsed = []
    for s in steps:
        say, _, do = str(s).partition("=>")
        parsed.append(own_lessons.Step(say=say.strip(), do=[a.strip() for a in re.split(r';(?=(?:[^"]*"[^"]*")*[^"]*$)', do) if a.strip()]))
    errors = []
    film = own_lessons._film(own_lessons.Animation(title=str(title), stage=str(stage), things=[str(t) for t in things], links=[str(x) for x in links or []], steps=parsed), errors, "animation")
    if film is None:
        return {"error": "The animation does not work yet. " + "; ".join(errors[:6])}
    return {"film": film, **({"left_out": errors[:4]} if errors else {})}


IN_CHAT = {"animate_message_exchange": message_exchange, "animate_packet_flow": packet_flow, "animate_sliding_window": sliding_window, "animate_dijkstra": dijkstra}


def described(text):
    """The description of a tool that made a video, now that it plays inside the chat."""
    text = re.sub(r"Make an ANIMATED video", "Make an ANIMATION, playing inside the chat,", text or "")
    return re.sub(r"\s*The\s+silent\s+video\s+is\s+saved\s+and\s+opened\s+for\s+the\s+student\.", " The result has a marker: write it alone on its own line where the animation helps.", text)
