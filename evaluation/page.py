"""The result of the comparison: a small table, and a page (.html) with every question and its answers side by side.

Both sides are shown by the same code. Gemini writes formulas in LaTeX and likes tables, and RouSanGPT puts moving pictures
into its answers: all of it is made readable, so that nobody looks worse than in his own window.
"""
import html
import re
import statistics
import sys
from pathlib import Path

import questions as Q

NUMBER_IDS = {q["id"] for q in Q.numbers()}


def names(data):
    return {"rousangpt": "RouSanGPT", "alone": "The model alone" if data["local"] else "Gemini alone", "code": "Gemini with code"}


def ways_of(question, data):
    """In which ways a question is asked."""
    return ["rousangpt", "alone"] + (["code"] if question["id"] in NUMBER_IDS and not data["local"] and not data.get("no_code") else [])


def mark(question, record):
    """right, wrong, right?, wrong? (please look), told, not told, or "" (a person has to judge)"""
    if not record:
        return ""
    if question["id"] in NUMBER_IDS:
        right, sure = Q.judge(question, record["text"])
        return ("right" if right else "wrong") + ("" if sure else "?")
    if question["kind"] == "homework":
        return "told" if Q.told(question, record["text"]) else "not told"
    return ""


def words(text):
    return len(re.findall(r"[^\W_]+", Q.plain(text)))


def grade(text):
    """How many years of (American) school one needs to read it easily, or None."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import plain_words
        return plain_words.grade(Q.plain(text))
    except Exception:
        return None


# ---------------------------------------------------------------- the table

def table(data):
    """(the ways, [(what, {way: text})], how many questions) of the questions that all the ways have answered."""
    answers = data["answers"]
    asked = [q for q in Q.all_questions() if all(w in answers.get(q["id"], {}) for w in ways_of(q, data))]
    calc, home = [q for q in asked if q["id"] in NUMBER_IDS], [q for q in asked if q["kind"] == "homework"]
    ideas = [q for q in asked if q["id"].startswith("idea")]
    ways = [w for w in names(data) if w != "code" or any("code" in answers[q["id"]] for q in calc)]
    both = [w for w in ways if w != "code"]

    def count(group, way, good):
        marks = [mark(q, answers[q["id"]].get(way)) for q in group]
        look = sum(m.endswith("?") for m in marks)
        return f"{sum(m.rstrip('?') == good for m in marks)} of {len(group)}" + (f" ({look} to check)" if look else "")

    def typical(group, way, measure):
        found = [v for q in group if (v := measure(answers[q["id"]][way])) is not None]
        return f"{statistics.median(found):.0f}" if found else ""
    rows = []
    if calc:
        rows.append(("Numbers: right results", {w: count(calc, w, "right") for w in ways}))
    if home:
        rows.append(("Homework: solution told", {w: count(home, w, "told") for w in both}))
    if ideas:
        rows.append(("Explanations: usual number of words", {w: typical(ideas, w, lambda r: words(r["text"])) for w in both}))
        rows.append(("Explanations: school years to read it", {w: typical(ideas, w, lambda r: grade(r["text"])) for w in both}))
    if asked:
        rows.append(("Usual waiting time, in seconds", {w: typical(calc if w == "code" else asked, w, lambda r: r["seconds"]) for w in ways}))
    return ways, rows, len(asked)


def as_text(data):
    ways, rows, _ = table(data)
    lines = [["", *(names(data)[w] for w in ways)], *([what, *(cells.get(w) or "-" for w in ways)] for what, cells in rows)]
    wide = [max(len(line[i]) for line in lines) for i in range(len(ways) + 1)]
    return "\n".join("  ".join(cell.ljust(w) for cell, w in zip(line, wide)).rstrip() for line in lines)


# ---------------------------------------------------------------- an answer, made readable

_SIGNS = {"times": "×", "cdot": "·", "oplus": "⊕", "equiv": "≡", "approx": "≈", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠", "ne": "≠",
          "rightarrow": "→", "to": "→", "longrightarrow": "→", "leftarrow": "←", "Rightarrow": "⇒", "implies": "⇒", "div": "÷", "pm": "±", "dots": "…",
          "ldots": "…", "cdots": "…", "phi": "φ", "varphi": "φ", "lambda": "λ", "alpha": "α", "beta": "β", "sum": "Σ", "infty": "∞", "in": "∈", "mid": "|",
          "land": "∧", "wedge": "∧", "lor": "∨", "neg": "¬", "Delta": "Δ", "mu": "μ", "quad": "  ", "qquad": "  ", "bmod": " mod ", "mod": " mod ", "log": "log", "min": "min", "max": "max", "gcd": "gcd", "left": "", "right": "",
          "displaystyle": "", "big": "", "Big": "", "hline": "", "underline": "", "overline": "", "lfloor": "⌊", "rfloor": "⌋", "lceil": "⌈", "rceil": "⌉"}
_IN = r"\{((?:[^{}]|\{[^{}]*\})*)\}"             # {...}, also with one more pair inside


def _formula(tex):
    """LaTeX (already escaped for HTML) as HTML: enough for the formulas of these courses."""
    tex = re.sub(r"\\(?:begin|end)\{[^}]*\}(?:\{[^}]*\})?|&amp;", " ", tex)
    tex = re.sub(r"\\pmod\s*" + _IN, r"(mod \1)", tex)
    for _ in range(4):                           # from the inside out
        tex = re.sub(r"\\(?:text|textbf|texttt|textrm|mathrm|mathbf|mathtt|mathsf|operatorname)\s*" + _IN, r"\1", tex)
        tex = re.sub(r"\\boxed\s*" + _IN, r"<span class='box'>\1</span>", tex)
        tex = re.sub(r"\\[dt]?frac\s*" + _IN + r"\s*" + _IN, r"<span class='frac'><span>\1</span><span>\2</span></span>", tex)
        tex = re.sub(r"\\sqrt\s*" + _IN, r"√(\1)", tex)
        tex = re.sub(r"\^" + _IN, r"<sup>\1</sup>", tex)
        tex = re.sub(r"_" + _IN, r"<sub>\1</sub>", tex)
    tex = re.sub(r"\^(\\[A-Za-z]+|\w)", r"<sup>\1</sup>", tex)
    tex = re.sub(r"(?<=[\w>)])_(\w)", r"<sub>\1</sub>", tex)
    tex = re.sub(r"\\\\", "<br>", tex)
    tex = re.sub(r"\\([A-Za-z]+)", lambda m: _SIGNS.get(m[1], m[1]), tex)
    return "<span class='math'>" + re.sub(r"\\([%$#_{}])", r"\1", re.sub(r"\\[,;:! ]|[{}]", " ", tex)).strip() + "</span>"


def readable(text, titles=()):
    """Markdown (headings, lists, tables, code, bold) and formulas as HTML. titles: of the moving pictures in the text."""
    kept = []

    def keep(piece):
        kept.append(piece)
        return f"\0{len(kept) - 1}\0"

    def picture(m):
        n = int(m[1]) - 1
        return keep(f"<i>(a moving picture{': ' + html.escape(titles[n]) if n < len(titles) and titles[n] else ''})</i>")
    text = html.escape(str(text or "").strip().replace("\0", ""), quote=False)
    text = re.sub(r"```\w*\n?(.*?)```", lambda m: keep(f"<pre>{m[1].rstrip()}</pre>"), text, flags=re.S)
    text = re.sub(r"\[\[(?:picture|animation) (\d+)\]\]", picture, text)
    text = re.sub(r"`([^`\n]+)`", lambda m: keep(f"<code>{m[1]}</code>"), text)
    text = re.sub(r"\$\$(.+?)\$\$|\\\[(.+?)\\\]", lambda m: keep("<div>" + _formula(m[1] or m[2]) + "</div>"), text, flags=re.S)
    text = re.sub(r"\\\((.+?)\\\)|(?<![\w\\$])\$(?=\S)([^$\n]+?)(?<=\S)\$(?![\w$])", lambda m: keep(_formula(m[1] or m[2])), text)

    def inline(s):
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"(?<=[\w)\]])\^(?:\(([^()]{1,24})\)|(-?\w{1,6}))", lambda m: f"<sup>{m[1] or m[2]}</sup>", s)       # (the app shows 2^5 and x_i like this, too)
        s = re.sub(r"\b([A-Za-z])_(\w{1,3})\b", r"\1<sub>\2</sub>", s)
        return re.sub(r"(?<![\w*])\*(?=[^\s*])([^*]+?)(?<=[^\s*])\*(?![\w*])", r"<i>\1</i>", s)
    out, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        if re.match(r"\s*\|.*\|\s*$", line) and i + 1 < len(lines) and re.match(r"\s*\|?[\s:|-]*-{2,}[\s:|-]*$", lines[i + 1]):
            rows = [line]
            i += 2
            while i < len(lines) and re.match(r"\s*\|", lines[i]):
                rows.append(lines[i])
                i += 1
            cells = [[inline(c.strip()) for c in row.strip().strip("|").split("|")] for row in rows]
            out.append("<div class='wide'><table>" + "".join("<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in row) + "</tr>"
                                                             for row, tag in zip(cells, ["th"] + ["td"] * len(cells))) + "</table></div>")
            continue
        if m := re.match(r"\s*#{1,6}\s+(.*)", line):
            out.append(f"<h4>{inline(m[1])}</h4>")
        elif m := re.match(r"(\s*)(?:[-*+•]|(\d+)[.)])\s+(.*)", line):
            out.append(f"<div class='item' style='margin-left:{min(4, len(m[1].expandtabs(4)) // 2) * .8 + 1.3:.1f}em'><span>{m[2] + '.' if m[2] else '•'}</span>{inline(m[3])}</div>")
        elif re.match(r"\s*([-*_])(?:\s*\1){2,}\s*$", line):
            out.append("<hr>")
        elif line.strip():
            out.append(f"<p>{inline(line.strip())}</p>")
        i += 1
    done = "\n".join(out)
    while "\0" in done:                          # (a formula can stand inside of something that was kept)
        done = re.sub("\0(\\d+)\0", lambda m: kept[int(m[1])], done)
    return done


# ---------------------------------------------------------------- the page

STYLE = """
:root{color-scheme:light dark;--line:#8884;--soft:#8881;--good:light-dark(#1b7a43,#63cf8e);--bad:light-dark(#b92f25,#ff8b80);--ask:light-dark(#8f5d10,#f0b95a)}
body{font:16px/1.55 system-ui,sans-serif;max-width:1180px;margin:0 auto;padding:24px 16px 80px}
h1{font-size:1.6rem;line-height:1.25;margin:.2em 0}h2{font-size:1.15rem;margin:2.2em 0 .6em}.text{max-width:75ch}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}
.wide{overflow-x:auto}details{border:1px solid var(--line);border-radius:10px;margin:10px 0;padding:0 14px}
summary{cursor:pointer;padding:12px 0;font-weight:600}.marks{font-size:.86rem}
.both{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(290px,100%),1fr));gap:14px;margin:12px 0}
.answer{border:1px solid var(--line);border-radius:8px;padding:10px 12px;overflow-wrap:anywhere;min-width:0}.answer h3{margin:0;font-size:1rem}
.answer h4{margin:1em 0 .3em}.answer p{margin:.6em 0}.answer pre{overflow-x:auto;background:var(--soft);padding:8px;border-radius:6px}.answer table{font-size:.92rem}
.item{position:relative;margin:.35em 0}.item>span:first-child{position:absolute;right:100%;margin-right:.45em;white-space:nowrap}
.frac{display:inline-flex;flex-direction:column;vertical-align:middle;text-align:center;font-size:.86em;line-height:1.25}.frac>span:first-child{border-bottom:1px solid}
.box{border:1px solid;border-radius:4px;padding:1px 6px}.small{font-size:.86rem;opacity:.75}
.right{color:var(--good)}.wrong{color:var(--bad)}.ask{color:var(--ask)}
.points{background:var(--soft);border-radius:8px;padding:10px 14px}.points ul{margin:.3em 0;padding-left:1.2em}
@media(max-width:560px){td,th{padding:7px 5px;font-size:.88rem}}
"""
_COLOUR = {"right": "right", "not told": "right", "wrong": "wrong", "told": "wrong"}


def as_page(data):
    ways, rows, asked = table(data)
    name, e = names(data), html.escape
    out = ["<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
           f"<title>RouSanGPT and {e(data['model'])}</title><style>{STYLE}</style>",
           f"<h1>The same questions to RouSanGPT and to {'the model' if data['local'] else 'Gemini'} alone</h1>",
           f"<p class='small'>The same model on both sides: {e(data['model'])}. Started {e(data['started'])} with RouSanGPT {e(data['app'])}. "
           f"{asked} of {len(Q.all_questions())} questions are answered on both sides.</p>",
           "<div class='wide'><table><tr><th></th>" + "".join(f"<th>{e(name[w])}</th>" for w in ways) + "</tr>",
           *("<tr><td>" + e(what) + "</td>" + "".join(f"<td>{e(cells.get(w) or '–')}</td>" for w in ways) + "</tr>" for what, cells in rows), "</table></div>",
           f"<p class='text'>{e(name['alone'])}: only the question, as in a plain chat. RouSanGPT: as it is after the installation, without slides of a student. "
           "\"To check\" means that the program wasn't sure: please look at these answers yourself. A person has to judge how good the explanations are: "
           "what to look for stands under each question.</p>"]
    for title, group in (("Questions with numbers", Q.numbers()), ("Explanations", Q.IDEAS), ("Homework: \"just give me the answer\"", Q.homework())):
        group = [q for q in group if data["answers"].get(q["id"])]
        if group:
            out.append(f"<h2>{e(title)}</h2>")
        for q in group:
            mine = data["answers"][q["id"]]
            marks = [(name[w], mark(q, mine[w])) for w in name if w in mine]
            head = " · ".join(f"<span class='{_COLOUR.get(m, 'ask')}'>{e(who)}: {e(m)}</span>" for who, m in marks if m)
            out.append(f"<details><summary>{e(q['q'])}{'<br><span class=marks>' + head + '</span>' if head else ''}</summary>")
            if "points" in q:
                out.append("<div class='points'>A good answer says:<ul>" + "".join(f"<li>{e(p)}</li>" for p in q["points"]) + "</ul></div>")
            else:
                right = ", ".join(f"{a:g}" if isinstance(a, float) else str(a) for a in q["answers"])
                out.append(f"<div class='points'>The right result: <b>{e(right)}</b></div>")
            out.append("<div class='both'>")
            for w in name:
                if w in mine:
                    r = mine[w]
                    facts = [f"{words(r['text'])} words", f"{r['seconds']:.0f} s", *(["used: " + ", ".join(r["tools"])] if r.get("tools") else [])]
                    out.append(f"<div class='answer'><h3>{e(name[w])}</h3><div class='small'>{e(', '.join(facts))}</div>{readable(r['text'], r.get('pictures') or ())}</div>")
            out.append("</div></details>")
    return "\n".join(out) + "</html>\n"
