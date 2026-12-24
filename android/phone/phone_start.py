"""Starts RouSanGPT inside the Android app.

The app (MainActivity.java) calls start(), and shows the page at the address that comes back. It is the same server and the
same page as on a computer. This file only brings the three things that are different on a phone: where the data is, who
converts sound (Android, instead of FFmpeg), and a password for the page, because every app on a phone can reach 127.0.0.1.
"""
import os
import secrets
import socket
import threading
import time
from pathlib import Path

COOKIE = "rousangpt"
KEPT = 12                                    # recordings that stay outside the package, for the next time


class Sound:
    """Android's own converter (Sound.java), in the place of FFmpeg. phone: the Java object, or the one of the tests."""

    def __init__(self, phone, folder):
        self.phone, self.folder = phone, Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)

    def _file(self):
        return self.folder / f"{secrets.token_hex(8)}.pcm"

    def read(self, path, rate):
        import numpy as np
        raw = self._file()
        try:
            found, channels = map(int, str(self.phone.decode(str(path), str(raw))).split())
            sound = np.fromfile(raw, dtype="<i2")
        except Exception as e:
            raise RuntimeError(f"This sound could not be read: {str(e)[:150]}") from None
        finally:
            raw.unlink(missing_ok=True)
        sound = sound[:len(sound) // channels * channels].reshape(-1, channels).mean(axis=1).astype(np.float32) / 32768
        return resampled(sound, found, rate)

    def write(self, sound, rate, path):
        import numpy as np
        raw = self._file()
        try:
            (np.clip(sound, -1, 1) * 32767).astype("<i2").tofile(raw)
            self.phone.encode(str(raw), int(rate), str(path))
        except Exception as e:
            raise RuntimeError(f"The sound could not be saved: {str(e)[:150]}") from None
        finally:
            raw.unlink(missing_ok=True)


def resampled(sound, have, want):
    """The same sound with another number of samples a second."""
    import numpy as np
    if have == want or not len(sound):
        return sound
    if have > want:                          # first without the high notes that the new rate can't hold (they would come back as noise)
        size = 32 * have // want + 1
        t = np.arange(size) - size // 2
        low = np.sinc(t * want / have * .92) * np.hamming(size)
        sound = np.convolve(sound, (low / low.sum()).astype(np.float32), "same")
    at = np.arange(int(len(sound) * want / have)) * (have / want)
    return np.interp(at, np.arange(len(sound)), sound).astype(np.float32)


class Packed:
    """The recordings of the lessons. They stay in the app's package, where they need no second place on the phone;
    the one that plays is copied out."""

    def __init__(self, phone, folder):
        self.phone, self.folder = phone, Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.names = set(str(phone.recordings()).split())

    def has(self, name):
        return name in self.names

    def file(self, name):
        path = self.folder / name
        if not path.is_file():
            part = self.folder / f"{name}.{secrets.token_hex(4)}.part"
            self.phone.copyRecording(name, str(part))
            part.replace(path)
        os.utime(path)
        old = sorted(self.folder.glob("*.ogg"), key=lambda p: p.stat().st_mtime)[:-KEPT]
        for one in old:
            one.unlink(missing_ok=True)
        return path


def only_this_app(app, password):
    """The server, but only for the page of this app: every request must bring the password in a cookie."""
    from http.cookies import SimpleCookie

    from starlette.responses import JSONResponse

    async def checked(scope, receive, send):
        if scope["type"] == "http":
            sent = SimpleCookie()
            for name, value in scope["headers"]:
                if name == b"cookie":
                    try:
                        sent.load(value.decode("latin-1"))
                    except Exception:
                        pass
            if COOKIE not in sent or not secrets.compare_digest(sent[COOKIE].value, password):
                await JSONResponse({"detail": "Only the RouSanGPT app can open this."}, status_code=403)(scope, receive, send)
                return
        await app(scope, receive, send)
    return checked


def start(phone):
    """Start the server. Returns "address password". phone: files(), cache(), recordings(), copyRecording(name, path),
    decode(sound file, raw file), encode(raw file, rate, sound file)."""
    began = time.time()
    data, cache = Path(str(phone.files())) / "data", Path(str(phone.cache()))
    data.mkdir(parents=True, exist_ok=True)
    os.environ.update(ROUSANGPT_PHONE="1", ROUSANGPT_DATA_DIR=str(data), MPLCONFIGDIR=str(cache / "matplotlib"))
    os.environ.setdefault("HOME", str(data))
    (cache / "matplotlib").mkdir(parents=True, exist_ok=True)

    import binaries
    import lesson_player
    binaries.phone_sound = Sound(phone, cache / "sound")
    lesson_player.packed = Packed(phone, cache / "recordings")

    import uvicorn

    import server
    password = secrets.token_urlsafe(24)
    listen = socket.socket()                 # taken here, so that no other app can take the address in between
    listen.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    for port in (47860, 47861, 47862, 0):    # the same one as last time, if possible: the page keeps its choices for each address
        try:
            listen.bind(("127.0.0.1", port))
            break
        except OSError:
            continue
    port = listen.getsockname()[1]
    web = uvicorn.Server(uvicorn.Config(only_this_app(server.app, password), log_level="warning", lifespan="off", ws="none", access_log=False,
                                        loop="asyncio", http="h11"))
    thread = threading.Thread(target=web.run, kwargs={"sockets": [listen]}, daemon=True, name="server")
    thread.start()
    while not web.started:
        if not thread.is_alive():
            raise RuntimeError("The server could not start")
        time.sleep(.02)
    threading.Thread(target=_later, args=(server,), daemon=True, name="warm-up").start()
    print(f"  (RouSanGPT is ready after {time.time() - began:.1f} s)", flush=True)
    return f"http://127.0.0.1:{port}/ {password}"


def _later(server):
    """What the first question would wait for."""
    try:
        server.agent.prepare_slides()
        server.agent.watch_models()
        import matplotlib                    # its first start makes a list of the letters it can draw: some seconds, once
        matplotlib.use("Agg")
        import matplotlib.font_manager       # noqa: F401
    except Exception as e:
        print(f"  (warm-up failed: {e})", flush=True)
