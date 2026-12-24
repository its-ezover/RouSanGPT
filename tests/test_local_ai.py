"""Which local model answers: a mixture of experts with 4 bits (Q4) comes first, if it fits into the computer. No Ollama and no
LM Studio are needed: their answers are stand-ins."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp()
os.environ.pop("LOCAL_MODEL", None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import lmstudio  # noqa: E402
import local_ai as L  # noqa: E402
import settings  # noqa: E402

failed = 0


def check(name, ok, detail=""):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or detail == "" else f"   {detail}"), flush=True)
    failed += not ok


# ---------- reading the names ----------
SAID = {"Q4_K_M": 4, "qwen3-30b-a3b@q4_k_s": 4, "UD-IQ4_XS": 4, "MXFP4": 4, "nvfp4": 4, "llama-3.2-3b-instruct-4bit": 4, "model-8bit": 8, "Q8_0": 8, "qwen2.5:7b-instruct-q8_0": 8, "F16": 16, "bf16": 16, "Q5_K_M": 5,
        "int4": 4, "qwen2.5:3b": None, "gemma4:26b": None, "phi-4": None, "": None}
check("bits: read from the name of a quant", all(L.bits(t) == b for t, b in SAID.items()) or print({t: L.bits(t) for t, b in SAID.items() if L.bits(t) != b}))
MOES = ["gpt-oss:20b", "qwen3-30b-a3b", "qwen/qwen3.6-35b-a3b", "granite4:tiny-h", "gemma4:26b", "mixtral:8x7b", "granite-4.0-h-tiny-7b-a1b"]
DENSE = ["qwen2.5:3b", "llama3.2:3b", "gemma3:27b", "phi-4", "mistral-small3.2:24b"]
check("moe: known by the name, or by the family that Ollama tells", all(map(L.is_moe, MOES)) and not any(map(L.is_moe, DENSE)) and L.is_moe("my-own-model", "qwen3moe"))

# ---------- the suggestion ----------
check("suggested: every model of the list is stored with 4 bits", all(L.bits(m["quant"]) == 4 for m in L.MODEL_CHOICES))
check("suggested: a mixture of experts whenever one fits", [L.recommended_model(16, None), L.recommended_model(16, 16), L.recommended_model(64, 24), L.recommended_model(4, None)] == ["granite4:tiny-h", "gpt-oss:20b", "qwen3.6:35b", "qwen2.5:3b"] or
      print([L.recommended_model(16, None), L.recommended_model(16, 16), L.recommended_model(64, 24), L.recommended_model(4, None)]))


# ---------- choosing among the downloaded ones ----------
def m(name, size=0, quant="", **more):
    return {"name": name, "size_gb": size, "quant": quant, **more}


check("best: with the same model twice, the one with 4 bits", L.best([m("qwen3-30b-a3b@q8_0", 32), m("qwen3-30b-a3b@q4_k_m", 18), m("qwen3-30b-a3b@q2_k", 11)], 40) == "qwen3-30b-a3b@q4_k_m")
check("best: a mixture of experts before a dense model", L.best([m("gemma3:12b", 8.1, "Q4_K_M"), m("granite4:tiny-h", 4.2, "Q4_K_M")], 20) == "granite4:tiny-h")
check("best: but only one that fits", L.best([m("qwen3.6:35b", 23, "Q4_K_M"), m("llama3.2:3b", 2, "Q4_K_M")], 9) == "llama3.2:3b" and L.best([m("a-70b", 40, "Q4_K_M"), m("b-32b", 20, "Q4_K_M")], 9) == "b-32b")
check("best: never a model that only makes numbers for the search", L.best([m("nomic-embed-text", .3), m("qwen2.5:3b", 1.9)], 9) == "qwen2.5:3b" and L.best([m("bge-m3", 1)], 9) is None and L.best([], 9) is None)

TAGS = {"models": [{"name": "llama3.1:8b-instruct-q8_0", "size": 8.5 * 1024 ** 3, "details": {"family": "llama", "families": ["llama"], "quantization_level": "Q8_0"}},
                   {"name": "someone/tutor:latest", "size": 5 * 1024 ** 3, "details": {"family": "qwen3moe", "quantization_level": "Q4_K_M"}}]}
L._get = lambda path, timeout=0: TAGS
here = L.installed_models()
check("ollama: the list says how many bits, and if it is a mixture of experts", here == [{"name": "llama3.1:8b-instruct-q8_0", "size_gb": 8.5, "quant": "Q8_0", "moe": False}, {"name": "someone/tutor:latest", "size_gb": 5.0, "quant": "Q4_K_M", "moe": True}])
L.ram_gb, L.vram_gb = (lambda: 32), (lambda: 16.0)
check("default: without the recommended model, the best one that is there", settings.local_model() == "someone/tutor:latest")
TAGS["models"].append({"name": "gpt-oss:20b", "size": 13 * 1024 ** 3, "details": {"quantization_level": "MXFP4"}})
L._default["at"] = 0
check("default: the recommended one as soon as it is there", settings.local_model() == "gpt-oss:20b")
L._get = lambda path, timeout=0: {"models": []}
L._default["at"] = 0
check("default: with nothing downloaded, the recommended one", settings.local_model() == "gpt-oss:20b")
settings.save({"local_model": "llama3.2:3b"})
check("default: what the student has chosen always wins", settings.local_model() == "llama3.2:3b")
settings.save({"local_model": ""})

# ---------- LM Studio ----------
KNOWN = {"dense-7b": {"name": "dense-7b", "quant": "Q4_K_M", "moe": False, "loaded": False}, "big-30b-a3b": {"name": "big-30b-a3b", "quant": "8bit", "moe": True, "loaded": False},
         "big-30b-a3b@q4": {"name": "big-30b-a3b@q4", "quant": "Q4_K_S", "moe": True, "loaded": False}}
lmstudio.details = lambda timeout=0: KNOWN
check("lm studio: the mixture of experts with 4 bits", lmstudio.model(list(KNOWN)) == "big-30b-a3b@q4")
KNOWN["dense-7b"]["loaded"] = True
check("lm studio: a model that is loaded already answers at once, so it comes first", lmstudio.model(list(KNOWN)) == "dense-7b")
lmstudio.details = lambda timeout=0: {}
check("lm studio: an older version only has names", lmstudio.model(["x-7b@q8_0", "x-7b@q4_k_m"]) == "x-7b@q4_k_m" and lmstudio.model(["only-one"]) == "only-one" and lmstudio.model([]) == "")

# ---- Ollama gets enough room for the question, the rules and the tools ----
import agent  # noqa: E402
import ollama  # noqa: E402

asked = []


def pretend(model=None, messages=None, tools=(), options=None, stream=False, **rest):
    import json
    from ollama._utils import convert_function_to_tool as as_tool
    size = sum(len(str(m["content"])) for m in messages) + sum(len(json.dumps(as_tool(f).model_dump(exclude_none=True))) for f in tools)
    asked.append((size, (options or {}).get("num_ctx", 0), {f.__name__ for f in tools}))
    answer = type("R", (), {"message": ollama.Message(role="assistant", content="Fine.")})()
    return iter([answer]) if stream else answer


ollama.chat = pretend
tutor = agent.Session.__new__(agent.Session)
tutor.transcript, tutor.hint, tutor.on_text, tutor.subject = [], False, None, "networks"
tutor.few = None
tutor._ask_local("Split 192.168.1.0/24 into 4 subnets")
size, room, names = asked[-1]
check(f"ollama: a networks question of {size:,} letters gets {room:,} tokens", size / 3.4 + 1500 < room <= 24576)
check("ollama: only the tools of the subject", "split_into_subnets" in names and "modular_inverse" not in names and len(names) < 40)
tutor.subject = "both"
tutor._ask_local("Hello")
size, big, names = asked[-1]
check(f"ollama: with every tool ({size:,} letters) it gets more, {big:,}", size / 3.4 + 1500 < big and "modular_inverse" in names)
tutor.subject = "networks"
tutor._ask_local("And with 8 subnets?")
check("ollama: the number never gets smaller, so the model isn't loaded again", asked[-1][1] == big)
check("ollama: Arabic needs more room", L.room("other", [{"role": "user", "content": "شبكة " * 4000}]) > L.room("third", [{"role": "user", "content": "abcd " * 4000}]))

# ---- a small model that never stops: "+ 0 + 0 + 0 ..." for 20 minutes ----
circle = [("Let us add: " + "0 + " * 200, "Let us add: 0 + "), ("The way.\n" + "1CECE + 1 = " * 40, "The way.\n1CECE + 1 = "), ("Divide.\n" + "Step: bring down the next bit and compare again.\n" * 9, "Divide.\nStep: bring down the next bit and compare again.\n"),
          ("The end." + "\n" * 700, "The end.\n")]
check("circles: found, and the piece stays only once", [L.in_circles(text) for text, _ in circle] == [short for _, short in circle], [L.in_circles(text) for text, _ in circle])
normal = ["TCP opens a connection with three messages. " * 3, "| a | b |\n|---|---|\n" + "| 1 | 0 |\n" * 5, "11110000" * 8, "0" * 64 + " is the start.", "|" + "-" * 300, "SHA-512 fills up: " + "00 " * 111, "10.0.0.1, 10.0.0.2, 10.0.0.3, " * 4, "ab" * 100 + "c", ""]
check("circles: normal text, tables, bits and lines are none", not any(L.in_circles(text) for text in normal), [text[:20] for text in normal if L.in_circles(text)])

told, written, closed = [], [0], [0]


def lost(model=None, messages=None, tools=(), options=None, stream=False, **rest):
    told.append(options or {})

    def endless():
        try:
            yield type("R", (), {"message": ollama.Message(role="assistant", content="The remainder is 011. Look: ")})()
            while written[0] < 100000:
                written[0] += 1
                yield type("R", (), {"message": ollama.Message(role="assistant", content="0 + ")})()
        finally:
            closed[0] += 1
    return endless()


ollama.chat = lost
tutor.hint = False
text = tutor._ask_local("What is the CRC?")[0]
check("lost model: it is stopped after a few lines, and the student gets the start", text == "The remainder is 011. Look: 0 + " and written[0] < 400 and closed[0] == 1 and tutor.cut, (text[-60:], written, closed))
tutor.hint = True
tutor._ask_local("This is my homework")
check("lost model: there is a limit for every answer, and a lower one for a hint", [t["num_predict"] for t in told] == [L.ANSWER_MOST, L.HINT_MOST], told)
agent.Session._start_ollama = lambda self: True
written[0] = 0
answer = agent.Session().ask("What does a router do inside?", language="english", backend="local")["reply"]
check("lost model: the answer says that it was stopped, and what to do", answer.startswith("The remainder is 011.") and "got lost here" in answer, answer[-200:])

ollama.chat = pretend
agent.Session().ask("Why is ECB a bad choice for a picture?", language="english", backend="local")
check(f"few tools: an explanation gets no calculators ({asked[-1][0]:,} letters)", asked[-1][2] == {"more_tools_needed"} and asked[-1][0] < 24000)
answer = agent.Session().ask("What is 54^89 mod 187?", language="english", backend="local")["reply"]
check("few tools: a finished calculation gets none either, and the app shows the steps", asked[-1][2] == {"more_tools_needed"} and "Step by step" in answer and "= **65**" in answer, answer[:300])

print(f"\n{failed} failed" if failed else "\nall passed")
sys.exit(1 if failed else 0)
