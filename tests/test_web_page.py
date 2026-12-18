"""The page's scripts must parse: one syntax error stops the whole page (no welcome
screen, no buttons). Checked with `node --check`; skipped when Node.js is not installed."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PAGE = Path(__file__).resolve().parent.parent / "web" / "index.html"

node = shutil.which("node")
if not node:
    print("skipped: Node.js is not installed")
    sys.exit(0)
scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", PAGE.read_text(encoding="utf-8"), re.S)
failed = 0
with tempfile.TemporaryDirectory() as tmp:
    for k, code in enumerate(scripts):
        f = Path(tmp) / f"script{k}.js"
        f.write_text(code, encoding="utf-8")
        r = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
        if r.returncode:
            failed += 1
            print(f"FAIL  script {k} of index.html does not parse:\n{r.stderr.strip()[:600]}")
        else:
            print(f"PASS  script {k} of index.html parses")
print("\nall passed" if not failed and scripts else f"\n{failed or 'no scripts'} failed")
sys.exit(1 if failed or not scripts else 0)
