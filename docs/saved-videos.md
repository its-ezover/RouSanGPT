# How the saved videos are made

This is the older way of making videos. The app still uses it for every topic that has no live lesson yet (see [lessons.md](lessons.md)). When all topics have one, this code goes away.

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
4. **The voice:** each narration is spoken by the natural voice when it is installed (`natural_voice.py`),
   otherwise by edge-tts (`en-US-AvaMultilingualNeural`). Both give the time of every word.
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
6. **The mascot** (`mascot.py`): Packo in the corner, in the app's look, whose mouth follows the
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
