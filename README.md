# RouSanGPT

<p align="center"><img src="web/logo.png" alt="RouSanGPT logo" width="160"></p>

<p align="center"><b>An AI teaching assistant for Computer Networks and Cryptography, with their labs,<br>
built on your own course slides.</b></p>

Course project for **NES 312 Computer Networks** (Instructor: Dr. Rousan).
Author: AbdulAzez Sawalma

<p align="center"><img src="docs/pictures/lesson.jpg" alt="Four lessons in four looks: Go-Back-N, TCP, NAT and RSA" width="820"></p>

---

## Contents
1. [What is RouSanGPT?](#what-is-rousangpt)
2. [What it can do](#what-it-can-do)
3. [Installation](#installation)
   - [Windows](#windows)
   - [Linux](#linux)
   - [From the source code (developers)](#from-the-source-code-developers)
   - [Android](#android)
4. [First steps](#first-steps)
5. [Add a course](#add-a-course)
6. [How it works](#how-it-works)
7. [The tools we use](#the-tools-we-use)
8. [Project structure](#project-structure)
9. [Tests and quality](#tests-and-quality)
10. [Privacy and security](#privacy-and-security)
11. [Known limitations](#known-limitations)

More to read: [how to add a whole course](docs/add-a-course.md), [how to add lessons, animations and questions](docs/lessons.md),
[how the saved videos are made](docs/saved-videos.md), [the overhaul plan](docs/overhaul-plan.md).

---

## What is RouSanGPT?

RouSanGPT is a tutor that a student installs on their own computer. It knows two
courses before you add a single file: **Computer Networks** and **Cryptography**. Their two
labs are courses of their own: the **Computer Networks Lab** and the **Information Security
Lab**. It has a written lesson, pictures and questions for 223 topics, and 69 of them are practical. You give it your course files
(slides, textbooks, homework), and then you ask it anything, in **English or Arabic**, by typing or speaking.

A general chatbot guesses numbers and invents diagrams. RouSanGPT does not:
- **The explanation starts from the course's own lesson**, and from your slides. It says
  which slide or page it used.
- **Calculations** go through exact calculators: subnetting, delays, CRC, checksums,
  Dijkstra, number theory, finite fields, ciphers.
- **Pictures** are drawn by real drawing code.
- **The app checks the AI's work** before you see it: quiz answers, known course
  mistakes, graphs against the slide, the language of the answer, and homework rules.

It uses **only free tools**: the free Gemini API, or a local model with no internet. It
runs on **Windows**, **Linux** and **Android**.

---

## What it can do

| | |
|---|---|
| **Course guide** | All 223 topics of the two courses and their two labs, in the order of the chapters: a clear explanation, moving pictures, the slides it belongs to, the common mistake, a question at the end. It tells you what to read first, remembers what you know, and brings a topic back after a few days, so you don't forget it. |
| **An animated lesson for every topic** | 223 animated lessons, 15 hours in all. 132 of them bring a natural voice with them. The others (most of the networks course and of its lab) get Microsoft's online voice when you open them for the first time; that takes a moment, once. Most of them take two to six minutes. They follow the chapters and their slides, idea by idea, with 1,286 animations. They start at once, everything moves on the exact word, worked examples are written out line by line, and each lesson asks you a question. *Full screen* shows only the lesson. You can save one as an MP4. |
| **A whole chapter as one lesson** | "Make a video about chapter 3", or "about the whole networks lab", or the button in the course guide: all topics in detail, one after the other (from 4 minutes to an hour and a half, a whole lab one to two hours). Stop whenever you like, and go on there the next day. |
| **Two labs, each one a whole course** | Every topic of the official course lists, and more, with what to type and what you should see. **Computer Networks Lab** (NES 413): 45 topics. Cables, Packet Tracer from the first router to OSPF, BGP, DHCP, FTP and NAT, IPv6, VLANs and trunks, spanning tree and access lists, Wireshark, GNS3 with MikroTik, and real routers. It was compared with the official lab manuals and slides. **Information Security Lab** (NES 455): how to write a report, Linux and permissions, encryption modes, keys that nobody can guess, the stack and its protections, buffer overflow, race conditions, SQL injection, XSS, CSRF. The crypto course has OpenSSL, CrypTool, GPG and Python. |
| **Your slides, next to every topic** | Add your professor's slides under *Materials*. Every page of the course guide then shows the slides that talk about the same thing, and "Explain it" asks the tutor about them. The tutor searches them for every question. |
| **New slides? The course grows** | Your professor has a new edition? Add it under *Materials* as always. The app compares it with the lessons by itself and says what it found: "the lessons know 50 slides, 2 are new". Press *Add to the course*, and the AI writes a lesson for the new slides, with animations. It stands in the right chapter of the course guide, marked "from your slides". Nothing on a slide gets lost: what the AI leaves out two times stands there word by word. The lessons of the app never change, and you can delete the new one again. |
| **A lesson that doesn't exist yet** | "Make a lesson about QUIC": when a topic is not in the guide, the AI writes a new lesson from its knowledge and your files. The app checks it, animates it and speaks it, and keeps it under *Your own lessons*. |
| **A chapter, slide by slide** | Write "explain chapter 6". The tutor shows one of your slides, explains it completely (the idea, an example with the slide's own numbers, what the phrases mean, what to know for the exam, a small question), and asks if you want the next one. Then the app compares the explanation with the slide: every number, name and term, also the ones that the AI has read inside the pictures. What is missing comes under "Also on this slide". You can ask something in between, go back, jump to a slide, or go on another day. Without your slides, it goes through the course guide in the same way. |
| **Past exams** | Add old exams under *Materials*, or write a question in the chat ("this came in the midterm 2023: ..."). Your slides then show what they asked, highlighted, and how often. The app already knows which topics three old exams of the university asked about (two of the networks lab, one of the networks course). It has only the topics, not the questions. "What is important for the exam?" gives you a list. |
| **Mark it and ask** | Mark any words in an answer or in the course guide, and a small bar appears: *Explain*, *Simpler*, *Example*, *More*, or *Ask…* for your own question. The tutor answers about exactly these words. |
| **Answers that teach** | The answer comes first, then one example from start to end. The picture or animation stands next to the step it shows, and plays inside the chat, also when the tutor makes a new one with your numbers. Choose your level: *New to this*, *Normal* or *Exam review*. |
| **Practice** | Questions with new numbers every time. A wrong choice is a mistake that students really make, and the app says which one you made. One round for a topic, a chapter, or the whole course. For *Exam practice* you pick the course and the chapters. |
| **Try it yourself** | 17 small labs. Networks: lose a packet in Go-Back-N, drive TCP's congestion window, find where a packet waits, cut a network into subnets, plan the addresses for three offices, find routes, watch a switch learn, follow a packet through NAT, configure two Cisco routers on a real command line, find a password in a Wireshark capture. Security: break a cipher, build RSA keys, see a picture through ECB, set the rights of a file, fill a stack until the canary dies, win a race, send a name that is a command. Each has 3 missions. |
| **Exact calculators** | Subnetting (CIDR), transmission and propagation delay, bandwidth-delay product, CRC, Internet checksum, Dijkstra, a safe calculator. |
| **Cryptography solvers** | Euclid and extended Euclid, modular inverse and powers, Euler's totient, Miller-Rabin, CRT, primitive roots, discrete logs, GF(p) and GF(2^n) polynomials (AES), and the classical ciphers. Each one shows its working the way the slides do. |
| **Pictures on request** | "Draw the TCP three-way handshake": message sequences, network layouts, flowcharts, packet headers, and 40 figures from the lectures, with your own numbers. |
| **Quizzes** | Multiple choice, fill in the blank and Wireshark-style packet questions from your materials, graded by the app, not the AI. |
| **ChatGPT and Claude** | Optional and paid: add your own key in Settings, then pick one at the top. PC version only. |
| **Hint mode** | Homework gets hints and similar practice problems, never the final answer. You can switch it off next to the message box ("Homework: full answers"). Answer keys are hidden from the tutor. |
| **Voice** | Listen to any answer with a natural voice that is made on your own computer. Ask by speaking, in English or Arabic. |
| **Your own tools** | Describe a formula in words, and the AI turns it into a calculator that the tutor can use. |
| **Several AIs** | Google Gemini (online, free key), Groq as a backup, or a local model with Ollama or LM Studio (offline). |
| **Packo** | The mascot is a data packet with a graduation cap. In a lesson he bounces along with every word, watches what moves, uses his hands on the right word, and gets a fright when a packet is lost. On the pages he looks where you point and type, reads an RFC, juggles packets, claps for a right answer, and falls asleep when you leave. Touch him. In the chat he looks over the edge of the message box, and now and then he sends a sticker that fits what you wrote. (**Settings → Look** turns this off.) |
| **Five looks** | Minimal, Frutiger Aero, Classic, Cybercore and Y2K, light and dark. Each one changes the whole app, every picture and animation, and Packo. |

<p align="center"><img src="docs/pictures/mascot.png" alt="Packo, the mascot, in the five looks" width="820"></p>

---

## Installation

**You need, in every case:**
- **A free Gemini API key.** Open https://aistudio.google.com/apikey, sign in with a
  Google account and press **Create API key**. The app asks for it the first time.
  Without a key you can still use a local model, see [Gemini or a local model](#gemini-or-a-local-model).
- **An internet connection** for Gemini and voice input. The course guide, the live lessons,
  practice and the labs work without it.
- **Your course files** (PDF, PPTX, PPT or TXT). They are not in this repository
  (they are copyrighted). You add them in the app.

| You want to… | Use |
|---|---|
| Use it as a normal app on Windows | [Windows](#windows): one setup file, nothing else to install |
| Use it as a normal app on Linux | [Linux](#linux): `./install.sh`, no sudo |
| Work on the code | [From the source code](#from-the-source-code-developers) |
| Use it on a phone | [Android](#android) |

All of them run the same program. The installed apps keep your data in their own
folder, so updating or reinstalling never touches your chats or files.

### Windows

1. Download **[RouSanGPT-Setup.exe](https://github.com/its-ezover/RouSanGPT/releases/latest/download/RouSanGPT-Setup.exe)**
   from the [Releases page](https://github.com/its-ezover/RouSanGPT/releases).
2. Open it and press **Next** until it finishes. If Windows says "Windows protected
   your PC", press **More info → Run anyway** (the setup is not signed with a paid
   certificate).
3. Open **RouSanGPT** from the Start menu.

The setup needs **no administrator rights** and **nothing else installed**. It
contains:
- its own Python, with every package;
- FFmpeg and Graphviz;
- the Visual C++ runtime;
- the course-search model.

It installs to `%LOCALAPPDATA%\Programs\RouSanGPT` and appears in **Settings → Apps**.
The app opens in its own **Microsoft Edge app window**, with no console. If Edge is
missing it uses Chrome, Brave or Firefox.

| | |
|---|---|
| Update | Run the new `RouSanGPT-Setup.exe`. It closes a running app first, and your data is kept. |
| Uninstall | **Settings → Apps → RouSanGPT → Uninstall**. It asks whether to delete your data too (the default is no). |
| Silent install (labs) | `RouSanGPT-Setup.exe /VERYSILENT /TASKS=desktopicon` |
| Your data | `%LOCALAPPDATA%\RouSanGPT\data` (chats, materials, videos, settings, API key) |
| Log file | `%LOCALAPPDATA%\RouSanGPT\data\logs\rousangpt.log` |
| See its messages | `%LOCALAPPDATA%\Programs\RouSanGPT\rousangpt-console.cmd` |

**Optional:**
- [LibreOffice](https://www.libreoffice.org/), so Gemini can *see* PowerPoint slides
  as pictures, and for old `.ppt` files.
- [Ollama](https://ollama.com/download), for the offline model.

**Microphone:** allow it when Edge asks, and turn on **Settings → Privacy & security →
Microphone → Let desktop apps access your microphone**.

**Building the setup yourself:** install [Inno Setup 6](https://jrsoftware.org/isdl.php),
PowerShell 7 and Python 3.13. Then run:
```powershell
pwsh windows\build.ps1                    # result: dist\RouSanGPT-Setup.exe
```
On GitHub, every push builds the setup (download it from the run's **Artifacts**).
Pushing a version tag (`git tag v1.2.0 && git push origin v1.2.0`) also publishes it
on the Releases page.

### Linux

```bash
git clone https://github.com/its-ezover/RouSanGPT.git
cd RouSanGPT
./install.sh
```

The installer needs **no sudo**. It:
1. checks the programs RouSanGPT uses, and prints the install command for anything
   missing;
2. copies the app to `~/.local/share/RouSanGPT/app`, and installs the Python packages
   in their own environment there (a few minutes the first time);
3. adds **RouSanGPT** to your app menu (Education), and the command
   `~/.local/bin/rousangpt`.

| Program | Needed for | Arch | Debian / Ubuntu | Fedora |
|---|---|---|---|---|
| Python 3.10+ with venv | everything | `python` | `python3 python3-venv` | `python3` |
| FFmpeg | videos, animations, voice input | `ffmpeg` | `ffmpeg` | `ffmpeg` |
| Graphviz | network diagrams | `graphviz` | `graphviz` | `graphviz` |
| LibreOffice *(optional)* | slides as pictures for Gemini, old `.ppt` | `libreoffice-fresh` | `libreoffice-impress` | `libreoffice-impress` |
| Chromium-based browser *(optional)* | the most app-like window | `chromium` | `chromium-browser` | `chromium` |
| Ollama *(optional)* | the offline model | `ollama` | see ollama.com | see ollama.com |

Start it from the app menu, or with `rousangpt`. It opens as an app window:
- with Chromium, Chrome, Brave, Edge or Vivaldi if one is installed;
- otherwise with Firefox, using its own profile without tabs;
- otherwise in your default browser.

Closing the window stops it.

| | |
|---|---|
| Update | `cd RouSanGPT && git pull && ./install.sh` (your data is kept) |
| Uninstall | `./uninstall.sh` (keeps your data), `./uninstall.sh --purge` (also deletes it, after asking) |
| Bring data from an old folder | `./install.sh --import-data ~/path/to/old/RouSanGPT` |
| Your data | `~/.local/share/RouSanGPT/data` (or `$XDG_DATA_HOME/RouSanGPT/data`) |
| Log file | `~/.local/share/RouSanGPT/data/logs/rousangpt.log` |
| See its messages | `~/.local/bin/rousangpt --console` |

**Troubleshooting:**
- **Videos or voice input fail:** install FFmpeg.
- **Network diagrams look simple:** without Graphviz the app draws them itself. Install Graphviz for finer ones.
- **It opens as a browser tab:** install Chromium or Firefox.
- **The local model on Arch:** the `ollama` package runs a system service with its
  models in `/var/lib/ollama`. A manually started `ollama serve` uses `~/.ollama`.
  **Settings → Local model** shows which one is in use.

### From the source code (developers)

Use this to work on the code. All the data (chats, course database, videos, settings)
then lives in the project folder, and the API key can come from a `.env` file.

```bash
git clone https://github.com/its-ezover/RouSanGPT.git
cd RouSanGPT
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                # Windows: copy .env.example .env
#   then put your key in .env:  GEMINI_API_KEY=...
```
Install FFmpeg and Graphviz:
- **Linux:** for example `sudo pacman -S ffmpeg graphviz` (also `portaudio` for the
  terminal app's microphone).
- **Windows:** `winget install -e --id Gyan.FFmpeg` and
  `winget install -e --id Graphviz.Graphviz`.

Start it in one of three ways:
```bash
python launcher.py    # the desktop app window
python server.py      # in your browser at http://127.0.0.1:8000
python chat.py        # in the terminal
```
On Windows, run Python with `-X utf8` (for example `python -X utf8 launcher.py`), so
Arabic text is always read and written correctly. `launcher.py --data-dir <folder>`
keeps the data in another folder.

To add many course files at once, put them in a folder named `materials` and run
`python ingest.py`.

### Android

1. Download **[RouSanGPT.apk](https://github.com/its-ezover/RouSanGPT/releases/latest/download/RouSanGPT.apk)** on your phone.
2. Open it, and allow "unknown apps" when Android asks. If Play Protect warns you, choose **More details → Install anyway**.

It is the same app as on the computer, and it works without one: the tutor, the course guide, the lessons with their voices, the
labs, practice, and your own slides. Only the saved MP4 videos, the local models and the natural voice for "Listen" stay on the computer.
You need Android 7 or newer and about 400 MB. How it is built: [android/README.md](android/README.md).

---

## First steps

1. **The first start** asks for your Gemini API key. The app tests it with Google
   and stores it only on your computer. No key yet? Press **Look around first**: the course
   guide, the lessons, the practice and the labs work without one.
2. **Get the natural voice** for the answers: **Settings → Voice** (about 190 MB, once).
   Until then the app reads them with Microsoft's online voice. The spoken lessons bring
   their own voice, so they need no download.
3. **Add your course files:** drag files or a whole folder onto the window, or open
   **Materials**. You can keep chatting meanwhile.
4. **Learn a topic:** open the **Course guide** and pick one. Press **Play the lesson**, read
   what you want to know more exactly, then press **Practise**.
5. **Or ask anything.** Some examples:
   - "How does Go-Back-N work?"
   - "What is the difference between TCP and UDP?"
   - "شو الفرق بين TCP و UDP؟"
   - "Explain chapter 5 slide 14"
   - "Split 192.168.1.0/24 into 4 subnets"
   - "Find the inverse of 17 mod 3120"
   - "Draw the TCP three-way handshake"
   - "Make a video about how ARP works"
   - "Make a video about the whole chapter 3"
   - "Make a lesson about QUIC" (not in the course: the AI makes a new one)
   - "How do I configure a static route in Packet Tracer?"
   - "Quiz me on subnetting with 3 questions"
6. **Something isn't clear?** Mark the words, in an answer or in the course guide, and choose
   *Explain*, *Simpler*, *Example*, *More* or *Ask…*.
7. **Under the newest answer** are buttons to go on: *Example*, *Simpler*, *Go deeper*,
   *Practise*, *Course guide* and *Try it yourself*. The small line below it has
   **Listen**, **Copy** and the sources.

**Lessons and videos.** "Make a video about NAT" opens the topic's lesson at once, and "make a
video about chapter 4" the whole chapter. "Make a
**detailed** video about NAT" makes a longer one from your slides, the older way: a plan to
approve first, then a few minutes of waiting. "Make scene 3 simpler" redoes only that scene.

---

## Add a course

You can add your own course, for example Wireless Networks or Digital Forensics. A course is **one folder with
four text files**. You don't touch the code. From these files, the app makes the pages of the
course guide, the spoken lessons, the practice rounds, and what the chat needs.

### Let an AI agent do it

Give this text to an agent that can work with files, like Claude Code, Codex or Cursor. Put your
syllabus and your slides into a folder first, and fill in the four places with `<...>`:

```text
Add a course to RouSanGPT for me.

Project:   https://github.com/its-ezover/RouSanGPT
Course:    <name and number, for example "Wireless Networks, NES 999">
Syllabus:  <link or file of the official syllabus of my university>
Slides:    <the folder with my slides and lab sheets>
Chapters:  <all of them, or only 1 to 3>

Read docs/add-a-course.md in the project completely. It is your plan. Follow its 9 steps in
their order, and follow its rules for good texts and for what must not go in.

- The official syllabus decides what is in the course. If my slides say something else, ask me.
- First show me the list of topics (step 3), and wait for my answer.
- Then write ONE topic completely, run "python add_course.py check", look at its animation in a
  browser, and show it to me. Go on with the others only when I say that the level is right.
- Use simple English and short sentences. Explain everything in your own words. Never copy text
  or pictures from the slides or the book.
- Work out every number with a program, not in your head. If you aren't sure about a fact, tell me.
- Every topic needs at least one animation, and every important idea should have its own.
- Icons: first use the ones the app has. If a device or thing in my course has no icon, draw a new
  one in MORE_ICONS in web/player/engine.js, in the same style. Then run "python tests/test_guide.py".
- Calculators: if my course has a formula or method to calculate, first look in
  topic_calculators.py, tools.py, more_tools.py and extra_tools.py. If it isn't there, add it to
  topic_calculators.py, in the same way as the others, and add a test with an example from the
  book to tests/test_topic_calculators.py. Then run that test.
- Apart from new icons, new calculators and their tests, change only the folder of the new course.
  Never change or delete an icon or calculator that is already there. Tell me what you added.
- No detail of my slides may get lost: run "python add_course.py compare <course> <slides>", look at
  every slide on its list as a picture, and go on until nothing is open (step 7).
- You are finished when "python add_course.py check" finds nothing wrong, the pictures are
  checked, the voice is recorded, and you have told me what I should compare with the book.
```

### Or do it yourself

```bash
python add_course.py new "Wireless Networks"        # makes courses/wireless_networks with four files
python add_course.py check wireless_networks        # says what is missing or wrong, with the line
python add_course.py compare wireless_networks ~/slides   # what is on the slides, but not in the course?
python tests/check_pictures.py                      # looks at every drawing in a browser
python lesson_player.py record                      # records the voice of the new lessons
```

[docs/add-a-course.md](docs/add-a-course.md) explains every step and every line of the four files.
`courses/_example` shows how it looks when it is finished: two topics about Wi-Fi. It is only a
sample to copy from, and the app doesn't show it. Start the app
again, and your course is in the Course guide. You can share it: send a pull request, or give the
folder to a friend.

---

## How it works

### The big picture
```mermaid
flowchart LR
    U[You] -->|type or speak| P[The page<br/>web/]
    P -->|HTTP on 127.0.0.1| S[Server<br/>server.py, FastAPI]
    S --> A[Tutor<br/>agent.py]
    S --> CG[Course guide, practice,<br/>lessons, labs]
    CG --> LP[(lesson_plans/<br/>lessons, animations, questions)]
    A -->|the lesson of this topic| LP
    A -->|hybrid search| DB[(Your materials<br/>SQLite keywords + ChromaDB meaning)]
    A -->|question + lesson + excerpts + tools| G[Gemini, Groq,<br/>Ollama or LM Studio]
    G -->|tool calls| T[Calculators, diagrams,<br/>animations, videos, quizzes]
    A --> C[The app's checks]
    S --> H[(chats.db)]
    LA[launcher.py] -->|starts| S
    LA -->|opens| W[App window]
    W --- P
```

Everything runs on your computer. The server only listens on `127.0.0.1`.

### One question, step by step
1. **The page** sends your message to `POST /api/chat`. The server works on it in the
   background, and the page shows the answer while it is being written.
2. **The topic** (`topic_pack.py`): the app finds which of the 223 topics the question is
   about, also from everyday words ("why three messages?"). The tutor gets the course's own
   lesson about it, with the calculators' numbers and the pictures that are ready.
3. **Your materials** (`knowledge.py`): the best pieces of your slides, books and homework.
4. **The rules** (`tutor_rules.py`): under 900 words, plus the shape that fits this kind of
   question. "What is", "how", "why", "compare" and "calculate" each get their own.
5. **The AI answers.** It never calculates by itself: it calls tools, which are ordinary
   Python functions with exact results. Where a picture helps, it writes `[[picture 1]]`,
   and the page puts the moving picture there.
6. **The app checks the answer:** known course mistakes, the language, homework results in
   hint mode, a drawing of the wrong topic, "I made a video" with no file.
7. **The check question** at the end counts. The next message is graded with the course's own
   answer, and a wrong one puts the topic on your list.

### The lessons
A lesson is text: what the voice says, and what happens on which word. The page draws it live
on a canvas (`web/player/`), and the sound is the clock, so picture and voice can't drift
apart. The voice was recorded once and comes with the app. **Save as MP4** sends every
picture to the app, and FFmpeg joins them with the voice.

The animations of the course guide (`lesson_plans/films/`) are the building blocks.
`short_lessons.py` turns the animations of a topic, one of its questions and its summary into a
lesson. Three topics have a file of their own (`lesson_plans/live/`):
encapsulation, Go-Back-N and TCP congestion control. The tables of the worked examples come from
the app's calculators. [docs/lessons.md](docs/lessons.md) shows how to write new ones.

**A whole chapter** is made from the same pieces. `chapter_lessons.py` gives the page the
lessons of the chapter, and for each one the details that the short lesson leaves out
(`lesson_plans/more/`), also spoken. `web/player/chapter.js` puts them together.

**When there is no lesson** (plan B), `own_lessons.py` asks the AI for one: a plan in a fixed
form, with scenes of a few kinds that the player can draw. The app repairs or refuses what
doesn't fit, asks once more if needed, records the voice on your computer, and saves the lesson
in your data folder. It is marked as made by the AI, because nobody has checked it. If it
doesn't work out, you get a written answer.

### The course guide on the web
`python site/build.py` makes `site/out/`: a folder with the course guide, the lessons, the
practice and the labs that runs in any browser, also on a phone. It needs no server and no key.
What you know is kept in the browser. The tutor is only in the app.

### The natural voice
`natural_voice.py` runs [Kokoro](https://github.com/hexgrad/kokoro), a small open model, on
your processor: no graphics card, no internet, no key. Before that, `spoken.py` turns the text
into what a teacher would say: "RTT = 30 ms" becomes "the round-trip time is thirty
milliseconds", and "200.23.16.0/21" is read in parts. Arabic is read by Microsoft's online voice.

### Course knowledge (your files)
- **Reading** (`ingest_lib.py`): PDF page by page, PPTX and old PPT slide by slide (PPT needs
  LibreOffice), TXT. Cut into pieces of 800 characters, kept in SQLite.
- **Search:** by words (SQLite FTS5) and by meaning (ChromaDB with a small local model), and
  the two lists are merged. Every question gets some slides, some homework and some book
  pieces, so one big textbook cannot crowd out the slides.
- **The kind of file comes from its name:** `.pptx` is slides, "hw" is homework, and names with
  "solution" or "answer" are **answer keys**, which are never searched.
- **Slides by number:** "chapter 5 slide 14" or "next slide" finds that slide, and Gemini also
  gets a picture of it.

### Groq backup (optional)
Gemini stays the main AI. Groq is a free backup that answers only when Gemini is busy,
out of quota or failing (429, timeouts, a wrong Gemini key):
1. Get a free key at [console.groq.com/keys](https://console.groq.com/keys) (no credit card).
2. **Settings → Groq (optional backup)**: paste the key, press **Test**, switch it on. The
   key is kept in `.env` as `GROQ_API_KEY` (in the data folder), never in the repo.
3. **Model**: *Auto (best available)* uses Groq's best model first
   (`openai/gpt-oss-120b`, then `llama-3.3-70b-versatile`, then other big models, small
   ones last), from Groq's own list (read once a day, or with **Refresh models**).

Limits: about 1,000 requests a day on most models. A model that hits its limit rests
until Groq's reset time (or midnight UTC for a daily limit) and the next one is used; the
card shows the status. A wrong key turns Groq off ("Groq key is not valid"). Pictures of
slides go only to Groq models that can see them; voice input uses Groq's Whisper when
Gemini cannot. An answer from Groq shows a small grey label ("Groq · gpt-oss-120b"), and
a video's `.json` lists the providers and models that wrote it. The Android app can use
Groq as well.

### Gemini or a local model
- **Gemini** (online, the default). Once a day the app asks Google which models the
  key can use, tests new ones, and puts newer models first. A model that is busy or
  out of free requests is skipped for a while, and the next one is used.
- **Ollama** (offline). **Settings → Local model** shows whether it is running,
  recommends a model for your computer, downloads it with a progress bar, and starts
  or stops `ollama serve` if needed. It prefers **MoE models** (mixture of experts):
  they know as much as a large model, but only a small part of them works for each
  word, so they answer as fast as a small one. It takes the **Q4** version of a model: a quarter
  of the size, and almost as good. The app looks at the graphics card and
  the memory: `granite4:tiny-h` (4 GB) for most laptops, `gpt-oss:20b` (14 GB) for a
  graphics card with 16 GB, `gemma4:26b` and `qwen3.6:35b` for stronger computers.
- **Auto** uses Gemini, and falls back to the local model without internet or a key.
  Both share the same chat memory.

### The desktop app
`launcher.py` is what the Start menu or app menu icon runs:
1. It allows only one copy: a second click opens another window to the running app.
2. It starts the server on `127.0.0.1`, on the same port as last time (47860 by
   default), and loads the search model.
3. It opens an app window (Edge, Chromium or Firefox).
4. It stops by itself when the window closes. The page also sends a heartbeat,
   which is a second safety net.

`app_paths.py` keeps the program (`CODE_DIR`) apart from what the app writes
(`DATA_DIR`). `binaries.py` finds FFmpeg, Graphviz, LibreOffice and Ollama: first
next to the program, then on the PATH, then in their usual Windows folders. A
missing program gives a clear message, not a crash.

### The installers
- **Linux (`install.sh`):**
  - checks the system programs;
  - copies the app (Python files, `web/`, `icons/`, `assets/`, `courses/`, `study_notes/`) to
    `~/.local/share/RouSanGPT/app`;
  - makes a virtual environment and installs `requirements.txt` (with uv when it
    can, which is faster, otherwise pip);
  - writes the menu entry, the icons and the `rousangpt` command.
- **Windows (`windows/build.ps1` + `windows/RouSanGPT.iss`):**
  - puts the official embeddable Python, the packages, the Visual C++ runtime,
    FFmpeg, Graphviz, the search model and the app (with the mascot pictures) in
    one folder;
  - checks that it all works (`windows/check_bundle.py`);
  - Inno Setup turns it into `RouSanGPT-Setup.exe`, whose shortcut runs
    `pythonw.exe`, so there is no console window.

---

## The tools we use

All free. Most are open source; the free Gemini API tier and Microsoft's read-aloud
voice are free services.

| Part | Tool | Used for |
|---|---|---|
| AI (online) | [Google Gemini API](https://ai.google.dev/) through `google-genai` | answers, tool calls, structured JSON, speech-to-text |
| AI (offline) | [Ollama](https://ollama.com/), [LM Studio](https://lmstudio.ai/) | local models |
| Voice out | [Kokoro-82M](https://github.com/hexgrad/kokoro) with [ONNX Runtime](https://onnxruntime.ai/), and the word list of [misaki](https://github.com/hexgrad/misaki) (both Apache 2.0) | the natural voice, on your computer |
| | [edge-tts](https://github.com/rany2/edge-tts) | Arabic, and English until the natural voice is installed |
| Voice in | the browser's microphone + FFmpeg + Gemini | asking by speaking |
| Data shapes | [Pydantic](https://docs.pydantic.dev/) | the JSON Gemini must return |
| Server | [FastAPI](https://fastapi.tiangolo.com/), [Uvicorn](https://www.uvicorn.org/) | the local web server and uploads |
| Page | HTML, CSS and JavaScript, without a library; the [Inter](https://rsms.me/inter/) font (OFL) | the chat, the guide, the lessons, the labs |
| App window | Edge, Chromium or Firefox in app mode | a desktop window without browser bars |
| Search | SQLite FTS5, [ChromaDB](https://www.trychroma.com/) + all-MiniLM-L6-v2 | finding pieces of the course by words and by meaning |
| Reading files | pypdf, pypdfium2, python-pptx, LibreOffice *(optional)* | slides, PDFs, slide pictures |
| Pictures and videos | [Pillow](https://python-pillow.org/), [matplotlib](https://matplotlib.org/), [Graphviz](https://graphviz.org/), [FFmpeg](https://ffmpeg.org/) | diagrams on request, saved videos |
| Installers | Inno Setup 6, the embeddable Python, uv | `RouSanGPT-Setup.exe`, `install.sh` |
| Phone app | [Chaquopy](https://chaquo.com/chaquopy/): Python inside an Android app (`android/`) | the same app on a phone |
| Tests | Playwright, ruff, GitHub Actions | browser tests, code checks, Linux and Windows |

---

## Project structure

| Files | Purpose |
|---|---|
| `launcher.py`, `server.py`, `chat.py` | the desktop app, the web server, the terminal app |
| `agent.py` | the tutor: one conversation with Gemini, Groq, Ollama or LM Studio, its tools and checks |
| `tutor_rules.py`, `topic_pack.py` | how the tutor writes; the course's lesson and pictures for a question |
| `course_map.json`, `course_map.py` | the 223 topics and their names |
| `lesson_plans/` | the written lessons, `films/` (animations), `live/` (three lessons with a file of their own, and the voice of all lessons), `more/` (what Packo says about a section without an animation), `questions/` |
| `course_guide.py`, `needs.py`, `guide_films.py`, `progress.py` | the pages of the course guide, what to read before a topic, its animations, what the student knows |
| `detail_check.py` | is everything in it? Compares slides with an explanation, or with the lessons of a course |
| `courses.py`, `add_course.py`, `courses/` | courses that students add: reading them, checking them, and an example |
| `marked.py`, `stickers.py` | questions about marked words; which sticker fits a message |
| `slide_tour.py`, `your_slides.py`, `past_exams.py` | a chapter slide by slide in the chat; the student's own slides next to a topic of the guide; what past exams asked, how often, and the highlight |
| `native_animations.py` | the animations that the tutor makes in an answer |
| `practice.py`, `practice_networks.py`, `practice_crypto.py` | practice questions and typical mistakes |
| `short_lessons.py`, `lesson_player.py`, `lesson_video.py` | the lessons: putting them together; reading, checking and recording them; saving one as MP4 |
| `lesson_sound.py` | the voice of a lesson that comes without a recording, made with the online voice when it is opened |
| `chapter_lessons.py`, `own_lessons.py` | a whole chapter as one lesson; lessons that the AI makes about something new |
| `new_slides.py` | what is new in the student's slides, and the lessons about it inside the chapters |
| `natural_voice.py`, `spoken.py`, `tts.py`, `voice.py` | the natural voice, what is said for what is written, choosing the voice, speech-to-text |
| `web/index.html` | the page: chat, settings, materials |
| `web/guide/` | the course guide, practice, the labs (`netsim.js` has the rules of the routers, the packet filter and the firewall), and pictures inside answers |
| `web/player/` | the lessons on the page: engine, stages, the colours of every look, and Packo: `mascot.js` draws him, `acting.js` decides what he does |
| `site/` | builds the course guide for the web |
| `studio/` | records the voices of all lessons on GitHub's computers, many at the same time |
| `knowledge.py`, `ingest_lib.py`, `ingest.py`, `slide_images.py` | your materials: reading, searching, pictures of slides |
| `followups.py`, `homework.py`, `quiz.py`, `quiz_rules.py` | follow-up questions, hint mode, quizzes |
| `calc_steps.py` | reads the numbers of a question, and shows the exact steps under the answer (made by the app, not by the AI) |
| `fact_check.py`, `drawing_check.py`, `graph_check.py`, `slide_graph.py`, `reply_check.py`, `tool_choice.py` | the app's checks on the AI |
| `gemini_models.py`, `gemini_client.py`, `providers.py`, `local_ai.py`, `lmstudio.py` | choosing and calling the AI models |
| `tools.py`, `more_tools.py`, `extra_tools.py`, `number_theory_tools.py`, `finite_field_tools.py`, `cipher_tools.py`, `cipher_steps.py`, `formula_tools.py` | the exact calculators, and your own formula tools |
| `diagram_tools.py`, `animation_tools.py`, `explainers.py`, `*_visuals.py`, `visual_kit.py`, `device_icons.py`, `looks.py` | pictures and animations on request, in the five looks |
| `video_*.py`, `lesson_plans.py`, `mascot.py`, `notebook.py`, `slide_lines.py`, `teaching_style.py` | the saved videos ([docs/saved-videos.md](docs/saved-videos.md)) |
| `history_store.py`, `settings.py`, `recipes.py`, `app_paths.py`, `binaries.py` | chats, settings, redrawing in another look, folders, external programs |
| `install.sh`, `windows/`, `android/` | the installers and the phone app |
| `graph_drawing.py` | network diagrams and flowcharts when there is no Graphviz: on the phone, and on a computer without it |
| `evaluation/` | how good the answers are: RouSanGPT against the same Gemini model alone, and the tests of the paper ([evaluation/README.md](evaluation/README.md)) |
| `tests/`, `docs/`, `art/` | the tests, more documents, the scripts that draw the mascot's pictures and make the capture of the Wireshark lab |

---

## Tests and quality

GitHub runs these on every push and every Monday, on Linux, and the Windows setup on
Windows. None of them use your data or your API key: the AI's answers are faked
where needed.

| Test | What it checks |
|---|---|
| `tests/check_pictures.py` | draws every animation and every lesson in a real browser, in a light and a dark look: no text cut off, too small or covered, nothing that stands still for long |
| `node tests/test_packo.js` | the mascot: every pose in every look, gestures on the right word, his own life while he waits |
| `tests/test_guide.py`, `node tests/test_labs.js` | the course guide, all 223 lessons and their voice, the worked examples, 117 kinds of number questions (50 of each), progress, the numbers behind the labs, the routers, and 44 display filters that must find the same packets as the real Wireshark |
| `tests/test_lesson_sound.py` | the voice of a lesson without a recording: made once, kept, stopped, and no internet |
| `tests/test_chapters.py`, `test_own_lessons.py` | which chapter a request means, whole chapters without a gap in the voice; lessons made by the AI, also when it answers badly |
| `tests/test_new_slides.py` | a new edition of the slides, and odd files: handouts, scans, copies, damaged and locked files, no AI, Stop |
| `tests/test_your_slides.py`, `test_slide_tour.py` | the right slides for a topic, a chapter slide by slide, what past exams asked, animations inside an answer; never an answer key |
| `tests/test_add_course.py` | the example course is complete, twelve kinds of mistakes in a course file are named, and the app shows an added course |
| `tests/test_marked.py`, `test_stickers.py`, `test_local_ai.py` | questions about marked words, when a sticker comes (never beside something serious), which local model fits a computer |
| `tests/test_tutor.py` | the right lesson for a question, the rules stay short, pictures at their place, check questions |
| `tests/test_overhaul.py`, `test_speech.py` | the natural voice, what is said for numbers and abbreviations |
| `tests/test_calc_steps.py` | the exact steps under a number answer: the results agree with separate code, and nothing is calculated when a number is missing |
| `tests/test_evaluation.py` | the comparison with Gemini (`evaluation/`): its questions have the right results, answers are judged correctly, and it goes on where it stopped |
| `tests/ask_questions.py` | not a test that runs by itself: it asks the real AI 30 questions with your key, and saves the answers for you to judge |
| `tests/test_backend.py`, `test_course_map.py`, `test_topic_calculators.py` | calculators and crypto tools give the textbook answers; search; settings |
| `tests/test_video.py` and the other video tests | make real videos with FFmpeg, offline, and check them |
| `tests/test_fixes.py`, `test_checks.py`, `test_chat_map.py`, `test_graphs_and_tools.py`, `test_teaching.py`, `test_plain.py` | slides and follow-ups, quizzes, language and homework checks |
| `tests/test_models.py`, `test_groq.py`, `test_lmstudio.py`, `test_cancel.py`, `test_edge.py` | choosing models, the backups, the Stop button, broken files and bad requests |
| `tests/ui_test.py` | the page in a real browser: drag and drop, chats, a narrow window, refusing other web sites |
| `tests/test_graph_drawing.py` | diagrams without Graphviz: nothing covers anything else, in 40 random networks |
| `android/tests/` | the phone app: played through at phone size, its stand-ins next to the real libraries (every request to Gemini must be the same), and a check of itself in a real Android |
| ruff | real mistakes in the code (misspelled names, missing imports) |

Run them yourself (they use a temporary data folder):
```bash
python tests/test_backend.py
python tests/test_guide.py
pip install playwright && playwright install chromium
python tests/check_pictures.py
```

---

## Privacy and security
- The server listens only on `127.0.0.1`. It refuses requests from other web sites
  open in your browser, and DNS-rebinding tricks, so a web page cannot read your
  chats or add files.
- Your API key is stored only in your data folder (or your own `.env` in dev mode),
  readable only by your user. It is never in the repository or in the installed program.
- With Gemini or Groq, your questions, the matching course excerpts and voice recordings go
  to that service. With a local model and the natural voice, nothing leaves your computer.
- What you know and practised is kept only on your computer. **Settings → Your progress**
  clears it.
- Course materials are copyrighted and are not in this repository.

## Known limitations
- **91 lessons bring no voice with them** (58 of the networks course, 33 of the networks lab). The app lets
  Microsoft's online voice read them when you open them, and keeps the sound. That needs the internet once, and a
  whole chapter needs some minutes. Without the internet they play with animations and text.
- The crypto and the networks course were compared with all their slides, text and pictures, and the networks lab
  with its manuals and slides (the sheet of lab 7 was missing). For the Information Security Lab there was only the official topic list.
- **Network Security and its lab are not part of the app at the moment.** Their 40 lessons wait in the folder `later/`, which is
  not installed. `later/README.md` says how to bring them back.
- A lesson that the AI makes about something new is not checked by a person. Compare it with
  your book.
- **New slides** are compared by their words. A slide that is only a picture is counted, but the app can't say if it is new.
  Slides of a course that the app doesn't have are only used in the chat. For a whole new course, see
  [docs/add-a-course.md](docs/add-a-course.md).
- The labs copy the important commands of Cisco's routers and of Wireshark's display filter, not
  all of them. For attacks, the app explains how they work and how to stop them. The commands are
  in the lab sheets of the course, for the virtual machines of the lab.
- Lessons, videos and the course guide are in English. The answers also do Arabic.
- Gemini and voice input need the internet. The free Gemini tier has a few requests a
  minute, so when it is busy the tutor switches models and can be slower.
- A local model is slower than Gemini, needs several GB of disk and memory, and its
  answers are simpler.
- Hint mode depends on your homework files and on what you say, so it reduces
  cheating but cannot prevent it completely.
- The phone app makes no MP4 videos and has no local model. It searches your files by words, and shows slides as pictures only from
  a PDF. The table is in [android/README.md](android/README.md).
