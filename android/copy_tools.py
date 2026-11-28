"""Copy the PC app's tool files into android/src, so the phone app uses the same tools.

Run it before `flet run` or `flet build apk` (build_apk.sh does it for you):
    python copy_tools.py
"""
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
SRC = HERE / "src"

TOOL_FILES = ["tools.py", "more_tools.py", "extra_tools.py", "number_theory_tools.py",
              "finite_field_tools.py", "cipher_tools.py"]

for name in TOOL_FILES:
    shutil.copy2(PROJECT / name, SRC / name)
    print("copied", name)

# (the phone app has its own one-colour logo: art/logo-mono.svg -> src/assets,
#  made by art/make_icons.sh, so the PC icon is no longer copied)
