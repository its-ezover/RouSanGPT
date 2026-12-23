# Add a course

> **Only a new edition of slides for a course that the app has already?** Then you don't need this page. Add the file under *Materials* and press **Add to the course**: the app puts lessons for the new slides into the right chapter on your computer. To put them into the app for everybody, use `python add_course.py compare networks <folder>`: it lists what is new.

You can add any course to RouSanGPT, for example Wireless Networks or Digital Forensics. You write **four text files**. You don't touch the code.

A student can do it alone. An AI agent (Claude Code, Codex, Cursor and others) can do most of it: the [README](../README.md#add-a-course) has the text to give it. **If you are that agent, this page is your plan. Follow it from step 1 to step 9, in this order.**

What your course gets by itself, only from these files:

- its own place in the Course guide, with chapters, topics and progress,
- a spoken lesson for every topic, and one for every whole chapter,
- practice rounds and exam practice,
- the chat finds its topics, plays its lessons and shows its animations in the answer.

---

## The plan

### Step 1. Get the project and look at the example

```bash
git clone https://github.com/its-ezover/RouSanGPT
cd RouSanGPT
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python add_course.py check _example
```

Read all four files in `courses/_example`. It is only a sample, two topics about Wi-Fi, but every part of a course is in it. The app doesn't show it, because its name starts with `_`.

### Step 2. Find out what the course teaches

Use the sources in this order:

1. The **official syllabus** of your university: course code, textbook, weeks, chapters. It decides what is in the course and what isn't.
2. The **slides** and the lab sheets of your lecturer: which topics, in which order, with which examples.
3. The **textbook**: only to be sure that a fact is right.
4. Old exams and student pages: only to see what is asked often. They can be out of date.

Write down where each topic comes from. If two sources disagree, the syllabus wins.

### Step 3. Make the list of topics, and show it to the student

One line for each topic, before anything else is written:

| Chapter | Short name | Title | In the book | The one question it answers |
|---|---|---|---|---|
| 1 Sharing the Air | `wn_hidden_terminal` | The hidden terminal | 7.2 | Two laptops listen first, and still their packets collide. Why? |

- A topic is what a student learns in 5 to 10 minutes. A chapter has about 4 to 10 of them.
- Start every short name with the letters of your course (`wn_`, `df_`). Then no other course has it already.
- **Agent: show this list to the student and wait for the answer.** It is easy to change now, and hard later.

### Step 4. Make the folder

```bash
python add_course.py new "Wireless Networks"
```

This makes `courses/wireless_networks` with the four files. Everything that you must write says `TODO`.

### Step 5. Write one topic completely, and check it

Not all texts first, and then all animations! Finish one topic in all four files, then run the check:

```bash
python add_course.py check wireless_networks
```

It names the file, the line and the mistake. `WRONG` must be repaired. A `hint` is only advice. Do it again until it says that all topics are complete.

### Step 6. Look at the pictures

```bash
pip install playwright && playwright install chromium
python tests/check_pictures.py wn_hidden_terminal
```

It draws every animation in a real browser and finds words that are too small, cut, or on top of each other. Then look at them yourself, too: `python server.py`, open the address that it shows, **Course guide**, your course.

Now show the first topic to the student. Is this the right level? Then write the others the same way, one after the other, and check after each one.

### Step 7. Compare the course with the slides, so that no detail gets lost

```bash
python add_course.py compare wireless_networks ~/slides
```

First it names the slides that are **NEW** (no topic explains them) and **CHANGED** (the lessons were made from an older edition). Then it takes every slide, and names each line whose numbers, names and special words stand nowhere in the course. It also lists all slides with a picture, because it can't read what is inside a picture. For every slide on the list:

1. Open the slide **and look at it as a picture**: every label, number, arrow, table row and formula. Small details hide there.
2. Is something missing? Put it into the course: a sentence, a line in a table, or a new scene in `animations.txt`.
3. Does the course say it in other words, or is it not needed (a calendar, a photo, a joke)? Write one line in `looked_at.txt` in your folder, with the reason:

```text
// file, the slides, and why nothing is missing
Chapter_1.pdf 2-3 | the university's calendar, and the authors of the book
Chapter_1.pdf 14 | says it in other words in wn_hidden_terminal/2
```

Run it again until it says **"Everything on the slides is in the course."** Agent: never write a slide into `looked_at.txt` without having looked at its picture, and show the student the finished list. The slides themselves stay out of the project: they belong to your lecturer.

### Step 8. Record the voice

```bash
python lesson_player.py record
```

It records only what is new. It needs the natural voice (in the app: **Settings → Voice**, about 190 MB, once). A normal laptop needs about as long as the lessons are. Record at the very end: if you change a sentence later, its lesson must be recorded again.

### Step 9. The last checks

```bash
python add_course.py check wireless_networks
python tests/test_add_course.py
python tests/test_course_map.py
```

Start the app again and try it like a student:

- [ ] `add_course.py compare` says that everything on the slides is in the course.
- [ ] Your course is in the Course guide, and every topic opens.
- [ ] One lesson and one whole chapter play from start to end.
- [ ] A practice round works, and every wrong answer says why it is wrong.
- [ ] Ask in the chat: "Explain ..." with a topic of your course, and "make a video of chapter 1 of ...".
- [ ] The student has read every text once. **An AI makes mistakes. Compare every number and every definition with the book.**

**Share it.** Send a pull request with your folder in `courses/`. Or give a friend the folder: he puts it into the `courses` folder of his app's data (Windows: `%LOCALAPPDATA%\RouSanGPT\data\courses`, Linux: `~/.local/share/RouSanGPT/data/courses`) and starts the app again.

---

## The four files

Lines that start with `//` are notes. The app doesn't read them.

### course.txt

```text
# Wireless Networks
code: NES 999
kind: course
names: wireless course; wifi course; الشبكات اللاسلكية
book: Kurose and Ross, Computer Networking

## 1 | Sharing the Air
about: Many laptops, one radio channel, and nobody who says whose turn it is.
hello: In a café, 20 laptops use the same radio channel. How can that work?

=== wn_csma_ca | 7.3 | CSMA/CA: wait, send, and get an answer | csma/ca; collision avoidance; rts cts
first: wn_hidden_terminal
hello: On Wi-Fi, a sender can't notice a collision. So how does it avoid one?

--- One packet, step by step
* Everybody waits a short time first, the DIFS
* Then a random number of short steps
The laptop waits 50 microseconds. Then it counts down a random number.

--- How much time is lost?
* 76 percent of the time is for data
We add everything up.
1) Write down all five times.
2) Divide the time of the packet by the sum.
$ python3 -c "print(1000 / 1320)"
| 0.7575757575757576

--- Summary: wait, send, get an answer
* Wi-Fi avoids collisions, because it can't notice them
First listen and wait, then send, and then wait for the answer.
??? Why is SIFS shorter than DIFS? | So that the answer always comes first.
```

| Line | What it is |
|---|---|
| `# name` | The name of the course. The first line. |
| `code:` | Its number in the study plan. |
| `kind:` | `course`, or `lab` for a lab. A lab can be played as a whole, and its topics have a week (`Week 3`) in place of a section of the book. |
| `names:` | How students call it, also in Arabic, with `;` between them. |
| `book:` | The textbook, for you and for others who go on with the course. |
| `adds to:` | Only if you want to add topics to a course that is there already: `adds to: networks`. Then the name of the course is not needed. |
| `## 1 \| title` | A chapter: its number and its title. |
| `about:` `hello:` | Under a chapter: one sentence for the guide, and what the voice says at the beginning. |
| `=== short_name \| 3.1 \| title \| other names` | A topic: its short name, where it stands in the book, its title, and how students ask for it. |
| `first:` | Under a topic: what a student must read before (short names, also of other courses). |
| `hello:` | Under a topic: how its lesson begins. A question is best. |
| `slides:` | Under a topic: the file name of the slides. Then a section can say which ones: `--- Its title @12, 13`. The app shows them if the student has the file. |
| `--- title` | A section. A topic has three or more, and the last one begins with `Summary:`. |
| `* text` | A short line. One to four in each section. |
| normal text | The explanation. It is shown and read aloud. |
| `1) text` | A step, for practical work. |
| `$ command`, `> python`, `\| answer` | What to type, and what the computer answers. |
| `??? question \| answer` | The question at the end of the topic. |

### animations.txt

Every topic needs at least one. `# wn_csma_ca/1 table | title` is an animation for section 1 of the topic (the first section is 0) on the stage `table`. [lessons.md](lessons.md#2-an-animation) shows all stages and actions.

| Your topic shows | Take this stage |
|---|---|
| Computers that send something to each other | `network`, or `timeline` for who sends what and when |
| Parts and how they belong together, states, a header | `board` |
| A calculation or an algorithm, line by line | `table` |
| Commands on Linux, a router, a database or in Python | `terminal` |

### questions.txt

Three or more for each topic. Every wrong answer is a mistake that students really make:

```text
# wn_csma_ca
? DIFS is 50, a step is 20, and the random number is 5. How long does the laptop wait before its packet?
+ 150 | 50 and then 5 times 20.
- 50 | That is only the DIFS. The 5 steps are missing.
- 100 | Those are only the 5 steps. Before them comes the DIFS.
! First the DIFS, then the steps.
```

`+` is the right answer, `-` a wrong one, `!` the hint. After the `|` stands the reason.

### words.txt

When somebody plays a whole chapter, the voice also talks about the sections without an animation. Here stand the two or three sentences for each of them:

```text
# wn_csma_ca
0: Ethernet notices a collision and stops. Wi-Fi can't notice it, so it does everything to avoid one.
```

---

## Rules for good texts

1. **Simple English.** Most readers are beginners, and English is not their first language. 8 to 16 words in a sentence. Explain every new word when it comes.
2. **Begin with a problem or a question**, not with a definition.
3. **One example with real numbers**, from the beginning to the end. Work it out twice, or let a program do it.
4. **Say why.** What would go wrong without it?
5. It is read aloud. No brackets, no lists in a sentence, no "see figure 3".
6. A section has 50 to 150 words, a caption 32 at most.
7. In every animation, something happens with every sentence.
8. The words of the app are "you" and "we". No hype, no jokes about students.

## What must not go in

- **No copied text or pictures** from slides, books or websites. They belong to somebody. Explain it in your own words, and only name the source.
- No answers to homework that is still open, no solutions of other students, no exam papers.
- No personal data, no passwords, no API keys.
- For security topics: explain how an attack works, how to see it and how to stop it. No ready programs or commands to attack a real system.
- Nothing that you didn't check. If you aren't sure, leave it out, or tell the student.

## What needs code (you don't need it)

These are extras. Do them only if you know Python or JavaScript:

- questions with new numbers each time: `practice_networks.py` shows how,
- a "Try it yourself" machine: `web/guide/lab.js` and its tests in `tests/test_labs.js`,
- a calculator for the chat: `topic_calculators.py`,
- a lesson with a file of its own: [lessons.md](lessons.md#1-a-lesson-with-a-file-of-its-own).
