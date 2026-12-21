# RouSanGPT

<p align="center"><img src="web/logo.png" alt="RouSanGPT logo" width="160"></p>

<p align="center"><b>An AI teaching assistant for Computer Networks and Cryptography,<br>
built on your own course slides.</b></p>

Course project for **NES 312 Computer Networks** (Instructor: Dr. Rousan).
Author: AbdulAzez Sawalma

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
5. [How it works](#how-it-works)
6. [The tools we use](#the-tools-we-use)
7. [Project structure](#project-structure)
8. [Tests and quality](#tests-and-quality)
9. [Privacy and security](#privacy-and-security)
10. [Known limitations](#known-limitations)

---

## What is RouSanGPT?

RouSanGPT is a tutor that a student installs on their own computer. You give it your
course files (lecture slides, textbooks, homework) and then ask it anything about the
course, in **English or Arabic**, by typing or speaking. It answers **from your own
slides**, and it says which slide or page it used.

A general chatbot guesses numbers and invents diagrams. RouSanGPT does not:
- **Calculations** go through exact calculators: subnetting, delays, CRC, checksums,
  Dijkstra, number theory, finite fields, ciphers.
- **Pictures** are drawn by real drawing code: diagrams, animations, narrated videos.
- **The app checks the AI's work** before you see it: quiz answers, known course
  mistakes, graphs against the slide, the language of the answer, and homework rules.

It is built **only with free tools**: the free Gemini API, or a local model with no
internet. It runs on **Windows**, **Linux** and **Android**.

---

## What it can do

| | |
|---|---|
| **Answers from your course** | Searches your slides, books and homework (keywords and meaning together) and shows the sources. "Chapter 5 slide 14" opens that exact slide, and Gemini sees its picture. |
| **Exact calculators** | Subnetting (CIDR), transmission and propagation delay, bandwidth-delay product, CRC, Internet checksum, Dijkstra, a safe calculator. |
| **Cryptography solvers** | Euclid and extended Euclid, modular inverse and powers, Euler's totient, Miller-Rabin, CRT, primitive roots, discrete logs, GF(p) and GF(2^n) polynomials (AES), and the classical ciphers (Caesar, affine, Vigenère, Playfair, Hill, Vernam, rail fence, transposition). Each one shows its working the way the slides do. |
| **Diagrams** | Message sequences (TCP handshake, DNS…), network layouts, flowcharts and packet headers, with 34 device icons. |
| **The slides' figures** | 40 figures from the lectures (Go-Back-N, congestion window, CRC division, fragmentation, a router's queues and HOL blocking, switching fabrics, output port scheduling, IPv6 tunneling, NAT, extended Euclid, Playfair…), with every number calculated. Each one is a picture or an animation that builds step by step. |
| **Narrated videos** | 1–3 minute lessons with a voice, slides, animations, your own lecture slides, captions, a talking mascot, a "pause and think" question, and buttons to jump to each scene. You approve the plan first, and you can redo one scene. |
| **Quizzes** | Multiple choice, fill in the blank and Wireshark-style packet questions from your materials, graded by the app, not the AI. |
| **Hint mode** | Homework gets hints and similar practice problems, never the final answer. Answer keys are hidden from the tutor, and no video solves one of the course's own exercises: it offers videos about the ideas behind it. |
| **Voice** | Ask by speaking in English or Arabic. Listen to any answer, with a Jordanian voice for Arabic. |
| **Your own tools** | Describe a formula in words, and the AI turns it into a calculator that the tutor can use. |
| **Two AIs** | Google Gemini (online, free key), or a local model with Ollama (offline). It switches automatically when one is unavailable. |
| **Five looks** | Minimal, Frutiger Aero, Classic, Cybercore and Y2K, in light and dark. Each look changes the whole app and every picture, animation and video. |

---

## Installation

**You need, in every case:**
- **A free Gemini API key.** Open https://aistudio.google.com/apikey, sign in with a
  Google account and press **Create API key**. The app asks for it the first time.
  Without a key you can still use a local model, see [Gemini or a local model](#gemini-or-a-local-model).
- **An internet connection** for Gemini, voice input and read-aloud.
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
- **Network diagrams fail:** install Graphviz.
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

`android/` holds the phone app, with the same tutor, tools, quizzes and course
materials. See `android/README.md`. The APK is on the Releases page.

---

## First steps

1. **The first start** asks for your Gemini API key. The app tests it with Google
   and stores it only on your computer.
2. **Add your course files:** drag files or a whole folder onto the window, or open
   **Materials**. Each file shows its progress, and you can keep chatting meanwhile.
3. **Ask anything.** Some examples:
   - "What is the difference between TCP and UDP?"
   - "شو الفرق بين TCP و UDP؟"
   - "Explain chapter 5 slide 14"
   - "Split 192.168.1.0/24 into 4 subnets"
   - "Find the inverse of 17 mod 3120"
   - "Draw the TCP three-way handshake"
   - "Show Dijkstra on A-B 2, A-C 5, B-C 1"
   - "Make a video about how ARP works"
   - "Quiz me on subnetting with 3 questions"
4. **Under every answer:** which AI answered, the tools it used, the course sources,
   **Listen** and **Copy**.
5. **Settings:** the look, light and dark, the language, the AI, the local model,
   and the video options (detail, quality, resolution, captions, mascot, ask before
   making a video).

**A video, step by step:**
1. Ask "make a video about OSPF".
2. A **plan card** shows each scene and its picture (for example "lecture slide 45"),
   the question at the end, and the **Detail** level with about how long the video
   will be:
   - **Quick:** one sentence per step, the shortest videos.
   - **Normal:** one or two sentences per step.
   - **Detailed** (the default): every step explained fully, with what is on screen,
     the operation and its numbers, and why.
   - **Full details:** everything and extras, with no limits of any kind: every
     sub-topic of the course material, at least two worked examples, common mistakes,
     real uses and comparisons; as many scenes as it needs (a whole chapter is one
     video), no word limit, steps never grouped. An hour or more is fine. Choose it in
     **Settings → Videos → Detail** before asking (or ask for "full details"): it
     plans more scenes than the other levels.

   Next to it, **Length**:
   - **Keep to time** (the default): short scenes; a whole chapter in about 5 minutes.
   - **No limit:** every scene explains everything it shows, however long it takes.
     Choosing Detailed on the card, or asking for a detailed video, picks it.

   Every picture is built step by step, and each step waits on screen until the
   voice has explained it. The defaults are in **Settings → Videos → Detail** and
   **Length**.
3. Press **Change** and type "add a scene about areas", or just say it in the chat
   ("explain it in more detail" only changes the level).
4. Press **Make video**. After a few minutes (longer at Detailed) the video appears,
   with a row of scene buttons under it.
5. Later, "make scene 3 simpler" redoes only that scene. The old video is kept.

---

## How it works

### The big picture
```mermaid
flowchart LR
    U[You] -->|type or speak| P[Web page<br/>web/index.html]
    P -->|HTTP on 127.0.0.1| S[Server<br/>server.py, FastAPI]
    S --> A[Tutor<br/>agent.py]
    A -->|hybrid search| DB[(Course materials<br/>SQLite keywords + ChromaDB meaning)]
    A -->|question + excerpts + tools| G[Gemini<br/>online]
    A -->|question + excerpts + tools| L[Ollama<br/>local model]
    G -->|tool calls| T[Tools: calculators, diagrams,<br/>animations, videos, quizzes]
    L -->|tool calls| T
    T -->|files| M[(diagrams, animations, videos)]
    A --> C[The app's checks]
    S --> H[(chats.db)]
    LA[launcher.py] -->|starts| S
    LA -->|opens| W[App window]
    W --- P
```

Everything runs on your computer. The server only listens on `127.0.0.1`. Only two
things leave your computer:
- requests to Gemini: your question, the matching course excerpts, and voice
  recordings;
- text sent to Microsoft's free read-aloud voice.

### One question, step by step
1. **The page** sends your message to `POST /api/chat`. The server works on it in
   the background and returns a job number at once, so a long job such as a video
   never times out. The page checks `/api/result/<job>` and shows progress
   ("Writing the script…", "Scene 2 of 5 ready").
2. **The tutor** (`agent.py`) searches your course materials and builds the prompt:
   - the best excerpts;
   - a map of this chat (which earlier message the new one continues);
   - a language note ("reply in Jordanian Arabic…");
   - only the tools the question's subject needs, which keeps the request small.
3. **The AI answers.** It never calculates or draws by itself: it **calls tools**,
   which are ordinary Python functions. They return exact results and files, and the
   AI explains them.
4. **The app checks the answer**:
   - a known course mistake is corrected;
   - an answer in the wrong language is translated;
   - homework results are taken out in hint mode;
   - a drawing of the wrong topic is refused;
   - "I made a video" with no file gets a note.
5. **The answer is saved** in `chats.db` with its tools, sources and media. The page
   shows it with the pictures and videos inside.

### Course knowledge (retrieval-augmented generation)
- **Reading files** (`ingest_lib.py`):
  - PDF page by page (pypdf), PPTX slide by slide (python-pptx), old PPT through
    LibreOffice, TXT a few lines at a time;
  - cut into overlapping pieces of 800 characters;
  - kept in `course_materials.db` (SQLite with an FTS5 keyword index).
- **Meaning search:** the same pieces as vectors in ChromaDB (`course_db/`), from a
  small local model (all-MiniLM-L6-v2) that runs offline.
- **Hybrid search:** every question is searched both ways, and the two lists are
  merged (reciprocal rank fusion). Contents and outline slides are skipped. Every
  question gets some slides, some homework and some book pieces, so one big
  textbook cannot crowd out the slides.
- **The kind of file comes from its name:**
  - `.ppt` and `.pptx` files are slides;
  - names with "hw" or "homework" are homework;
  - names with "solution" or "answer" are **answer keys**, never searched.
- **Slides by number and follow-ups:** "chapter 5 slide 14", "next slide", or
  "explain the process" after a slide all find the right slide. Gemini also gets a
  picture of it (LibreOffice turns `.pptx` into PDF once, in the background), so it
  can read graphs and figures.
- **Long chats:** Gemini gets the last 60 messages, the local model the last 20.
  Only the newest question keeps its course excerpts and slide pictures in Gemini's
  memory. In a 12-question test, what was sent levelled off around 50 000 characters
  (about 13 000 tokens), and the tutor still remembered the student's name and first
  question at the end.

### Videos
A video is made from scenes. Each scene is a slide, a diagram, an animation or one
of your lecture slides, with a narration.

**What the videos do now:**
- **No padding** (`teaching_style.VIDEO_RULES`, checked in `video_beats.padding` for any
  topic): at most one "why it matters" sentence a scene; no analogies unless the slide
  uses one; no definitions of basic course words (packet, protocol, router, switch, host,
  IP address, header) unless the video is about that word; no generic consequences
  ("routers would crash").
- **On the topic** (`topic_scope.py`): every scene is about the requested topic. What it
  builds on is a reminder of at most 2 sentences, never a scene; a neighbouring topic (DHCP
  in a subnetting video, encapsulation or ICANN in a DNS video) is sent back to the AI,
  then left out.
- **Slides from the topic's own section:** the topic's chapter is the one whose headings
  name it most; its section is the slides of that chapter whose title names the topic (or
  its headings' and key facts' words), or whose text says it twice. A slide from elsewhere
  that only mentions the word is used at most once, and only for a scene about exactly
  what it shows; otherwise the section's best slide is shown, or bullets.
- **Replies:** a message exchange shows the reply to every request (a forwarded query is
  answered back along its path). A long exchange (5 arrows or more, such as the DNS query
  from the host to the root, TLD and authoritative servers) says one sentence per arrow.
- **Chapter series:** "explain chapter 4" makes Part 1 of a series of videos of about
  5 minutes each. Each part opens with its own title ("Part 3: Switching and
  scheduling") and ends with what the next part covers.
- **Step highlights in sync with the voice:** each table row, header field, message
  arrow or part of a figure is lit while its sentence is spoken. A box or an
  arrow, never both.
- **Lecture slides, zoomed in line by line:** the slide's text lines and where they are
  come from its PDF page (`slide_lines.py`; text that is only a picture on the slide is
  read by Gemini once and kept). Each sentence names the line it explains; the camera
  zooms smoothly to that line (its text about 24 px at 720p), a box goes
  around that line only, and the camera zooms back out at the end of the scene. No
  arrows, and never a tint or a box over the whole slide. The narration says only
  numbers written on the slide (rounded the same way: 97.4% as 97 percent), or worked
  out by code.
- **Numbers from code:** `course_facts.py` works out the course's examples (web caching:
  utilization 0.97 without a cache, about 2 s with a 154 Mbps link, 0.58 and about 1.2 s
  with a cache) and the script is told to use them exactly, never to compute or round
  numbers itself.
- **Key facts are said, not only left uncontradicted:** `key_facts.json` lists, per topic,
  the facts a video must SAY and the scene each belongs to (web caching: 1.50 Mbps, 97%,
  a delay of minutes; about 2 s with a 154 Mbps link, but expensive; 0.9 Mbps, 0.58 and
  about 1.2 s with a cache). They are checked in the script and again in the narration;
  a missing one is asked from Gemini (once more if needed), and if it still is not said
  the app puts in the fact's own sentence.
- **What it means:** every worked example ends with a sentence that starts with "So"
  ("So the cache is faster than the 154 Mbps link, about 1.2 seconds versus 2, and much
  cheaper").
- **Predict:** a video that works out a result asks the student to guess it first: a
  "Predict" card with a 3-2-1 countdown, then the reveal, just before that scene.
- **Never how the video is made:** no "line 4", "row 9", "the box" or "zooming in" is said.
- **Zoom only inside the card:** the title, the captions and the mascot's corner never
  move; a line is shown whole with about 40 px around it, its text 18 to 28 px tall.
- **One opening question, a short summary:** the first scene asks one question, then
  explains each of its bullets in one sentence; no later scene asks it again or repeats
  an earlier sentence. The summary is one sentence per bullet and one closing sentence
  (about 20 to 25 seconds).
- **The picture from the first second:** a scene with a picture opens on it (a table's
  headers and empty rows, a diagram's parties), never on a lone bullet slide.
- **A talking mascot** in the corner, whose mouth follows the voice.
- **Captions** of at most two lines, always in the strip kept for them at the bottom
  (a long sentence is cut into short ones, and a long caption into pieces).
- **Transitions** between scenes, chosen by the look.
- **New drawings:** router architecture, HOL blocking, IPv6 tunneling, NAT, the DHCP
  message animation, the SDN match-plus-action table, switching fabrics (memory, bus,
  crossbar), output port scheduling (FIFO, priority, round robin, WFQ), and the IP
  address figure with its network bits, host bits, mask, network address, broadcast
  address and host range lit in turn.

1. **The script:** Gemini writes a storyboard with structured JSON (Pydantic
   schemas) from the course excerpts: titles, bullets, narration, a picture for each
   scene, and a question for the end. It is told which of *your* slides match the
   topic and can show one, whole or zoomed in.

   **A whole chapter** ("explain chapter 4", "the transport layer"):
   - The chapter's section headings come from the course materials: its slide
     titles, or its notes' headings.
   - Gemini groups them into main sections. Neighbours about the same thing are
     joined, and a section with too many headings is split.
   - **One picture topic per scene.** Each section is split into topics, one for each
     picture it names (a heading's own words, or the bold labels in its notes: the
     "IPv6" notes give its datagram format and tunneling). A heading that names no
     picture goes with the topic before it, as context. Every scene gets its planned
     picture (if Gemini draws another, the planned one replaces it); the overview of
     the network layer is forwarding vs routing.
   - The video gets a short intro, one scene for each topic and a summary
     (8 scenes, about 5 minutes, 2 or 3 bullets each). The middle scenes share one
     budget of spoken words (about 440, an address counted as the words the voice
     says): each gets its share of what its picture needs (a header of 14 fields more),
     and never less than one short sentence for each step, part and bullet. Steps are
     never cut; sentences are kept short. With Length set to No limit there is no
     word limit.
   - **A series** when there are more topics than 6 scenes hold. Gemini groups the
     whole topics (in the lecture's order) into the chapter's main areas: "the IP
     datagram, then fragmentation", "addressing, then DHCP, then NAT". A topic the notes
     give 3 or more headings is always an area of its own. Part 1 has the first topic of
     each area (the big subjects first when there are more than 6; never two pictures of
     the same sort, such as two headers) and is made at once. Its summary ends with
     "Part 2 covers: ...", and the tutor offers Part 2. "Part 2" in the student's words
     makes it. The parts are kept (`videos/chapter_series.json`), so Part 2 is always
     what Part 1 promised. A topic whose picture looks deeper into a device another
     topic draws (switching fabrics and output port scheduling, inside the router) is
     planned with the topic before it, so Parts 1 and 2 do not change, and is made in a
     short last part. Chapter 4 of Networks:
     Part 1 is forwarding vs routing, the router, input queues (HOL blocking), the IPv4
     header, IP addressing and IPv6 tunneling. Part 2 is longest prefix matching,
     fragmentation, DHCP, NAT, the IPv6 header and generalized forwarding (match plus action).
     Part 3 is switching fabrics (memory, bus, crossbar) and output port scheduling (FIFO,
     priority, round robin, WFQ).
   - Two chapters fit (both courses have a chapter 4): the student is asked which one.
2. **The checks** (`video_rules.py`) catch:
   - a sentence that tells how to read the picture ("each arrow is one message", "the
     parties are the columns", "time goes down") instead of what each step does: sent
     back once, then left out;
   - message names that are not among the participants;
   - a graph without its start node;
   - header fields that do not fit in 32-bit rows;
   - a missing lecture slide, or one out of range;
   - the same picture twice;
   - narrations too short to explain their scene, and an intro longer than 2 sentences;
   - filler sentences ("the backbone of the internet");
   - two scenes on the same topic;
   - a bullet-only scene about something that can be drawn (a router, a header, a table);
   - a flowchart or network narration that names a shape or direction the picture does not have,
     or says what a flowchart's shapes mean ("diamonds show a decision", "the oval ends the flow");
   - **the wrong picture or the wrong numbers:** every number the student gives for a scene
     must be in its figure's inputs (never the slides' example in silence); GF(2^8) values
     are read as hexadecimal ({57}, 0x57); an inverse in GF(2^8) is `gf2n_inverse` (never an
     integer inverse modulo 256); RSA encryption and decryption are `modular_power` with the
     exact exponent (d = 27 for p = 5, q = 11, e = 3), never gcd; polynomial arithmetic is a
     polynomial example; ARP is a broadcast request to FF-FF-FF-FF-FF-FF and a unicast
     reply; a title that names another figure. When Gemini cannot fix it, a known fix is
     made (the right figure with the student's numbers) before falling back to bullets;
   - a picture part never explained (every field of a header, every marked part of a figure);
   - a bullet never taught (see "taught" below): a passing mention is not enough;
     short names count ("NAT");
   - a chapter scene that leaves out most of its section's headings (with Length set
     to No limit: any of them);
   - a chapter scene sentence about another scene's topic (it names it: "DHCP",
     "generalized forwarding") that its picture does not show. The beats are checked
     the same way, and such a sentence (or bullet) is left out at the end;
   - known course mistakes.

   Gemini fixes only those scenes. What is still wrong becomes a plain bullet slide.
   **Every chapter** gets its pictures from its headings: Networks 1 packet vs circuit
   switching and delay; Networks 2 HTTP response time and a DNS query; Networks 3
   stop-and-wait, Go-Back-N, Selective Repeat, RTT, the 3-way handshake and congestion
   control; Networks 6 CRC, ALOHA, ARP and switch learning; Crypto 1 the CIA triad and
   passive vs active attacks; Crypto 4 a Feistel round and a stream cipher; Crypto 5
   GF(p), GF(2^n) multiplication and inverses. A section with no planned picture may
   draw a flowchart, a message exchange or a network.
3. **The plan** (on by default) is shown as a card first. Changes rewrite it with
   the same rules and checks.
4. **The voice:** each narration is spoken by edge-tts (`en-US-AvaMultilingualNeural`),
   which also gives the time of every word.
5. **Pictures follow the voice** (`video_beats.py`). One more Gemini request writes
   the narration as beats: one sentence for each step of the picture. Then:
   - each arrow, Dijkstra step or bullet appears when its sentence starts;
   - effects (fade, wipe, typewriter, pulse, count-up) and pointers (an arrow,
     circle, spotlight or magnifier at the part being named) are drawn by
     `video_fx.py`. The spotlight darkens everything outside the part.
   - **A box OR an arrow, never both.** A header's field and a figure's part get a box
     around them (the box hugs a thin part, such as a header row, instead of covering
     half the rows next to it); a table built row by row highlights its own row. Even at
     Quick, a short table (6 rows or fewer: longest prefix matching, fragmentation, the
     match-plus-action rules) is built row by row, each row lit while its sentence is
     said, then the winning row is outlined; and a short message exchange (DHCP) draws
     each arrow when its sentence starts, inside the picture card. Arrows are only for
     pictures without highlights (bullets, message diagrams, networks, slides):
     at most 2 a scene, only on a sentence that points ("look", "here", "this",
     "notice"), and only once the target is on screen (a bullet after it appears, a
     figure's part from the step that draws it). An arrow that would cross another
     label becomes a circle around the target. An arrow at a bullet ends at the
     middle of the right side of the whole bullet (all its lines).
   - every sentence has at most about 20 words: a longer one is sent back once, then
     cut where it reads well ("X, which Y" becomes "X. This Y"); a box on a header field
     stays on through both halves. At Quick, a picture built step by step gets at most
     one sentence before its first step, so its empty table never waits long;
   - **a long run of steps** (letters, bits, table rows): only the first 3 are told; the
     rest are shown quickly without words (about 1 second each, at most 12 seconds, with
     the row as a caption), then the result is told. There is no length limit:
     a scene takes the time its picture needs (video_rules.VIDEO_RULES);
   - GF values are said as hex digits ("hex 8 A"); a caption never starts with a
     step's number;
   - addresses and bit strings are said in parts ("200 dot 23 dot 16 dot 0 slash
     21"), while the captions show them as written.
   - the beats are checked again: every part of the picture named, every bullet
     taught; if not, Gemini is asked once more, and the answer that leaves out the
     least is kept. Then:
     - a header field still not explained gets its own sentence from the course's
       meaning of that field, in its place and pointing at it;
     - a bullet still not taught is taken off the screen (beside a picture), so the
       video never shows what it does not explain.
   - "taught" depends on the detail level: at Quick, one sentence ABOUT the bullet
     (it is the subject); at Normal and Detailed, at least 2 sentences. A bullet of
     two topics ("fragmentation and reassembly") needs both.
6. **The mascot** (`mascot.py`): a robot in the corner whose mouth follows the
   loudness of the voice. It blinks, changes mood, and points at what the narration
   talks about. It is a small 12-frames-a-second strip that FFmpeg lays over the
   scene, so it costs little time.
7. **Drawing:**
   - Pillow draws every frame and pipes it into FFmpeg (x264, `veryfast`);
   - every finished scene is kept in `videos/.cache/`, so remaking a video, or
     changing one scene, takes seconds;
   - the scenes are made in parallel.
8. **Joining:**
   - FFmpeg joins the scenes with transitions (the look chooses which), and adds a
     title card, a "pause and think" question with a 3-2-1 countdown (only drawn: a
     countdown written into the question or its answer is taken out), and an end card;
   - captions are burned in (libass) and also saved as an `.srt` file. A caption wider
     than two lines (measured in the caption font) is cut into pieces, after a comma
     where one is near, each shown for its share of the sentence's time. Two captions are
     never on screen at once (at a transition the clips overlap): libass would push the
     new one up over the picture for all its time;
   - a thumbnail (`.poster.jpg`) and each scene's start time are saved for the
     chat's scene buttons.
9. **Never broken:** if any extra fails (transitions, captions, mascot, a slide, a
   card), the video is made without it.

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
a video's `.json` lists the providers and models that wrote it. The Android app uses
Gemini only.

### Gemini or a local model
- **Gemini** (online, the default). Once a day the app asks Google which models the
  key can use, tests new ones, and puts newer models first. A model that is busy or
  out of free requests is skipped for a while, and the next one is used.
- **Ollama** (offline). **Settings → Local model** shows whether it is running,
  recommends a model for your computer's memory, downloads it with a progress bar,
  and starts or stops `ollama serve` if needed.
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
  - copies the app (Python files, `web/`, `icons/`, `assets/`, `study_notes/`) to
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
| AI (online) | [Google Gemini API](https://ai.google.dev/) through `google-genai` | answers, tool calls, storyboards (structured JSON), speech-to-text |
| AI (offline) | [Ollama](https://ollama.com/) (`ollama`) | local models such as Qwen 2.5 |
| Data shapes | [Pydantic](https://docs.pydantic.dev/) | the JSON Gemini must return (storyboards, quizzes, beats) |
| Server | [FastAPI](https://fastapi.tiangolo.com/), [Uvicorn](https://www.uvicorn.org/), python-multipart | the local web server and uploads |
| Interface | HTML, CSS and JavaScript in one file (`web/index.html`) | the chat, plan cards, scene buttons, settings |
| App window | Edge, Chromium or Firefox in app mode | a desktop window without browser bars |
| Keyword search | SQLite FTS5 | finding pieces of the course by their words |
| Meaning search | [ChromaDB](https://www.trychroma.com/) + all-MiniLM-L6-v2 (ONNX) | finding pieces by meaning |
| Reading files | pypdf, pypdfium2, python-pptx, LibreOffice *(optional)* | slides, PDFs, slide pictures |
| Pictures | [Pillow](https://python-pillow.org/), [matplotlib](https://matplotlib.org/), [Graphviz](https://graphviz.org/), NumPy | frames, diagrams, network layouts, the mascot's mouth |
| Video | [FFmpeg](https://ffmpeg.org/) (x264, xfade, libass captions) | encoding, transitions, captions, thumbnails |
| Voice out | [edge-tts](https://github.com/rany2/edge-tts) | the narration and **Listen** (with word timings) |
| Voice in | the browser's microphone + FFmpeg + Gemini; sounddevice in the terminal | asking by speaking |
| Installers | Inno Setup 6, the embeddable Python, uv | `RouSanGPT-Setup.exe`, `install.sh` |
| Phone app | Flet (`android/`) | the Android app |
| Tests | Playwright (Chromium), ruff, GitHub Actions | browser tests, code checks, Linux and Windows CI |

---

## Project structure

| File | Purpose |
|---|---|
| `launcher.py` | the desktop app: one copy only, the server, the app window, stopping by itself |
| `server.py` | the web server (FastAPI): chats, answers, materials, voice, settings, video plans |
| `web/index.html` | the whole interface |
| `chat.py` | the terminal app |
| `agent.py` | the tutor: prompts, Gemini, Ollama and LM Studio, tools, media, checks |
| `teaching_style.py` | how RouSanGPT explains, in one place: for a complete beginner, every term explained, a topic taught as a small lesson (chat and videos) |
| `plain_words.py` | how easy a text is to read (reading grade, long sentences): a too-hard answer is made simpler |
| `knowledge.py`, `ingest_lib.py`, `ingest.py` | course materials: reading files, hybrid search |
| `followups.py`, `slide_images.py` | the chat map, follow-ups, pictures of slides for Gemini |
| `gemini_models.py`, `gemini_client.py`, `local_ai.py` | choosing Gemini models, the connection, Ollama |
| `tools.py`, `more_tools.py`, `extra_tools.py` | exact networking calculators |
| `number_theory_tools.py`, `finite_field_tools.py`, `cipher_tools.py` | exact cryptography solvers |
| `formula_tools.py` | your own formula tools (safe evaluator, AI drafts) |
| `diagram_tools.py`, `animation_tools.py` | diagrams and animations |
| `explainers.py`, `net_visuals.py`, `crypto_visuals.py`, `hierarchy_visuals.py`, `visual_kit.py` | the slides' figures, as pictures and animations |
| `device_icons.py`, `looks.py`, `rich_text.py`, `ui_icons.py` | icons, the five looks, math in pictures |
| `video_tools.py` | the video maker: script, plan, scenes, joining, redoing a scene |
| `video_script.py` | the script made better after it is written, pass by pass in a fixed order (`polish`): must-cover scenes, slides, terms, repeats, the numeric question |
| `video_beats.py`, `video_fx.py` | pictures that follow the voice; effects and pointers |
| `providers.py` | Gemini first, Groq as the optional backup (or first, chosen at the top): model ranking, rests after 429, JSON and pictures |
| `lmstudio.py` | LM Studio as a local model, chosen at the top of the window |
| `slide_lines.py`, `course_facts.py`, `key_facts.json` | a lecture slide's text lines and their boxes (for zooming in); numbers worked out by code; what a topic's video must say and cover |
| `video_cards.py`, `mascot.py` | intro, question and end cards; the talking mascot (`assets/mascot/`) |
| `video_rules.py` | checks a storyboard before it is made |
| `quiz.py`, `quiz_rules.py` | quizzes and grading |
| `fact_check.py`, `drawing_check.py`, `graph_check.py`, `slide_graph.py`, `homework.py`, `reply_check.py`, `tool_choice.py` | the app's checks on the AI |
| `tts.py`, `voice.py` | read-aloud and speech-to-text |
| `history_store.py`, `recipes.py`, `settings.py`, `app_paths.py`, `binaries.py` | chats, redrawing in another look, settings, folders, external programs |
| `install.sh`, `uninstall.sh` | the Linux installer |
| `windows/` | the Windows setup: `build.ps1`, `RouSanGPT.iss`, `check_bundle.py` |
| `android/` | the phone app |
| `art/`, `logo.svg`, `icons/` | the logo and mascot art sources |
| `tests/` | the automatic tests |

---

## Tests and quality

GitHub runs these on every push and every Monday, on Linux, and the Windows setup on
Windows. None of them use your data or your API key: the AI's answers are faked
where needed.

| Test | What it checks |
|---|---|
| ruff | real mistakes in the code (misspelled names, missing imports) |
| `tests/test_backend.py` | calculators and crypto tools give the textbook answers; every tool can be given to Gemini and Ollama; search; settings |
| `tests/test_video.py` | makes real videos with FFmpeg, offline, and checks them: storyboard checks, scene cache, quality, transitions, timing to the words, effects, pointers, captions (including braces and backslashes), the mascot, lecture slides, cards, plans, redoing a scene, scene start times and thumbnails |
| `tests/test_fixes.py`, `test_checks.py`, `test_chat_map.py`, `test_models.py`, `test_graphs_and_tools.py` | slides and follow-ups, quiz, language and homework checks, the chat map, choosing Gemini models, graphs |
| `tests/ui_test.py` | the page in a real browser, light and dark: drag and drop, chats, plan cards, a narrow window, refusing other web sites |
| `tests/test_topic_videos.py` | padding, scenes on the topic, slides from the topic's own section, the DNS key facts, reply arrows |
| `tests/test_review_fixes.py` | the right figure with the student's numbers, GF values in hex, RSA's exact exponent, ARP, pictures for every chapter, the new crypto drawings, long step runs shown quickly, captions and summary slides above the caption strip, fact rules |
| `android/tests/` | the phone app and the files it shares with the PC app |
| Windows setup (GitHub) | builds the setup, installs it on a fresh Windows, adds a course file, updates the running app, uninstalls it |

Run them yourself (they use a temporary data folder):
```bash
python tests/test_backend.py
python tests/test_video.py
pip install playwright && playwright install chromium
python tests/ui_test.py
```

**Speed** (`tests/bench_video.py`, a 6-scene, 70-second video with every feature on):

| Computer | Time to make | Peak memory | Again from the scene cache |
|---|---|---|---|
| 12-core laptop, Normal quality | 16 s | 1.1 GB | 4 s |
| 2 cores (`--cores 2`), Light quality | 28 s | 0.7 GB | 12 s |
| 2 cores, Normal quality | 35 s | 0.7 GB | 12 s |

**Tested with the real Gemini** (by hand, December 2026):
- an Arabic question got a Jordanian Arabic answer;
- a homework problem got hints only;
- subnet facts were right;
- a 60 000-character message was answered;
- a 12-question chat remembered its start;
- videos picked the right lecture slide (for example Chapter 6, slide 45 for ARP)
  and passed every automatic check (picture and sound in sync, no black frames,
  captions in order).

---

## Privacy and security
- The server listens only on `127.0.0.1`. It refuses requests from other web sites
  open in your browser, and DNS-rebinding tricks, so a web page cannot read your
  chats or add files.
- Your API key is stored only in `settings.json` in your data folder (or your own
  `.env` in dev mode), readable only by your user. It is never in the repository or
  in the installed program.
- Your questions, the matching course excerpts and voice recordings go to Google
  Gemini. With the local model, nothing leaves your computer except text you choose
  to have read aloud.
- Course materials are copyrighted and are not in this repository.

## Known limitations
- Videos are narrated in English (the answers and read-aloud also do Arabic).
- Gemini, voice input and read-aloud need the internet. The free Gemini tier has a
  few requests a minute, so when it is busy the tutor switches models and can be
  slower.
- The local model is slower than Gemini, needs several GB of disk and memory, and
  its answers are simpler.
- Hint mode depends on your homework files and on what you say, so it reduces
  cheating but cannot prevent it completely.
- The mascot's pictures are placeholders (`art/mascot_art.py`). Replace the PNGs in
  `assets/mascot/` with your own drawing (same names and sizes).
