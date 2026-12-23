"""Pictures of lecture slides, so that Gemini can see a figure and not only its text
(in a drawn graph, only the picture shows which link a cost belongs to).

A .pptx is turned into a PDF by LibreOffice. That takes 20 to 30 seconds for a whole
file, so it happens in the background (prepare) when the app starts or a file is added,
and the PDF is kept in DATA_DIR/slide_cache until the file changes or is removed. If a
student asks before that, only the slide they want is converted (under 10 seconds). A slide is then one page of it, drawn by pypdfium2 (slides saved as PDF need no
LibreOffice). An old .ppt gets a .pptx copy in the same folder first (modern), and then it is treated like any other. When anything is missing the answer is None, and the tutor works with
the slide's text as before.
"""
import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
from pathlib import Path

import binaries
from app_paths import DATA_DIR

MATERIALS = DATA_DIR / "materials"
CACHE = DATA_DIR / "slide_cache"
PICTURED = (".pptx", ".ppt", ".pdf")     # the files whose slides or pages can be shown
WIDTH = 1400                 # pixels: small labels stay readable
CONVERT_TIMEOUT = 120        # seconds

_full_lock = threading.Lock()    # one whole file at a time (a question does not wait for it)
_draw_lock = threading.Lock()    # PDFium is not thread-safe
_failed = set()                  # files that could not be converted: not tried again in this run
_queue, _queue_lock = [], threading.Lock()
_worker = {"running": False}
_running, _stopping = set(), threading.Event()      # LibreOffice processes


def _key(name):
    return hashlib.sha256(name.encode("utf-8")).hexdigest()[:20]


def _clear(name, keep=None):
    if CACHE.is_dir():
        for old in CACHE.iterdir():
            if old.name.startswith(_key(name) + "-") and old != keep:
                old.unlink(missing_ok=True)


def forget(name):
    """Delete the saved PDF of a file that was removed from the materials."""
    _clear(name)


# ---------------------------------------------------------------- LibreOffice

def _kill(proc):
    try:
        if binaries.WINDOWS:
            proc.kill()
        else:
            os.killpg(proc.pid, signal.SIGKILL)      # soffice starts other programs
    except OSError:
        pass


def stop():
    """The app is closing: do not leave LibreOffice running."""
    _stopping.set()
    for proc in list(_running):
        _kill(proc)


def _soffice():
    return binaries.find_tool("soffice") or binaries.find_tool("libreoffice")


def _export(path, folder, page=None, background=False):
    """PowerPoint -> PDF in this folder: the whole file, or one page. Hidden slides are
    included: without them every later page would be a different slide."""
    soffice = _soffice()
    if soffice is None:
        raise binaries.ToolMissing("soffice")
    options = {"ExportHiddenSlides": {"type": "boolean", "value": "true"}}
    if page is not None:
        options["PageRange"] = {"type": "string", "value": str(page)}
    command = [soffice, f"-env:UserInstallation={(Path(folder) / 'profile').as_uri()}",
               "--headless", "--convert-to", f"pdf:impress_pdf_Export:{json.dumps(options)}",
               "--outdir", str(folder), str(path)]      # (own profile: LibreOffice may be open)
    _run(command, background)
    made = Path(folder) / (path.stem + ".pdf")
    if not made.is_file():
        raise RuntimeError("LibreOffice did not make a PDF")
    return made


def _run(command, background=False):
    """Run LibreOffice and wait for it. It ends with the app, and after CONVERT_TIMEOUT."""
    if background and not binaries.WINDOWS and shutil.which("nice"):
        command = ["nice", "-n", "10"] + command
    if _stopping.is_set():
        raise RuntimeError("the app is closing")
    proc = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=not binaries.WINDOWS, **binaries.NO_WINDOW)
    _running.add(proc)
    try:
        if _stopping.is_set():                   # stop() ran just before it was added
            _kill(proc)
        proc.wait(timeout=CONVERT_TIMEOUT)
    except subprocess.TimeoutExpired:
        _kill(proc)
        proc.wait()
        raise RuntimeError("LibreOffice took too long") from None
    finally:
        _running.discard(proc)


_old_lock = threading.Lock()


def modern(path):
    """The file itself, or for an old .ppt its .pptx copy in the cache, made by LibreOffice the first time (5 to 20 seconds).
    Every function here that looks into a file opens this one. None: it can't be converted."""
    path = Path(path)
    if path.suffix.lower() != ".ppt":
        return path
    with _old_lock:
        target = _target(path).with_suffix(".pptx")
        if target.is_file():
            return target
        soffice = _soffice()
        if soffice is None or target in _failed:
            return None
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            _run([soffice, f"-env:UserInstallation={(Path(tmp) / 'profile').as_uri()}", "--headless", "--convert-to", "pptx", "--outdir", tmp, str(path)])
            made = Path(tmp) / (path.stem + ".pptx")
            if not made.is_file():
                if not _stopping.is_set():
                    _failed.add(target)
                return None
            CACHE.mkdir(parents=True, exist_ok=True)
            _clear(path.name)                        # the copy of an older version of the file
            part = target.with_suffix(".part")
            part.write_bytes(made.read_bytes())
            part.replace(target)
        return target


def _open(path):
    """python-pptx's view of a PowerPoint file, old or new."""
    from pptx import Presentation
    new = modern(path)
    if new is None:
        raise RuntimeError("LibreOffice could not open the old .ppt file")
    return Presentation(new)


def _convert(path, target, background=False):
    """The whole file, into the cache."""
    from pypdf import PdfReader
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        made = _export(path, tmp, background=background)
        pages, slides = len(PdfReader(made).pages), len(_open(path).slides)
        if pages != slides:                      # never show the wrong slide
            raise RuntimeError(f"the PDF has {pages} pages for {slides} slides")
        CACHE.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(".part")       # a half-written PDF is never used
        part.write_bytes(made.read_bytes())
        part.replace(target)


def _target(path):
    info = path.stat()
    return CACHE / f"{_key(path.name)}-{info.st_mtime_ns}-{info.st_size}.pdf"


def _full(path, background=False):
    """The PDF of the whole file, converted now if needed (None: it failed before)."""
    with _full_lock:
        target = _target(path)
        if target.is_file():
            return target
        if target in _failed:
            return None
        _clear(path.name, keep=target.with_suffix(".pptx"))      # the PDF of an older copy of the file
        try:
            _convert(path, target, background)
        except Exception:
            if not _stopping.is_set():
                _failed.add(target)
            raise
        if not path.is_file():                   # removed while it was converted
            _clear(path.name)
            return None
        return target


def _one_slide(path, number, width=WIDTH):
    """The picture of one slide without converting the whole file, or None when that
    is not safe (files with hidden slides need the page check of _convert)."""
    slides = list(_open(path).slides)
    if not 1 <= number <= len(slides) or any(s._element.get("show") in ("0", "false") for s in slides):
        return None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        return _draw(_export(path, tmp, page=number), 1, pages=1, width=width)


# ---------------------------------------------------------------- in the background

def prepare(names):
    """Convert these files in the background, one after the other, so that questions
    about their slides do not wait. Files that are ready are skipped at once."""
    if _soffice() is None:
        return
    with _queue_lock:
        _queue.extend(n for n in names if n.lower().endswith((".pptx", ".ppt")) and n not in _queue)
        if _worker["running"] or not _queue:
            return
        _worker["running"] = True
    threading.Thread(target=_work, daemon=True, name="slide-pictures").start()


def _work():
    while True:
        with _queue_lock:
            if not _queue or _stopping.is_set():
                _worker["running"] = False
                return
            name = _queue.pop(0)
        try:
            path = MATERIALS / Path(name).name
            if path.is_file():
                _full(path, background=True)
        except Exception as e:
            print(f"  (could not prepare the pictures of {name}: {str(e)[:150]})", flush=True)


# ---------------------------------------------------------------- drawing

def _draw(pdf, number, pages=None, width=WIDTH):
    import pypdfium2
    with _draw_lock:
        doc = pypdfium2.PdfDocument(str(pdf))
        try:
            if not 1 <= number <= len(doc) or (pages is not None and len(doc) != pages):
                return None
            page = doc[number - 1]
            image = page.render(scale=width / page.get_width()).to_pil()
            out = io.BytesIO()
            image.convert("RGB").save(out, "PNG")
            return out.getvalue()
        finally:
            doc.close()


_counts = {}


def slide_count(name):
    """How many slides (or PDF pages) a file has, or None when the file is not here."""
    path = MATERIALS / Path(name).name
    if path.suffix.lower() not in PICTURED or not path.is_file():
        return None
    info = path.stat()
    key = (path.name, info.st_mtime_ns, info.st_size)
    if key not in _counts:
        try:
            if path.suffix.lower() != ".pdf":
                _counts[key] = len(_open(path).slides)
            else:
                from pypdf import PdfReader
                _counts[key] = len(PdfReader(path).pages)
        except Exception as e:
            print(f"  (could not count the slides of {name}: {str(e)[:120]})", flush=True)
            _counts[key] = None
    return _counts[key]


_blank = {}


def is_blank(name, number):
    """True when a PowerPoint slide has nothing but its date, footer and number (and
    empty text boxes). False when it has anything else, or when that is not known."""
    path = MATERIALS / Path(name).name
    if path.suffix.lower() not in (".pptx", ".ppt") or not path.is_file():
        return False
    info = path.stat()
    key = (path.name, info.st_mtime_ns, info.st_size, number)
    if key not in _blank:
        _blank[key] = False
        try:
            from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
            small = (PP_PLACEHOLDER.DATE, PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.SLIDE_NUMBER)
            slides = _open(path).slides
            if 1 <= number <= len(slides):
                slide = slides[number - 1]
                tree = slide.shapes._spTree
                # (every drawn thing must be known: python-pptx skips some, such as ink)
                things = [e for e in tree if e.tag.split("}")[-1] not in ("nvGrpSpPr", "grpSpPr", "extLst")]
                notes = slide.has_notes_slide and slide.notes_slide.notes_text_frame \
                    and slide.notes_slide.notes_text_frame.text.strip()
                _blank[key] = not notes and len(things) == len(slide.shapes) \
                    and slide._element.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}bg") is None \
                    and all((s.is_placeholder and s.placeholder_format.type in small)
                            or (s.shape_type in (MSO_SHAPE_TYPE.TEXT_BOX, MSO_SHAPE_TYPE.PLACEHOLDER)
                                and s.has_text_frame and not s.text_frame.text.strip()) for s in slide.shapes)
        except Exception as e:
            print(f"  (could not look at slide {number} of {name}: {str(e)[:120]})", flush=True)
    return _blank[key]


def slide_pdf(name):
    """(PDF file, page number offset 0) of a lecture file whose slides are ready as PDF
    pages: a PDF itself, or a PowerPoint's converted copy. None when it is not ready."""
    path = MATERIALS / Path(name).name
    if path.suffix.lower() == ".pdf" and path.is_file():
        return path
    if path.suffix.lower() in (".pptx", ".ppt") and path.is_file():
        target = _target(path)
        return target if target.is_file() else None
    return None


def slide_png(name, number, on_convert=None, width=WIDTH):
    """The picture of one slide (PNG bytes), or None. on_convert() is called before a
    slow conversion, to tell the student. width: in pixels (a video that zooms into the
    slide asks for a bigger one, so its text stays sharp)."""
    path = MATERIALS / Path(name).name
    if path.suffix.lower() not in PICTURED or not path.is_file():
        return None
    try:
        sized = {} if width == WIDTH else {"width": width}          # (the usual size: called as before)
        if path.suffix.lower() == ".pdf":
            return _draw(path, number, **sized)
        target = _target(path)
        if not target.is_file():
            if target in _failed:
                return None
            if on_convert:
                on_convert()
            png = _one_slide(path, number, **sized)
            if png:
                prepare([name])                  # the next slide of this file is then quick
                return png
            target = _full(path)
        return _draw(target, number, **sized) if target else None
    except Exception as e:                       # the slide's text still works
        print(f"  (no picture of {name}, slide {number}: {str(e)[:150]})", flush=True)
        return None
