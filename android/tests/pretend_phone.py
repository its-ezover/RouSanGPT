"""The phone app on a computer: the same collected files, the same packages, the same start as on a phone. Only Android itself
is played by this file (FFmpeg takes the place of Android's sound converter).

    python tests/pretend_phone.py           opens a phone-sized page: python -m playwright install chromium, once

It needs the packages of requirements.txt, and no others: pip install -r requirements.txt "pypdfium2==5.16.0"
"""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent


class PretendPhone:
    """What Phone.java does on a real phone."""

    def __init__(self, folder, voices):
        self.folder, self.voices = Path(folder), Path(voices)
        for name in ("files", "cache"):
            (self.folder / name).mkdir(parents=True, exist_ok=True)

    def files(self):
        return str(self.folder / "files")

    def cache(self):
        return str(self.folder / "cache")

    def recordings(self):
        return " ".join(p.name for p in self.voices.glob("*.ogg"))

    def copyRecording(self, name, path):
        Path(path).write_bytes((self.voices / name).read_bytes())

    def decode(self, path, raw):
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", "48000", raw], check=True, capture_output=True)
        return "48000 1"

    def encode(self, raw, rate, path):
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(rate), "-ac", "1", "-i", raw, "-c:a", "aac", "-b:a", "48k", path],
                       check=True, capture_output=True)


FFMPEG = "ffmpeg"


def begin(folder=None):
    """Collect the app, and start it as on a phone. Returns (address, password, the folder of its data)."""
    global FFMPEG
    import shutil
    FFMPEG = shutil.which("ffmpeg") or FFMPEG
    folder = Path(folder or tempfile.mkdtemp(prefix="rousangpt-phone-"))
    sys.path.insert(0, str(HERE))
    import collect
    collect.collect(folder / "app/python", folder / "app/voice")
    sys.path[:] = [str(folder / "app/python")] + [p for p in sys.path if Path(p or ".").resolve() not in (HERE, HERE.parent, HERE / "tests")]
    import phone_start
    address, password = phone_start.start(PretendPhone(folder, folder / "app/voice")).split()
    return address, password, folder


if __name__ == "__main__":
    address, password, _ = begin()
    print(f"  {address}   cookie: rousangpt={password}")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        page = p.chromium.launch(headless=False, args=["--window-size=430,960"]).new_context(viewport={"width": 412, "height": 860}, has_touch=True, is_mobile=True)
        page.add_cookies([{"name": "rousangpt", "value": password, "url": address}])
        page = page.new_page()
        page.goto(address)
        page.wait_for_event("close", timeout=0)
