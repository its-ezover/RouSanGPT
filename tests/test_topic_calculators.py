"""The topic calculators (topic_calculators.py): every plan's numbers come from one of them, and
every draft plan's templates are filled from its calculator's values. Offline: no AI is asked."""
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ROUSANGPT_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(ROOT))
os.chdir(os.environ["ROUSANGPT_DATA_DIR"])

import course_facts  # noqa: E402
import lesson_plans as L  # noqa: E402
import topic_calculators as T  # noqa: E402

failed = 0


def check(name, ok):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name, flush=True)
    if not ok:
        failed += 1


def values(name, **inputs):
    return T.CALCULATORS[name](**inputs)[1]


check("every calculator runs with its defaults and returns facts and values",
      all(isinstance(T.CALCULATORS[n]()[0], dict) and T.CALCULATORS[n]()[1] for n in T.CALCULATORS))
check("course_facts knows every topic calculator", set(T.CALCULATORS) <= set(course_facts.CALCULATOR_BY_NAME))
check("CRC: 101110 divided by 1001 leaves R = 011", values("crc")["R"] == "011")
check("ALOHA with 10 nodes: slotted 0.387, pure 0.199",
      (values("aloha")["slotted"], values("aloha")["pure"]) == ("0.387", "0.199"))
check("fragmentation: 3 fragments, the second at offset 185",
      (values("ip_fragmentation")["count"], values("ip_fragmentation")["second_off"]) == ("3", "185"))
check("Euclid: gcd(710, 310) = 10", values("euclid")["gcd"] == "10")
check("extended Euclid: 1759 x -111 + 550 x 355 = 1", (values("extended_euclid")["x"], values("extended_euclid")["y"])
      == ("-111", "355"))
check("Fermat: 7^18 mod 19 = 1", values("modular_power", base=7, exponent=18, modulus=19)["result"] == "1")
check("Miller-Rabin calls 1729 composite with a = 671", values("miller_rabin")["verdict"] == "composite")
check("CRT: 2, 3, 2 mod 3, 5, 7 gives 23", values("chinese_remainder")["x"] == "23")
check("Caesar: meet me after the toga party -> PHHWPHDIWHUWKHWRJDSDUWB",
      values("caesar")["cipher"] == "PHHWPHDIWHUWKHWRJDSDUWB")
check("AES: S-box(95) = 2A, MixColumns 87 6E 46 A6 -> 47 37 94 ED",
      (values("aes_byte")["sbox"], values("aes_byte")["mixed"]) == ("2A", "47 37 94 ED"))
check("LFSR b4 = b1 xor b0 from 0001: period 15", values("lfsr")["period"] == "15")
check("RC4 toy example: S = 2 3 7 4 6 0 1 5, C = 4 3 2 3",
      (values("rc4")["S"], values("rc4")["cipher"]) == ("2 3 7 4 6 0 1 5", "4 3 2 3"))

drafts = sorted(L.DRAFTS_DIR.glob("*.json")) if L.DRAFTS_DIR.exists() else []
bad = []
for path in drafts:
    plan = L.LessonPlan.model_validate_json(path.read_text())
    calc = T.CALCULATORS.get(plan.calculator) or course_facts.CALCULATOR_BY_NAME.get(plan.calculator)
    have = set(calc(**plan.inputs)[1]) if calc else set()
    text = " ".join([s.narration + " " + " ".join(s.bullets) + " " + " ".join(s.inputs) for s in plan.scenes])
    missing = set(re.findall(r"\{(\w+)\}", text)) - have
    if missing:
        bad.append(f"{path.stem}: {sorted(missing)}")
check(f"every draft plan's templates are calculator values ({len(drafts)} drafts)", not bad)
for b in bad:
    print("   ", b)

print("\nall passed" if not failed else f"\n{failed} failed")
sys.exit(1 if failed else 0)
