import math
import re
import subprocess
import tempfile
import threading
import time
from functools import lru_cache
from pathlib import Path

from PIL import ImageDraw, ImageFont

import binaries
import cancel
import device_icons
import looks
import recipes
import settings
from more_tools import _read_edge, dijkstra_shortest_paths

W, H, FPS = 1280, 720, 30
ANIMATION_TIMEOUT = 1800       # seconds the animation's FFmpeg may take (drawing + encoding); beyond that it hung
BG = "#0f172a"
PALETTE = ["#38bdf8", "#a78bfa", "#f472b6", "#fb923c", "#facc15", "#4ade80"]
_CAPTURE = None   # video_tools uses this to borrow the drawing code
# Taken while a video borrows the drawing code, and by Settings > Look's redraw, so the
# two never use "capture" mode at the same time
RENDER_LOCK = threading.RLock()

# ---------- Drawing helpers ----------

@lru_cache(maxsize=None)
def font_path(bold=False):
    """DejaVu Sans, which comes with matplotlib. Imported here, not at the top:
    the first import builds a font list, which would slow down every app start."""
    from matplotlib import font_manager
    if bold:
        return font_manager.findfont(font_manager.FontProperties(family="DejaVu Sans", weight="bold"))
    return font_manager.findfont("DejaVu Sans")


INTER = Path(__file__).resolve().parent / "web" / "fonts"      # the letters of the page, for the drawings too


@lru_cache(maxsize=None)
def _signs(name):
    """The signs that a font file has (Inter has no superscript letters, for example)."""
    from fontTools.ttLib import TTFont                          # (comes with matplotlib)
    with TTFont(INTER / name, lazy=True) as f:
        return frozenset(f.getBestCmap())


class _Letters(ImageFont.FreeTypeFont):
    """Inter, and DejaVu Sans for a text with a sign that Inter does not have."""

    def _for(self, text):
        return super() if all(ord(c) in self.signs or c == "\n" for c in text) else self.other

    def getmask2(self, text, *args, **kwargs):
        return self._for(text).getmask2(text, *args, **kwargs)

    def getlength(self, text, *args, **kwargs):
        return self._for(text).getlength(text, *args, **kwargs)

    def getbbox(self, text, *args, **kwargs):
        return self._for(text).getbbox(text, *args, **kwargs)


@lru_cache(maxsize=None)
def font(size, bold=False):
    other, name = ImageFont.truetype(font_path(bold), size), "Inter-Bold.ttf" if bold else "Inter-Medium.ttf"
    if not (INTER / name).is_file():
        return other
    letters = _Letters(str(INTER / name), size)
    letters.signs, letters.other = _signs(name), other
    return letters


@lru_cache(maxsize=None)
def mono_font(size, bold=False):
    """DejaVu Sans Mono (comes with matplotlib), for the Cybercore look."""
    from matplotlib import font_manager
    path = font_manager.findfont(font_manager.FontProperties(family="DejaVu Sans Mono",
                                                             weight="bold" if bold else "normal"))
    return ImageFont.truetype(path, size)


def ease(x):
    """Smooth start and stop: turns 0..1 into a gentle curve."""
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


# ---------- the look (Settings > Look, see looks.py) ----------

def aero_background(light=False):
    return looks.background("aero", light)


def gloss_rect(d, xy, radius, fill, outline=None, width=1, light=False):
    """A box in the chosen look's style (flat, glossy, neon or candy)."""
    looks.box(d, xy, radius, fill, outline, width, light)


def frame_title(d, title, light=False):
    looks.title(d, title, None, light)


def new_frame(title):
    """A frame in the chosen look: its background, top bar and title."""
    look = looks.current()
    img = looks.background(look, False).copy()
    d = ImageDraw.Draw(img)
    looks.title(d, title, look, False)
    return img, d


def render_video(frame_fn, duration, out_path, overlay=None):
    """_render_video, ended at once when the student presses Stop."""
    cancel.check()
    try:
        _render_video(frame_fn, duration, out_path, overlay)
    except RuntimeError:
        cancel.check()                                 # FFmpeg was stopped, it did not fail
        raise
    cancel.check()


def _feed(proc, frame_fn, total, watchdog):
    """Draw the frames and write them to FFmpeg."""
    try:
        previous, data = None, b""
        for i in range(total):
            if i % 90 == 0:
                print(f"  (drawing frames {i}/{total}...)", flush=True)
            cancel.check()
            frame = frame_fn(i / FPS)
            if frame is not previous:      # the same picture as before (a held step): same bytes
                previous = frame
                if frame.mode != "RGB":
                    frame = frame.convert("RGB")
                if frame.size != (W, H):
                    raise ValueError(f"a frame is {frame.size[0]}x{frame.size[1]}, not {W}x{H}")
                data = frame.tobytes()
            proc.stdin.write(data)
        proc.stdin.close()
    except BrokenPipeError:
        pass                                       # FFmpeg stopped (or was stopped): see below
    except BaseException:
        watchdog.cancel()
        proc.kill()
        proc.wait()
        raise


def _render_video(frame_fn, duration, out_path, overlay=None):
    """Draw every frame with frame_fn(time_in_seconds) and hand it straight to FFmpeg,
    which makes the MP4 while the next frames are drawn (no picture files in between).
    overlay: (picture pattern, x, y, fps) of a strip laid over the frames (the mascot)."""
    total = int(duration * FPS)
    extra = []
    if overlay:
        pattern, x, y, fps = overlay
        extra = ["-framerate", str(fps), "-i", str(pattern), "-filter_complex",
                 f"[0:v][1:v]overlay={x}:{y}:eof_action=repeat,format=yuv420p[v]", "-map", "[v]"]
    cmd = [binaries.require_tool("ffmpeg"), "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-framerate", str(FPS),
           "-i", "-", *extra, *binaries.x264_args(settings.light_videos()), str(out_path)]
    with tempfile.TemporaryFile() as errors:          # a file, so FFmpeg can never block on it
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                stderr=errors, **binaries.NO_WINDOW)
        hung = threading.Event()

        def stop_hung():                               # the deadline passed: stop FFmpeg. This also frees
            hung.set()                                 # a frame write stuck on a full pipe (BrokenPipeError)
            proc.kill()
        watchdog = threading.Timer(ANIMATION_TIMEOUT, stop_hung)   # drawing + encoding, from the start
        watchdog.daemon = True
        watchdog.start()
        with cancel.stops(proc.kill):
            _feed(proc, frame_fn, total, watchdog)
            while proc.poll() is None and not hung.is_set():   # encoding the last frames; the watchdog
                time.sleep(0.2)                                # still bounds it
        watchdog.cancel()
        if hung.is_set():
            proc.wait()
            raise RuntimeError(f"animation ffmpeg hung and was stopped after {ANIMATION_TIMEOUT} s")
        if proc.returncode != 0:
            errors.seek(0)
            raise RuntimeError("ffmpeg failed: " + errors.read().decode(errors="replace")[-300:])


def _clean_name(name):
    return re.sub(r"[^A-Za-z0-9_-]+", "", name) or "animation"


def _open_file(path):
    binaries.open_file(path)


def _simplified(result, asked, shown):
    """Tell the AI when the numbers were made smaller than the student asked (the
    animation has limits), so it says so instead of claiming the numbers asked for."""
    if asked != shown and isinstance(result, dict) and "error" not in result:
        result["simplified"] = (f"The animation can't show {asked}: it shows {shown} instead. Tell the "
                                "student it was simplified to fit, and that the idea is the same.")
    return result


def _finish(name, frame_fn, duration, step_times=None, anchors=None):
    """step_times: when each step of the animation starts (the videos time them to the
    voice, see video_beats.py), or None when its steps overlap. anchors: the parts that
    can be pointed at, {name: (x1, y1, x2, y2)} in pixels, or {name: function(time) -> box}
    for a part that moves."""
    if _CAPTURE is not None:      # video_tools only wants the drawing function
        _CAPTURE.append((frame_fn, duration, step_times, anchors or {}))
        return {"captured": True}
    Path("animations").mkdir(exist_ok=True)
    out = Path("animations") / f"{recipes.file_name('animations', _clean_name(name), '.mp4')}.mp4"
    try:
        render_video(frame_fn, duration, out)
    except Exception as e:
        return {"error": f"Could not make the animation: {e}"}
    _open_file(out)
    return {"saved_to": str(out), "duration_seconds": round(duration, 1),
            "message": "Animation created and opened for the student."}

# ---------- 1. Message exchange ----------

def message_label_least(bare):
    """The smallest font (frame pixels) of a message label: MESSAGE_LABEL_PX at 720p once
    the frame is scaled into the video's picture card (bare), else 15."""
    if not bare:
        return 15
    import math
    import video_rules
    return math.ceil(video_rules.MESSAGE_LABEL_PX / video_rules.ANIM_CARD_SCALE)


def _two_lines(text):
    """The text split at the space nearest its middle."""
    spaces = [i for i, ch in enumerate(text) if ch == " "]
    if not spaces:
        return [text]
    cut = min(spaces, key=lambda i: abs(i - len(text) / 2))
    if re.fullmatch(r"\d+\.", text[:cut]):          # "8. 128.119.245.12": never its number alone on a line
        return [text]
    return [text[:cut], text[cut + 1:]]


def animate_message_exchange(title: str, participants: list[str],
                             messages: list[str], name: str = "message_exchange") -> dict:
    """Make an ANIMATED video of a message exchange, for example a TCP three-way
    handshake, a DNS lookup, an HTTP request, DHCP or ARP. The arrows appear one by
    one between the parties. title: the animation title. participants: the parties
    from left to right, for example ["Client", "Server"]. messages: at most 8 steps
    in time order, each written exactly as 'Sender -> Receiver: label', for example
    'Client -> Server: SYN (seq=x)'. name: short file name without spaces. The silent
    video is saved and opened for the student. If the result contains an 'error',
    fix the input and call this tool again."""
    if not 2 <= len(participants) <= 5 or not 1 <= len(messages) <= 8:
        return {"error": "Use 2 to 5 participants and 1 to 8 messages."}
    index = {p: i for i, p in enumerate(participants)}
    steps = []
    for msg in messages:
        try:
            route, label = msg.split(":", 1)
            sender, receiver = [s.strip() for s in route.split("->")]
            steps.append((index[sender], index[receiver], label.strip()))
        except (ValueError, KeyError):
            return {"error": f"Bad message format: '{msg}'. Use 'Sender -> Receiver: label' "
                             f"with names taken from {participants}."}

    per_msg = 1.6
    n = len(participants)

    def layout(bare):
        """(xs, icon y, icon size, lifeline top, first arrow y, step, bottom, text size). Bare
        (in a video's picture card, which has the title): no title, bigger, the arrows
        spread over the whole height so the card is filled."""
        if bare:
            xs = [int(170 + i * (W - 340) / (n - 1)) for i in range(n)]
            bottom = H - 40
            step_h = min(130, (bottom - 250) / len(steps))
            return xs, 95, 84, 165, 230, step_h, min(bottom, int(230 + len(steps) * step_h)), 30
        xs = [int(180 + i * (W - 360) / (n - 1)) for i in range(n)]
        return xs, 150, 64, 210, 280, min(90, (H - 50 - 250 - 20) / len(steps)), H - 50, 24

    placed = {}                                     # bare? -> [(y of the arrow, label lines, font size)]

    def rows(bare):
        """Where each arrow is and how its label is written. The arrows are evenly spaced; when a
        label on two lines would touch the arrow or label above it, each row gets the height its
        own label needs instead (and the rest is shared), so no text covers another."""
        if bare in placed:
            return placed[bare]
        xs, _, _, line_top, first, step_h, _, size = layout(bare)
        least, said = message_label_least(bare), []     # never under 16 px at 720p (video_rules)
        for k, (s, r, label) in enumerate(steps):
            text, fit, room = f"{k + 1}. {label}", size, abs(xs[r] - xs[s]) - 24
            while fit > least and font(fit).getlength(text) > room:   # it fits between the parties
                fit -= 1
            said.append(([text] if font(fit).getlength(text) <= room else _two_lines(text), fit))

        def tall(k):                                    # the label above its arrow, and the arrow's head
            return 12 + len(said[k][0]) * (said[k][1] + 4) + 10
        ys = [int(first + k * step_h) for k in range(len(steps))]
        top, end = line_top + 8, H - (34 if bare else 50)
        if ys[0] - tall(0) + 10 < line_top or any(b - a < tall(k + 1) for k, (a, b) in enumerate(zip(ys, ys[1:]))):
            spare = max(0.0, end - top - sum(tall(k) for k in range(len(steps)))) / len(steps)
            squeeze = min(1.0, (end - top) / sum(tall(k) for k in range(len(steps))))
            y, ys = float(top), []
            for k in range(len(steps)):
                y += tall(k) * squeeze + min(spare, 40)
                ys.append(int(y - 10))
        placed[bare] = [(y, lines, fit) for y, (lines, fit) in zip(ys, said)]
        return placed[bare]

    def frame(t):
        import visual_kit
        bare = bool(visual_kit._BARE[0])
        xs, icon_y, icon, line_top, _, _, bottom, size = layout(bare)
        where = rows(bare)
        bottom = max(bottom, where[-1][0] + 20)
        if bare:
            th = visual_kit.bare_theme()
            img, d = visual_kit.canvas(title, th)
            text, line = th["text"], th["line"]
            packets = [th["accent"], th["second"], th.get("good", th["accent"]), th.get("bad", th["second"])]
            theme = "light" if th is visual_kit.LIGHT else "dark"
        else:
            img, d = new_frame(title)
            c = looks.anim()
            text, line, packets, theme = c["text"], c["line"], c["packets"], "dark"
        for pname, x in zip(participants, xs):
            device_icons.device(d, pname, x, icon_y, icon, theme, text, size - 2)
            d.line([(x, line_top), (x, bottom)], fill=line, width=3)
        for k, (s, r, _) in enumerate(steps):
            start = 0.6 + k * per_msg
            if t < start:
                break
            p = min(1.0, (t - start) / (per_msg * 0.6))
            y, lines, fit = where[k]
            x1, x2 = xs[s], xs[r]
            xe = x1 + (x2 - x1) * ease(p)
            color = packets[k % len(packets)]
            d.line([(x1, y), (xe, y)], fill=color, width=6 if bare else 5)
            direction = 1 if x2 >= x1 else -1
            d.polygon([(xe, y), (xe - direction * 18, y - 10), (xe - direction * 18, y + 10)],
                      fill=color)
            if p > 0.25:
                for j, part in enumerate(reversed(lines)):              # a long label: 2 lines, not tiny
                    d.text(((x1 + x2) / 2, y - 12 - j * (fit + 4)), part, font=font(fit), fill=text, anchor="ms")
        return img

    def anchor(name):
        """A part's box at time t, in the frame drawn then (bare or not); a message's box
        only once its arrow is drawn (a highlight waits for it)."""
        def box(t):
            import visual_kit
            bare = bool(visual_kit._BARE[0])
            xs, icon_y, icon, _, _, _, _, size = layout(bare)
            if name in participants:
                x = xs[participants.index(name)]
                return (x - 70, icon_y - icon / 2 - 6, x + 70, icon_y + icon / 2 + size * 1.2)
            k = int(name.split()[-1]) - 1
            if t < 0.6 + k * per_msg:
                return None
            s, r, _ = steps[k]
            y, lines, fit = rows(bare)[k]
            return (min(xs[s], xs[r]), y - max(size, len(lines) * (fit + 4)) - 14, max(xs[s], xs[r]), y + 12)
        return box

    anchors = {p: anchor(p) for p in participants}
    anchors.update({f"message {k + 1}": anchor(f"message {k + 1}") for k in range(len(steps))})
    return _finish(name, frame, 0.6 + len(steps) * per_msg + 1.5,
                   [0.6 + k * per_msg for k in range(len(steps))], anchors)


# ---------- 2. Packet flow (store-and-forward) ----------

FLOW_HOP, FLOW_PAUSE, FLOW_GAP, FLOW_START = 1.4, 0.3, 0.7, 0.6     # seconds


def packet_flow_events(nodes, num_packets):
    """[(time, text)] of a packet flow, in time order: when each packet starts each hop
    (it has fully arrived at the device before: store and forward), then the delivery."""
    n, num_packets = len(nodes), max(1, min(int(num_packets), 6))
    seg = FLOW_HOP + FLOW_PAUSE
    events = []
    for p in range(num_packets):
        for h in range(n - 1):
            at = FLOW_START + p * FLOW_GAP + h * seg
            if h == 0:
                text = f"packet {p + 1} leaves {nodes[0]} for {nodes[1]}"
            else:
                text = (f"packet {p + 1} has fully arrived at {nodes[h]}, which only now sends it on to "
                        f"{nodes[h + 1]}")
            events.append((at, text))
    end = FLOW_START + (num_packets - 1) * FLOW_GAP + (n - 1) * seg
    events.sort()
    events.append((end, f"all {num_packets} packet{'s' if num_packets > 1 else ''} reached {nodes[-1]}"))
    return events


def animate_packet_flow(title: str, nodes: list[str], num_packets: int = 4,
                        name: str = "packet_flow") -> dict:
    """Make an ANIMATED video of packets travelling from a source through routers to
    a destination with store-and-forward, so the student sees pipelining. title: the
    animation title. nodes: the devices in order from source to destination, for
    example ["Source", "Router 1", "Router 2", "Destination"] (2 to 6 nodes).
    num_packets: from 1 to 6. name: short file name without spaces. The silent video
    is saved and opened for the student."""
    n = len(nodes)
    asked = int(num_packets)
    num_packets = max(1, min(asked, 6))
    if not 2 <= n <= 6:
        return {"error": "Use 2 to 6 nodes."}
    xs = [int(150 + i * (W - 300) / (n - 1)) for i in range(n)]
    y = 360
    hop_time, pause, gap = FLOW_HOP, FLOW_PAUSE, FLOW_GAP
    seg = hop_time + pause

    def frame(t):
        img, d = new_frame(title)
        c = looks.anim()
        for i in range(n - 1):
            d.line([(xs[i], y), (xs[i + 1], y)], fill=c["line"], width=6)
        delivered = 0
        for p in range(num_packets):
            elapsed = t - (FLOW_START + p * gap)
            if elapsed < 0:
                continue
            hop = int(elapsed // seg)
            if hop >= n - 1:
                delivered += 1
                continue
            frac = min(1.0, (elapsed - hop * seg) / hop_time)
            x = xs[hop] + (xs[hop + 1] - xs[hop]) * frac
            gloss_rect(d, [x - 24, y - 20, x + 24, y + 20], 6, c["packets"][p % len(c["packets"])])
            d.text((x, y), str(p + 1), font=font(22, True), fill=c["bg"], anchor="mm")
        for node, x in zip(nodes, xs):      # drawn last, so packets "enter" the devices
            device_icons.device(d, node, x, y, 104, "dark", c["text"], 24)
        d.text((W // 2, 560), f"Packets delivered: {delivered} / {num_packets}",
               font=font(32, True), fill=c["good"], anchor="mm")
        d.text((W // 2, 620), "Each router receives the whole packet before forwarding it",
               font=font(22), fill=c["muted"], anchor="mm")
        return img

    return _simplified(_finish(name, frame, FLOW_START + (num_packets - 1) * gap + (n - 1) * seg + 1.5,
                   [at for at, _ in packet_flow_events(nodes, num_packets)],
                   anchors={node: (x - 60, y - 58, x + 60, y + 70) for node, x in zip(nodes, xs)}),
                       f"{asked} packets", f"{num_packets} packets")


# ---------- 3. Sliding window ----------

def animate_sliding_window(total_packets: int = 10, window_size: int = 4,
                           name: str = "sliding_window") -> dict:
    """Make an ANIMATED video of a sliding window protocol: the sender transmits
    packets inside the window and the window slides forward as acknowledgements
    arrive. total_packets: from 3 to 12. window_size: from 1 to 6 (1 means
    stop-and-wait). name: short file name without spaces. The silent video is saved
    and opened for the student."""
    total = max(3, min(int(total_packets), 12))
    win = max(1, min(int(window_size), 6, total))
    asked = f"window {int(window_size)} with {int(total_packets)} packets"
    round_len = 1.2
    box_w, gap = 70, 18
    start_x = (W - (total * box_w + (total - 1) * gap)) // 2
    y = 320

    def frame(t):
        img, d = new_frame(f"Sliding window (window size = {win})")
        c = looks.anim()
        r_float = max(0.0, (t - 0.8) / round_len)
        r = int(r_float)
        frac = r_float - r
        if r >= total:
            acked, left = total, float(total)
        else:
            acked = r + (1 if frac >= 0.5 else 0)
            left = r + (ease((frac - 0.5) / 0.5) if frac >= 0.5 else 0.0)
        sent = min(acked + win, total)

        for i in range(total):
            x = start_x + i * (box_w + gap)
            if i < acked:
                color = c["good"]          # acknowledged
            elif i < sent:
                color = c["waiting"]       # sent, waiting for the ACK
            else:
                color = c["line"]          # not sent yet
            gloss_rect(d, [x, y, x + box_w, y + box_w], 8, color)
            d.text((x + box_w / 2, y + box_w / 2), str(i), font=font(26, True),
                   fill=c["bg"], anchor="mm")
        wx = start_x + min(left, total - win) * (box_w + gap) - 8   # it stops at the last packet
        ww = win * (box_w + gap) - gap + 16
        d.rounded_rectangle([wx, y - 14, wx + ww, y + box_w + 14], radius=12,
                            outline=c["accent"], width=5)
        d.text((wx + ww / 2, y - 26), "window", font=font(24, True), fill=c["accent"], anchor="ms")
        d.text((W // 2, 500), f"base = {acked}      next packet to send = {sent}",
               font=font(30, True), fill="white", anchor="mm")
        for k, (color, label) in enumerate([(c["good"], "acknowledged"),
                                            (c["waiting"], "sent, waiting for ACK"),
                                            (c["line"], "not sent yet")]):
            lx = 100 + k * 335                # clear of the mascot in a video's corner
            gloss_rect(d, [lx, 590, lx + 28, 618], 5, color)
            d.text((lx + 42, 604), label, font=font(24), fill=c["text"], anchor="lm")
        return img

    def window_box(t):
        r_float = max(0.0, (t - 0.8) / round_len)
        r, frac = int(r_float), r_float - int(r_float)
        left = float(total) if r >= total else r + (ease((frac - 0.5) / 0.5) if frac >= 0.5 else 0.0)
        wx = start_x + min(left, total - win) * (box_w + gap) - 8
        return (wx, y - 14, wx + win * (box_w + gap) - gap + 16, y + box_w + 14)
    anchors = {f"packet {i}": (start_x + i * (box_w + gap), y, start_x + i * (box_w + gap) + box_w, y + box_w)
               for i in range(total)}
    anchors["window"] = window_box
    return _simplified(_finish(name, frame, 0.8 + total * round_len + 1.5, [0.8 + r * round_len for r in range(total)],
                               anchors), asked, f"window {win} with {total} packets")


# ---------- 4. Dijkstra ----------

def _what_changes(steps):
    """Dijkstra's steps in words: what each one changes (the AI overlooked changes when
    it had to compare the lists of distances itself)."""
    lines, before = [], None
    for s in steps:
        now, node = s["distances"], s["node_finalised"]
        if before is None:
            known = [f"{n} = {d}" for n, d in now.items() if n != node and d != "infinity"]
            lines.append(f"Start: add {node} (cost 0). Its links give: {', '.join(known) or 'nothing'}.")
        else:
            changed = [f"{n}: {before[n]} -> {d}" for n, d in now.items() if d != before[n]]
            lines.append(f"Add {node} (cost {now[node]}). Changes: {', '.join(changed) or 'none'}.")
        before = now
    return lines


def animate_dijkstra(edges: list[str], source: str, name: str = "dijkstra") -> dict:
    """Make an ANIMATED video of Dijkstra's shortest-path algorithm on a network
    graph. Each step finalises the closest node, updates the distances of its
    neighbours, and in the end the shortest-path tree is highlighted. edges: the
    links, each written as 'A-B:cost', for example ['A-B:2', 'A-C:5', 'B-C:1']
    (at most 8 nodes). source: the starting node. name: short file name without
    spaces. The silent video is saved and opened for the student."""
    result = dijkstra_shortest_paths(edges, source)
    if "error" in result:
        return result
    nodes = list(result["shortest_distances"].keys())
    if len(nodes) > 8:
        return {"error": "Use at most 8 nodes."}
    steps = result["steps"]
    source = source.strip()

    links = []
    for e in edges:                      # the same reader as the tool ('R-1->R-2:3' works too)
        a, b, cost = _read_edge(e)
        links.append((a, b, str(int(cost)) if cost.is_integer() else f"{cost:g}"))
    tree = set()
    for path in result["shortest_paths"].values():
        if path != "unreachable":
            parts = path.split(" -> ")
            tree.update(frozenset((u, v)) for u, v in zip(parts, parts[1:]))

    cx, cy, rad = W // 2, 428, 182
    pos = {}
    for i, node in enumerate(nodes):
        angle = 2 * math.pi * i / len(nodes) - math.pi / 2
        pos[node] = (cx + rad * math.cos(angle), cy + rad * math.sin(angle))
    step_len = 2.2

    def frame(t):
        img, d = new_frame("Dijkstra's shortest path algorithm")
        c = looks.anim()
        k = min(int((t - 0.8) // step_len), len(steps) - 1) if t >= 0.8 else -1
        if k < 0:
            dist = {n: (0 if n == source else "infinity") for n in nodes}
            done, current = [], None
            caption = f"Start: the source node is {source}, its distance is 0"
        else:
            dist = steps[k]["distances"]
            done = [s["node_finalised"] for s in steps[:k + 1]]
            current = steps[k]["node_finalised"]
            caption = (f"Step {k + 1}: finalise {current} (shortest distance {dist[current]}), "
                       f"then update its neighbours")
        d.text((80, 115), caption, font=font(26), fill=c["caption"])

        for a, b, w in links:
            (x1, y1), (x2, y2) = pos[a], pos[b]
            in_tree = frozenset((a, b)) in tree and a in done and b in done
            d.line([(x1, y1), (x2, y2)], fill=c["good"] if in_tree else c["line"],
                   width=9 if in_tree else 4)
        for a, b, w in links:
            (x1, y1), (x2, y2) = pos[a], pos[b]
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            d.ellipse([mx - 19, my - 19, mx + 19, my + 19], fill=c["bg"])
            d.text((mx, my), w, font=font(22, True), fill=c["text"], anchor="mm")
        for node in nodes:
            x, y = pos[node]
            if node == current:
                fill, outline = c["warn"], c["warn"]
            elif node in done:
                fill, outline = c["good"], c["good"]
            else:
                fill, outline = c["node"], c["accent"]
            # a router in a ring: orange = being finalised, green = finalised, blue = not yet
            d.ellipse([x - 46, y - 46, x + 46, y + 46], fill=c["bg"], outline=outline, width=5)
            device_icons.paste_icon(d, "router", x, y - 8, 58, "dark")
            d.text((x, y + 30), node, font=font(20, True), fill=outline if fill != c["node"] else c["text"],
                   anchor="mm")
            ox, oy = (x - cx) / rad, (y - cy) / rad
            value = dist[node]
            label = "d = ∞" if value == "infinity" else f"d = {value}"
            d.text((x + ox * 76, y + oy * 76), label, font=font(22, True),
                   fill=c["text"], anchor="mm")
        return img

    made = _finish(name, frame, 0.8 + len(steps) * step_len + 2.0,
                   [0.8 + k * step_len for k in range(len(steps))],
                   {node: (x - 50, y - 50, x + 50, y + 50) for node, (x, y) in pos.items()})
    if "error" not in made:                      # so that the explanation uses these numbers
        made["calculated"] = {k: result[k] for k in ("shortest_distances", "shortest_paths")}
        made["step_by_step"] = _what_changes(steps)
        made["note"] = ("Explain the animation by repeating every line of step_by_step, with all its changes. "
                        "Do not add, skip or change any.")
    return made


# The list we give to the AI
ANIMATION_TOOLS = [animate_message_exchange, animate_packet_flow,
                   animate_sliding_window, animate_dijkstra]


# Quick self-test: run `python animation_tools.py`
if __name__ == "__main__":
    print(animate_message_exchange(
        "TCP three-way handshake", ["Client", "Server"],
        ["Client -> Server: SYN (seq=x)",
         "Server -> Client: SYN-ACK (seq=y, ack=x+1)",
         "Client -> Server: ACK (ack=y+1)"], "test_handshake"))
    print(animate_packet_flow("Store-and-forward packet switching",
                              ["Source", "Router 1", "Router 2", "Destination"], 4, "test_flow"))
    print(animate_sliding_window(8, 3, "test_window"))
    print(animate_dijkstra(["A-B:2", "A-C:5", "B-C:1", "B-D:4", "C-D:3"], "A", "test_dijkstra"))