"""The extras of a video (plan step E2), drawn with Pillow in the chosen look:
- an intro card with the video's title, and an end card,
- a "Pause and think" question with a 3-2-1 countdown, then its answer,
- a recap checklist in the last scene (its bullets get a check mark as they are said),
- progress dots on every slide (● ● ○ ○: scene 2 of 4).
"""
import textwrap

from PIL import Image, ImageDraw

import animation_tools
import looks
import rich_text as rich
import video_fx

W, H = 1280, 720
INTRO = 2.6                  # seconds of the intro card
END = 2.6                    # seconds of the end card
COUNTDOWN = 3                # seconds to think
CARD_FADE = 0.6


def _font(look):
    return animation_tools.mono_font if look == "cybercore" else animation_tools.font


def _muted(look):
    return "#94a3b8" if look != "minimal" else looks.PICTURE["minimal"]["dark"]["muted"]


def _accent(look):
    return {"classic": "#38bdf8", "aero": "#3fb2f5", "cybercore": "#00f0ff", "y2k": "#ff7ad9"}.get(
        look, looks.ACCENT["dark"])


def _background(look):
    if look == "classic":
        img = Image.new("RGB", (W, H), "#0f172a")
        ImageDraw.Draw(img).rectangle([0, 0, W, 12], fill="#38bdf8")
        return img
    img = looks.background(look, False).copy()
    looks.title(ImageDraw.Draw(img), "", look, False)            # the look's top bar
    return img


# ---------- on every slide ----------

def progress_dots(d, number, total, right, y, look):
    """● ● ○ ○: the scenes so far, ending at x = right, centred on y."""
    if total < 2:
        return
    color, r, step = _accent(look), 6, 22
    for k in range(total):
        x = right - (total - 1 - k) * step - r
        box = [x - r, y - r, x + r, y + r]
        if k < number:
            d.ellipse(box, fill=color)
        else:
            d.ellipse(box, outline=_muted(look), width=2)


def is_recap(number, total, bullets, diagram_png):
    """The last scene of a video of 3 or more scenes is a summary: its bullets are a checklist."""
    return number == total and total >= 3 and bool(bullets) and not diagram_png


def check_box(d, x, y, checked, look):
    """The mark of a recap bullet, centred at (x, y): an empty box, or a ticked one."""
    color = _accent(look)
    d.rounded_rectangle([x - 13, y - 13, x + 13, y + 13], radius=5, outline=color, width=3)
    if checked:
        d.line([(x - 8, y + 1), (x - 2, y + 8), (x + 10, y - 9)], fill="#4ade80", width=5, joint="curve")


# ---------- intro and end cards ----------

def _centred(d, lines, y, size, color, look, bold=True):
    for line in lines:
        width = d.textlength(line, font=_font(look)(size, bold))
        rich.draw(d, ((W - width) / 2, y), line, size, color, bold, "la", _font(look))
        y += int(size * 1.25)
    return y


def intro_frames(video_title, scenes, look):
    """frame_fn(t) of the intro card: the title rises into place, then the scenes' count."""
    base = _background(look)
    full = base.copy()
    d = ImageDraw.Draw(full)
    lines = textwrap.wrap(video_title, width=26)[:3] or ["RouSanGPT"]
    y = _centred(d, lines, 250 - 34 * (len(lines) - 1), 60, looks.slide_text_color(look), look)
    d.line([(W / 2 - 90, y + 18), (W / 2 + 90, y + 18)], fill=_accent(look), width=4)
    _centred(d, [f"RouSanGPT  ·  {scenes} short scenes"], y + 40, 28, _muted(look), look, bold=False)

    def frame(t):
        p = video_fx.ease(min(1.0, t / CARD_FADE))
        return Image.blend(base, full.transform(full.size, Image.Transform.AFFINE, (1, 0, 0, 0, 1, -18 * (1 - p))),
                           p) if p < 1 else full
    return frame, INTRO


def end_frames(video_title, look):
    """frame_fn(t) of the end card."""
    base = _background(look)
    full = base.copy()
    d = ImageDraw.Draw(full)
    y = _centred(d, ["That's a wrap!"], 250, 64, looks.slide_text_color(look), look)
    lines = textwrap.wrap(video_title, width=44)[:2]
    y = _centred(d, lines, y + 20, 30, _muted(look), look, bold=False)
    _centred(d, ["Made with RouSanGPT"], y + 40, 24, _accent(look), look, bold=False)

    def frame(t):
        p = video_fx.ease(min(1.0, t / CARD_FADE))
        return Image.blend(base, full, p) if p < 1 else full
    return frame, END


# ---------- "Pause and think" ----------

PICTURE_BOX = (640, 120, 1230, 450)     # a Predict card's picture: top right, clear of the mascot's corner


def question_lines(question, narrow=False):
    """(text size, row height, lines) of a card's question: smaller when it is long, so the
    whole question is always on the card."""
    sizes = ((34, 26, 46), (29, 31, 39), (25, 36, 34), (22, 41, 30), (19, 47, 25)) if narrow else \
        ((40, 40, 54), (34, 47, 46), (30, 54, 40), (26, 62, 35), (22, 73, 30))
    for size, width, step in sizes:
        lines = textwrap.wrap(question, width=width)
        if len(lines) * step <= QUESTION_ROOM:
            break
    return size, step, lines[:QUESTION_ROOM // step]


QUESTION_ROOM = 190          # pixels for the question, above the countdown and the answer


def think_frames(question, answer, question_end, look, heading="Pause and think", picture=None):
    """frame_fn(t) of the question card: the question while it is read, then a 3-2-1
    countdown, then the answer. Times in seconds from the start of the card. heading:
    "Pause and think" at the end, "Predict" before a worked example's result. picture: the
    figure the question is about (a PIL image), shown on the right the whole time, so the
    student can look at it while guessing; the text then takes the left half."""
    base = _background(look)
    d = ImageDraw.Draw(base)
    text_color = looks.slide_text_color(look)
    looks.title_text(d, (80, 60), heading, 46, look, False, _font(look))
    narrow = picture is not None
    right = 600 if narrow else 1060
    if narrow:
        x1, y1, x2, y2 = PICTURE_BOX
        pic = picture.convert("RGB")
        scale = min((x2 - x1) / pic.width, (y2 - y1) / pic.height)
        pic = pic.resize((max(1, int(pic.width * scale)), max(1, int(pic.height * scale))), Image.Resampling.LANCZOS)
        px, py = x1 + ((x2 - x1) - pic.width) // 2, y1 + ((y2 - y1) - pic.height) // 2
        d.rounded_rectangle([px - 6, py - 6, px + pic.width + 6, py + pic.height + 6], radius=12,
                            outline=_accent(look), width=3)
        base.paste(pic, (px, py))
    y = 170
    q_size, q_step, q_lines = question_lines(question, narrow)
    for line in q_lines:
        rich.draw(d, (80, y), line, q_size, text_color, False, "la")
        y += q_step
    top = max(y + 30, 360)
    answered = base.copy()
    da = ImageDraw.Draw(answered)
    da.rounded_rectangle([70, top, right, top + 210], radius=18, fill=looks.mix("#0f172a", _accent(look), 0.18),
                         outline=_accent(look), width=3)
    check_box(da, 110, top + 40, True, look)
    rich.draw(da, (140, top + 40), "The answer", 30, _accent(look), True, "lm")
    ay = top + 80
    fits = ((30, 30, 38), (26, 35, 32), (22, 42, 27), (19, 48, 23)) if narrow else \
        ((32, 46, 42), (28, 54, 36), (24, 64, 30), (21, 74, 26))
    for size, width, step in fits:                                            # the whole answer fits
        lines = textwrap.wrap(answer, width=width)
        if len(lines) * step <= 125:
            break
    for line in lines[:125 // step]:
        rich.draw(da, (100, ay), line, size, text_color, False, "la")
        ay += step
    answer_at = question_end + COUNTDOWN
    centre = ((70 + right) / 2, top + 105) if narrow else (W / 2 - 60, top + 105)

    def frame(t):
        if t >= answer_at:
            p = min(1.0, (t - answer_at) / CARD_FADE)
            return video_fx.reveal(base, answered, (70, top, right, top + 210), "fade_in", p)
        img = base.copy()
        if t >= question_end:                                 # 3, 2, 1
            left = answer_at - t
            number = min(COUNTDOWN, int(left) + 1)
            d2 = ImageDraw.Draw(img)
            x, y0, r = centre[0], centre[1], 86
            d2.ellipse([x - r, y0 - r, x + r, y0 + r], outline=_muted(look), width=6)
            d2.arc([x - r, y0 - r, x + r, y0 + r], -90, -90 + 360 * (left / COUNTDOWN), fill=video_fx.ORANGE,
                   width=10)
            rich.draw(d2, (x, y0), str(number), 92, text_color, True, "mm")
        return img
    return frame

