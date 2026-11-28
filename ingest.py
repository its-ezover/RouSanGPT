"""Rebuild the course materials from the materials/ folder (dev mode).

    python ingest.py

Starts fresh every time, so re-running never creates duplicates. The pieces go into
the materials file (course_materials.db, keyword search) and the meaning index
(course_db, ChromaDB): see knowledge.py. In the app you can add files one by one
instead (Materials panel).
"""
from pathlib import Path

import ingest_lib
import knowledge

MATERIALS = Path("materials")

for name in list(knowledge.PIECES):          # start fresh
    knowledge.remove_source(name)

for file in sorted(MATERIALS.iterdir()):
    if file.suffix.lower() not in ingest_lib.SUPPORTED:
        print("Skipping (unknown type):", file.name, flush=True)
        continue
    print("Reading", file.name, "...", flush=True)
    try:
        n = ingest_lib.add_file(file, lambda m: print("   ", m, flush=True))
        print(f"  done: {n} pieces", flush=True)
    except Exception as e:
        print("  PROBLEM with this file:", str(e)[:150], flush=True)

knowledge.refresh_sources()
print("\nTotal pieces stored:", knowledge.count())
