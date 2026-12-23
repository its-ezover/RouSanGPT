"""How the page turns an answer into what the student sees (md() in web/index.html), run with
Node.js: numbered steps keep counting over blank lines, bullets, code and extra lines.
Skipped when Node.js is not installed.

    python tests/test_page_text.py
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

PAGE = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text(encoding="utf-8")
node = shutil.which("node")
if not node:
    print("skipped: Node.js is not installed")
    sys.exit(0)

start = PAGE.index("function esc(")
end = PAGE.index("\n}\n", PAGE.index("function md(")) + 3
code = "\n".join(m.group(0) for m in re.finditer(r"^function (?:esc|mathText|mathScripts|md)\(.*?^}\n", PAGE, re.S | re.M))
consts = "\n".join(re.findall(r"^const (?:MATH|SUP|SUB|GREEK)[^\n]*", PAGE, re.M))

CASES = {
    "blank": "1. One\n\n2. Two\n\n3. Three\n\n4. Four",
    "sub-bullets": "1. One\n   - a\n   - b\n\n2. Two\n   - c\n\n3. Three",
    "flat bullets": "1. **One**\n\n- a\n- b\n\n2. **Two**\n\n- c\n\n3. Three",
    "text between": "1. One\n\nSome text.\n\n2. Two\n3. Three",
    "code": "1. One\n\n   ```\n   x = 1\n   ```\n2. Two",
    "more lines": "1. One\n   more about one\n2. Two",
    "bullets": "- a\n- b\n\n- c",
    "bullets then steps": "- a\n- b\n\n1. One\n2. Two",
    "numbers in bullets": "- a\n  1. x\n  2. y\n- b",
    "heading": "1. One\n\n### Next\n\n1. Again",
}
script = consts + "\n" + code + "\nconst c = " + json.dumps(CASES) + \
    ";\nconst out = {}; for (const k in c) out[k] = md(c[k]); console.log(JSON.stringify(out));"
run = subprocess.run([node, "-e", script], capture_output=True, text=True)
if run.returncode:
    print("FAIL  md() does not run:\n" + run.stderr[-800:])
    sys.exit(1)
html = json.loads(run.stdout)
failed = 0


def check(what, ok, got=""):
    global failed
    failed += not ok
    print(("PASS  " if ok else "FAIL  ") + what + ("" if ok else f"\n      {got}"))


def numbers(text):
    """The numbers a browser shows for the numbered steps, in order (a list inside a step has its own)."""
    out, stack = [], []
    for tag in re.findall(r"<ol(?: start=\"\d+\")?>|</ol>|<ul>|</ul>|<li>", text):
        if tag.startswith("<ol"):
            stack.append(int(re.search(r"\d+", tag).group()) if "start" in tag else 1)
        elif tag == "<ul>":
            stack.append(None)
        elif tag.startswith("</"):
            stack.pop()
        elif stack[-1] is not None:
            out.append(stack[-1])
            stack[-1] += 1
    return out


for case, want in (("blank", [1, 2, 3, 4]), ("sub-bullets", [1, 2, 3]), ("flat bullets", [1, 2, 3]),
                   ("text between", [1, 2, 3]), ("code", [1, 2]), ("more lines", [1, 2]), ("heading", [1, 1]),
                   ("bullets then steps", [1, 2]), ("numbers in bullets", [1, 2])):
    check(f"steps count: {case}", numbers(html[case]) == want, html[case])
check("bullets under a step are inside it", "One<ul><li>a</li><li>b</li></ul></li><li>Two" in html["sub-bullets"], html["sub-bullets"])
check("one list of bullets over a blank line", html["bullets"].count("<ul>") == 1, html["bullets"])
check("more lines of a step stay in it", "One<br>more about one</li>" in html["more lines"], html["more lines"])
for name, text in html.items():
    check(f"every list and item is closed: {name}", all(text.count(f"<{t}>") + text.count(f"<{t} ") == text.count(f"</{t}>")
                                                         for t in ("ol", "ul", "li")), text)
print("\nproblems:", failed or "none")
sys.exit(1 if failed else 0)
