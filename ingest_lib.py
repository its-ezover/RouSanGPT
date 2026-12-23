import logging
import subprocess
from pathlib import Path

import binaries

# The PDF and PowerPoint readers are imported when a file is added, not when the
# app starts (they take a while to load and most starts never need them).
logging.getLogger("pypdf").setLevel(logging.ERROR)
SUPPORTED = (".pdf", ".pptx", ".ppt", ".txt", ".md")


def split_text(text, size=800, overlap=150):
    pieces = []
    start = 0
    while start < len(text):
        pieces.append(text[start:start + size])
        start += size - overlap
    return pieces


def read_pdf(path, progress=None):
    from pypdf import PdfReader
    reader = PdfReader(path)
    total = len(reader.pages)
    for n, page in enumerate(reader.pages, start=1):
        if progress and n % 25 == 0:
            progress(f"page {n}/{total}")
        yield f"page {n}", page.extract_text() or ""


def _all_shapes(shapes):
    """Every shape, also the ones inside groups: figures and the values of many slide
    tables (such as Dijkstra's) are grouped text boxes."""
    for shape in shapes:
        if hasattr(shape, "shapes"):
            yield from _all_shapes(shape.shapes)
        else:
            yield shape


def read_pptx(path, progress=None):
    from pptx import Presentation
    prs = Presentation(path)
    for n, slide in enumerate(prs.slides, start=1):
        name = slide.shapes.title                    # the title first, wherever it lies among the shapes
        parts = [name.text_frame.text] if name is not None and name.has_text_frame else []
        for shape in _all_shapes(slide.shapes):
            if name is not None and shape.shape_id == name.shape_id:
                continue
            if shape.has_text_frame:
                parts.append(shape.text_frame.text)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    parts.append(" | ".join(cell.text for cell in row.cells))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            parts.append(slide.notes_slide.notes_text_frame.text)
        yield f"slide {n}", "\n".join(parts)


def read_ppt(path, progress=None):
    """Old .ppt: LibreOffice makes a .pptx copy (kept for the pictures of the slides, see slide_images.modern). Without it, catppt."""
    import slide_images
    if progress:
        progress("converting the old .ppt file")
    try:
        copy = slide_images.modern(path)
    except Exception as e:                       # (it can be busy, or the disk is full)
        print(f"  (could not convert {Path(path).name}: {str(e)[:150]})", flush=True)
        copy = None
    if copy:
        yield from read_pptx(copy, progress)
        return
    catppt = binaries.find_tool("catppt")
    if catppt is None:
        raise RuntimeError("Old .ppt files need LibreOffice or catdoc. "
                           + str(binaries.ToolMissing("soffice")))
    result = subprocess.run([catppt, str(path)], capture_output=True, text=True, **binaries.NO_WINDOW)
    yield "all slides", result.stdout


def read_txt(path, progress=None):
    lines = Path(path).read_text(encoding="utf-8", errors="ignore").splitlines()
    for i in range(0, len(lines), 4):
        yield f"lines {i + 1}-{i + 4}", "\n".join(lines[i:i + 4])


def read_md(path, progress=None):
    """Markdown notes (for example study_notes/): one piece group per '## ' section, the
    section name as the location, and the topic at the start of each section's text."""
    title, heading, lines, sections = Path(path).stem, "introduction", [], []
    for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.startswith("## "):
            sections.append((heading, lines))
            heading, lines = line[3:].strip(), []
        elif not line.startswith("# "):
            lines.append(line)
    sections.append((heading, lines))
    for heading, body in sections:
        text = "\n".join(body).strip()
        if text:
            yield heading, f"{title} - {heading}\n{text}"


READERS = {".pdf": read_pdf, ".pptx": read_pptx, ".ppt": read_ppt, ".txt": read_txt, ".md": read_md}


def remove_source(name):
    import knowledge
    knowledge.remove_source(name)


def add_file(path, progress=None):
    """Read one file and add its pieces to the course materials (the materials file and
    the meaning index, see knowledge.py). Returns the number of pieces."""
    import knowledge
    path = Path(path)
    reader = READERS.get(path.suffix.lower())
    if reader is None:
        raise ValueError(f"{path.suffix} files are not supported")
    pieces = []
    for location, text in reader(path, progress):
        for i, piece in enumerate(split_text(text)):
            if piece.strip():
                pieces.append((f"{path.name}|{location}|{i}", location, piece))
        if progress and len(pieces) and len(pieces) % 200 < 20:
            progress(f"{len(pieces)} pieces read")
    knowledge.remove_source(path.name)            # replace an older copy of the same file
    if progress:
        progress(f"storing {len(pieces)} pieces")
    return knowledge.add_pieces(path.name, pieces)
