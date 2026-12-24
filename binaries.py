"""Finding and using the other programs RouSanGPT needs (ffmpeg, Graphviz, LibreOffice...)."""
import glob
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from app_paths import CODE_DIR, PHONE

WINDOWS = sys.platform.startswith("win")
MAC = sys.platform == "darwin"

# How to install each program, shown when it is missing
INSTALL_HINTS = {
    "ffmpeg": "Arch: sudo pacman -S ffmpeg | Debian/Ubuntu: sudo apt install ffmpeg | "
              "Fedora: sudo dnf install ffmpeg",
    "dot": "Arch: sudo pacman -S graphviz | Debian/Ubuntu: sudo apt install graphviz | "
           "Fedora: sudo dnf install graphviz",
    "soffice": "Arch: sudo pacman -S libreoffice-fresh | Debian/Ubuntu: sudo apt install "
               "libreoffice-impress | Fedora: sudo dnf install libreoffice-impress",
    "catppt": "Arch: sudo pacman -S catdoc | Debian/Ubuntu: sudo apt install catdoc | "
              "Fedora: sudo dnf install catdoc",
    "ollama": "see https://ollama.com/download (Arch: sudo pacman -S ollama)",
}

NICE_NAMES = {"ffmpeg": "FFmpeg", "dot": "Graphviz", "soffice": "LibreOffice",
              "catppt": "catdoc (catppt)", "ollama": "Ollama"}

# On Windows, programs started from the app must not open a black console window
NO_WINDOW = {"creationflags": 0x08000000} if WINDOWS else {}

# Usual install folders on Windows (winget, the official installers); glob patterns allowed
_WINGET = r"%LOCALAPPDATA%\Microsoft\WinGet"
_WINDOWS_PLACES = {
    "ffmpeg": [_WINGET + r"\Links", _WINGET + r"\Packages\Gyan.FFmpeg*\*\bin",
               _WINGET + r"\Packages\BtbN.FFmpeg*\*\bin", r"C:\ffmpeg\bin",
               r"%ProgramFiles%\ffmpeg\bin"],
    "dot": [r"%ProgramFiles%\Graphviz\bin", r"%ProgramFiles(x86)%\Graphviz\bin",
            _WINGET + r"\Links"],
    "soffice": [r"%ProgramFiles%\LibreOffice\program", r"%ProgramFiles(x86)%\LibreOffice\program"],
    "ollama": [r"%LOCALAPPDATA%\Programs\Ollama", r"%ProgramFiles%\Ollama"],
}


class ToolMissing(RuntimeError):
    """A program RouSanGPT needs is not installed."""

    def __init__(self, name):
        self.name = name
        hint = INSTALL_HINTS.get(name, "")
        super().__init__(f"This needs {NICE_NAMES.get(name, name)}, which does not run on a phone. Use RouSanGPT on a computer for it." if PHONE else
                         f"{NICE_NAMES.get(name, name)} is not installed on this computer."
                         + (f" Install it ({hint})." if hint else ""))


def find_tool(name):
    """Full path of a program: first CODE_DIR/bin, then PATH, then the usual places.
    Returns None when it cannot be found."""
    if PHONE:                                    # an app on a phone can't start other programs
        return None
    exe = name + ".exe" if WINDOWS else name
    bundled = CODE_DIR / "bin" / exe
    if bundled.is_file():
        return str(bundled)
    found = shutil.which(name)
    if found:
        return found
    if WINDOWS:
        for pattern in _WINDOWS_PLACES.get(name, []):
            for folder in sorted(glob.glob(os.path.expandvars(pattern)), reverse=True):
                candidate = Path(folder) / exe
                if candidate.is_file():
                    return str(candidate)
    return None


def require_tool(name):
    """Like find_tool, but raises a clear ToolMissing error when it is missing."""
    path = find_tool(name)
    if path is None:
        raise ToolMissing(name)
    return path


def _run_stoppable(command, timeout, cwd):
    """subprocess.run, ended when the student presses Stop (cancel.py)."""
    import cancel
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=cwd,
                          **NO_WINDOW) as proc, cancel.stops(proc.kill):
        try:
            out, err = proc.communicate(timeout=timeout)
        except BaseException:
            proc.kill()
            raise
    return subprocess.CompletedProcess(command, proc.returncode, out, err)


def run_ffmpeg(args, timeout=None, cwd=None):
    """Run ffmpeg quietly (in the folder cwd, so file names need no Windows paths).
    Raises RuntimeError with ffmpeg's message on failure — or when it hangs past timeout."""
    import cancel
    command = [require_tool("ffmpeg"), "-y", "-loglevel", "error"] + list(args)
    try:
        if cancel.active():                          # the Stop button ends it
            cancel.check()
            result = _run_stoppable(command, timeout, cwd)
            cancel.check()
        else:
            result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, cwd=cwd, **NO_WINDOW)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"ffmpeg hung and was stopped after {timeout} s") from None
    if result.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + result.stderr[-300:])
    return result


# ---------- sound: FFmpeg on a computer, Android's own converter on the phone ----------
phone_sound = None                       # set by the Android app: an object with read(path, rate) and write(sound, rate, path)
SOUND_FILE = ".m4a" if PHONE else ".ogg"  # what write_sound makes: Opus, or AAC on the phone (every Android can write that)


def read_sound(path, rate):
    """Any sound file as one channel of numbers from -1 to 1 (numpy, float32), `rate` of them a second."""
    import numpy as np
    if phone_sound:
        return phone_sound.read(path, rate)
    raw = subprocess.run([require_tool("ffmpeg"), "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(rate), "-"],
                         capture_output=True, timeout=120, check=True, **NO_WINDOW).stdout
    return np.frombuffer(raw, dtype="<f4").astype(np.float32)


def write_sound(sound, rate, path):
    """These numbers as a small sound file (its name ends with SOUND_FILE)."""
    if phone_sound:
        return phone_sound.write(sound, rate, path)
    run = subprocess.run([require_tool("ffmpeg"), "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1",
                          "-i", "-", "-c:a", "libopus", "-b:a", "28k", "-ar", "48000", str(path)],
                         input=sound.astype("<f4").tobytes(), capture_output=True, timeout=300, **NO_WINDOW)
    if run.returncode:
        raise RuntimeError(run.stderr.decode(errors="replace")[-300:])


def wav_bytes(path, rate=16000):
    """Any sound file as the bytes of a WAV file with one channel, for the AI that writes down what was said."""
    import io
    import wave

    import numpy as np
    out = io.BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes((np.clip(read_sound(path, rate), -1, 1) * 32767).astype("<i2").tobytes())
    return out.getvalue()


def x264_args(light=False):
    """How every video is encoded: fast to make on any laptop ("veryfast"), and in the
    Light video quality a little smaller (a higher CRF: fewer details kept)."""
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "28" if light else "23",
            "-pix_fmt", "yuv420p"]


def media_seconds(path, default=10.0):
    """Length of an audio or video file in seconds, read from ffmpeg's output
    (so ffprobe is not needed)."""
    try:
        result = subprocess.run([require_tool("ffmpeg"), "-hide_banner", "-i", str(path)],
                                capture_output=True, text=True, timeout=30, **NO_WINDOW)
    except (ToolMissing, subprocess.TimeoutExpired):
        return default
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", result.stderr)
    if not m:
        return default
    h, mnt, s = m.groups()
    return int(h) * 3600 + int(mnt) * 60 + float(s)


def open_file(path_or_url):
    """Open a file or web address with the computer's default program."""
    target = str(path_or_url)
    try:
        if WINDOWS:
            os.startfile(target)                      # noqa: S606 (Windows only)
        elif MAC:
            subprocess.Popen(["open", target],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.Popen(["xdg-open", target],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, AttributeError):
        pass
