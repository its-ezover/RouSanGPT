"""Every rule of a RouSanGPT video, in one place: the text the AI is given and the checks
the app runs on what it writes. Nothing else defines a video rule; video_tools,
video_script and video_beats import what they need from here.

    python video_rules.py      prints the policy: each rule, what it is for, where it is checked

THE POLICY (RULES below lists each one with the code that enforces it):
- no length limit, for the video or a scene;
- a picture only when it matches the scene's topic (no minimum share of pictures);
  in this order: the lesson plan's picture, a matching course slide, a matching figure
  or animation, then bullets;
- numbers computed in code win over everything, a slide's text included (say the
  computed value and kindly point out the slide's);
- the plan's key facts are SAID, not only left uncontradicted;
- at most one "why it matters" sentence per idea; no analogy the slide does not make;
  no generic consequences; no definitions of the basic course words;
- a highlighted line's numbers are read aloud; a slide's question is answered; never
  "line 4", "the box" or "zooming in";
- the Predict question shows its picture; "Pause and think" uses numbers when the topic
  has a calculation (its answer computed in code);
- no repeated sentence or idea (the summary aside); no "It is" / "This is" / "These
  are" with nothing named just before;
- captions at most 2 lines; a zoom never cuts text; message labels at least 16 px at 720p.

Sections: 1 the rule index, 2 the prompt text, 3 the numbers (pacing, sizes, slides),
4 the phrase rules and padding, 5 the storyboard checks (check_storyboard, make_safe).
"""
import re
from pathlib import Path

import fact_check
import visual_kit
from more_tools import _read_edge

# ===== 1. THE RULE INDEX =====
# (id, what it is for, where the AI is told, the check that enforces it)
RULES = [
    ("length", "no time limit: a topic takes the time it needs", "VIDEO_RULES", "check_storyboard (fewest words only)"),
    ("pictures", "a picture only when it matches the scene; plan > slide > figure > bullets",
     "VIDEO_RULES, _script_rules", "wrong_picture, off_topic, video_script.prefer_slides, lesson_plans.follow"),
    ("numbers", "code-computed numbers win, even over a slide (point out the slide's kindly)",
     "VIDEO_RULES, _script_rules, BEATS_PROMPT", "video_beats.on_slide_only, check_video (spoken numbers)"),
    ("key facts", "the plan's key facts are said", "VIDEO_RULES, course_facts.facts_text",
     "_key_fact_problems, lesson_plans.problems (must_say)"),
    ("never say", "a lesson plan's never_say phrases are never said", "lesson_plans.scene_prompt",
     "lesson_plans.problems"),
    ("why", "at most one 'why it matters' sentence per idea", "VIDEO_RULES", "padding (WHY_PER_IDEA)"),
    ("analogies", "no analogy unless the slide makes it", "VIDEO_RULES", "padding_reason, analogy_on_slide"),
    ("consequences", "no generic doom ('routers would crash')", "VIDEO_RULES", "padding_reason (CONSEQUENCE)"),
    ("basic words", "packet, protocol, router... are never defined (unless the video is about them)",
     "VIDEO_RULES", "padding_reason, defines_basic"),
    ("on topic", "every scene is about the topic; prerequisites are a 2-sentence reminder",
     "VIDEO_RULES, _script_rules", "topic_problems, video_script.only_on_topic"),
    ("read numbers", "a highlighted line's numbers and addresses are said", "VIDEO_RULES, BEATS_PROMPT",
     "video_beats.vague_value, video_beats.say_values"),
    ("slide questions", "a question written on a slide is answered", "VIDEO_RULES, BEATS_PROMPT",
     "video_beats.unanswered_questions"),
    ("how it is made", "never 'line 4', 'the box', 'zooming in'", "VIDEO_RULES, BEATS_PROMPT",
     "INTERNAL, internal_talk"),
    ("predict", "the Predict question shows the picture it asks about", "_script_rules", "video_cards (PICTURE_BOX)"),
    ("pause and think", "numbers when the topic calculates; the answer computed in code", "_script_rules",
     "course_facts.think_question, lesson_plans (answer_from)"),
    ("no repeats", "no sentence or idea said twice (the summary aside)", "VIDEO_RULES", "IDEA_MOST, video_script.without_repeats, check_video"),
    ("subject", "no 'It is / This is / These are' with nothing named before", "VIDEO_RULES", "subjectless"),
    ("filler", "no sentence that teaches nothing", "_script_rules", "FILLER, is_filler"),
    ("captions", "a caption is at most 2 lines", "VIDEO_RULES (LONG_SENTENCE)", "video_tools.caption_pieces, check_video"),
    ("zoom", "a zoom never cuts a line of text", "", "video_tools line zoom, check_video (zoom boxes)"),
    ("labels", "message labels at least 16 px at 720p", "", "MESSAGE_LABEL_PX (animation_tools, video_tools)"),
]


def policy_text():
    """The rule index as text (python video_rules.py)."""
    return "\n".join(f"- {name}: {what}\n    told in: {told or '-'}\n    checked by: {check}"
                      for name, what, told, check in RULES)


# ===== 2. THE PROMPT TEXT =====


# A VIDEO spends its time on the topic, so where these rules and BEGINNER disagree, these win. The code checks them too
# (video_beats.padding and video_rules), whatever the topic.
VIDEO_RULES = """VIDEO RULES (they win over the teaching style above wherever the two disagree):
- LENGTH: no time limit for the video or a scene. Take the time the topic needs, and
  spend it on the topic's key facts and its worked example: never on padding.
- KEY FACTS: every key fact of the plan is SAID in words (not just left uncontradicted).
- NUMBERS: a number computed by the app (the FACTS, a figure's steps) wins over
  everything, even a slide. When a slide shows another value, say the computed one and
  kindly point out the slide's ("the slide shows 9.7%, but the right value is 0.97%").
- WHY: at most ONE "why it matters" / "without this ..." sentence per idea, never one
  after every fact.
- No analogies or everyday comparisons ("think of it as a phone book", "like an
  envelope"), unless the scene's own lecture slide uses that comparison.
- No generic consequences ("routers would crash", "broadcast storms would slow down every
  computer", "browsing would be impossible"): say what the mechanism does, not doom.
- Never define basic course words the student already knows: packet, protocol, router,
  switch, host, server, client, IP address, header. Define one only when the video is
  about that word.
- STAY ON THE TOPIC: every scene is about the requested topic. What it builds on gets a
  short reminder (at most 2 sentences, inside the first scene that needs it), never a
  scene of its own, and a neighbouring topic (another section of the course) never gets
  a scene.
- PICTURES only when they match the scene's topic; bullets are fine otherwise (there is
  no minimum number of pictures). Prefer, in this order: the lesson plan's picture, a
  matching course slide, a matching figure or animation of the app, then bullets.
- A highlighted line with numbers or addresses is READ ALOUD with them ("Organization 1
  gets 200.23.18.0/23"), never "this block". A question written on a slide ("Why 3
  bits??") is answered.
- Never mention how the video is made: no line numbers, boxes or zoom ("line 4", "the
  box", "zooming in").
- Never say the same sentence or idea twice (only the summary repeats). Never start a
  sentence with "It is", "This is" or "These are" unless it points at something named
  in the sentence just before.
- Short sentences: each caption fits in 2 lines.
"""


def _script_rules(topic, detail=None, words=None):
    """The rules of a video script (also used when the student changes a plan).
    words: (fewest, most) words of a scene's narration, when not the detail level's; only
    the fewest is used (no length limit: VIDEO_RULES)."""
    import course_facts
    import video_tools
    slides = video_tools._slides_text(video_tools.course_slides(topic), topic)
    low = (words or video_beats.DETAILS[video_beats.detail_level(detail)]["words"])[0]
    size = f"at least {low} words, and as long as it needs to explain everything"
    import teaching_style
    return f"""{teaching_style.BEGINNER}
{VIDEO_RULES}
Rules (the teaching style and the video rules above come first):
- THE VIEWER KNOWS NOTHING about this subject. Teach like a patient teacher who could
  turn a complete beginner into an engineer:
  * never use a NEW term, symbol or letter of this topic before saying what it means
    (say what "GF", "mod", "gcd", "window" mean the first time they appear); the basic
    course words (packet, protocol, router, switch, host, IP address, header) need no
    explanation
  * say WHY (the problem this solves, once per idea), then HOW it works
  * build up in order: the idea first, then the terms, then the method, then an example
    with numbers, then what the result means
  * say a formula in words, with what each letter stands for
  * after a calculation, say what the answer MEANS ("so the inverse of 550 is 355,
    because 550 times 355 leaves remainder 1")
- The first scene is a short introduction: ONE opening question that says WHY the topic
  matters (the real problem it solves), then ONE sentence for each of its 2 or 3 bullets
  that explains that bullet in everyday words (a "What is X" scene explains every term
  its bullets use: "a proxy is a server to your browser and a client to the origin
  server"). Its bullets say something real, never "Overview" or "Let's begin". That
  opening question is the only one of the video: no other scene opens with a question
  like it ("Have you ever wondered..."), and no scene repeats another scene's sentences.
- STAY ON THE TOPIC: every scene is about "{topic}" itself; what it builds on is a
  REMINDER of at most 2 sentences (before subnetting: "an IP address is 32 bits, 4
  octets of 8 bits"), never a scene (no DHCP scene in a subnetting video, no
  encapsulation or ICANN scene in a DNS video).
- PACE FOR A BEGINNER: one small step per sentence. Binary is worked one octet at a
  time, saying which place values add up; a calculation is said one operation at a
  time with its numbers; after a result, say what it means before moving on.
- The last scene is a short summary: ONE sentence for each bullet, then ONE closing
  sentence (about 20 to 25 seconds); never a sentence said before.
- No filler: every sentence teaches something. Never "this is the backbone of the
  internet", "it plays a crucial role", "let's dive in", "isn't that amazing".
- Each scene teaches its OWN topic: never two scenes about the same thing.
- Every bullet is TAUGHT in the narration, in at least 2 sentences (what it is and
  how it works, with an example): a bullet said only in passing is a broken promise.
  Show only the bullets the narration really teaches.
- A picture with named parts (a header's fields) is explained WHOLE: one short
  sentence for every part it shows, none left out (such a scene may be longer).
- Each scene has: a title (at most 6 words), 2 to 4 bullet points (at most 8 words
  each, each a complete phrase that reads well alone: never drop the words that make
  it make sense), and a narration of {size}.
- Write numbers in digits (1970, 0.37), never in words.
- Facts students often get wrong (say them exactly so): queueing delay grows large as the
  traffic intensity La/R APPROACHES 1 (not only above 1; above 1 it grows without limit);
  sequence numbers are added in rdt2.1 (rdt2.0 has none); GF(2^8) has 256 elements and
  each fits in 8 bits; in Euclid's algorithm the smaller number goes into the bigger one
  ("550 goes into 1759 3 times", never the reverse). In the web caching example a faster
  access link DOES cut the delay (from minutes to about 2 seconds), it is only expensive.
  Never write two sentences that contradict each other.
- Every number the narration says must be one the scene's picture or slide shows, or
  one of the FACTS below (the same value, or it rounded: 97.4% as 97 percent): never
  work out a new number yourself. When a slide and a FACT disagree, the FACT wins: say
  it, and kindly point out the slide's value.{course_facts.facts_text(topic)}
- Explain, do not just mention: say what is on screen and what is being done, step
  by step, with the numbers, so a student who has never seen it can follow. A
  bullet point is a claim to explain (what it means, why it is true), not a line to
  read aloud.
- Every picture must show what its scene is about: the scene's title and narration
  describe the picture's own example (never a figure of another topic as decoration).
- Write the narration the way a warm, enthusiastic teacher talks to a class, not
  the way a textbook is written:
  * short sentences, mostly under 15 words
  * use contractions (it's, we'll, that's) and talk to the student ("you", "let's")
  * once in a while ask a question and then answer it
  * vary how sentences start; never start two sentences the same way
  * use commas and full stops to create natural pauses
- Do not just read the bullets aloud; explain them.
- Never tell the student how to read the picture ("each arrow is one message", "the
  parties are the columns", "time goes down", "read it from top to bottom"): use the
  time to explain what each step does and why.
- No markdown, no symbols, no emojis, no bullet characters, no brackets.
- Spell out an acronym the first time it appears, for example "Transmission
  Control Protocol, or TCP".
- Say each idea once (only the summary says them again), and
  never end with grand filler ("you now understand how IP organizes communication across
  the entire globe"): end on the last real fact or what the result means.
- A sentence about a figure ("3 routers connect 6 subnets") belongs to the scene that
  shows that figure.
- predict_question: when a scene works out a result with numbers (a worked example),
  one short question (at most 15 words) that asks the student to GUESS that result
  first ("Will the cache be faster or slower than the 154 Mbps link?"); it is asked just
  before that scene, with a countdown, and that scene's picture or slide is shown next to
  it: it may ask about that picture, never about one from another scene; a scene
  without a picture gets a question that makes sense on its own (with the numbers it
  needs). predict_answer: the result in one short sentence
  with its numbers. predict_before: that scene's number (from 1). Without a worked
  example: "", "" and 0.
- think_question: one short question (at most 15 words) about the video's main idea,
  that the student can answer after watching it; it is asked at the end (the video
  shows a countdown itself: never write one). think_answer: its answer, in one or two
  short sentences (at most 30 words), with the same rules as the narration.

Pictures: a scene gets a picture only when the picture shows exactly what the scene is
about; otherwise bullets (no scene needs a picture). Prefer, in this order: a matching
lecture slide ("course_slide"), then a matching figure or animation below, then bullets.
Prefer an ANIMATION when movement is the point (use at most two animations per video).
Use a DIFFERENT picture in each scene: never the same type and kind twice in one video.
For a scene with a picture, the narration must refer to it ("look at...", "watch
how..."), and any numbers in the narration must be the ones of that picture's inputs.
Call the picture what it is (the figure, the diagram, the table, the chart); the
student never hears the word "explainer".
Every number the student or the scene gives goes into the picture's inputs: never leave
explainer_inputs [] when the scene has its own numbers (the slides' example would be
drawn instead). GF(2^n) values are hexadecimal: write {{57}} as "0x57" (never "57").
The picture must fit the scene's subject:
- an inverse in GF(2^8) or AES: gf2n_inverse (never an integer inverse modulo 256)
- a multiplication in GF(2^8): gf2n_multiply with the given a and b
- polynomial arithmetic: gf2n_multiply (or polynomial addition with XOR), never the
  integer gcd table
- RSA encryption: modular_power with [m, e, n]; RSA decryption: modular_power with
  [c, d, n] and the exact d (for example 27, binary 11011); never gcd for either. Never
  shorten the exponent; if you ever do, say so in the narration.
- ARP: an anim_message_exchange: the host broadcasts an ARP request to
  FF-FF-FF-FF-FF-FF ("who has this IP address?") and the owner answers with a unicast
  ARP reply; never the IP address picture.
- a flowchart's narration explains the algorithm's own steps and decisions, never what
  the shapes mean ("diamonds show a decision", "the oval ends the flow").
Fill ONLY the fields of the type you choose; leave all other fields empty
([] or "" or 0).
- "explainer" (still picture) or "anim_explainer" (built step by step): the figures
  of the lecture slides, with every number calculated for you. explainer_kind is
  one of the kinds below; explainer_inputs are its inputs as text, or [] for the
  slides' own example. This is the BEST choice whenever a kind matches the topic,
  and the ONLY choice for calculations, algorithms with numbers and ciphers: never
  draw a calculation or a cipher as a "sequence" of messages. Choose inputs that fit
  the scene: [] shows the slides' own example, which may be about something else (a
  scene about the prime field GF(p) needs a prime modulus, not the default 26).
{visual_kit.kinds_text()}
- "flowchart": the steps of an algorithm or the parts of a system as boxes and
  arrows (for example the Miller-Rabin TEST, the symmetric cipher model, a Feistel
  round). topology_dot is complete Graphviz DOT code: a digraph with at most 9 nodes,
  for example: digraph {{ rankdir=TB; node [shape=box]; A [label="n - 1 = 2^k q"]; B
  [label="a^q mod n = 1?" shape=diamond]; A -> B; }}
- "sequence" (still picture) or "anim_message_exchange" (arrows appear one by one):
  ONLY a real message exchange between parties, such as a handshake, DNS lookup or
  HTTP request. Every request or query gets its REPLY arrow too (a DNS query is
  answered; a forwarded query is answered back along the same path).
  sequence_participants lists the parties from left to right, for example
  ["Client", "Server"]. sequence_messages lists at most 8 steps in time order, each
  written exactly as 'Sender -> Receiver: short label', for example
  'Client -> Server: SYN (seq=x)'. Names must come from sequence_participants.
- "packet_header": a protocol header (TCP, UDP or IP). header_fields lists the
  fields in order, each written as 'Field name:bits', for example 'Source port:16'.
  Use the real field sizes.
- "topology": a network layout. topology_dot is complete Graphviz DOT code with at
  most 8 nodes, for example: graph {{ rankdir=LR; PC1 -- Switch; Switch -- Router; }}
- "anim_packet_flow": packets travelling through routers with store-and-forward.
  flow_nodes lists the devices from source to destination, for example
  ["Source", "Router 1", "Router 2", "Destination"] (2 to 6). flow_packets is 1 to 6.
- "anim_sliding_window": a sliding window protocol. window_total is 3 to 12 and
  window_size is 1 to 6.
- "anim_dijkstra": Dijkstra's shortest path algorithm. graph_edges lists the links,
  each written as 'A-B:cost' (at most 8 nodes), and graph_source is the start node.
{slides}
- "none": no picture (bullets are shown)."""


FULL_RULES = """
FULL DETAILS (the student chose it: everything, with no limits of any kind, even if the video
lasts an hour or more):
- Cover EVERY sub-topic, definition, formula, rule and example of the course excerpts
  about this topic, each in its own scene, in a sensible teaching order.
- Then the extras: at least TWO worked examples with numbers (the course's own and a
  new one), common mistakes and misconceptions, where it is used in real networks,
  how it compares with the alternatives, and its history when the course gives it.
- Never shorten, group or skip anything to save time: as many scenes as it needs.
"""


BEATS_PROMPT = """You wrote this educational video script about "{topic}". Now write the
narration again as BEATS, so that what is on screen follows the voice: every beat is
ONE spoken sentence. The picture of a scene is built step by step, and each step WAITS
on screen until its sentences have been said, so the student never sees a step that
is not explained.

For each scene below you get its STEPS (what appears on screen, in order, numbered
from 0, with every number already calculated) and its ANCHORS (the parts of the
picture that can be pointed at).
- Explain EVERY step, in step order: {per_step}. The first sentence of a step has
  "step" set to that step's number; its other sentences have "step": -1 (they keep
  the same step on screen). Never skip a step and never explain two steps in one
  sentence (a step that already joins several, "a; b", is said in one go). Never
  read the step numbers aloud ("Step 0 shows..."): say what appears.
- THE VIEWER KNOWS NOTHING about this subject: teach like a patient teacher who could
  turn a complete beginner into an engineer. Never use a word, symbol or letter before
  saying what it means (the basic course words, such as packet, router or IP address,
  need no explanation). Say WHY once (the problem being solved, why each operation is
  done) and HOW (the operation, with its numbers). No analogies or everyday comparisons
  unless the scene's own lecture slide makes one.
- A scene with a LESSON is taught BEFORE step 0, in sentences with "step": -1: {teach}.
  The last step (the result) says the result AND why the method gives the right
  answer (its WHY IT WORKS line), so the student understands, not just sees.
- Every step says what the numbers MEAN. Never read a row as a list of "name equals
  value" pairs ("i equals 0, r equals 550, x equals 0"): say "550 goes into 1759 3
  times with 109 left over", and why.
- A scene has at most {max_beats} sentences (and at most {teach_max} of them before step 0).
- Every sentence has at most {long} words (the caption shows two lines): one idea per
  sentence; split a longer one in two.{first_second}
- Never tell the student how to read the picture ("each arrow is one message", "the
  parties are the columns", "time goes down", "read it from top to bottom", "each row
  is one fragment"): use that time to say what each step DOES and why.
- A scene without steps gets {no_steps} sentences, all with "step": -1, that walk
  through the picture part by part (point at its ANCHORS one after the other).
- Use the numbers of the steps exactly; never invent other numbers.
- Write every number in digits, as in the steps (1970, 1066, 109, 0.37, 2^8), never in
  words ("nineteen seventy", "one oh nine"): the captions show them and the voice
  reads digits correctly.
- A scene with FACTS shows a calculated figure: walk the student through it with
  those numbers (what goes in, the formula, the result), never vaguely ("maths helps").
- Call a picture what its PICTURE line says it is (the table, the timing diagram, the
  chart...); never say "explainer", and never call it a table unless it is one.
- Same voice as before: a warm teacher, short sentences, contractions, talk to the
  student. Each sentence ends with . ! or ? and has no other full stop inside.
- "mood" is one of: {moods}. Use "happy" to welcome, "thinking" for a question,
  "surprised" for something unexpected, "nervous" for a common mistake, "proud" for
  a result or the summary, otherwise "calm".
- "point_at" is one of the scene's ANCHORS when the sentence talks about that part
  ("look here, at the sequence number"), else "". "row" is the table row highlighted
  in that step: point at it while telling that step. At most one pointer per sentence,
  and at most one pointer every two sentences.
- A scene with PICTURE PARTS: describe only those boxes, arrows and labels, in the
  direction it reads; never a shape (a diamond, a circle) or a direction (the top, the
  left) that the picture does not have.
- Teach the subject, never the slide: never say "bullet", "point", "the second bullet
  appears", "on screen" or "this shows"; say the idea itself ("Some applications need
  every byte to arrive, others prefer speed"). Never say the same point twice.
- A header scene says what each field is FOR (its LESSON), not only its size.
- A scene without steps that has a LESSON explains each part WHILE pointing at it (one
  pass through the picture), never once in words and then again while pointing.
- Never invent a reason. When a step has no why of its own, say what it means for the
  whole (a loss is not "to test recovery"; it just happens on a real network).
- A protocol run (Go-Back-N, Selective Repeat...) first says the example's setup (its
  window, its packets, which one is lost), then follows it, then says what the result
  means.
- Point only at what is on screen: a bullet appears with its step, so a sentence that
  points at "bullet 2" IS the sentence of step 1. A bullet slide shows its first bullet
  by its second sentence: never talk over an empty slide.
- "board" is always "" (the picture is on screen from the first second).
- "on_word" is the word of the sentence at which the pointer appears (for example
  "here", "this", "look"), or "".
- "effect" is how the step or the pointed part is shown, or "": entrance
  {entrance}; emphasis {emphasis}; exit {exit}; "motion_path" (a packet moves to the
  pointed part); pointer styles {pointers}. Leave it "" most of the time.
- Never say how the video is made: no "line 4", "row 9", "the box", "zooming in".
- A sentence that points at a part with numbers or addresses SAYS them ("Organization 1
  gets 200.23.18.0/23"): never only "this block", "this address" or "this one".
- A question or call-out written on a slide ("Why 3 bits??", "how many?") is pointed at
  and ANSWERED in that sentence or the next, with its reason and numbers.
- Words a child of about 12 understands: short sentences, everyday words, every NEW term
  explained plainly the first time.
- Pace for a beginner: binary ONE octet per sentence, saying the place values that add up
  ("200 is 128 plus 64 plus 8, so 11001000"); a calculation one operation per sentence.
- A scene that works out a result with numbers ENDS with one sentence that says what the
  result means, starting with "So" ("So the cache is faster than the 154 Mbps link, and
  much cheaper.").
- No markdown, symbols, emojis or brackets in the sentences.

THE SCENES:
{scenes}

Answer with every scene, by its number."""


# ===== 3. THE NUMBERS: PACING, SIZES, SCENES AND SLIDES =====

TERM_WORDS = 22            # words of one term's explanation at most


MUST_COVER_SCENES = 12    # scenes a video may grow to so that every must-cover sub-topic has its scene


REMIND_MOST = 2           # sentences of a reminder of what a topic builds on (never a scene of its own)


SLIDE_WINS = 7.0           # a slide that shows at least this much of a scene replaces its new drawing


ELSEWHERE_FITS = 4.0      # a slide from outside the topic's section is used only when it fits its scene this well


ELSEWHERE_MOST = 1        # and at most this many times in a video


LABEL_PX_GOOD = 18         # a drawn picture's labels are at least this tall at 720p when they can be


LABEL_PX_LEAST = 14        # a picture whose labels would be smaller is not used


POINTERS_PER_SCENE = 2     # arrows (and circles) in one scene, at most


MESSAGE_LABEL_PX = 16      # a message exchange's labels at least this tall at 720p (readable on a phone)
ANIM_CARD_SCALE = 0.6      # an animation's 1280x720 frame is shown at about this scale in the picture card
CAPTION_LINES = 2          # a caption takes at most 2 lines of the caption strip (LONG_SENTENCE words)


# ===== 4. THE PHRASE RULES AND PADDING =====

PAUSE_BINARY = 1.6         # seconds after a sentence that shows bits


PAUSE_MATH = 1.1           # after a calculation


PAUSE_MEANING = 0.9        # after the "So ..." sentence that says what a result means


PAUSE_TERM = 0.8           # after a sentence that defines a term


PAUSE_THINK = 1.2          # after a question, so the student can think


MAX_BEATS = 8              # sentences in one scene (Quick; see DETAILS)


# How much a video explains (Settings > Videos > Detail, or the plan card). Every step of
# a picture gets its own sentences, and the picture waits on that step until they are
# said; the levels differ in how many steps a picture is cut into and how much is said
# about each one.
#   max_steps  steps of one picture (longer ones are grouped: "letters 4 to 8")
#   max_beats  sentences in one scene
#   per_step   what is said about each step (for the prompt)
#   no_steps   sentences of a scene that has no steps
#   words      the script's narration per scene (video_rules)
DETAILS = {
    "quick": dict(label="Quick", max_steps=6, max_beats=10, no_steps="3 to 5", words=(35, 60), teach_max=2,
                  per_step="ONE short sentence per step (at most 15 words): its key fact and what it means; "
                           "the picture shows the rest, so never read a whole row aloud",
                  teach="ONE or TWO sentences: what the main term means, and why it matters"),
    "normal": dict(label="Normal", max_steps=8, max_beats=26, no_steps="4 to 7", words=(45, 110), teach_max=6,
                   per_step="ONE OR TWO sentences per step: the operation with its numbers, and what it means",
                   teach="the WHY in one sentence, every TERM in a few everyday words, and the FORMULA said in "
                         "words"),
    "detailed": dict(label="Detailed", max_steps=12, max_beats=40, no_steps="6 to 10", words=(60, 160),
                     teach_max=10,
                     per_step="TWO OR THREE sentences per step, like a teacher at the board: (1) what happens "
                              "now, in the subject's words (which packet, row, letter or bit), (2) the "
                              "operation done in this step, said with its numbers and their meaning (for example "
                              "\"1066 goes into 1970 once, with 904 left over\"), (3) WHY it is done or what it "
                              "tells us",
                     teach="the WHY (the problem it solves), then every TERM in everyday words, the FORMULA with "
                           "what each letter stands for: one idea per sentence"),
    # everything and extras, never cut: no word limit, no step grouping, up to 30 scenes (an hour is fine)
    "full": dict(label="Full details", max_steps=10 ** 6, max_beats=10 ** 6, no_steps="10 or more",
                 words=(160, None), teach_max=10 ** 6,
                 per_step="THREE TO FIVE sentences per step, like a teacher at the board with all the time in the "
                          "world: (1) what happens now, in the subject's words, (2) the operation with ALL its "
                          "numbers and their meaning, (3) WHY it is done, (4) a common mistake, (5) how it "
                          "connects to the steps before",
                 teach="the WHY (the problem it solves and its history), then every TERM in everyday words, the "
                       "FORMULA with what each letter stands for, and where it is used in real networks: one idea "
                       "per sentence"),
}


DEFAULT_DETAIL = "detailed"


NARRATED_STEPS = 3     # a long run of steps (letters, bits, table rows): only the first 3 are told, the rest are


                       # shown quickly without words (FAST_STEP seconds each, captions only), then the result
FAST_LEAST = 2         # ...when at least this many steps would be shown quickly (else every step is told)


# words about how the video is made, never said: "in line 4", "row 9", "the box", "zooming in"
INTERNAL = re.compile(r"\b(?:lines?|rows?)\s+\d+\b|\b(?:this|that|the next|each|the top|the first|the last) line\b|"
                      r"\bzoom(?:s|ed|ing)?\s+(?:in|out|into|on)\b|\bzooming\b|\b(?:the|a|this) zoom\b|"
                      r"\b(?:highlight(?:ed)?|orange|red|this|that|"
                      r"the)\s+box(?:es)?\b|\bboxed\b|\bhighlighted\b", re.I)


MEANING = re.compile(r"^\s*(?:so|this means|that means|which means|in other words|the (?:take-?away|lesson|result) is|"
                     r"bottom line|in short)\b", re.I)


def internal_talk(sentence):
    """The words of a sentence about how the video is made ("line 4", "the box"), or ""."""
    m = INTERNAL.search(sentence)
    return m.group(0) if m else ""


PART_WORDS = 9            # words to explain one part of a picture (a header field: what it is for)


BULLET_WORDS = 25         # words to teach one bullet (what it is and how it works)


STEP_WORDS = 20           # words to say one step of a worked example with its numbers (never squeezed out)


QUESTION_WORDS = 35       # words to answer a question written on a slide ("Why 3 bits??"), with its reason


TAUGHT_SENTENCES = 2      # sentences about a bullet that teach it (one passing mention does not)


TAUGHT_AT = {"quick": 1, "normal": 2, "detailed": 2, "full": 3}    # by detail level: Quick says one sentence a step



LONG_SENTENCE = 20     # words in one sentence at most: its caption fits on two lines


FIRST_SECOND = """
- A picture built step by step is on screen, empty, from the first second: say at most
  ONE short sentence before step 0 (what the scene is about), then start the steps; teach
  the terms inside the steps."""


# at least this many sentences per step (on average), when strict (a message exchange: one an arrow)
MIN_PER_STEP = {"quick": 0.0, "normal": 1.2, "detailed": 1.7, "full": 2.5}


MESSAGES = ("sequence", "anim_message_exchange")


MANY_ARROWS = 5            # a message exchange with this many arrows says ONE sentence an arrow


def one_an_arrow(scene):
    """True for a long message exchange (the DNS query from the host to the root, the TLD
    and the authoritative server and back): one sentence per arrow, whatever the topic."""
    return scene.diagram_type in MESSAGES and len(scene.sequence_messages) >= MANY_ARROWS


_STEP_TALK = re.compile(r"\bsteps?\s+\d+\b", re.I)    # "Step 0 shows...", "now step 0 appears"


_PAIR = r"[\w'()^]{1,14} (?:equals|=|is) -?[\w.^]+"


_SEP = r"(?:,\s*(?:and\s+)?|\s+and\s+)"


_DUMP = re.compile(rf"\b{_PAIR}(?:{_SEP}{_PAIR}){{2,}}(?![\w ]*(?:minus|plus|times|divided))", re.I)  # "i equals 0, r equals 550, x equals 0"


TEACH_FIRST = {"quick": 0, "normal": 2, "detailed": 3, "full": 5}   # sentences before step 0 when there is a lesson


# Sentences that sound like teaching but say nothing a student can use
FILLER = re.compile(
    r"\b(?:the )?backbone of (?:the )?(?:internet|modern|network|communication|everything)|"
    r"\b(?:plays?|playing) (?:a |an )?(?:crucial|vital|key|important|huge|big|central|pivotal|essential) role\b|"
    r"\b(?:is|are) (?:absolutely |really |super |so )?(?:crucial|essential|vital|fundamental|important) (?:to|for) "
    r"(?:the )?(?:internet|modern|today|everything|how the internet|our)\b|"
    r"\blet(?:'?s| us) (?:dive|jump|get started|begin|explore|take a (?:closer )?look)\b(?! at)|"
    r"\blet(?:'?s| us) (?:see|find out|look at) what (?:we(?:'ll| will)?|you(?:'ll| will)?) (?:learn|cover|see)\b|"
    r"^\s*(?:now,? )?let(?:'?s| us) (?:look at|examine|check|go through) (?:the|this|each) (?:picture|diagram|figure|"
    r"table|chart|part)s?(?: of (?:the|this) (?:picture|diagram|figure|table))?(?: to see how it works| row by row| "
    r"one by one)?\s*[.!]?$|"
    r"\b(?:are you|get) ready\b|\bbuckle up\b|\bin today'?s (?:digital |connected |modern )?world\b|"
    r"\bisn'?t (?:that|it) (?:amazing|cool|fascinating|neat|incredible)\b|\bpretty (?:amazing|cool|neat)\b|"
    r"\bthe magic (?:of|behind|happens)\b|\bstay tuned\b|\bwithout (?:it|them|this), the internet would\b|"
    r"\b(?:let'?s|we'?ll) (?:wrap up|recap) (?:what we'?ve|everything)\b(?=[^.!?]*[.!?]?$)|"
    r"\byou(?:'ve| have)? now (?:understand|know|see|learned|mastered)\b|\bnow you (?:understand|know)\b|"
    r"\bacross the (?:entire |whole )?(?:globe|world|planet)\b|\b(?:the )?(?:entire|whole) "
    r"(?:globe|planet)\b|\bin today's (?:\w+ )?world\b|\bthe digital age\b|\bbackbone of (?:the )?"
    r"(?:modern )?(?:internet|communication|the web)|\bmagic of\b|\bpower of (?:the )?internet\b|"
    r"\bseamless(?:ly)?\b|\bincredible journey\b|\bfascinating world\b",
    re.I)


# A sentence that tells how to read the picture ("each arrow is one message", "the
# parties are the columns", "time goes down") instead of what happens in it
_DRAWN = r"(?:arrows?|columns?|rows?|boxe?s?|circles?|lines?|colou?rs?|bands?|lanes?|bars?|cells?|dots?|shapes?)"


READING = re.compile(
    rf"\b(?:each|every) {_DRAWN}\b(?: (?:of|in|on) (?:the|this) (?:picture|diagram|figure|table|chart|drawing))?"
    rf" (?:is|are|stands? for|represents?|means?) (?:one|a|an)\b|"
    rf"\b(?:the )?(?:parties|participants|devices|hosts|senders?|receivers?) are (?:the )?{_DRAWN}\b|"
    r"\btime (?:goes|runs|flows|moves|passes|increases) (?:down|downwards?|from (?:the )?top|to the right|left to right)\b|"
    r"\bread (?:the |this |each |it |them )?(?:arrows?|picture|diagram|figure|table|chart|rows?|columns?)?\s*"
    r"(?:from )?(?:the )?(?:top to (?:the )?bottom|left to right|bottom to top)\b|"
    # what a flowchart's shapes mean, the same in every flowchart: "diamonds show a decision", "the oval ends the flow"
    r"\b(?:diamonds?|ovals?|rectangles?|rounded boxes|boxe?s?|parallelograms?|ellipses?)\b[^.!?]{0,30}?\b(?:shows?|marks?|"
    r"means?|stands? for|represents?|is|are|ends?|starts?|begins?|holds?|contains?|asks?)\b[^.!?]{0,20}?\b(?:an? )?"
    r"(?:decisions?|questions?|choices?|yes.or.no|steps?|actions?|something done|start|end|the flow|process(?:es)?|"
    r"inputs?|outputs?)\b|"
    r"\barrows? (?:show|shows|give|gives|mark|marks|point|points) (?:the )?(?:flow|direction|order|next step)\b",
    re.I)


def is_reading(sentence):
    """A sentence about how to read the picture, not about the subject."""
    return bool(READING.search(sentence))


def is_filler(sentence):
    """A sentence that only sounds important ("this is the backbone of the internet")
    and says nothing a student can use: no number, no term, nothing to learn."""
    if not FILLER.search(sentence):
        return False
    rest = FILLER.sub(" ", sentence)
    return len(re.findall(r"[a-z]{4,}", rest.lower())) < 6 and not re.search(r"\d", rest)


# "why it matters" sentences: at most ONE a scene
WHY_MATTERS = re.compile(
    r"\bwithout (?:this|that|it|them|these|those|such|a|an|the|\w+ing)\b[^.!?]{0,90}?\b(?:would|could|can'?t|cannot|"
    r"won'?t|wouldn'?t|might|will|has no|have no)\b|"
    r"\b(?:this|that|it|which) (?:is|'s|was) (?:exactly |precisely )?(?:why|what makes|the reason)\b|"
    r"\b(?:this|that|it|which) (?:really |truly )?matters\b|\bwhy (?:this|it|that|they) matters?\b|"
    r"\b(?:this|that|it|which) (?:is|'s) (?:so |very |really |super |extremely )?(?:important|essential|crucial|vital|"
    r"useful|helpful|key)\b|"
    r"\b(?:is|are) (?:so |very |really )?(?:important|essential|crucial|vital) (?:because|since|so)\b|"
    r"^\s*otherwise\b",
    re.I)


# analogies: none unless the scene's own slide uses one
ANALOGY = re.compile(
    r"\bthink of (?:it|this|that|them|these|\w+(?: \w+)?) (?:as|like)\b|"
    r"\b(?:is|are|acts?|works?|behaves?|functions?|serves?|looks?) (?:just |much |a bit |kind of |sort of |exactly )?"
    r"(?:like|as) (?:a|an|your|our|giving|sending|having|writing|adding|putting|\w+ing)\b(?! (?:result|example|"
    r"rule|whole)\b)|"
    r"\b(?:it|that|this)'?s (?:just |a bit |kind of )?like\b|\bjust (?:as|like) (?:a|an|you|your|when)\b|"
    r"^\s*imagine\b|\bsimilar to (?:a|an|your|how you)\b|"
    r"\bphone ?books?\b|\baddress books?\b|\bpost offices?\b|\bpostm[ae]n\b|\bmail ?m[ae]n\b|\blibrarians?\b|"
    r"\bcontact (?:name|list)\b|\benvelopes?'?s?\b|\bhome address\b|\bstreet address\b|\bflat number\b|"
    r"\bapartment number\b|\bin (?:everyday|real) life\b",
    re.I)


# generic consequences: doom instead of the mechanism
CONSEQUENCE = re.compile(
    r"\b(?:would|will|could|might)(?: \w+){0,2} (?:crash|collapse|break down|grind to a halt|stop working|fall "
    r"apart|be (?:impossible|chaos|chaotic|a mess|lost)|melt down|slow down (?:every|all|the whole|the entire))\b|"
    r"\bwould break (?:how|the (?:internet|web|network)|everything)\b|"
    r"\b(?:chaos|catastroph\w*|disasters?)\b|\bbroadcast storms?\b[^.!?]*\b(?:would|will|could)\b|"
    r"\b(?:browsing|surfing|the internet|the web|communication|everything|nothing) would (?:be impossible|stop|"
    r"break|work|fail)\b|\bimpossible to (?:browse|surf|use the (?:internet|web)|find (?:any )?websites?)\b|"
    r"\bno (?:one|website) could (?:ever )?(?:browse|connect|be found)\b",
    re.I)


# basic course words: never defined, unless the video is about that word
BASIC_TERMS = ("packet", "protocol", "router", "switch", "host", "server", "client", "IP address", "header")


_DEFINED_AS = (r"(?:device|program|computer|machine|box|piece|unit|number|label|rule|set|chunk|bundle|container|"
               r"address|part|name|thing|system|software|application|app|phone|laptop|message|bit|block|line)s?")


def _plural(term):
    return re.escape(term) + r"(?:s|es)?"


# words before a basic word that keep it the basic word ("a local switch", "an IP packet"); any other
# word makes a term of its own ("a DNS server", "the root server", "an edge router")
_PLAIN_BEFORE = {"a", "an", "the", "every", "each", "your", "any", "this", "that", "these", "those", "our", "my",
                 "is", "are", "as", "or", "and", "what", "so", "ip", "data", "network", "local", "small", "simple",
                 "home", "digital", "nearby", "ordinary", "normal", "regular", "single", "tiny", "big", "first",
                 "hop", "computer", "internet", "physical", "basic", "client", "end"}


def defines_basic(sentence, about=""):
    """The basic course word (BASIC_TERMS) a sentence defines ("A router is a device that...",
    "devices called routers", "a host, which is any device..."), or "": never when the
    video is about that word (`about`: the topic, and its key facts' topic pattern), and
    never a term of its own built on it ("a DNS server is...", "an edge router is...")."""
    for term in BASIC_TERMS:
        if _about(term, about):
            continue
        for m in re.finditer(rf"\b{_plural(term)}\b", sentence, re.I):
            before, after = sentence[:m.start()], sentence[m.end():]
            if re.search(r"\b(?:called|known as|named)\s+(?:a |an |the )?$", before, re.I):
                return term
            prev = re.findall(r"[A-Za-z']+", before)[-1:]
            if prev and prev[0].lower() not in _PLAIN_BEFORE:
                continue                              # "DNS server", "edge router": a term of its own
            if re.match(rf"\s*(?:is|are) (?:[\w-]+ ){{1,4}}?{_DEFINED_AS}\b|\s*(?:is|are) what\b|"
                        rf"\s*(?:means?|refers? to|stands? for)\b|"
                        rf"\s*,?\s*(?:which|that|who) (?:is|are) (?:a|an|any|just|simply|basically)\b|"
                        rf"\s*,\s*(?:a|an|the) (?:\w+ ){{0,3}}{_DEFINED_AS} (?:that|which|who)\b", after, re.I):
                return term
    return ""


def _about(term, about):
    """True when the video is about this word: the topic names it, or the topic's key
    facts pattern matches it (an "IP addressing" or subnetting video is about IP addresses)."""
    text, pattern = (about if isinstance(about, tuple) else (about, ""))
    if re.search(rf"\b{_plural(term)}\b", str(text or ""), re.I):
        return True
    try:
        return bool(pattern) and bool(re.search(pattern, term, re.I))
    except re.error:
        return False


def video_about(topic):
    """(topic, its key facts' topic pattern) for defines_basic and padding."""
    import course_facts
    entry = course_facts.key_facts(topic) or {}
    return str(topic or ""), str(entry.get("topic") or "")


def is_why(sentence):
    return bool(WHY_MATTERS.search(sentence))


def is_analogy(sentence):
    return bool(ANALOGY.search(sentence))


def analogy_on_slide(scene, sentence):
    """True when the scene's own lecture slide makes the comparison the sentence makes
    (its comparison words are on the slide), so the narration may use it."""
    if scene is None or getattr(scene, "diagram_type", "") != "course_slide":
        return False
    m = ANALOGY.search(sentence)
    try:
        slide = " ".join(line["text"] for line in video_beats.slide_text_lines(scene))
    except Exception:
        return False
    if not m or not slide:
        return False
    compared = set(video_beats._stems(sentence[m.start():])) - set(video_beats._stems(getattr(scene, "title", "")))
    return bool(compared & set(video_beats._stems(slide)))


def padding_reason(sentence, scene=None, about="", why_before=False, key=False):
    """Why a sentence is padding (video_rules.VIDEO_RULES), or "": filler, a generic
    consequence, a definition of a basic course word, an analogy the slide does not make,
    or a second "why it matters" sentence about the same idea (why_before: one was said). key: the
    sentence says a key fact, so its consequence, its "why" or a basic word it names is kept
    (never an analogy)."""
    if is_filler(sentence):
        return "filler: it says nothing to learn"
    if CONSEQUENCE.search(sentence) and not re.search(r"\d", sentence) and not key:
        return "a generic consequence: say what the mechanism does instead"
    term = "" if key else defines_basic(sentence, about)
    if term:
        return f"it defines '{term}', a basic course word the student already knows"
    if is_analogy(sentence) and not analogy_on_slide(scene, sentence):
        return "an analogy the slide does not use: explain the thing itself"
    if why_before and is_why(sentence) and not re.search(r"\d", sentence) and not key:
        return "a second 'why it matters' sentence about the same idea (one an idea at most)"
    return ""


# "It is ...", "This is ...", "These are ..." with nothing named just before for it to
# point at ("This is important because ...", "It is worth noting ..."): say the subject
SUBJECTLESS = re.compile(r"^\s*(?:it(?:'s| is| was)|this(?:'s| is| was)|these are|those are)\b", re.I)
_EMPTY_SUBJECT = re.compile(r"^\s*(?:it|this)(?:'s| is| was)\s+(?:(?:very|really|so|also|especially)\s+)?"
                            r"(?:important|crucial|essential|key|vital|critical|worth|interesting|useful|"
                            r"helpful|good|great|necessary|why|how|what|where|because|the reason|the key|the "
                            r"secret|the magic|the trick|exactly|basically|simply|just)\b", re.I)
_PLURAL = re.compile(r"\b(?!(?:is|was|has|does|this|its|us|as|thus|plus|always|bus|status|process|address|"
                     r"class|less|access|across|unless|yes|chess)\b)[a-z]{3,}s\b|\b\d+\s+\w+", re.I)


def subjectless(sentences):
    """The sentences that start with "It is" / "This is" / "These are" without pointing at
    something named in the sentence just before (the first sentence of a scene, an empty
    "This is important", or "These are" after a sentence that names nothing plural)."""
    out = []
    for k, sentence in enumerate(sentences):
        if not SUBJECTLESS.search(sentence):
            continue
        before = sentences[k - 1] if k else ""
        if not before or _EMPTY_SUBJECT.search(sentence) or before.rstrip().endswith("?") or \
                (re.match(r"\s*(?:these|those) are", sentence, re.I) and not _PLURAL.search(before)):
            out.append(sentence)
    return out


def padding(sentences, scene=None, about="", keep=None):
    """[(index, reason)] of the padding sentences of one scene, in order (keep(sentence):
    True for a sentence that says a key fact: its "why" or consequence counts as teaching,
    but an analogy or a basic word's definition never does). WHY_PER_IDEA: an idea is the
    fact sentences since the last "why" sentence, so a second "why" with no new fact
    between, or one that says an earlier "why" again, is padding."""
    out, why_seen, whys = [], False, []
    for k, sentence in enumerate(sentences):
        key = bool(keep and keep(sentence))
        again = any(video_beats.same_idea(sentence, w) for w in whys) and is_why(sentence)
        reason = padding_reason(sentence, scene, about, why_seen or again, key)
        if reason:
            out.append((k, reason))
        elif is_why(sentence):
            why_seen = True
            whys.append(sentence)
        elif not is_filler(sentence):
            why_seen = False                  # a new fact: a new idea, which may have its own "why"
    return out


def without_padding_text(text, scene=None, about="", keep=None):
    """A narration without its padding sentences (all of it when nothing else is left)."""
    said = video_beats.split_sentences(text)
    drop = {k for k, _ in padding(said, scene, about, keep)}
    kept = [x for k, x in enumerate(said) if k not in drop]
    return " ".join(kept) if kept else text


def without_padding(beats, scene=None, about="", keep=None):
    """The beats without padding. A padding sentence that starts a step hands the step
    to the next sentence when that one belongs to the same step and is not padding; else
    it stays (a step is never left unsaid)."""
    beats = list(beats)
    drop = {k for k, _ in padding([b.sentence for b in beats], scene, about, keep)}
    out = []
    for k, beat in enumerate(beats):
        if k not in drop:
            out.append(beat)
            continue
        nxt = beats[k + 1] if k + 1 < len(beats) else None
        if beat.step >= 0 and nxt is not None and nxt.step < 0 and k + 1 not in drop:
            beats[k + 1] = nxt.model_copy(update={"step": beat.step, "effect": nxt.effect or beat.effect,
                                                  "point_at": nxt.point_at or beat.point_at})
        elif beat.step >= 0:
            out.append(beat)                          # the step's only sentence: kept
    return out or beats


INTRO_SENTENCES = 2


OPENING_QUESTION = re.compile(r"^\s*(?:so,?\s+)?(?:have you ever|ever wondered|did you ever|do you ever|have you noticed|"
                              r"why do some\b|what if\b|imagine\b)", re.I)


IDEA_MOST = 1              # times one idea is said in a video (the summary not counted): no repeats


_EMPTY_POINTER = re.compile(r"^\s*(?:and\s+)?(?:now\s+)?(?:look(?:\s+at)?|see|examine|check|notice|observe|here is|"
                            r"and)\b", re.I)


# talking about the slide instead of the subject ("the second bullet appears", "on screen")
_ORDINAL = r"(?:first|second|third|fourth|fifth|next|last|final)"


_SLIDE_TALK = re.compile(rf"\b(?:{_ORDINAL}\s+(?:bullet|point)s?\b|bullets?\b|bullet points?|on\s+(?:the\s+|your\s+)?"
                         rf"screen|appears on|slide\b)", re.I)


# a value only pointed at ("this block", "this address", "the one shown"): the voice must read the value
_VAGUE = re.compile(r"\b(?:this|that|the)\s+(?:(?:ip|ipv4)\s+)?(ip|address|block|network|subnet|prefix|range|"
                    r"one|value|number|slice)(?:\s+(?:shown|here|highlighted))?\b|\bthe\s+(ip|address|block|"
                    r"network|subnet|prefix|range|one|value|number)\s+shown\b", re.I)


# ===== 5. THE STORYBOARD CHECKS =====


# what each picture type needs (the limits of the drawing tools)
_SEQUENCE = ("sequence", "anim_message_exchange")
_EXPLAINER = ("explainer", "anim_explainer")

# problems that come from the picture (a scene with one of these becomes bullets)
PICTURE = "picture"
WORDS = "words"
MISTAKE = "mistake"
REQUEST = "request"        # a picture the student asked for is missing (nothing to make safe)
TOPIC = "topic"            # a scene about another topic (video_script.only_on_topic leaves it out)

# The words a scene about each picture uses (title or bullets). A figure whose words are
# not there is about something else: "Connecting via DHCP" with the encapsulation figure.
TOPIC_WORDS = {
    "gcd": r"gcd|greatest common|euclid", "extended_euclid": r"extended|euclid|bezout|inverse",
    "modular_inverse": r"inverse|multiplicative|\bmod", "modular_power": r"power|exponent|square|rsa|encrypt|decrypt|mod",
    "miller_rabin": r"miller|rabin|prime|primality", "chinese_remainder": r"chinese|crt|remainder",
    "gf2n_multiply": r"gf|galois|finite field|polynomial|multipl|xtime|aes",
    "gf2n_inverse": r"inverse|gf|galois|finite field", "caesar": r"caesar|shift|substitution|monoalphabetic",
    "vigenere": r"vigen|polyalphabetic|keyword|key ?stream|repeat", "playfair": r"playfair|digraph|5 ?(?:x|by) ?5|pairs? of letters", "rail_fence": r"rail|zig.?zag",
    "row_transposition": r"transposition|column", "vernam": r"vernam|one.time|xor|\botp\b",
    "encapsulation": r"encapsulat|header|stack|layer", "packet_vs_circuit": r"circuit|packet switch",
    "http_response_time": r"http|persistent|response time|pipelin", "stop_and_wait": r"stop.and.wait|utili[sz]|pipelin",
    "end_to_end_delay": r"delay|store.and.forward|transmission|propagation", "go_back_n": r"go.back|\bgbn\b|cumulative|resend|retransmi",
    "selective_repeat": r"selective|individual ack|buffer|retransmi", "tcp_rtt": r"\brtt|round.trip|timeout|estimat",
    "tcp_congestion": r"congestion|cwnd|slow start|reno|tahoe", "internet_checksum": r"checksum|complement|error detect",
    "crc": r"\bcrc|cyclic|generator|modulo.?2|\bxor|remainder|polynomial|error detect|redundan|divi", "longest_prefix_match": r"prefix|forwarding", "ip_fragmentation": r"fragment|\bmtu",
    "forwarding_routing": r"forward|rout|data plane|control plane", "hol_blocking": r"queue|buffer|block|hol\b|drop",
    "switching_fabrics": r"switching fabric|crossbar|memory|\bbus\b|interconnection",
    "packet_scheduling": r"schedul|\bfifo\b|priorit|round.robin|weighted fair|\bwfq\b|queue|drop",
    "ipv6_tunneling": r"ipv6|tunnel", "nat": r"\bnat\b|address translation|private|public", "flow_table":
    r"match|action|sdn|software.defined|generalized forwarding|openflow|flow table",
    "ip_address": r"subnet|address|mask|cidr|prefix", "router_architecture": r"router|switching fabric|input port|output port|queue", "dijkstra_table": r"dijkstra|link.state|shortest|routing",
    "distance_vector": r"distance.vector|bellman|routing|\brip\b",
    "cia_triad": r"\bcia\b|confidential|integrity|availab|security (?:objective|goal)",
    "security_attacks": r"attack|passive|active|eavesdrop|intercept",
    "feistel": r"feistel|\bdes\b|round|block cipher", "stream_cipher": r"stream|keystream|\brc4\b", "switch_learning": r"switch|learning|mac (?:address|table)|forwarding table", "aloha": r"aloha|random access|collision|slot",
}
TYPE_WORDS = {"anim_dijkstra": r"dijkstra|shortest|link.state|routing",
              "anim_sliding_window": r"window|pipelin|go.back|selective|sliding"}


_PRIME_SCENE = re.compile(r"prime (?:finite )?fields?|\bGF ?\(? ?p\b|\bGF of p\b|modulo a prime|mod a prime", re.I)
_UNFIT = "the scene is about a prime field"
_MODULUS = {"modular_inverse": (1, ["11", "26"]), "extended_euclid": (0, ["1759", "550"])}


def unfit_example(scene):
    """A problem when the figure's example does not fit the scene: a scene about a prime
    field (GF(p)) whose inverse is taken modulo a number that is not prime."""
    kind = scene.explainer_kind.strip().lower()
    if scene.diagram_type not in _EXPLAINER or kind not in _MODULUS:
        return None
    if not _PRIME_SCENE.search(" ".join([scene.title, *scene.bullets, scene.narration])):
        return None
    where, default = _MODULUS[kind]
    inputs = list(scene.explainer_inputs) or default
    try:
        n = abs(int(str(inputs[where]).strip()))
        a = abs(int(str(inputs[1 - where]).strip()))
    except (ValueError, IndexError):
        return None
    if kind == "modular_inverse" and a >= n:
        return f"{_UNFIT}: the number ({a}) must be smaller than the modulus ({n}), for example [\"3\", \"7\"]"
    if n < 2 or any(n % d == 0 for d in range(2, int(n ** 0.5) + 1)):
        return (f"{_UNFIT}, but its figure works modulo {n}, which is not prime: give "
                f"explainer_inputs with a prime modulus (for example {'[\"3\", \"7\"]' if where else '[\"7\", \"3\"]'})")
    return None


def off_topic(scene):
    """A problem when the scene's picture is about another topic than the scene, or None."""
    kind = scene.diagram_type
    pattern = TOPIC_WORDS.get(scene.explainer_kind.strip().lower()) if kind in _EXPLAINER else TYPE_WORDS.get(kind)
    if not pattern:
        return None
    text = " ".join([scene.title, *scene.bullets, scene.narration])   # the narration says what is shown too
    if re.search(pattern, text, re.I):
        return None
    shown = scene.explainer_kind if kind in _EXPLAINER else kind
    return (f"the picture ({shown}) is not about this scene's subject ('{scene.title}'): choose the picture "
            "that shows this scene's subject, or make the scene about what the picture shows")


# ---------- the right picture with the right numbers ----------
# A figure drawn with the slides' example (inputs []) or with numbers of its own, while
# the student asked for other numbers, teaches the wrong calculation; a figure of
# another kind (the integer inverse modulo 256 for an inverse in GF(2^8)) teaches the
# wrong method. Both are problems of the picture: Gemini fixes the scene once, else a
# known fix is made here (fitting_fix), else the scene becomes bullets.

_GF = re.compile(r"\bgf\s*\(\s*2\s*\^|\bgf\(2|galois|\baes\b|\{[0-9a-f]{1,4}\}|\b0x[0-9a-f]+\b", re.I)
_INTEGER_KINDS = ("gcd", "extended_euclid", "modular_inverse", "modular_power")
_ARP = re.compile(r"\barp\b|address resolution", re.I)
_BROADCAST = re.compile(r"ff[-:]ff[-:]ff", re.I)       # the ARP request goes to FF-FF-FF-FF-FF-FF
ARP_EXCHANGE = (["Host A", "Host B"],
                ["Host A -> Host B: ARP request, broadcast to FF-FF-FF-FF-FF-FF: who has IP 137.196.7.14?",
                 "Host B -> Host A: ARP reply, unicast: 137.196.7.14 is at MAC 58-23-D7-FA-20-B0"])


def _hex_values(text):
    """GF(2^n) values written {57} or 0x57, as numbers."""
    return [int(a or b, 16) for a, b in re.findall(r"\{([0-9a-fA-F]{1,4})\}|\b0[xX]([0-9a-fA-F]{1,4})\b", text)]


def _plain_numbers(text):
    """The whole numbers of a sentence, without GF(2^8), x^8, {57}, 0x57 or "an 8-scene video"."""
    text = re.sub(r"\bgf\s*\(\s*\d+\s*(?:\^\s*\d+)?\s*\)|\bx\s*\^\s*\d+|\{[0-9a-fA-F]{1,4}\}|\b0[xX][0-9a-fA-F]+\b|"
                  r"\b\d+[- ]scenes?\b", " ", text, flags=re.I)
    return [int(n) for n in re.findall(r"(?<![\w.])\d+(?![\w.]\d)", text)]


def _sentences(request):
    return [" ".join(x.split()) for x in re.split(r"(?<=[.!?])\s+(?=[A-Z])", str(request or "")) if x.strip()]


def asked_numbers(kind, request):
    """[(ordered inputs or None, the numbers)] that the student's request gives for a figure
    of this kind: "the inverse of 550 mod 1759" -> ([550, 1759] for modular_inverse)."""
    kind = kind.strip().lower()
    found = []
    for sentence in _sentences(request):
        gf = bool(_GF.search(sentence))
        if kind in ("gf2n_multiply", "gf2n_inverse"):
            if not gf:
                continue
            for part in re.split(r"(?i)\bthen\b|;", sentence):
                wanted = r"multipl|product|\btimes\b" if kind == "gf2n_multiply" else r"inverse"
                values = _hex_values(part)
                if re.search(wanted, part, re.I) and values:
                    count = 2 if kind == "gf2n_multiply" else 1
                    found.append((values[:count], values[:count]))
            continue
        if gf:
            continue
        nums = _plain_numbers(sentence)
        if kind == "gcd" and re.search(r"\bgcd\b|greatest common", sentence, re.I) and \
                not re.search(r"extended|inverse", sentence, re.I):
            m = re.search(r"gcd\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", sentence, re.I)
            found.append(([int(m.group(1)), int(m.group(2))] if m else None, set(nums[:2])))
        elif kind in ("modular_inverse", "extended_euclid") and re.search(r"inverse|extended euclid", sentence, re.I):
            m = re.search(r"inverse of (\d+) (?:mod|modulo) (\d+)", sentence, re.I)
            if m:
                a, n = int(m.group(1)), int(m.group(2))
                found.append(([a, n] if kind == "modular_inverse" else [n, a], {a, n}))
            elif len(nums) >= 2:
                found.append((None, set(nums[:2])))
        elif kind == "modular_power":
            m = re.search(r"(\d+)\s*\^\s*(\d+)\s*(?:mod|modulo)\s*(\d+)", sentence, re.I)
            if m:
                found.append(([int(g) for g in m.groups()], {int(g) for g in m.groups()}))
        elif kind == "miller_rabin" and re.search(r"miller|rabin", sentence, re.I):
            n, a = re.search(r"\bn\s*=\s*(\d+)", sentence), re.search(r"\ba\s*=\s*(\d+)", sentence)
            if n and a:
                found.append(([int(n.group(1)), int(a.group(1))], {int(n.group(1)), int(a.group(1))}))
    return found


def rsa_numbers(request):
    """{"p", "q", "e", "n", "phi", "d", "m", "c"} when the request sets RSA's p, q and e (and a
    message): what RSA's encryption and decryption pictures must compute; else None."""
    text = str(request or "")
    if not re.search(r"\brsa\b", text, re.I):
        return None
    got = {k: re.search(rf"\b{k}\s*=\s*(\d+)", text) for k in ("p", "q", "e")}
    if not all(got.values()):
        return None
    p, q, e = (int(got[k].group(1)) for k in ("p", "q", "e"))
    n, phi = p * q, (p - 1) * (q - 1)
    try:
        d = pow(e, -1, phi)
    except ValueError:
        return None
    out = {"p": p, "q": q, "e": e, "n": n, "phi": phi, "d": d}
    m = re.search(r"\b(?:message|plaintext|m)\s*(?:=\s*|is\s+)?(\d+)\b", text, re.I)
    if m and int(m.group(1)) < n:
        out["m"] = int(m.group(1))
        out["c"] = pow(out["m"], e, n)
    return out


def _input_values(kind, inputs):
    """A figure's inputs as numbers (GF values as their bits), or None when they cannot be read."""
    import finite_field_tools as ff
    try:
        if kind.startswith("gf2n"):
            count = 2 if kind == "gf2n_multiply" else 1
            return [ff.parse_gf2(x) for x in inputs[:count]]
        return [int(n) for x in inputs for n in re.findall(r"-?\d+", str(x))]
    except (ValueError, TypeError):
        return None


def _rsa_role(scene, request=""):
    """"encrypt" or "decrypt" when the scene is RSA's encryption or decryption, else ""."""
    title = scene.title
    text = " ".join([scene.title, *scene.bullets, scene.narration, "RSA" if rsa_numbers(request) else ""])
    if not re.search(r"\brsa\b", text, re.I) or re.search(r"key gen|generat|comput\w* d\b|"
                                                       r"find(?:ing)? d\b|choos", title, re.I):
        return ""
    if re.search(r"decrypt", title, re.I):
        return "decrypt"
    if re.search(r"encrypt", title, re.I):
        return "encrypt"
    return ""


def wrong_picture(scene, request=""):
    """[(problem, the fields that fix it or None)] when a scene's picture is not the one its
    subject needs, or does not have the numbers the student gave."""
    out = []
    kind = scene.explainer_kind.strip().lower() if scene.diagram_type in _EXPLAINER else ""
    text = " ".join([scene.title, *scene.bullets, scene.narration])
    title = scene.title
    gf = bool(_GF.search(text))
    rsa = rsa_numbers(request)

    def asked(k):
        return [want for want, _ in asked_numbers(k, request) if want]
    role = _rsa_role(scene, request)
    if kind in _INTEGER_KINDS and not gf:          # the student's GF value read as a plain number: {95} as 95
        typed = {int(f"{v:x}") for k in ("gf2n_inverse", "gf2n_multiply") for want in asked(k) for v in want
                 if f"{v:x}".isdigit()}
        if typed & set(_input_values(kind, scene.explainer_inputs) or []):
            gf = True

    if kind in ("gcd", "extended_euclid", "modular_inverse") and gf and re.search(r"inverse", title + " " +
                                                                                 " ".join(scene.bullets), re.I):
        want = asked("gf2n_inverse")
        out.append(("an inverse in GF(2^n) is found with polynomials, not integers: use explainer_kind "
                    "gf2n_inverse with the element in hexadecimal (for example [\"0x95\"]), never an integer "
                    "inverse modulo 256",
                    {"explainer_kind": "gf2n_inverse", "explainer_inputs": [f"0x{want[0][0]:02X}"]} if want else None))
    elif kind in _INTEGER_KINDS and gf and re.search(r"multipl|product", title + " " + " ".join(scene.bullets), re.I) \
            and not role:
        want = asked("gf2n_multiply")
        out.append(("a multiplication in GF(2^n) is done with polynomials (shift and XOR): use explainer_kind "
                    "gf2n_multiply with a and b in hexadecimal (for example [\"0x57\", \"0x83\"])",
                    {"explainer_kind": "gf2n_multiply", "explainer_inputs": [f"0x{v:02X}" for v in want[0]]}
                    if want else None))
    elif kind in ("gcd", "extended_euclid", "modular_inverse") and re.search(r"polynomial", title, re.I):
        out.append(("polynomial arithmetic needs a polynomial example: use explainer_kind gf2n_multiply (or "
                    "polynomial addition with XOR), never the integer gcd table",
                    {"explainer_kind": "gf2n_multiply", "explainer_inputs": []}))
    if role and (scene.diagram_type not in _EXPLAINER or kind != "modular_power"):
        fix = None
        if rsa and ("c" in rsa or role == "encrypt" and "m" in rsa):
            fix = {"diagram_type": "anim_explainer", "explainer_kind": "modular_power",
                   "explainer_inputs": [str(rsa["m"]), str(rsa["e"]), str(rsa["n"])] if role == "encrypt" else
                   [str(rsa["c"]), str(rsa["d"]), str(rsa["n"])]}
        if scene.diagram_type in _EXPLAINER or fix:
            out.append((f"RSA {role}ion is a power modulo n: use explainer_kind modular_power with "
                        f"{'[m, e, n]' if role == 'encrypt' else '[c, d, n]'}" +
                        (f", here {fix['explainer_inputs']}" if fix else "") + ", never gcd or Euclid's table", fix))
    elif role and rsa and kind == "modular_power":
        values = _input_values(kind, scene.explainer_inputs) or []
        want = [rsa["m"], rsa["e"], rsa["n"]] if role == "encrypt" and "m" in rsa else \
            [rsa["c"], rsa["d"], rsa["n"]] if role == "decrypt" and "c" in rsa else None
        if want and values[:3] != want:
            out.append((f"RSA {role}ion with p = {rsa['p']}, q = {rsa['q']} and e = {rsa['e']} computes "
                        f"{want[0]}^{want[1]} mod {want[2]}: explainer_inputs must be "
                        f"{[str(v) for v in want]} (the exact exponent, never shortened)",
                        {"explainer_inputs": [str(v) for v in want]}))
    if _ARP.search(title) and not (scene.diagram_type in _SEQUENCE and
                                   _BROADCAST.search(" ".join(scene.sequence_messages))):
        out.append(("ARP is a message exchange: use diagram_type anim_message_exchange, a broadcast ARP request "
                    "to FF-FF-FF-FF-FF-FF ('who has this IP address?') and a unicast ARP reply; never the IP "
                    "address picture",
                    {"diagram_type": "anim_message_exchange", "sequence_participants": list(ARP_EXCHANGE[0]),
                     "sequence_messages": list(ARP_EXCHANGE[1])}))
    if kind and not out:
        wanted = asked_numbers(kind, request)
        if wanted:
            values = _input_values(kind, scene.explainer_inputs) if scene.explainer_inputs else []
            given = set(values or [])
            if not any(set(nums) <= given for _, nums in wanted):
                order = next((w for w, _ in wanted if w), None)
                shown = [f"0x{v:02X}" for v in order] if order and kind.startswith("gf2n") else \
                    [str(v) for v in order] if order else None
                listed = [f"0x{v:02X}" for v in wanted[0][1]] if kind.startswith("gf2n") else sorted(wanted[0][1])
                out.append((f"the student gave the numbers {listed} for this {kind} picture, but its "
                            f"explainer_inputs are {list(scene.explainer_inputs) or '[] (the slides example)'}: put "
                            f"the student's numbers in explainer_inputs" + (f", {shown}" if shown else ""),
                            {"explainer_inputs": shown} if shown else None))
    named = next((k for k, words in DRAWS.items() if re.search(words, title, re.I)), "")
    if kind and named and named != kind and not re.search(TOPIC_WORDS.get(kind, "$^"), title, re.I) and \
            not any(p.startswith("the student gave") for p, _ in out):
        out.append((f"the title '{title}' names {named.replace('_', ' ')}, but the picture is {kind}: choose the "
                    "picture of the title's subject", None))
    return out


def fitting_fix(scene, request=""):
    """The scene with its picture fixed by a known fix (the right kind and numbers), or None."""
    for _, fix in wrong_picture(scene, request):
        if fix:
            fixed = scene.model_copy(update=fix)
            if not picture_problems(fixed) and not wrong_picture(fixed, request):
                return fixed
    return None


# pictures a student names, and the scene types that are that picture
_ASKED = [(re.compile(r"\bflow ?chart", re.I), ("flowchart",), "a flowchart"),
          (re.compile(r"\btopolog|\bnetwork (?:layout|path)|\bshow the network\b", re.I), ("topology",),
           "a network layout (topology)"),
          (re.compile(r"\bheaders?\b(?! (?:are|is) added)", re.I), ("packet_header",), "a packet header")]


def missing_pictures(board, request):
    """[(scene number, problem)] for each picture the student's request names that no
    scene has: the problem goes to the scene (not the first or the last) whose title
    and bullets share the most words with the request's sentence."""
    if not request or len(board.scenes) < 3:
        return []
    found = []
    sentences = [" ".join(x.split()) for x in re.split(r"(?<=[.!?])\s+", request) if x.strip()]
    for pattern, types, name in _ASKED:
        asked = [x for x in sentences if pattern.search(x)]
        if not asked or any(sc.diagram_type in types for sc in board.scenes):
            continue
        if types == ("packet_header",) and not re.search(r"\b(tcp|udp|ip|ipv4|ipv6)\b", asked[0], re.I):
            continue
        want = set(re.findall(r"[a-z]{4,}", asked[0].lower()))
        middle = range(1, len(board.scenes) - 1)
        best = max(middle, key=lambda k: (len(want & set(re.findall(r"[a-z]{4,}", (
            board.scenes[k].title + " " + " ".join(board.scenes[k].bullets)).lower()))),
            board.scenes[k].diagram_type == "none"))
        found.append((best + 1, f"the student asked for {name} ('{asked[0][:160]}') but no scene has it: "
                                f"make this scene that picture (diagram_type {types[0]})"))
    return found


def _messages(scene):
    """The problems of a message exchange (names must come from the participants)."""
    found = []
    names = [p.strip() for p in scene.sequence_participants if p.strip()]
    if len(names) < 2:
        return ["a message exchange needs at least 2 participants"]
    if scene.diagram_type == "anim_message_exchange" and not 2 <= len(names) <= 5:
        found.append(f"use 2 to 5 participants, not {len(names)}")
    if not 1 <= len(scene.sequence_messages) <= 8:
        found.append(f"use 1 to 8 messages, not {len(scene.sequence_messages)}")
    for msg in scene.sequence_messages:
        try:
            route, _ = msg.split(":", 1)
            sender, receiver = [s.strip() for s in route.split("->")]
        except ValueError:
            found.append(f"message '{msg}' is not written 'Sender -> Receiver: label'")
            continue
        missing = [n for n in (sender, receiver) if n not in names]
        if missing:
            found.append(f"message '{msg}' uses {', '.join(repr(n) for n in missing)}, "
                         f"which is not in sequence_participants {names}")
    return found


# a message that asks for something, and one that answers
_ASKS = re.compile(r"\b(?:quer(?:y|ies)|requests?|asks?|where is|who has|look ?up|resolve|discover|syn|get)\b|\?", re.I)
_ANSWERS = re.compile(r"\b(?:repl(?:y|ies)|respon\w*|answers?|ack|synack|offer|ok|here is|is at|returns?|"
                      r"not modified)\b", re.I)


def _route(message):
    try:
        route, label = message.split(":", 1)
        sender, receiver = [x.strip() for x in route.split("->")]
        return sender, receiver, label.strip()
    except ValueError:
        return None


def unanswered(messages):
    """The requests of a message exchange (a query, a request, "where is ...?") that get no
    message back from the party they were sent to, in order. A message back to a party
    whose request is still open is its answer ("Root DNS -> Local DNS: ask the TLD server"),
    never a new request."""
    pending = []
    for r in (_route(m) for m in messages):
        if not r:
            continue
        asked = next((p for p in pending if p[0] == r[1] and p[1] == r[0]), None)
        if asked is not None:
            pending.remove(asked)
        elif _ASKS.search(r[2]) and not _ANSWERS.search(r[2]):
            pending.append(r)
    return pending


def with_replies(board):
    """Every message exchange of the storyboard showing the reply to each of its requests
    (a DNS query without its answer, a forwarded query without the way back), for any
    topic: the replies are added after the last message, the last request answered first,
    so a forwarded query is answered back along its path. At most 8 messages."""
    scenes, changed = list(board.scenes), False
    for k, scene in enumerate(scenes):
        if scene.diagram_type not in _SEQUENCE or not scene.sequence_messages:
            continue
        missing = unanswered(scene.sequence_messages)
        if not missing:
            continue
        room = 8 - len(scene.sequence_messages)
        replies = []
        for sender, receiver, label in reversed(missing):
            name = next((w for w in re.findall(r"\b[A-Z][A-Z0-9]{1,6}\b", label) if w not in ("GET", "SYN")), "")
            replies.append(f"{receiver} -> {sender}: {name + ' reply' if name else 'Reply'}")
        if room < len(replies):
            print(f"  (scene {k + 1}: no room for the reply to {len(replies) - max(room, 0)} request(s))", flush=True)
            replies = replies[:max(room, 0)]
        if replies:
            print(f"  (scene {k + 1}: reply arrows added: {'; '.join(replies)})", flush=True)
            scenes[k] = scene.model_copy(update={"sequence_messages": list(scene.sequence_messages) + replies})
            changed = True
    return board.model_copy(update={"scenes": scenes}) if changed else board


def _dijkstra(scene):
    nodes = set()
    for edge in scene.graph_edges:
        try:
            a, b, cost = _read_edge(edge)
        except ValueError:
            return [f"edge '{edge}' is not written 'A-B:cost'"]
        if cost < 0:
            return [f"edge '{edge}' has a negative cost"]
        nodes |= {a, b}
    if not nodes:
        return ["graph_edges is empty"]
    found = []
    if len(nodes) > 8:
        found.append(f"use at most 8 nodes, not {len(nodes)}")
    if scene.graph_source.strip() not in nodes:
        found.append(f"graph_source '{scene.graph_source}' is not in graph_edges (nodes: {sorted(nodes)})")
    return found


def _header(scene):
    """Fields must fill rows of 32 bits: none may cross from one row to the next, and a
    field longer than 32 bits starts a row and fills whole rows."""
    if not scene.header_fields:
        return ["header_fields is empty"]
    used = 0
    for field in scene.header_fields:
        try:
            label, bits = field.rsplit(":", 1)
            bits = int(bits)
            if bits <= 0:
                raise ValueError
        except ValueError:
            return [f"field '{field}' is not written 'Field name:bits'"]
        if bits > 32:
            if used or bits % 32:
                return [f"field '{field}' must start a row and fill whole rows of 32 bits"]
        elif used + bits > 32:
            return [f"field '{field}' crosses into the next 32-bit row ({used} bits are used "
                    "in this row): check the field sizes"]
        else:
            used = (used + bits) % 32
    if used:
        return [f"the last row has {used} bits, not 32: check the field sizes"]
    return []


# The real layouts of the headers the course draws (as in the slides): a header scene
# about one of them always uses this, so the sizes never depend on Gemini.
STANDARD_HEADERS = {
    "TCP": ["Source port:16", "Destination port:16", "Sequence number:32",
            "Acknowledgment number:32", "Head len:4", "Not used:4",
            "Flags (CEUAPRSF):8", "Receive window:16", "Checksum:16",
            "Urgent data pointer:16", "Options (variable length):32",
            "Application data (variable length):32"],
    "UDP": ["Source port:16", "Destination port:16", "Length:16", "Checksum:16",
            "Application data (message):32"],
    "IPv4": ["Version:4", "Head len:4", "Type of service:8", "Datagram length (bytes):16",
             "16-bit identifier:16", "Flags:3", "Fragment offset:13", "Time to live:8",
             "Upper-layer protocol:8", "Header checksum:16", "Source IP address:32",
             "Destination IP address:32", "Options (if any):32", "Data (variable length):32"],
    "IPv6": ["Version:4", "Traffic class:8", "Flow label:20", "Payload length:16",
             "Next header:8", "Hop limit:8", "Source address (128 bits):128",
             "Destination address (128 bits):128", "Data (variable length):32"],
}
_HEADER_WORDS = re.compile(r"\bheaders?\b|\bsegment format\b|\bdatagram format\b", re.I)


def standard_header(scene):
    """The name of the course header a scene is about ("TCP", "UDP", "IPv4", "IPv6"), or
    None. Read from the title first, then the bullets and the fields."""
    for text in (scene.title, " ".join(scene.bullets) + " " + " ".join(scene.header_fields)):
        if re.search(r"\bIPv6\b", text, re.I):
            return "IPv6"
        if re.search(r"\bTCP\b", text):
            return "TCP"
        if re.search(r"\bUDP\b", text):
            return "UDP"
        if re.search(r"\b(IPv4|IP)\b", text):
            return "IPv4"
    return None


def use_standard_headers(board):
    """The storyboard with every header scene about TCP, UDP or IP drawn with the real
    field sizes. A scene without a picture whose title is about such a header (for
    example "Inspecting the TCP Header") gets the header picture too."""
    scenes = []
    for scene in board.scenes:
        kind = standard_header(scene)
        about_header = scene.diagram_type == "packet_header" or (
            scene.diagram_type == "none" and _HEADER_WORDS.search(scene.title))
        if kind and about_header:
            scene = scene.model_copy(update={"diagram_type": "packet_header",
                                             "header_fields": list(STANDARD_HEADERS[kind])})
        scenes.append(scene)
    return board.model_copy(update={"scenes": scenes})


# "explainer" is the code's word for a course figure; a student should never hear it
_JARGON = re.compile(r"\bexplainer(?:\s+(?:table|picture|figure|diagram|animation|chart))?\b", re.I)


def plain_words(text):
    """Text without the code's own words: "the explainer table" -> "the figure"."""
    return _JARGON.sub("figure", text or "")


_DANGLING = re.compile(r"\b(?:to|of|the|a|an|and|or|with|for|by|from|in|on|at|as|than|per|"
                       r"up to [a-z]+)$", re.I)


def bullet_problems(scene):
    """Bullets that stop in the middle of a phrase ("acknowledge up to byte")."""
    found = []
    for bullet in scene.bullets:
        text = bullet.strip().rstrip(".!?")
        if _DANGLING.search(text) and not re.search(r"up to (?:date|\d)", text, re.I):
            found.append(f"the bullet '{bullet}' stops in the middle of a phrase: "
                         "write a complete phrase of at most 8 words")
        if _JARGON.search(bullet):
            found.append(f"the bullet '{bullet}' says 'explainer': say what the figure shows")
    if _JARGON.search(scene.narration):
        found.append("the narration says 'explainer': call it the figure, the table or the chart "
                     "it really is, and say what it shows")
    return found


def _explainer(scene):
    try:
        visual_kit.build(scene.explainer_kind, scene.explainer_inputs)
    except Exception as e:
        return [f"explainer '{scene.explainer_kind}' with inputs {scene.explainer_inputs} "
                f"cannot be drawn: {str(e)[:120]}"]
    return []


def picture_problems(scene):
    """What is wrong with a scene's picture ([] when it can be drawn)."""
    kind = scene.diagram_type
    if kind in _SEQUENCE:
        return _messages(scene)
    if kind == "anim_dijkstra":
        return _dijkstra(scene)
    if kind == "packet_header":
        return _header(scene)
    if kind in _EXPLAINER:
        return _explainer(scene)
    if kind in ("topology", "flowchart"):
        return [] if scene.topology_dot.strip() else ["topology_dot is empty"]
    if kind == "course_slide":
        return _course_slide(scene)
    if kind == "anim_packet_flow":
        nodes = [n for n in scene.flow_nodes if n.strip()]
        found = [] if 2 <= len(nodes) <= 6 else [f"use 2 to 6 flow_nodes, not {len(nodes)}"]
        if not 1 <= scene.flow_packets <= 6:
            found.append(f"flow_packets is 1 to 6, not {scene.flow_packets}")
        return found
    if kind == "anim_sliding_window":
        found = [] if 3 <= scene.window_total <= 12 else [f"window_total is 3 to 12, not {scene.window_total}"]
        if not 1 <= scene.window_size <= 6:
            found.append(f"window_size is 1 to 6, not {scene.window_size}")
        if re.search(r"\b(lost|loss|lose|drops?|dropped|timeouts?|timed out|resen[dt]|retransmi)", scene.narration, re.I):
            found.append("the sliding window animation cannot show a lost packet: for a loss use an "
                         "explainer (go_back_n or selective_repeat, inputs [window, packets, lost packets])")
        return found
    return []


def zoom_box(zoom):
    """A course slide's zoom box (left, top, right, bottom from 0 to 1), or None for
    the whole slide (also when the box makes no sense or is tiny)."""
    if not zoom or len(zoom) != 4:
        return None
    left, top, right, bottom = (float(v) for v in zoom)
    if 0 <= left < right <= 1 and 0 <= top < bottom <= 1 and (right - left) * (bottom - top) >= 0.04:
        return left, top, right, bottom
    return None


def _course_slide(scene):
    import slide_images
    name = scene.slide_file.strip()
    count = slide_images.slide_count(name) if name else None
    if not count:
        return [f"there is no lecture file '{name}' with slides: choose one from the list or another picture"]
    if not 1 <= scene.slide_number <= count:
        return [f"{name} has slides 1 to {count}, not {scene.slide_number}"]
    if slide_images.is_blank(name, scene.slide_number):
        return [f"slide {scene.slide_number} of {name} is empty"]
    if scene.slide_zoom and not zoom_box(scene.slide_zoom):
        return ["slide_zoom must be [] or [left, top, right, bottom] from 0 to 1, not too small"]
    import video_beats
    off = sorted({n for sentence in video_beats.split_sentences(scene.narration)
                  for n in video_beats.off_slide_numbers(scene, sentence)})
    if off:
        return [f"the narration says {', '.join(off[:6])}, which slide {scene.slide_number} does not show: say only "
                "the numbers written on the slide, or choose the slide that shows them"]
    return []


def _picture_key(scene):
    """Two scenes show 'the same picture' when type and kind match (explainers differ by kind)."""
    kind = scene.diagram_type
    if kind == "none":
        return None
    if kind in _EXPLAINER:      # still or built step by step: the same figure
        return "explainer", scene.explainer_kind.strip().lower().replace(" ", "_").replace("-", "_")
    if kind == "course_slide":                 # two different slides are two pictures
        return kind, scene.slide_file.strip().lower(), scene.slide_number
    return (kind,)


def words(text):
    return len(re.findall(r"[A-Za-z0-9']+", text))


_POINTS_AT_PICTURE = re.compile(
    r"\b(?:look at|see|watch|notice|in|on) (?:the|this) (?:diagram|chart|figure|table|animation|graph|drawing|picture)"
    r"|\b(?:this|the) (?:diagram|chart|figure|table|animation|graph) (?:here |below |above )?"
    r"(?:shows|compares|illustrates|displays)", re.I)


def same_topic(a, b):
    """True when two scenes teach the same thing (their titles and bullets share most
    of their words)."""
    import video_beats
    x = set(video_beats._stems(a.title + " " + " ".join(a.bullets)))
    y = set(video_beats._stems(b.title + " " + " ".join(b.bullets)))
    shared = x & y
    title = set(video_beats._stems(a.title)) & set(video_beats._stems(b.title))
    return len(shared) >= 3 and len(shared) >= 0.6 * min(len(x), len(y)) or \
        len(title) >= 2 and len(title) >= 0.75 * min(len(video_beats._stems(a.title)), len(video_beats._stems(b.title)))


def missed_headings(scene, section):
    """The headings of a scene's section ("Title: heading; heading") that its bullets and
    narration never name: their short name (CIDR), or their main words (both of a
    longer one)."""
    import video_beats
    text = " ".join(scene.bullets) + " " + scene.narration
    said = set(re.findall(r"[a-z0-9]+", text.lower()))

    def named(piece):
        key = video_beats._key_words(piece)
        short = video_beats._acronym(piece)
        caps = [c.lower() for c in re.findall(r"\b[A-Z]{3,}\d?\b", piece)]   # "CIDR: Classless InterDomain Routing"
        if any(c in said or video_beats.spelled_out(c, text) for c in caps + ([short] if short else [])):
            return True
        need = len(key) if (short or caps) else min(2, len(key))    # a named term: its short name or all of it
        return not key or sum(any(video_beats._same_word(w, t) for t in said) for w in key) >= need
    return [heading for heading in video_beats.section_headings(section)       # one of its topics is enough
            if not any(named(p) for p in re.split(r"\s+and\s+|,\s*|:\s*", heading) if p.strip())]


def covers(scene, section):
    """True when a scene is about its section (they share words)."""
    import video_beats
    mine = set(video_beats._stems(" ".join(scene.bullets) + " " + scene.narration))   # what it says, not its title
    return len(mine & set(video_beats._stems(section))) >= 2


def drawable(scene):
    """The picture that would show a bullet-only scene's subject ("explainer kind" or
    "packet_header"), or "" when nothing fits."""
    if scene.diagram_type != "none":
        return ""
    title = scene.title
    if _HEADER_WORDS.search(title) and re.search(r"\b(?:tcp|udp|ip|ipv4|datagram|segment)\b", title, re.I):
        return "packet_header"
    for kind, words in DRAWS.items():
        if re.search(words, title, re.I):
            return f"explainer {kind}"
    return ""


# Titles that a figure shows better than bullets (kind: what the title says)
DRAWS = {"forwarding_routing": r"forwarding (?:vs\.?|versus|and) routing|data plane (?:and|vs\.?|versus) (?:the )?"
                               r"control plane|two key network.layer functions",
         "switching_fabrics": r"switching fabric|crossbar|switching via (?:memory|(?:a )?bus)",
         "packet_scheduling": r"packet scheduling|scheduling (?:polic|disciplin|mechanism)|\bfifo\b|round.robin|"
                              r"weighted fair|\bwfq\b|priority (?:queu|schedul)",
         "hol_blocking": r"head.of.(?:the.)?line|\bhol blocking|input port queu|output port queu|buffer management|"
                         r"how much buffering",
         "ipv6_tunneling": r"ipv6 tunnel|tunnel\w* (?:for |of )?ipv6|ipv6 transition|from ipv4 to ipv6",
         "nat": r"\bnat\b|network address translation",
         "flow_table": r"generalized forwarding|match plus action|match.action|\bopenflow\b|flow table|\bsdn\b",
         "router_architecture": r"router (?:architecture|inside|internals)|inside (?:a|the) router|switching fabric|"
                                r"input ports?|output ports?",
         "longest_prefix_match": r"longest prefix|forwarding table|destination.based forwarding",
         "ip_fragmentation": r"fragment", "ip_address": r"(?<!another )\bsubnet|cidr|ip address(?:es|ing)?\b",
         "crc": r"\bcrc\b|cyclic redundancy", "internet_checksum": r"checksum",
         "packet_vs_circuit": r"circuit switching|packet switching (?:vs\.?|versus)",
         "end_to_end_delay": r"sources of (?:packet )?delay|packet delay|nodal delay|end.to.end delay|"
                             r"transmission delay|loss and delay|queu\w* delay|caravan",
         "http_response_time": r"persistent|http connections|response time",
         "stop_and_wait": r"stop.and.wait|rdt ?3\.0|pipelined protocols",
         "aloha": r"aloha|random access", "cia_triad": r"cia triad|security objectives",
         "security_attacks": r"security attacks|passive attacks?|active attacks?",
         "feistel": r"feistel", "stream_cipher": r"stream ciphers?",
         "gf2n_inverse": r"multiplicative inverse in gf|inverse in gf|polynomial gcd",
         "gf2n_multiply": r"polynomial arithmetic|polynomials over gf|polynomial division|gf\(2\^n\)|"
                          r"gf\(2\^8\) multiplication|gf\(2\^3\)|xtime|n.bit word",
         "dijkstra_table": r"dijkstra|link.state", "distance_vector": r"distance.vector|bellman",
         "switch_learning": r"self.learning|switch table|ethernet switch",
         "tcp_congestion": r"congestion control|slow start|\baimd\b|tahoe|reno",
         "tcp_rtt": r"\brtt\b|round.trip time|timeout interval", "go_back_n": r"go.back.n",
         "selective_repeat": r"selective repeat", "encapsulation": r"encapsulation",
         "caesar": r"caesar", "playfair": r"playfair", "vigenere": r"vigen", "rail_fence": r"rail.fence",
         "extended_euclid": r"extended euclid", "gcd": r"(?<!polynomial )\bgcd\b|euclid", "miller_rabin": r"miller",
         "chinese_remainder": r"chinese remainder", "modular_power": r"modular exponent|fast power",
         "modular_inverse": r"form gf\(p\)|\bgf\(p\)|prime fields?",
         "aes_subbytes": r"subbytes|s.box|substitute bytes", "aes_affine": r"affine", "aes_shiftrows": r"shift ?rows",
         "aes_mixcolumns": r"mix ?columns", "aes_key_expansion": r"key expansion|round keys?",
         "block_modes": r"modes? of operation|\b(?:ecb|cbc|cfb|ofb|ctr)\b|electronic code ?book|cipher block "
                        r"chaining|cipher feedback|output feedback|counter mode",
         "lfsr": r"\blfsr\b|feedback shift register", "lcg": r"linear congruential",
         "bbs": r"blum blum shub|\bbbs\b", "rc4_init": r"\brc4\b", "rsa_keygen": r"\brsa\b"}


def _key_patterns(about):
    """keep(sentence): True for a sentence that says one of the topic's key facts (key_facts.json)."""
    import course_facts
    entry = course_facts.key_facts(about) or {}
    groups = list(entry.get("facts") or []) + list(entry.get("must_cover") or []) + \
        ([entry["conclusion"]] if entry.get("conclusion") else [])
    patterns = [p for f in groups for p in f.get("said") or []]
    return lambda sentence: any(re.search(p, sentence, re.I) for p in patterns)


def topic_problems(board, topic, request=""):
    """[(scene number, kind, problem)] of a single-topic video, whatever the topic: a middle
    scene about another topic (TOPIC), and padding sentences (video_rules.VIDEO_RULES:
    a second "why it matters" in a scene, an analogy its slide does not make, a basic
    course word defined, a generic consequence). Nothing for a whole-chapter video."""
    if not topic or getattr(board, "chapter", ""):
        return []
    import topic_scope
    import video_beats
    about = f"{topic} {request}".strip()
    keep = _key_patterns(about)
    facts_about = video_beats.video_about(about)
    found = []
    last = len(board.scenes)
    planned = bool(getattr(board, "lesson_plan", ""))   # a lesson plan chose each scene's topic
    for i, scene in enumerate(board.scenes, start=1):
        if 1 < i < last and not planned and not topic_scope.on_topic(scene, about):
            found.append((i, TOPIC, f"this scene is not about {topic}: make it about {topic} itself, or about a part "
                                    f"of {topic} the video does not cover yet. A neighbouring topic never gets a "
                                    "scene; what the topic builds on is at most 2 sentences inside another scene"))
        said = video_beats.split_sentences(scene.narration)
        for k, why in video_beats.padding(said, scene, facts_about, keep)[:2]:
            found.append((i, WORDS, f"'{said[k][:70]}' is padding ({why}): leave it out"))
    return found


def check_storyboard(board, request="", topic=""):
    """[(scene number from 1, kind, problem)] where kind is PICTURE, WORDS, MISTAKE,
    REQUEST or TOPIC. request: the student's own words (pictures they name must be there).
    topic: a single-topic video's topic (its scenes stay on it, without padding)."""
    import video_beats
    found, seen = [], {}
    low, high = video_beats.DETAILS[video_beats.detail_level(getattr(board, "detail", "") or None)]["words"]
    import video_tools
    words_here = video_tools.scene_words(board)
    if words_here:
        low, high = words_here
    high = 10 ** 6                            # no length limit (VIDEO_RULES): only the fewest words count
    sections = list(getattr(board, "sections", []) or [])
    planned = bool(getattr(board, "lesson_plan", ""))   # a lesson plan fixed its scenes, topics and pictures
    import lesson_plans
    plan = lesson_plans.board_plan(board) if planned else None
    written = {k + 1 for k, s in enumerate(plan.scenes) if s.narration.strip() and k < len(board.scenes) and
               " ".join(s.narration.split()) == " ".join(board.scenes[k].narration.split())} if plan else set()
    for i, scene in enumerate(board.scenes, start=1):
        for problem in picture_problems(scene):
            found.append((i, PICTURE, problem))
        for problem in (off_topic(scene), unfit_example(scene)):
            if problem:
                found.append((i, PICTURE, problem))
        for problem, _ in wrong_picture(scene, request):
            found.append((i, PICTURE, problem))
        key = _picture_key(scene)
        if key in seen and not planned:
            found.append((i, PICTURE, f"the same picture ({scene.diagram_type} "
                                      f"{scene.explainer_kind}".strip() + f") as scene {seen[key]}: "
                                      "choose a different one"))
        elif key:
            seen[key] = i
        for problem in bullet_problems(scene):
            found.append((i, WORDS, problem))
        if scene.diagram_type == "none" and _POINTS_AT_PICTURE.search(scene.narration):
            found.append((i, WORDS, "the narration talks about a picture (a diagram, chart, figure, table or "
                                    "animation), but this scene has only bullet points: talk about the "
                                    "bullet points, or give the scene that picture"))
        wrong = video_beats.picture_mismatch(scene, scene.narration)
        if wrong:
            found.append((i, WORDS, wrong))
        filler = [s for s in video_beats.split_sentences(scene.narration) if video_beats.is_filler(s)]
        if filler:
            found.append((i, WORDS, f"'{filler[0][:70]}' is filler: it says nothing to learn; leave it out"))
        internal = [s for s in video_beats.split_sentences(scene.narration) if video_beats.internal_talk(s)]
        if internal:
            found.append((i, WORDS, f"'{internal[0][:70]}' talks about how the video is made (line or row numbers, "
                                    "boxes, zooming): leave that out and say the idea itself"))
        reading = [s for s in video_beats.split_sentences(scene.narration) if video_beats.is_reading(s)]
        if reading:
            found.append((i, WORDS, f"'{reading[0][:70]}' tells how to read the picture: leave it out and say "
                                    "what each step does instead"))
        if len(scene.bullets) > 5:                # a slide shows 5: the rest would never be seen or taught
            found.append((i, WORDS, f"{len(scene.bullets)} bullets is too many: at most 5 (join two close ones)"))
        intro = i == 1 and len(board.scenes) > 2 and not planned   # (a plan's first scene teaches)
        n = words(scene.narration)
        most = video_beats.room_for(scene, high)          # a picture of many parts may take longer
        missed = [] if intro else video_beats.unsaid_parts(scene, scene.narration)
        level = video_beats.detail_level(getattr(board, "detail", "") or None)
        untaught = video_beats.untaught_bullets(scene, scene.narration, None, level) \
            if 1 < i < len(board.scenes) and i not in written else []      # (a written plan's own length)
        if untaught:
            need = video_beats.taught_sentences(level)        # (n stays the word count)
            found.append((i, WORDS, "these bullets are shown but never taught: "
                                    + "; ".join(f"'{b}'" for b in untaught)
                                    + (f". Teach each in at least {need} sentences (what it is and how it works)"
                                       if need > 1 else
                                       ". Give each its own sentence about it (what it is and how it works)")
                                    + ", or replace the bullet with what the scene does teach"))
        if missed:
            found.append((i, WORDS, "the narration never explains these parts of its picture: "
                                    + "; ".join(missed[:8]) + ". Explain every part, one short sentence each"))
        if intro:
            most = 1 + len(scene.bullets) if scene.bullets else video_beats.INTRO_SENTENCES
            if len(video_beats.split_sentences(scene.narration)) > most:
                found.append((i, WORDS, f"the introduction must be at most {most} sentences: one opening question, "
                                        "then one sentence that explains each bullet"))
        elif getattr(board, "chapter", "") and i == len(board.scenes):
            pass                              # a chapter's summary: one line a section
        elif i in written:
            pass                              # words written in the plan: its length is the plan's
        elif n < (low * 0.85 if getattr(board, "chapter", "") else low):
            found.append((i, WORDS, f"the narration has {n} words, fewer than {low}: explain it fully"))
        for sentence in subjectless(video_beats.split_sentences(scene.narration)):
            found.append((i, WORDS, f"'{sentence[:70]}' starts with no subject of its own: name what it is about"))
        if sections and 1 < i < len(board.scenes) and i - 2 < len(sections):
            section = sections[i - 2]
            missed = missed_headings(scene, section)
            total = len(section.split(": ", 1)[-1].split("; "))
            whole = getattr(board, "length", "") == "full"        # no limit: every heading is taught
            if not covers(scene, section) or (missed and (whole or len(missed) * 2 > total)):
                found.append((i, WORDS, f"this scene must teach its own section: {section}"
                                        + (f". It leaves out: {'; '.join(missed)}" if missed else "")))
            others = [t for t in getattr(board, "topics", []) or [] if t != section]
            for sentence, name in video_beats.off_picture(scene, scene.narration, section, others)[:2]:
                found.append((i, WORDS, f"'{sentence[:70]}' is about {name}, which another scene teaches and this "
                                        "picture does not show: leave it out (one topic per scene)"))
        twin = next((j for j, other in enumerate(board.scenes[:i - 1], start=1) if same_topic(scene, other)), None)
        if twin and 1 < i < len(board.scenes) and not planned:
            found.append((i, WORDS, f"it teaches the same topic as scene {twin}: give it a different topic"))
        for sentence, fact in fact_check.mistakes(scene.narration + "\n" + "\n".join(scene.bullets)):
            found.append((i, MISTAKE, f"'{sentence}' is wrong: {fact}"))
    found += [(i, REQUEST, problem) for i, problem in missing_pictures(board, request)]
    found += _key_fact_problems(board, request)
    found += topic_problems(board, topic, request)
    last = board.scenes[-1] if board.scenes else None
    if last is not None and len(board.scenes) > 2 and last.diagram_type != "none" and \
            not getattr(board, "next_part", ""):
        found.append((len(board.scenes), PICTURE, "the last scene must be the short SUMMARY: diagram_type none, one "
                                                   "bullet for each main idea of the video, one sentence for each "
                                                   "bullet and one closing sentence"))
    return found


def _other_topics_facts(board, request, topic):
    """True when the board follows the lesson plan of one course topic and the key facts its
    words match belong to another topic (the web caching facts for the P9 caching problem)."""
    import course_facts
    import lesson_plans
    if not getattr(board, "lesson_plan", ""):
        return False
    owner = course_facts.key_facts_id(topic)
    plan = lesson_plans.board_plan(board, request)
    return bool(owner and plan is not None and plan.map_id and plan.map_id != owner)


def _key_fact_problems(board, request):
    """The topic's key facts (key_facts.json) that the script does not say, in the scene
    they belong to, and a missing prediction question when the video works out a result."""
    import course_facts
    import video_beats
    topic = f"{request} {board.video_title}"
    found = []
    every = " ".join(s.narration for s in board.scenes)
    for fact, k in ([] if _other_topics_facts(board, request, topic) else
                    course_facts.missing_facts(topic, board.scenes)):
        if getattr(board, "lesson_plan", "") and course_facts.said(fact, every):
            continue                          # a lesson plan chose the scene that says it
        if k is not None:
            found.append((k + 1, WORDS, f"it must SAY {fact.get('name', 'this')}: \"{fact['say']}\""))
    worked = [i for i, sc in enumerate(board.scenes[1:-1], start=2) if video_beats.worked_example(sc)]
    if worked and not (getattr(board, "predict_question", "") or "").strip() and \
            not course_facts.prediction(topic, board.scenes):
        found.append((worked[0], WORDS, "this scene works out a result: set predict_question (the student guesses "
                                        f"the result first), predict_answer and predict_before = {worked[0]}"))
    return found


# "3, 2, 1." or "Three, two, one!" written into a question or its answer: the card
# shows its own countdown, so it is never said
COUNTDOWN = re.compile(r"[\s,.;:!-]*\b(?:3|three)\s*[,.]?\s*(?:2|two)\s*[,.]?\s*(?:1|one)\b(?:\s*\.\.\.)?[\s,.;:!-]*",
                       re.I)


def no_countdown(text):
    """The text without a countdown ("3, 2, 1.") that only the picture shows."""
    out = COUNTDOWN.sub(" ", str(text or ""))
    out = re.sub(r"\s+", " ", out).strip(" ,;:-")
    return out + "." if out and out[-1] not in ".!?" else out


def safe_question(board):
    """The storyboard without its "Pause and think" question when the question or its
    answer is empty, too long, or has a known mistake (the video then has no question).
    A countdown written into them is taken out (the card shows its own)."""
    question, answer = no_countdown(board.think_question), no_countdown(board.think_answer)
    if (question, answer) != (board.think_question.strip(), board.think_answer.strip()):
        board = board.model_copy(update={"think_question": question, "think_answer": answer})
    if (question and answer and words(question) <= 25 and words(answer) <= 45
            and not fact_check.mistakes(question + "\n" + answer)):
        return board
    return board.model_copy(update={"think_question": "", "think_answer": ""})


def as_text(problems):
    """The problems as lines for Gemini, grouped by scene."""
    lines = []
    for i in sorted({i for i, _, _ in problems}):
        lines.append(f"Scene {i}:")
        lines += [f"  - {text}" for j, _, text in problems if j == i]
    return "\n".join(lines)


def _without_mistakes(text, joiner=" "):
    wrong = {sentence for sentence, _ in fact_check.mistakes(text)}
    if not wrong:
        return text
    kept = [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip() not in wrong]
    return joiner.join(kept).strip()


def make_safe(board, problems, request=""):
    """The storyboard with what is still wrong made safe (a new Storyboard; the old one is
    not changed): a scene whose picture cannot be drawn becomes bullets, and sentences
    or bullets with a known mistake are left out. A too long or too short narration
    is kept: it only makes the scene a little longer or shorter."""
    scenes = [s.model_copy(deep=True) for s in board.scenes]
    for i in sorted({i for i, kind, _ in problems if kind == PICTURE}):
        scene = scenes[i - 1]
        mine = [why for j, kind, why in problems if j == i and kind == PICTURE]
        fixed = fitting_fix(scene, request)
        if fixed is not None and not [p for p in picture_problems(fixed)]:     # a known fix: the right picture
            scenes[i - 1] = fixed
            continue
        if all(why.startswith(_UNFIT) for why in mine):     # only its example is wrong: fix the numbers
            fitting = {"modular_inverse": ["3", "7"], "extended_euclid": ["1759", "550"]}
            scenes[i - 1] = scene.model_copy(update={"explainer_inputs":
                                                     fitting.get(scene.explainer_kind.strip().lower(), [])})
            continue
        blank = {name: ([] if isinstance(value, list) else 0 if isinstance(value, int) else "")
                 for name, value in scene.model_dump().items()
                 if name not in ("title", "bullets", "narration", "diagram_type")}
        scenes[i - 1] = scene.model_copy(update={"diagram_type": "none", **blank})
    for i in sorted({i for i, kind, _ in problems if kind == MISTAKE}):
        scene = scenes[i - 1]
        bullets = [b for b in scene.bullets if not fact_check.mistakes(b)] or [scene.title]
        narration = _without_mistakes(scene.narration) or ". ".join(bullets) + "."
        scenes[i - 1] = scene.model_copy(update={"narration": narration, "bullets": bullets})
    import video_beats
    for k, scene in enumerate(scenes):               # never "each arrow is one message, time goes down"
        said = video_beats.split_sentences(scene.narration)
        kept = [s for s in said if not video_beats.is_reading(s)]
        if kept and len(kept) < len(said):
            scenes[k] = scene.model_copy(update={"narration": " ".join(kept)})
    return board.model_copy(update={"scenes": scenes})


# ===== 6. THE FINISHED VIDEO'S CHECKS (name.check.txt next to every video) =====
# Run on the storyboard as it was drawn (its beats) and the captions file. Each problem
# is (scene number or 0 for the whole video, rule id from RULES, what is wrong).
SMALL_COUNT = 10           # a whole number up to this is a count ("3 levels"), never checked
_NUMBER_TOKEN = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?:/\d{1,2})?|(?<![\w.])\d+(?:,\d{3})*(?:\.\d+)?")


def spoken(board):
    """[(scene number, sentence)] the video says: each scene's beats (else narration),
    then the Predict and Pause cards (scene 0)."""
    out = []
    for k, scene in enumerate(board.scenes, start=1):
        said = [b.sentence for b in scene.beats] or video_beats.split_sentences(scene.narration)
        out += [(k, x) for x in said]
    for text in (board.predict_question, board.predict_answer, board.think_question, board.think_answer):
        out += [(0, x) for x in video_beats.split_sentences(text or "")]
    return out


def _numbers(text):
    return [n.replace(",", "") for n in _NUMBER_TOKEN.findall(str(text or ""))]


def _picture_text(scene, detail=""):
    """Every text a scene's picture shows (its slide's lines, its figure's steps, its
    messages, fields and inputs)."""
    parts = [*scene.explainer_inputs, *scene.sequence_messages, *scene.header_fields, scene.topology_dot,
             *scene.flow_nodes, *scene.graph_edges]
    if scene.diagram_type == "course_slide" and scene.slide_file:
        try:
            import slide_lines
            parts += [line["text"] for line in slide_lines.lines(scene.slide_file, scene.slide_number, False)]
        except Exception as e:
            print(f"  (slide lines of {scene.slide_file}#{scene.slide_number} could not be read: "
                  f"{str(e)[:120]} — the picture text is missing)", flush=True)
    if scene.diagram_type in ("explainer", "anim_explainer") and scene.explainer_kind:
        try:
            info = video_beats.scene_steps(scene, detail or None)
            parts += [str(x) for x in info.get("steps") or []] + [str(info.get("facts") or "")]
        except Exception as e:
            print(f"  (explainer steps of {scene.explainer_kind!r} could not be computed: "
                  f"{str(e)[:120]} — the picture text is missing)", flush=True)
    return " ".join(str(p) for p in parts)


def allowed_numbers(board, plan=None, request="", topic=""):
    """The numbers the video may say: computed by a calculator, written in the plan or the
    topic's key facts, shown on a scene's picture or slide, or given by the student."""
    import json as _json
    import course_facts
    import lesson_plans
    texts = [request, topic, board.video_title]
    if plan is not None:
        facts, values = lesson_plans.computed(plan, request)
        texts += [*facts.values(), *values.values(), lesson_plans.fill(plan.model_dump_json(), values)]
    texts += list(course_facts.facts_for(f"{topic} {request}").values())
    entry = course_facts.key_facts(f"{topic} {request}")
    if entry:
        texts.append(_json.dumps(entry))
    texts += [_picture_text(s, board.detail) for s in board.scenes]
    allowed = set()
    for n in _numbers(" ".join(texts)):
        allowed.add(n)
        if "." in n and "/" not in n and n.count(".") == 1:
            value = float(n)
            allowed.add(f"{value * 100:g}")                   # 0.97 is said as 97 percent
            for places in range(0, 4):
                allowed.add(f"{round(value, places):g}")      # 97.4 said as 97
                allowed.add(f"{round(value * 100, places):g}")
    return allowed


def unexplained_numbers(board, plan=None, request="", topic=""):
    """[(scene, sentence, number)] of numbers said that nothing computed or shown gives."""
    allowed = allowed_numbers(board, plan, request, topic)
    out = []
    for k, sentence in spoken(board):
        for n in _numbers(sentence):
            plain = n.rstrip("0").rstrip(".") if "." in n and "/" not in n and n.count(".") == 1 else n
            if n in allowed or plain in allowed:
                continue
            if n.isdigit() and int(n) <= SMALL_COUNT:
                continue
            out.append((k, sentence, n))
    return out


def unrelated_beats(board, topic, plan=None):
    """[(scene, sentence)] of sentences about another topic of the course: at least 2
    words that belong to other sections' headings, none of the topic's, and none shown in
    the scene or the video's pictures."""
    import topic_scope
    about = plan.topic + " " + " ".join(plan.aliases) if plan is not None else topic
    try:
        own = topic_scope.section_stems(about) | topic_scope.topic_stems(about)
    except Exception as e:
        print(f"  (topic stems of {about[:40]!r} could not be computed: {str(e)[:120]} — no unrelated-beat "
              f"check runs for this video)", flush=True)          # a crash, not a clean result
        return []
    if not own:
        return []
    video = " ".join(" ".join([s.title, *s.bullets, _picture_text(s, board.detail)]) for s in board.scenes)
    shown = {topic_scope._stem(w) for w in topic_scope._tokens(video)}
    out = []
    import lesson_plans
    for k, sentence in spoken(board):
        if k and lesson_plans.scene_written(plan, k - 1):
            continue                          # reviewed words in the plan
        stems = {topic_scope._stem(w) for w in topic_scope._tokens(sentence)
                 if w not in topic_scope._STOP and w not in topic_scope._GENERIC and len(w) > 2}
        if stems & own:
            continue
        other = {s for s in stems if 1 <= topic_scope._df(s) <= 2} - shown
        if len(other) >= 2:
            out.append((k, sentence))
    return out


def repeated(board):
    """[(scene, sentence)] said again: the same words, or the same idea (video_beats.same_idea),
    outside the summary."""
    out, words = [], set()
    last = len(board.scenes)
    said = spoken(board)
    for part in _topic_parts(board):
        computed = {k: video_beats.computed_sentences(board.scenes[k - 1], board.detail) for k in part
                    if 0 < k <= last}
        lines = [s for k, s in said if k in part]
        counts = {}
        for sentence in lines:
            for w in video_beats._idea_words(sentence):
                counts[w] = counts.get(w, 0) + 1
        common = {w for w, n in counts.items() if n >= max(3, 0.15 * len(lines))}   # the topic's own words
        earlier = []
        for k, sentence in said:
            if k not in part or k == last and last > 2 or _topic_summary(board, k) or \
                    k == 1 and getattr(board, "chapter", "") or \
                    sentence in computed.get(k, ()):    # a chapter video's intro: the topics' titles; a working's rows
                continue
            key = re.sub(r"\W+", " ", sentence.lower()).strip()
            if key in words or any(video_beats.same_idea(sentence, e, common) for e in earlier):
                out.append((k, sentence))
            words.add(key)
            earlier.append(sentence)
    return sorted(out, key=lambda x: x[0])


def _topic_summary(board, k):
    """A chapter video's scene k is one topic's own summary (its plan's last scene)."""
    return bool(getattr(board, "chapter", "")) and 1 < k < len(board.scenes) and \
        board.scenes[k - 1].title.lower().startswith("summary")


def _topic_parts(board):
    """[set of scene numbers]: a chapter video's topics (each ends with its summary scene),
    else the whole video as one part. A sentence repeats an idea only within its topic;
    the same words said twice anywhere are still a repeat."""
    n = len(board.scenes)
    if not getattr(board, "chapter", ""):
        return [set(range(1, n + 1))]
    parts, now = [], set()
    for k in range(1, n + 1):
        now.add(k)
        if _topic_summary(board, k):
            parts.append(now)
            now = set()
    if now:
        parts.append(now)
    return parts


def caption_problems(srt_path):
    """[(cue text)] of captions longer than CAPTION_LINES lines in the caption strip."""
    import video_tools
    path = Path(srt_path)
    if not path.exists():
        return []
    cues = [c.strip() for c in re.split(r"\n\s*\n", path.read_text(encoding="utf-8", errors="replace"))]
    out = []
    for cue in cues:
        lines = cue.split("\n")
        text = " ".join(lines[2:]) if len(lines) > 2 and "-->" in lines[1] else ""
        if text and video_tools.caption_width(text) > CAPTION_LINES * video_tools.CAPTION_LINE * 0.98:
            out.append(text)
    return out


def check_video(board, plan=None, request="", topic="", srt=None, zooms=None):
    """[(scene, rule, problem)] of a finished video (C.2 of the restructuring): the plan's
    must_say and never_say, numbers nothing computed or shows, pictures not from the plan
    (or off the topic without one), unrelated beats, repeats, banned phrases, sentences
    without a subject, captions over 2 lines and zooms that cut text."""
    import lesson_plans
    import topic_scope
    found = []
    if plan is not None:
        for k, problem in lesson_plans.problems(plan, board, request):
            found.append((k, "plan", problem))
    else:
        about = f"{topic} {request}"
        for k, scene in enumerate(board.scenes, start=1):
            if scene.diagram_type == "course_slide" and scene.slide_file:
                try:
                    inside = topic_scope.in_section(about, scene.slide_file, scene.slide_number)
                    title = topic_scope.slide_title(scene.slide_file, scene.slide_number)
                except Exception as e:
                    print(f"  (slide {scene.slide_file}#{scene.slide_number} could not be checked against "
                          f"{about[:40]!r}: {str(e)[:120]} — the slide is assumed to be in the section)", flush=True)
                    inside, title = True, ""
                if not inside and not topic_scope._has(title, topic_scope.section_stems(about)):
                    found.append((k, "pictures", f"slide {scene.slide_number} ({title[:40]}) is not about the "
                                                 "topic"))
            for problem in (off_topic(scene), unfit_example(scene)):
                if problem:
                    found.append((k, "pictures", problem))
    for k, sentence, n in unexplained_numbers(board, plan, request, topic):
        found.append((k, "numbers", f"{n} in '{sentence[:70]}' is not a computed or shown number"))
    for k, sentence in unrelated_beats(board, topic or request, plan):
        found.append((k, "on topic", f"'{sentence[:80]}' is about another topic"))
    for k, sentence in repeated(board):
        found.append((k, "no repeats", f"said again: '{sentence[:80]}'"))
    about = video_beats.video_about(f"{topic} {request}")
    by_scene = {}
    for k, sentence in spoken(board):
        by_scene.setdefault(k, []).append(sentence)
    for k, said in by_scene.items():
        scene = board.scenes[k - 1] if k else None
        for sentence in said:
            if is_filler(sentence):
                found.append((k, "filler", f"'{sentence[:80]}'"))
            elif internal_talk(sentence) and not (scene and sentence in video_beats.computed_sentences(scene, board.detail)):
                found.append((k, "how it is made", f"'{sentence[:80]}'"))      # (the rows of AES's State are its own)
        reviewed = bool(k) and lesson_plans.scene_written(plan, k - 1)
        for j, reason in padding(said, scene, about):
            if reviewed and "analogy" in reason:
                continue                      # a comparison the lesson plan's own words make, before a definition
            if not is_filler(said[j]):
                found.append((k, "why" if "why" in reason else "analogies" if "analogy" in reason else
                              "consequences" if "consequence" in reason else "basic words", f"'{said[j][:70]}': {reason}"))
        for sentence in subjectless(said):
            found.append((k, "subject", f"'{sentence[:80]}'"))
    for text in caption_problems(srt) if srt else []:
        found.append((0, "captions", f"over {CAPTION_LINES} lines: '{text[:80]}'"))
    for z in zooms or []:
        if z.get("cut"):
            found.append((0, "zoom", f"the zoom on {z['line']} cuts {', '.join(z['cut'])} ('{z['sentence'][:50]}')"))
    return found


def check_text(found, board=None, plan=None, seconds=None):
    """The check as the .check.txt file says it."""
    head = [f"video: {board.video_title}" if board is not None else "",
            f"lesson plan: {plan.topic}" if plan is not None else "lesson plan: none (" +
            "No lesson plan for this topic yet - please check this video before sharing.)",
            f"length: {seconds:.0f} s" if seconds else "",
            f"problems: {len(found)}", ""]
    rows = [f"[scene {k}] {rule}: {problem}" if k else f"[video] {rule}: {problem}" for k, rule, problem in found]
    return "\n".join([h for h in head if h is not None] + (rows or ["no problems found"])) + "\n"


def write_check(out_file, board, plan=None, request="", topic=""):
    """Checks a finished video and writes name.check.txt next to it; the problems."""
    import video_tools
    out_file = Path(out_file)
    found = check_video(board, plan, request, topic, out_file.with_suffix(".srt"), list(video_tools.ZOOM_LOG))
    seconds = None
    try:
        import json as _json
        data = _json.loads(out_file.with_suffix(".json").read_text(encoding="utf-8"))
        seconds = (data.get("seconds") or None)
    except Exception:
        pass
    seconds = seconds or video_seconds(out_file)
    out_file.with_suffix(".check.txt").write_text(check_text(found, board, plan, seconds), encoding="utf-8")
    print(f"  (video checked: {len(found)} problems, {out_file.with_suffix('.check.txt').name})", flush=True)
    return found


def video_seconds(path):
    """The length of a video file in seconds, or None."""
    try:
        import binaries
        return binaries.media_seconds(str(path), default=None)
    except Exception:
        return None


if __name__ == "__main__":
    print(policy_text())


import video_beats  # noqa: E402  (last: these modules import the rules above)
