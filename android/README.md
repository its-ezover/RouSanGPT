# RouSanGPT for Android 📱

A phone version of RouSanGPT. It runs **on its own** (no PC server needed): the
phone talks to Gemini directly over the internet and runs the same Python tools as
the PC app.

**What it has**
- Chat with the tutor (English, or Arabic in the Jordanian dialect)
- All 36 calculator and cryptography tools (subnetting, delays, CRC, checksum,
  Dijkstra, calculator, number theory, GF(2^n), classical ciphers)
- Quizzes: the app itself shows the questions, checks the answers (also other words
  with the same meaning) and keeps the score, the same as the PC app
- Gemini models that stay up to date: new ones are found and tested once a day, the
  newest are used first, and a busy or used-up model is skipped for a while
- Answers in the asked language (a wrong one is translated), and an empty answer is
  asked again
- Hint mode for homework
- The course materials (slides, homework questions, textbooks), packed into the app
- Your last chat is saved on the phone

**What it does not have** (use the PC app for these)
- Videos, animations and diagrams
- Adding new materials on the phone (add them in the PC app, then rebuild the APK)

## Files

| File | What it does |
|---|---|
| `src/main.py` | The screens: API key screen and chat screen |
| `src/mobile_agent.py` | The tutor rules and the tool loop (phone version of `agent.py`) |
| `src/gemini_rest.py` | Sends requests to Gemini, switches models when one is busy |
| `src/mobile_quiz.py` | The quiz tools (phone version of `quiz.py`) |
| `src/materials.py` | Searches the packed course materials (keyword search, works offline) |
| `build_materials.py` | Packs the PC app's course materials into `src/course_materials.db` |
| `copy_tools.py` | Copies the tool files from the main project into `src/` |
| `build_apk.sh` | Copies the tools and builds the APK in one go |

The tool files (`tools.py`, `cipher_tools.py`, ...) and the rules shared with the PC
app (`gemini_models.py`, `quiz_rules.py`, `reply_check.py`) are **copied** from the main
project, so if you change one of them on the PC, run `python copy_tools.py` again.

## The course materials

The PC app searches its materials with a model that is too heavy for a phone. So
`build_materials.py` packs the same pieces into one SQLite file with a keyword
index, on the PC, and the APK carries that file. The phone searches it with
Python's built-in `sqlite3`: no extra packages and no internet needed for the search.

```bash
python build_materials.py              # everything except the answer keys (~14 MB)
python build_materials.py --only-notes # only RouSanGPT's own notes, for an app you give away
python build_materials.py --no-books   # only slides and homework (much smaller)
```

It finds the installed app's database by itself (`~/.local/share/RouSanGPT/data/course_db`);
use `--db PATH` for another one. Answer keys (file names with "solution" or "answer")
are never packed, just like the PC tutor never reads them. After you add materials
in the PC app, run it again and rebuild the APK.

Every question is sent with the best matching excerpts (3 from the slides, 2 from
the homework, 3 from the books), like on the PC. The materials are in English, so
for Arabic questions the tutor searches again with English keywords
(`search_course_materials` tool).

**Sharing the APK:** the default pack includes the full text of the textbooks. That
is fine on your own phone, but slides and textbooks are copyrighted. If you give the APK to
others, build it with `bash build_apk.sh --only-notes`: then it holds only RouSanGPT's own notes.

## Step 1: try it on your PC first

```bash
cd android
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install "flet[all]==0.28.3" certifi
python copy_tools.py
python build_materials.py
flet run
```

A phone-shaped window opens. Paste your Gemini key and ask something like
"how many hosts in 192.168.1.0/26?".

## Step 2: build the APK

```bash
bash build_apk.sh                  # or: bash build_apk.sh --no-books
```

The first build takes a long time (10 to 30 minutes): Flet downloads Flutter, Java
and the Android SDK by itself. Later builds are much faster.

The APK ends up in `android/build/apk/`. Copy it to your phone and open it (allow
"install unknown apps" when Android asks).

## Tests (no internet needed)

```bash
python tests/test_mobile.py
```
