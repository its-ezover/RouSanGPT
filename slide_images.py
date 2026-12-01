"""Pictures of lecture slides, so that Gemini can see a figure and not only its text
(in a drawn graph, only the picture shows which link a cost belongs to).

A .pptx is turned into a PDF by LibreOffice. That takes 10 to 30 seconds for a whole
file, so the PDF is kept in DATA_DIR/slide_cache until the file changes or is removed.
A slide is then one page of it, drawn by pypdfium2 (slides saved as PDF need no
LibreOffice). When anything is missing the answer is None, and the tutor works with
the slide's text as before.
"""
import hashlib
import io
import json
import subprocess
import tempfile
import threading
from pathlib import Path

import binaries
from app_paths import DATA_DIR

MATERIALS = DATA_DIR / "materials"
CACHE = DATA_DIR / "slide_cache"
WIDTH = 1400                 # pixels: small labels stay readable
CONVERT_TIMEOUT = 120        # seconds

_lock = threading.Lock()     # one conversion at a time (and PDFium is not thread-safe)
_failed = set()              # files that could not be converted: not tried again in this run


def _key(name):
    return hashlib.sha256(name.encode("utf-8")).hexdigest()[:20]


def _clear(name):
    if CACHE.is_dir():
        for old in CACHE.iterdir():
            if old.name.startswith(_key(name) + "-"):
                old.unlink(missing_ok=True)


def forget(name):
    """Delete the saved PDF of a file that was removed from the materials."""
    with _lock:
        _clear(name)


def _convert(path, target):
    """PowerPoint -> PDF. Hidden slides are included: without them every later page
    would be a different slide."""
    soffice = binaries.find_tool("soffice") or binaries.find_tool("libreoffice")
    if soffice is None:
        raise binaries.ToolMissing("soffice")
    options = json.dumps({"ExportHiddenSlides": {"type": "boolean", "value": "true"}})
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        # its own profile: otherwise it fails while the student has LibreOffice open
        subprocess.run([soffice, f"-env:UserInstallation={(Path(tmp) / 'profile').as_uri()}",
                        "--headless", "--convert-to", f"pdf:impress_pdf_Export:{options}",
                        "--outdir", tmp, str(path)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=CONVERT_TIMEOUT, **binaries.NO_WINDOW)
        made = Path(tmp) / (path.stem + ".pdf")
        if not made.is_file():
            raise RuntimeError("LibreOffice did not make a PDF")
        from pptx import Presentation
        from pypdf import PdfReader
        pages, slides = len(PdfReader(made).pages), len(Presentation(path).slides)
        if pages != slides:                      # never show the wrong slide
            raise RuntimeError(f"the PDF has {pages} pages for {slides} slides")
        CACHE.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(".part")       # a half-written PDF is never used
        part.write_bytes(made.read_bytes())
        part.replace(target)


def _pdf_of(path, on_convert):
    if path.suffix.lower() == ".pdf":
        return path
    info = path.stat()
    target = CACHE / f"{_key(path.name)}-{info.st_mtime_ns}-{info.st_size}.pdf"
    if not target.is_file():
        if target in _failed:
            return None
        if on_convert:
            on_convert()
        _clear(path.name)                        # the PDF of an older copy of the file
        try:
            _convert(path, target)
        except Exception:
            _failed.add(target)
            raise
    return target


def slide_png(name, number, on_convert=None):
    """The picture of one slide (PNG bytes), or None. on_convert() is called before the
    slow first conversion of a file, to tell the student."""
    path = MATERIALS / Path(name).name
    if path.suffix.lower() not in (".pptx", ".pdf") or not path.is_file():
        return None
    with _lock:
        try:
            pdf = _pdf_of(path, on_convert)
            if pdf is None:
                return None
            import pypdfium2
            doc = pypdfium2.PdfDocument(str(pdf))
            try:
                if not 1 <= number <= len(doc):
                    return None
                page = doc[number - 1]
                image = page.render(scale=WIDTH / page.get_width()).to_pil()
                out = io.BytesIO()
                image.convert("RGB").save(out, "PNG", optimize=True)
                return out.getvalue()
            finally:
                doc.close()
        except Exception as e:                   # the slide's text still works
            print(f"  (no picture of {name}, slide {number}: {str(e)[:150]})", flush=True)
            return None
