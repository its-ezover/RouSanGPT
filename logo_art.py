"""The RouSanGPT logo: a minimal one-colour mark (a graduation cap on a padlock,
linked into a small network) for the two courses: Computer Networks and Cryptography.

The mark itself is logo.svg (one colour, "currentColor"). The phone app uses the
same file (android/art/make_icons.sh). This script makes the PC app's images from it:

    python logo_art.py

writes icons/ (app menu, Windows setup), web/logo-mark.png (tab, sidebar, avatar),
web/logo.png and logo.png (with the name, for the welcome screen and the README).
Needs rsvg-convert (librsvg) or the cairosvg package to read the SVG.
"""
import io
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
SVG = ROOT / "logo.svg"
ACCENT = "#4F5BD5"                          # the one colour (same as the phone app)
S = 1024                                    # drawn this big, then made smaller


def render(color, size):
    """The mark in one colour on a transparent background, size x size pixels."""
    svg = SVG.read_text(encoding="utf-8").replace("currentColor", color).encode("utf-8")
    if shutil.which("rsvg-convert"):
        png = subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size)],
                             input=svg, capture_output=True, check=True).stdout
    else:
        import cairosvg                     # pip install cairosvg
        png = cairosvg.svg2png(bytestring=svg, output_width=size, output_height=size)
    return Image.open(io.BytesIO(png)).convert("RGBA")


def tile():
    """The app icon: the white mark on an indigo rounded square (readable on any
    background, light or dark, in every look of the app)."""
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, S - 1, S - 1), radius=round(S * 0.22), fill=ACCENT)
    mark = render("#ffffff", round(S * 0.78))
    img.alpha_composite(mark, ((S - mark.width) // 2, (S - mark.height) // 2 + round(S * 0.01)))
    return img


def with_name():
    """The mark with the name under it, all in the one colour."""
    from matplotlib import font_manager
    bold = font_manager.findfont(font_manager.FontProperties(family="DejaVu Sans", weight="bold"))
    mark = render(ACCENT, 1180)
    mark = mark.crop(mark.getbbox())
    font = ImageFont.truetype(bold, 250)
    text = "RouSanGPT"
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = probe.textbbox((0, 0), text, font=font)
    gap = 90
    w = max(mark.width, r - l) + 40
    img = Image.new("RGBA", (w, mark.height + gap + (b - t) + 20), (0, 0, 0, 0))
    img.alpha_composite(mark, ((w - mark.width) // 2, 0))
    ImageDraw.Draw(img).text(((w - (r - l)) / 2 - l, mark.height + gap - t), text,
                             font=font, fill=ACCENT)
    return img.crop(img.getbbox())


def export():
    icon = tile()
    (ROOT / "icons").mkdir(exist_ok=True)
    for size in (48, 64, 128, 256, 512):
        icon.resize((size, size), Image.Resampling.LANCZOS).save(
            ROOT / "icons" / f"rousangpt-{size}.png", optimize=True)
    icon.resize((256, 256), Image.Resampling.LANCZOS).save(
        ROOT / "icons" / "rousangpt.ico",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    icon.resize((128, 128), Image.Resampling.LANCZOS).save(ROOT / "web" / "logo-mark.png", optimize=True)
    named = with_name()
    for path, width in ((ROOT / "web" / "logo.png", 360), (ROOT / "logo.png", 480)):
        named.resize((width, round(named.height * width / named.width)),
                     Image.Resampling.LANCZOS).save(path, optimize=True)
    return icon, named


if __name__ == "__main__":
    export()
    print("logo written: icons/, web/logo-mark.png, web/logo.png, logo.png")
