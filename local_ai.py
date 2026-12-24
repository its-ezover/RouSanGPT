"""Managing the local AI (Ollama): status, starting it, choosing and downloading models."""
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

import binaries
from app_paths import LOG_DIR, PHONE

OLLAMA_URL = "http://127.0.0.1:11434"
INSTALL_URL = "https://ollama.com/download"

# Models that work well with the tutor's tools, smallest first. moe: a mixture of experts. It is as large as its
# size says, but only a small part of it works for each word (1 to 4 billion numbers), so it knows as much as a
# large model and answers as fast as a small one. That is why they come first; the other ones are for computers
# where no such model fits. quant: every number of the model is stored with only 4 bits (Q4), so it is half as large
# as with 8 bits (Q8), and the answers are almost the same. (Names, sizes and quants: ollama.com/library, December 2026.)
MODEL_CHOICES = [
    {"name": "qwen2.5:1.5b", "size_gb": 1.0, "quant": "Q4_K_M", "moe": False, "about": "very small, basic answers"},
    {"name": "qwen2.5:3b", "size_gb": 1.9, "quant": "Q4_K_M", "moe": False, "about": "small, simple answers"},
    {"name": "granite4:tiny-h", "size_gb": 4.2, "quant": "Q4_K_M", "moe": True, "about": "MoE, fast, good for most laptops"},
    {"name": "gpt-oss:20b", "size_gb": 14.0, "quant": "MXFP4", "moe": True, "about": "MoE, strong and fast, fits a 16 GB graphics card"},
    {"name": "gemma4:26b", "size_gb": 18.0, "quant": "Q4_K_M", "moe": True, "about": "MoE, very good answers"},
    {"name": "qwen3.6:35b", "size_gb": 23.0, "quant": "Q4_K_M", "moe": True, "about": "MoE, the best answers, needs a strong computer"},
]

_started = None          # the "ollama serve" process RouSanGPT started, if any
_start_lock = threading.Lock()   # two chats must not start two servers
# Talk to Ollama directly: a system proxy (common on Windows) must not get localhost requests
_local = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _get(path, timeout=1.5):
    with _local.open(OLLAMA_URL + path, timeout=timeout) as r:
        return json.loads(r.read().decode())


def server_version():
    if PHONE:                                             # no local AI on a phone: don't look for it
        return None
    try:
        return _get("/api/version").get("version")
    except Exception:
        return None


def ram_gb():
    """Total memory in GB (None if unknown)."""
    try:
        if sys.platform.startswith("linux"):
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemTotal:"):
                    return round(int(line.split()[1]) / 1024 / 1024, 1)
        if sys.platform.startswith("win"):
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MEMORYSTATUSEX()
            m.dwLength = ctypes.sizeof(m)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return round(m.ullTotalPhys / 1024 ** 3, 1)
        if sys.platform == "darwin":
            out = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True)
            return round(int(out.stdout.strip()) / 1024 ** 3, 1)
    except Exception:
        pass
    return None


@lru_cache(maxsize=1)
def vram_gb():
    """Memory of the largest graphics card in GB (None: none found, or nobody can tell)."""
    found = []
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=6, **binaries.NO_WINDOW)
        found += [int(x) / 1024 for x in out.stdout.split() if x.isdigit()]
    except (OSError, subprocess.SubprocessError):
        pass
    for path in Path("/sys/class/drm").glob("card*/device/mem_info_vram_total"):       # AMD on Linux
        try:
            found.append(int(path.read_text()) / 1024 ** 3)
        except (OSError, ValueError):
            pass
    return round(max(found), 1) if found and max(found) >= 2 else None


def recommended_model(ram=None, vram=None):
    """The largest model that runs well here, a mixture of experts whenever one fits. All of them have 4 bits (Q4)."""
    room = room_gb(ram, vram)
    fits = [m for m in MODEL_CHOICES if m["size_gb"] <= room] or MODEL_CHOICES[:1]
    return ([m for m in fits if m["moe"]] or fits)[-1]["name"]


def _system_service_active():
    """Is Ollama running as a systemd system service (for example Arch's ollama package)?"""
    if not sys.platform.startswith("linux"):
        return False
    try:
        out = subprocess.run(["systemctl", "is-active", "ollama"], capture_output=True,
                             text=True, timeout=3)
        return out.stdout.strip() == "active"
    except Exception:
        return False


def who_runs_it():
    """Which Ollama is answering, and where its models are stored."""
    if server_version() is None:
        return None, ""
    if _started is not None and _started.poll() is None:
        return "app", os.environ.get("OLLAMA_MODELS") or str(Path.home() / ".ollama" / "models")
    if sys.platform.startswith("win"):
        return "windows-app", os.environ.get("OLLAMA_MODELS") or str(Path.home() / ".ollama" / "models")
    if _system_service_active():
        place = "/var/lib/ollama" if Path("/var/lib/ollama").exists() else "/usr/share/ollama/.ollama"
        return "system", place
    return "other", os.environ.get("OLLAMA_MODELS") or str(Path.home() / ".ollama" / "models")


_BITS = re.compile(r"(?:^|[^a-z0-9])(?:i?q|w|int)(\d{1,2})(?!\d)|(?:mx|nv)fp(\d)|(?:^|[^a-z0-9])b?fp?(16|32)(?!\d)|(?:^|[^a-z0-9])(\d{1,2})[- ]?bit", re.I)
_MOE = re.compile(r"moe|mixtral|gpt-?oss|[-_:/ ]a\d+(?:\.\d+)?b(?![a-z0-9])", re.I)


def bits(text):
    """With how many bits a model stores its numbers: 4 for "Q4_K_M", "UD-IQ4_XS", "MXFP4" or "4bit", 16 for "F16". None: the text doesn't say it."""
    m = _BITS.search(str(text or ""))
    return int(next(g for g in m.groups() if g)) if m else None


def is_moe(name, family=""):
    known = next((m["moe"] for m in MODEL_CHOICES if m["name"] == str(name).removesuffix(":latest")), None)
    return bool(known if known is not None else _MOE.search(f"{name} {family}"))


def room_gb(ram=None, vram=None):
    """The largest model that runs well here: whole on the graphics card, or in at most half of the computer's memory (the app,
    the browser and the system need the rest)."""
    if ram is None and vram is None:
        ram, vram = ram_gb(), vram_gb()
    return max((vram or 0) * .92, (ram or 6) * .56)


def best(models, room=None):
    """The name of the best of these downloaded models, or None: one that fits into this computer, then a mixture of experts, then one with
    4 bits (Q4), then the largest. models: [{"name", "size_gb", "quant", "moe"}], what is not known can be missing."""
    room = room_gb() if room is None else room
    able = [m for m in models if not re.search(r"embed|minilm|\bbge\b|rerank", m["name"], re.I)]

    def points(m):
        size, b = m.get("size_gb") or 0, bits(m.get("quant")) or bits(m["name"])
        return size <= room, bool(m.get("moe", is_moe(m["name"]))), b == 4, -abs((b or 5) - 4), size if size <= room else -size
    return max(able, key=points)["name"] if able else None


def installed_models():
    """The downloaded models: [{"name", "size_gb", "quant", "moe"}]"""
    if PHONE:
        return []
    try:
        found = _get("/api/tags", timeout=3).get("models", [])
    except Exception:
        return []
    out = []
    for m in found:
        about = m.get("details") or {}
        out.append({"name": m["name"], "size_gb": round(m.get("size", 0) / 1024 ** 3, 1), "quant": about.get("quantization_level") or "",
                    "moe": is_moe(m["name"], " ".join([about.get("family") or "", *(about.get("families") or [])]))})
    return out


_default = {"at": 0.0, "name": ""}


def default_model():
    """The model when the student has not chosen one: the recommended one when it is downloaded, or else the best of the downloaded ones. When
    nothing is downloaded yet, the recommended one."""
    if time.time() - _default["at"] > 10:                 # (this is asked with every look at the status)
        want, here = recommended_model(), installed_models()
        _default.update(at=time.time(), name=want if not here or has_model(here, want) else best(here) or want)
    return _default["name"]


def has_model(models, wanted):
    names = [m["name"] if isinstance(m, dict) else m for m in models]
    return any(n == wanted or n == wanted + ":latest" or n.split(":")[0] == wanted for n in names)


def status(current_model):
    program = binaries.find_tool("ollama")
    version = server_version()
    runner, models_dir = who_runs_it()
    models = installed_models() if version else []
    ram = ram_gb()
    return {
        "installed": program is not None,
        "program": program or "",
        "running": version is not None,
        "version": version or "",
        "runner": runner or "",
        "models_dir": models_dir,
        "models": models,
        "current": current_model,
        "current_ready": has_model(models, current_model),
        "ram_gb": ram,
        "vram_gb": vram_gb(),
        "recommended": recommended_model(),
        "choices": MODEL_CHOICES,
        "install_url": INSTALL_URL,
    }


def start():
    """Start "ollama serve" only if nothing answers on localhost:11434."""
    with _start_lock:
        return _start()


def _start():
    global _started
    if server_version() is not None:
        return "Ollama is already running."
    program = binaries.require_tool("ollama")
    log = open(LOG_DIR / "ollama.log", "ab")
    kwargs = {"stdout": log, "stderr": log, "stdin": subprocess.DEVNULL}
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = 0x08000000          # no console window
    else:
        kwargs["start_new_session"] = True
    _started = subprocess.Popen([program, "serve"], **kwargs)
    for _ in range(120):                              # GPU set-up can take a while
        time.sleep(0.25)
        if server_version() is not None:
            return "Ollama started."
        if _started.poll() is not None:
            break
    raise RuntimeError("Ollama did not start. See logs/ollama.log in the data folder.")


# Local models answer much sooner without long hidden "thinking", so ask every model for
# the least it allows. Ollama's think=False works for models it lists as "thinking";
# gpt-oss cannot stop thinking, only think less; Inkling reads its effort from a system
# line (Ollama cannot pass reasoning_effort to it); other models do not think at all.
INKLING_EFFORT = "Thinking effort level: 0.2"
_thinking_cache = {}


ROOMS = (8192, 12288, 16384, 24576, 32768, 49152, 65536)
_room = {}


def room(model, messages, tools=()):
    """How many tokens (num_ctx) Ollama has to keep free for this request and its answer. Without this number it takes its
    own, often only 4,096: older versions then forget the start (the tutor's rules), and newer ones refuse the request.
    It never gets smaller for a model: with another number, Ollama loads the model again."""
    from ollama._utils import convert_function_to_tool
    text = "".join(str(m["content"] if isinstance(m, dict) else m.content or "") for m in messages)
    for f in tools:
        try:
            text += json.dumps(convert_function_to_tool(f).model_dump(exclude_none=True))
        except Exception:
            text += "x" * 900                   # Ollama's own reading of it fails too, and says so
    other = sum(ord(c) > 127 for c in text)      # Arabic letters: more tokens for the same length
    need = int((len(text) - other) / 3.1 + other / 1.3) + 2500
    size = next((r for r in ROOMS if r >= need), ROOMS[-1])
    _room[model] = max(size, _room.get(model, 0))
    return _room[model]


# The longest answer, in tokens. Without a number, a small model that got lost wrote on for 20 minutes and more.
# (The usual ones have 300 to 1,500; what a model thinks before counts, too.)
ANSWER_MOST, HINT_MOST = 6000, 2500


def in_circles(text, longest=200):
    """A small model sometimes writes the same piece again and again, and never stops ("+ 0 + 0 + 0 ..."). When the text ends
    like that, this gives it back with the piece only once, else None."""
    for size in range(1, longest + 1):
        if text[-size:] != text[-2 * size:-size]:
            continue
        enough = 240 if re.search(r"[^\W\d_]", text[-size:]) else 600       # (zeros in a block of bytes, or a line of ----, can be long)
        times = max(6, -(-enough // size))       # (a short piece has to come more often: a line of a table is no circle)
        end = text[-size * times:]
        if len(end) == size * times and end == end[-size:] * times:
            piece = end[-size:]
            while text.endswith(piece):
                text = text[:-size]
            return text + piece
    return None


def fast_thinking(model):
    """How to ask `model` for low thinking effort: (extra ollama.chat arguments, system lines)."""
    if model in _thinking_cache:
        return _thinking_cache[model]
    import ollama
    try:
        info = ollama.show(model)
        caps = [str(c) for c in (info.capabilities or [])]
        family = str(getattr(info.details, "family", "") or "").lower()
    except Exception:
        return {}, ([INKLING_EFFORT] if "inkling" in model.lower() else [])   # do not cache
    name = model.lower()
    if "thinking" in caps:
        result = ({"think": "low"} if "gpt-oss" in name or "gptoss" in family else {"think": False}), []
    elif "inkling" in family or "inkling" in name:
        result = {}, [INKLING_EFFORT]
    else:
        result = {}, []
    _thinking_cache[model] = result
    return result


def is_installed():
    return binaries.find_tool("ollama") is not None


def stop_if_started_by_us():
    global _started
    if _started is not None and _started.poll() is None:
        _started.terminate()
        try:
            _started.wait(5)
        except Exception:
            _started.kill()
    _started = None


def pull(model, progress):
    """Download a model, calling progress(text) as it goes."""
    import ollama
    last = -1
    for part in ollama.pull(model, stream=True):
        total = getattr(part, "total", None) or 0
        done = getattr(part, "completed", None) or 0
        state = getattr(part, "status", "") or ""
        if total:
            pct = int(done * 100 / total)
            if pct != last:
                last = pct
                progress(f"{state}: {pct}% ({done / 1024 ** 3:.1f} of {total / 1024 ** 3:.1f} GB)", pct)
        else:
            progress(state, None)
