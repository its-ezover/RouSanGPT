"""Packo's stickers in the chat: at the right moments, not too often, and never beside a sad message.

    python tests/test_stickers.py
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import history_store  # noqa: E402
import settings  # noqa: E402
import stickers  # noqa: E402

failed = []


def check(name, ok, got=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"\n        got: {got!r}"))
    if not ok:
        failed.append(name)


class Chat:
    """A pretend chat. say() answers with a result, and returns the sticker's pose ("" for none)."""

    def __init__(self, often="sometimes"):
        self.messages, self.often, self.last = [], often, None

    def say(self, text, reply="An answer in English.", **result):
        self.last = stickers.choose(text, {"reply": reply, **result}, self.messages, self.often)
        self.messages += [{"role": "user", "text": text}, {"role": "bot", "text": reply, **result, **({"sticker": self.last} if self.last else {})}]
        return self.last["pose"] if self.last else ""


# ---------- the moments ----------
c = Chat()
check("first message of a chat: hello", c.say("Explain NAT") == "hello")
check("an ordinary question: none", c.say("and what is a port?") == "")
check("the final answer is 67: six seven", Chat().say("gcd of 134 and 201", reply="The **gcd(134, 201) is 67**. It divides both.") == "sixseven")
check("... written as a calculation", Chat().say("60 + 7", reply="60 + 7 = **67**.") == "sixseven")
check("... alone on the last line", Chat().say("what is 60+7", reply="Add the two numbers.\n\n**67**") == "sixseven")
check("... also in Arabic", Chat().say("ما هو القاسم المشترك؟", reply="إذن الإجابة هي **٦٧**.") == "sixseven")
c67 = Chat()
c67.say("Explain NAT")
check("... but not a slide or a port number", [c67.say("where is it?", reply="Open slide 67."), c67.say("DHCP", reply="DHCP listens on ports 67 and 68."), c67.say("60 + 8", reply="60 + 8 = **68**.")] == ["", "", ""])
check("a right answer", c.say("5001", graded="right") == "right", c.last)
check("... the next one waits for its turn", c.say("80", graded="wrong") == "", c.last)
check("... but thanks never waits", c.say("thanks a lot!!") == "thanks", c.last)
check("... once is enough", c.say("thank you!") == "", c.last)
check("... and nobody waits because of a greeting", c.say("443", graded="wrong") == "wrong", c.last)
c = Chat("often")
got = [c.say("x"), *[c.say("a", graded="right") for _ in range(10)]]
check("three, five and ten right answers in a row", [i for i, p in enumerate(got) if p == "streak"] == [3, 5, 10] and "" not in got, got)
check("... with the number on it", c.last["say"] == "10 IN A ROW!", c.last)
check("... a wrong answer ends the row", [c.say("b", graded="wrong"), c.say("a", graded="right")] == ["wrong", "right"], c.last)
c = Chat("often")
said = [c.say("a", graded="wrong") and c.last["say"] for _ in range(4)]
check("the words take turns", len(set(said)) == 3 and all(a != b for a, b in zip(said, said[1:])), said)
c = Chat("never")
check("never: none at all", [c.say("hi"), c.say("a", graded="right"), c.say("thanks")] == ["", "", ""])


def slide(k, of=20, title="Chapter 5", **more):
    return {"tour": {"title": title, "k": k, "of": of, "next": k < of, "show": True, "on": True}, **more}


c = Chat()
c.say("hi")
check("a chapter begins, slide after slide", c.say("explain chapter 5 slide by slide", **slide(1)) == "go", c.last)
check("... the next slides are quiet", [c.say("next", **slide(k)) for k in range(2, 6)] == [""] * 4)
check("... a slide from a past exam", c.say("next", exam=True, **slide(6)) == "exam", c.last)
check("... halfway", [c.say("next", **slide(k)) for k in (7, 8, 9, 10)] == ["", "", "", "half"], c.messages[-1])
check("... a pause every ten slides", [c.say("next", **slide(k, of=60)) for k in range(17, 21)][-1] == "break", c.last)
check("... the end", c.say("next", tour={"title": "Chapter 5", "k": 20, "of": 20, "next": False, "show": False, "on": True}) == "done", c.last)
check("an exam tomorrow", Chat("often").say("my midterm is tomorrow, help") == "study")
check("I don't get it", Chat("often").say("I still don't get it") == "idea")
check("a video is ready", Chat("often").say("make a video", media=[{"type": "video"}]) == "ready")
check("a new lesson is ready", Chat("often").say("a lesson about VLANs", made_lesson=True) == "ready")
check("good night, bye", [Chat().say("good night!"), Chat().say("bye"), Chat().say("see you tomorrow")] == ["night", "bye", "bye"])
check("... but not a question that only holds the word", [Chat().say("thanks, but how does the NAT table find the port of the second laptop?"), Chat().say("what does the TCP goodbye look like?")] == ["hello", "hello"])

# ---------- Arabic ----------
c = Chat("often")
check("an Arabic answer: Arabic words", c.say("شكرا", reply="على الرحب والسعة، إذا بدك إشي ثاني احكيلي") == "thanks" and stickers._ARABIC.search(c.last["say"]), c.last)
c = Chat("often")
c.say("هاي", reply="أهلا وسهلا فيك")
check("... also for a right answer", c.say("١", reply="صح عليك، ممتاز كثير", graded="right") == "right" and stickers._ARABIC.search(c.last["say"]), c.last)

# ---------- never beside something sad ----------
c = Chat("often")
check("a sad message: none", [c.say("my grandfather died yesterday and my exam is tomorrow"), c.say("5", graded="right")] == ["", ""], c.last)
check("... and in Arabic", Chat("often").say("بفكر انتحر") == "")
check("... but a process may be killed", Chat("often").say("how do I kill a process?") == "hello")

# ---------- saved with the chat, and the setting ----------
history_store.init()
chat = history_store.create_chat()
history_store.add_exchange(chat, "Explain NAT", {"reply": "One address for all.", "sticker": {"pose": "hello", "say": "HEY!"}})
check("a sticker is saved with its message", history_store.get_messages(chat)[1].get("sticker") == {"pose": "hello", "say": "HEY!"})
check("the setting is known", settings.get("stickers") == "sometimes" and set(settings.STICKERS) == set(stickers.GAP))
settings.save({"stickers": "never"})
check("... and used", stickers.choose("hi", {"reply": "x"}, []) is None)
settings.save({"stickers": "sometimes"})
page = (Path(stickers.__file__).parent / "web" / "player" / "stickers.js").read_text(encoding="utf-8")
check("the page can draw every pose", all(f"  {p}: {{" in page or f'  "{p}": {{' in page for p in stickers.SAYS), stickers.SAYS.keys())
check("no words are too long for a sticker", all(len(w) <= 16 for says in stickers.SAYS.values() for words in says for w in words))

print(f"\n{len(failed)} failed" if failed else "\nAll sticker tests passed")
sys.exit(bool(failed))
