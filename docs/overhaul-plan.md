# RouSanGPT overhaul plan

Updated on 2026-12-23. The overhaul is release **3.0.0**, on `main`. The tag `before-overhaul` marks where it started.

**How to use it:** sections 1 to 3 are for you. The rest is for your local agent, one step at a time.

## 1. Where it stands

| You asked for | Now | Still to do |
|---|---|---|
| Better videos | **All 223 topics have an animated lesson**, 15 hours in all, most of them two to six minutes. They follow the chapters and your slides, idea by idea. A lesson starts at once, things move on the exact word, and it stops to ask you something. Only one plays at a time, *Full screen* shows nothing but the lesson, and "Save as MP4" makes a video file. Text and pictures of all your crypto and networks slides were compared with them | Watch a few with your slides next to you |
| A video with the whole chapter | Write "make a video about chapter 3", or press the button in the course guide. You get all topics in detail as one lesson, from 4 minutes to an hour and a half. A whole lab works, too (one to two hours). It remembers where you stopped | |
| Chapter 12 of cryptography | 7 topics: hash functions, MAC, HMAC, CMAC, GCM, and the attacks on them. With lessons, animations and questions | |
| **Network Security and its lab** | Finished on 2026-12-22 (40 topics), and taken out of the guide again on 2026-12-23, as you wanted. Everything waits in the folder `later/`, with a page that says how to bring it back | |
| **Each lab is a whole course** | Two more courses in the guide, with their own chapters, chapter videos and exam practice. I compared them week by week with the official syllabi. **Computer Networks Lab** (NES 413), 45 topics: cables, Packet Tracer (static routes, RIP, OSPF, BGP, DHCP, FTP, NAT, IPv6, VLANs, spanning tree and access lists), Wireshark, GNS3 with MikroTik, real routers, a plan for the lab exam. It was compared line by line with your lab manuals and slides. **Information Security Lab** (NES 455), 18 topics: the report, Linux, permissions, ciphers, keys that nobody can guess, the stack and its protections, buffer overflow, SQL injection, XSS, CSRF. Almost every lab topic has a part "In the lab, step by step" | Compare them with your lab sheets |
| **Your slides in the app** | Add them under *Materials*. The tutor searches them for every question, and now every page of the guide has a part "From your slides" with the slides that fit | I tested it with the 18 files you sent me. Look at five topics yourself |
| **New: the last part of the crypto course** | 2 topics: how a computer checks who you are (passwords, codes, fingerprints), and who may do what | |
| What to read first | Every topic that needs another one says so: "Read this first". So you can start in the middle and find your way back | |
| The practical side | The two labs above, from the two lab pages you sent me and the official syllabi. In the crypto course: OpenSSL, CrypTool, GPG and Python | |
| A plan B for topics that aren't covered | "Make a lesson about QUIC": the AI writes a new lesson, the app checks it, animates it and speaks it. It is marked as made by the AI | Try it with your real key (step 1) |
| **"Explain chapter 6" in the chat** | One slide at a time, like the examples you sent me: the idea, an example with the slide's numbers worked out, what the phrases mean, "For the exam", "Your turn", and then "say next". You can ask in between, go back, jump, or go on another day. Without slides, it uses the course guide and needs no AI | Try it with your key (step 1). The pattern is in `slide_tour.py`, `NOTE` |
| **New: mark it and ask** | Mark any words in an answer or in the guide. A small bar appears: Explain, Simpler, Example, More, or your own question. The tutor answers about exactly these words | Try it with your real key (step 1) |
| **New: anybody can add a course** | A course is one folder with four text files. `python add_course.py new` makes it, `check` names every mistake with its line. The README has a text that a student can give to an AI agent, and [add-a-course.md](add-a-course.md) is the plan the agent follows. `courses/_example` is only a sample (two topics about Wi-Fi). The app doesn't show it | |
| **Past exams** | Add them under *Materials*, or write the question in the chat. The asked lines are yellow on your slides, with "EXAM 2x", and the answer says in which exams. "What is important for the exam?" gives a list | It compares words, so it can miss a question. A scanned exam (a photo) can't be read yet |
| **Animations inside the chat** | The lesson animations play in the answer. New ones that the tutor makes with your numbers (messages, packets, a window, Dijkstra, or a free one) play there, too, and are no video files any more | |
| Better chat explanations | The tutor teaches from the course's own lesson, with short rules, a fitting shape for each kind of question, three levels, live text, and the picture next to the step it shows | Test it with your real Gemini key (step 1) |
| A new mascot that fits every theme | **Packo**, a data packet with a graduation cap. It is drawn by code, so it has its own colours and material in all five looks | |
| The mascot should feel alive | It watches what moves, its hands do the right thing on the right word, and a lost packet gives it a fright. When it waits, it reads an RFC, juggles packets, follows your finger, listens while you type, and falls asleep when you leave. **Touch it.** Do it six times | Tell me what else it should do |
| Packo in the chat, like a Bitmoji | He looks over the edge of the message box and reacts to what you write. Now and then he sends a sticker that fits: 16 poses, in all five looks, in English and Arabic. Never beside something serious. You can turn it off in **Settings → Look** | |
| The Cybercore mascot looked cheap | New: dark glass, a glowing edge, light that runs along it, and a face like a screen | |
| Animations and diagrams for every scenario | 1,286 animations, one for practically every section, and 69 pictures. They also show what goes wrong: losses, collisions, loops, attacks. The worked examples fill in tables line by line | More for the topics you find thin |
| A natural voice, and how it reads | Kokoro, a small model on your own computer: free, offline, no graphics card. 132 of the 223 lessons are recorded with it; the 91 others (networks and its lab) get the online voice of release 2.1 when they are opened. New reading rules: "RTT = 30 ms" is said "the round trip time is thirty milliseconds" | An Arabic one (today it is Microsoft's online voice) |
| **What the old exams ask** | The app knows the topic of every question of three old exams from Ghirass: the lab final 2021, the lab midterm 2020 and the networks final 2020/2021. The course guide shows a star, and "what is important for the networks lab exam?" gives you the list. The questions themselves are not in the app. Add your own exams under *Materials* | Send me more exams, or add them yourself |
| Smart questions | 117 kinds of number questions with new numbers every time, and 562 about ideas. In the exam practice you pick the course and the chapters. Every wrong choice is a typical mistake, and the app says which one you made. Wrong topics come back after some days | |
| Better UI | New home screen, one font, one quiet line under an answer, a friendlier first start, phone width, keyboard | |
| Clear explanation and guide for the courses | **The course guide:** all 223 topics in order, each with a short explanation, moving pictures, its lesson, its slides, the common mistake and a question | |
| Generational | What a chatbot doesn't have: **17 small labs** where you lose a packet, break a cipher, configure two Cisco routers on a real command line, watch a switch learn, fill a stack until the canary dies, or find a password in a Wireshark capture. A tutor that remembers what you got wrong. The guide is also a web page that opens on any phone (`site/`). I made one for you, and only you can open it | Your idea of what is missing |
| A more efficient app | I measured it. The app starts in 0.8 seconds and needs 130 MB. Rust or C++ would change almost nothing, because the waiting is for the AI. The one slow place, opening the course guide, went from 4.7 to 0.4 seconds | |
| Local AI, MoE models first | The app could already start one. Now it looks at your graphics card and suggests a mixture-of-experts model: `gpt-oss:20b` for your 16 GB card. It takes the Q4 version | Try it once on your PC |

## 2. What you should do now

1. Install release 3.0.0 (or start the app from `main`) and look around for ten minutes.
2. **Watch three lessons with the sound on:** Go-Back-N, NAT and AES. Then play one whole chapter for a few minutes. Then answer these:
   - Did you understand it without reading the captions?
   - Did something happen on the screen in every sentence?
   - Would you show it to Dr. Rousan?
3. Open the lab **Configure two routers**, press "Broken network", and find the mistake.
4. **Mark some words in an answer**, and press Explain. Then write "thank you", and look at Packo.
5. **Add your slides** under Materials, and open a topic in the guide. Are the slides at the end of the page the right ones?
6. **Write "explain chapter 6 of crypto"**, and go through five slides. Is it as good as the chats you sent me? Then add one old exam, and look at the same slides again.
7. Ask the chat your own questions, and try "make a lesson about QUIC". Then run `python tests/ask_questions.py`. It asks 30 questions with your key and saves the answers.
8. Tell me what you don't like.

## 3. Choices I made for you

Tell me if you want one of them changed.

1. **Lessons play live in the app, and MP4 is a button.** So there is nothing to wait for. If Dr. Rousan wants video files, the button makes them.
2. **Every lesson follows its chapter and its slides.** So nothing gets lost, and an important topic is simply longer (Dijkstra: 10 minutes).
3. **The professor's slides are a small link** to open, not the picture of a lesson.
4. **The natural voice is downloaded once** (about 190 MB, in Settings), for the "Listen" button and your own videos. The spoken lessons already have it inside.
5. **"Make a video about X" opens the lesson at once.** Only "a detailed video about X" starts the old video maker, which needs some minutes. It has the new voice and the new mascot.
6. **Attack labs without attack commands.** For SYN floods, ARP spoofing, Shellshock and XSS, the app explains how they work, how you see them, and how to stop them. The commands are in the lab sheet, for the lab's virtual machine.
7. **A lesson that the AI made says so.** Nobody has checked it, so the app tells the student to compare it with the book.
8. **Free tools only**, and everything runs on a weak laptop.

## 4. Why it was needed

I read the code, counted all 138 written lessons, and made five videos with the old way.

- **68% of the words were spoken over a photo of a slide**, 20% over plain bullets, and only 12% over a drawn picture.
- **Almost nothing moved.** The picture was changing 3 to 10% of the time, and stood still for up to 55 seconds. Each video took 3 to 5.5 minutes to make first.
- **The tutor never saw the best text.** For "explain this topic" it got on average 40% of the key facts of the networks lessons, which were in the app all the time.
- **It had about 3,000 words of rules** for every question, more than a free model can follow, and one form with six headings for everything.
- **Nine bugs**, for example: numbered steps showed 1. 1. 1. 1., "Listen" stopped after 1,500 characters, and the word "video" in a question brought up an old, unrelated video. They are fixed. Only the note "please check this video before sharing" is still on the old videos, because it is true.

## 5. How we know it works

| | Before | Now |
|---|---|---|
| How long you wait for "a video about NAT" | 3 to 5.5 minutes | It starts at once |
| How much of the time something moves | 3 to 10% | about 26%, and always at the right word |
| The longest moment where nothing moves | 45 to 55 seconds | usually below 7, at most about 10 seconds |
| Rules for the tutor in every question | about 3,000 words | 763 words |
| Questions that find the right lesson (28 tries) | 19 | 28 |
| Topics with a lesson, animations and practice | 5 with a checked plan | 223 |

I also tested these things:

- **Every drawing** of every lesson was made in a real browser, in light and dark: no text is cut off or covered.
- **The voice:** a second program listened to 25 lessons and wrote down what it heard. 1.2% of the words were different, mostly names.
- **The Wireshark lab** finds the same packets as the real Wireshark for 44 different filters.
- **39 test programs** run without a mistake.

## 6. The next steps

Rules for every step: free tools only, the app works after every step, one step at a time, run the tests, look at the result yourself, commit.

### Step 1: Test the chat with a real key (small)

- Do: `python tests/ask_questions.py`, then give every answer points with the score sheet at the top of that file. For the comparison, do the same with the version before the overhaul.
- If an answer is weak, the place to change it is `tutor_rules.py` (how it writes) or `topic_pack.py` (what it knows). Don't add new rules to the prompt before you took one out: a test keeps it under 900 words.
- Done when: no answer is worse than before, and the three results in questions 23 to 25 are right.

### Step 2: Try the real installs (small, before the demo)

- Do: build the Windows setup and run `install.sh`. On both, ask one question, play one lesson, save one MP4, download the natural voice, and start the local model.
- Done when: all of it works on a computer that never had the app before.

### Step 3: Compare the lessons with your slides, picture by picture (done for crypto and networks)

All 18 slide files are compared now, their text and the pictures on them. In the crypto course, 37 scenes were added for what stood only in pictures (for example X.800's kinds of confidentiality, the one-time pad with two stories, the table of iris distances). In the networks course, almost everything was there already.

The networks lab was compared on 2026-12-23 with your manuals and slides: labs 1 to 6 and 8, and 17 new topics came out of it. Not compared, because I had no files: the sheet of lab 7, and the sheets of the Information Security Lab. When you have them:

- Do: `python add_course.py compare infolab <the folder with the slides>` (or `netlab`). It lists every line that no lesson talks about, and every slide with a picture. Look at those pictures yourself.
- Put what is missing into the animations in `lesson_plans/films/` ([lessons.md](lessons.md), section 2), and record the lesson again.
- Done when: the list is empty, or you know for every line why it isn't needed.

### Step 4: Delete the old video maker (medium, after the demo)

- First move the helpers that other files still use, such as `_ask_json`, `SEQUENCES`, `split_sentences`, `_deck` and `section_slides`.
- Then delete `video_*.py`, `notebook.py`, `slide_lines.py`, `topic_scope.py`, `mascot.py`, their tests and [saved-videos.md](saved-videos.md). That is a third of the Python code.

### Step 5: More courses (big, one at a time)

- Network Security and its lab are finished, but taken out of the guide since 2026-12-23. They wait in [later](../later/README.md). The other network and security courses of the study plan can follow, with [add-a-course.md](add-a-course.md). The order and the topics of each course are in [future-courses.md](future-courses.md).

### Extras, only if there is time

- The lab sheets of your own semester. Compare them with the practical part, topic by topic. If something is different, change the text in `lesson_plans/drafts/<topic>.json`.

- ~~The guide and the lessons in the Android app.~~ Done: the phone app is now the same app as on the computer ([android/README.md](../android/README.md)).
- An Arabic voice for the lessons. Only the spoken lines need a translation, the pictures stay the same.
- The student's own numbers in a lesson ("Go-Back-N with window 4, packet 2 lost"). The lab can do it already.

**Still open: when is the final demo?** If it is close, do steps 1 and 2, and leave step 3 for later.

## 7. What is where

| Part | Files |
|---|---|
| The tutor's rules, the topic of a question | `tutor_rules.py`, `topic_pack.py`, `agent.py` |
| Course guide, progress, what to read first | `course_guide.py`, `progress.py`, `needs.py`, `web/guide/guide.js` |
| Animations | `lesson_plans/films/`, `guide_films.py`, `web/guide/guide.js` (`MiniFilm`) |
| Practice | `practice.py`, `practice_networks.py`, `practice_crypto.py`, `lesson_plans/questions/`, `web/guide/practice.js` |
| Labs | `web/guide/sims.js`, `netsim.js` and `infosim.js` (the calculations, the routers, the filter, the stack), `web/guide/lab.js` to `lab4.js` (what you see) |
| Marked words | `marked.py`, `web/guide/ask.js` |
| Stickers, and Packo at the message box | `stickers.py`, `web/player/stickers.js` |
| Courses that students add | `courses.py`, `add_course.py`, `courses/_example/`, [add-a-course.md](add-a-course.md) |
| Whole chapters | `chapter_lessons.py`, `lesson_plans/more/`, `web/player/chapter.js` |
| Plan B | `own_lessons.py` |
| A chapter slide by slide, past exams, the student's slides in the guide | `slide_tour.py`, `past_exams.py`, `your_slides.py` |
| New animations inside an answer | `native_animations.py` |
| Local AI | `local_ai.py`, `lmstudio.py` |
| Lessons | `short_lessons.py` (puts them together), `lesson_plans/live/` (three with a file of their own, and all voices), `lesson_player.py`, `lesson_video.py`, `web/player/` |
| The mascot | `web/player/mascot.js` (how it looks), `web/player/acting.js` (what it does), `art/make_mascot.py` (its pictures for the saved videos) |
| The voice and what it says | `natural_voice.py`, `spoken.py`, `tts.py`, `assets/voice/` |
| The web version | `site/build.py`, `site/site.js` |
| The checks | `tests/check_pictures.py`, `test_guide.py`, `test_chapters.py`, `test_own_lessons.py`, `test_labs.js`, `test_packo.js`, `test_tutor.py`, `test_overhaul.py` |

## 8. What I couldn't test

- **Real Gemini answers: the slide by slide explanations, marked words, new animations, and plan B lessons.** I had no key. All were tested with a stand-in that writes fixed answers.
- **A local model.** There is no graphics card here. I only tested which model the app suggests.
- **Packet Tracer, GNS3, MikroTik and pfSense themselves.** The commands and menus come from their documentation, but do one lab with the app next to you.
- **Microsoft's online voice, and the download of the natural voice inside the app.** Both services are blocked where I work. (The voice itself I could run, from another copy.)
- **Scanned slides and exams.** Your 18 real files were read and matched, on my side only: they are not in the repo and not on the web page, because they belong to your professor. A scanned page (a photo) can't be read yet.
- **Windows, Firefox, iPhone, Android and your own PC.** Phone sizes were tested in a browser window. The Android app was played through on a computer with the phone's packages; the real APK is built and checked by GitHub, not by me.

## 9. What to send your local agent

```text
Read docs/overhaul-plan.md and docs/lessons.md completely. Do ONLY step 3, for the information security lab. My lab sheets are in the folder <...>.
First give me a list of what is on the slides but not in the lessons, and wait for my OK.
Then add it, record the lessons, run tests/check_pictures.py for it, look at the pictures yourself,
show me the result, and commit.
```
