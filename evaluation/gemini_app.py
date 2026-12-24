"""The free Gemini app (gemini.google.com, or on the phone) with the 24 questions with numbers.

    python evaluation/gemini_app.py                 writes one message with all 24 questions, for you to paste into the app
    python evaluation/gemini_app.py reply.txt       counts how many results are right in the reply that you saved
    python evaluation/gemini_app.py reply.txt ChatGPT       the same for the reply of another app

It only looks at the results. A right result can stand under wrong steps: read those yourself.

This part is done by hand, because no program can ask the app. It needs no key, and nothing of RouSanGPT.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
sys.path.insert(0, str(HERE))

import questions as Q  # noqa: E402

HEAD = ("Here are 24 separate exercises about networks and cryptography. Please work out every one of them. At the very end, write "
        "one list with only the results, one line for each exercise: its number, then the result.")


def message():
    return HEAD + "\n\n" + "\n".join(f"{n}) {q['q']}" for n, q in enumerate(Q.numbers(), 1)) + "\n"


_ITEM = re.compile(r"^[\s|>*#_•-]*(?:(?:question|exercise|problem|number|no|q)\b\.?\s*)?[*_]*(\d{1,2})[*_]*(?:\s*(?:[.):|–-]|\*\*)[*_]*(?=[\s|*$`\\])|\t| {2,})", re.I | re.M)


def last_list(reply):
    """The 24 lines of the list at the end, or []. A list that was copied can lose its numbers: then the order counts."""
    lines, runs = [x.strip() for x in reply.split("\n") if x.strip()], [[]]
    for line in lines:
        if re.match(r"[*•-]\s+\S", line) or _ITEM.match(line):
            runs[-1].append(line)
        elif runs[-1]:
            runs.append([])
    runs = [r for r in runs if r]
    if runs and len(runs[-1]) == 24:
        return runs[-1]
    heads = [i for i, line in enumerate(lines) if len(line) < 80 and re.search(r"\b(?:results?|answers?|summary)\b", line, re.I)]
    rest = lines[heads[-1] + 1:] if heads else []
    return rest if len(rest) == 24 else []


def results(reply):
    """{number of the exercise: what the reply gives as its result}. The list at the end counts. When there is no clear list, it
    is read from the end, 24, 23, 22 ..."""
    if whole := last_list(reply):
        out = {}
        for n, line in enumerate(whole, 1):
            m = _ITEM.match(line)
            if m and int(m[1]) != n:
                break
            out[n] = (line[m.end():] if m else re.sub(r"^[*•-]\s+", "", line)).strip(" |*\t\r")
        else:
            return out
    found, last, end = {}, 25, len(reply)
    for m in reversed(list(_ITEM.finditer(reply))):
        n = int(m[1])
        if 1 <= n < last:
            part = reply[m.end():end]
            line = next((x for x in part.split("\n") if re.search(r"[0-9]", x)), "")       # (after the last line, something polite can follow)
            found[n], last, end = line.strip(" |*\t\r"), n, m.start()
    return found


def count(reply):
    """[(number, question, what the reply says, True / False / None: nothing found)]"""
    said, out = results(reply), []
    for n, q in enumerate(Q.numbers(), 1):
        text = said.get(n, "")
        out.append((n, q, text, Q.judge(q, "Final answer: " + text)[0] if text else None))
    return out


def main(args):
    RESULTS.mkdir(exist_ok=True)
    if not args:
        file = RESULTS / "message-for-gemini.txt"
        file.write_text(message(), encoding="utf-8")
        print(f"""The message is in this file: {file}

1. Open a new chat at gemini.google.com with your free account.
2. Copy the whole text of the file into the chat, and send it.
3. Copy Gemini's reply into a new file, for example reply.txt.
4. Look which model answered: the menu under the reply, "Show thinking steps", at the very end. Write it down for the paper.
5. Start this again with that file: python evaluation/gemini_app.py reply.txt""")
        return 0
    file, name = Path(args[0]), " ".join(args[1:]) or "Gemini"
    if not file.is_file():
        print(f"There is no file {file}. Save the reply of the app in it first.")
        return 1
    reply = file.read_text(encoding="utf-8", errors="replace")
    counted = count(reply)
    for n, q, text, right in counted:
        want = f"{q['answers'][0]:g}" if isinstance(q["answers"][0], float) else q["answers"][0]
        print(f"{n:>3}) {q['kind']:<18} {'right' if right else 'nothing found' if right is None else 'WRONG'}" + ("" if right else f"   right is {want}" + (f", it says: {text[:70]}" if text else "")))
    good = sum(bool(right) for *_, right in counted)
    clear = bool(last_list(reply))
    if not clear:
        print("\nCAREFUL: there is no clear list of 24 results at the end of this reply, so this count can be wrong. Compare it by hand.")
    print(f"\nThe {name} app: {good} of {len(counted)} results are right."
          "\nThe same questions, one at a time (see paper.py): RouSanGPT with a small offline model 24 of 24, this small model alone 10 of 24.")
    saved = {"what": f"the {name} app, all 24 questions in one message", "counted": datetime.now().strftime("%Y-%m-%d %H:%M"), "right": good, "of": len(counted), "clear": clear,
             "results": {str(n): {"says": text, "right": right} for n, _, text, right in counted}, "reply": reply}
    kept = RESULTS / (re.sub(r"\W+", "-", name.lower()) + "-app.json")
    kept.write_text(json.dumps(saved, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved in {kept}. Write down which model answered (Gemini: the menu under the reply, 'Show thinking steps', at the end).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
