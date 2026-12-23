# How to add lessons, animations and questions

Everything a topic needs is in text files. You don't have to touch any code. After every change, run the check that is named at the end of each part. It tells you the line and the mistake.

| You want | The file | Check it with |
|---|---|---|
| An animation, in the course guide and in the topic's lesson | `lesson_plans/films/<any name>.txt` | `python tests/check_pictures.py <topic>` |
| A lesson with a file of its own, for effects that an animation file can't do | `lesson_plans/live/<topic>.json` | `python lesson_player.py check <topic>` |
| Practice questions about ideas | `lesson_plans/questions/<any name>.txt` | `python tests/test_guide.py` |
| What a whole chapter says about a section without an animation | `lesson_plans/more/<any name>.txt` | `python tests/test_chapters.py` |
| A new topic, or a whole course | One folder with four text files: [add-a-course.md](add-a-course.md) | `python add_course.py check <course>` |

`<topic>` is the topic's short name in `course_map.json`, for example `go_back_n`.

**Every topic has a spoken lesson.** `short_lessons.py` puts it together from what the topic already has:

1. Packo says the first sentences of the topic's text. (If they don't fit, write better ones in `OPENING` in `short_lessons.py`.)
2. The animations play one after the other, and the voice reads their captions. So a caption is a sentence for the ear.
3. The first question of the topic's practice comes, ready to click.
4. "Remember" shows the points of the topic's summary.

So if you add an animation, the lesson gets better, too. Follow the slides of the topic, one animation for each idea, and leave no small detail out. Three topics have a file of their own instead (section 1). After any change, record the voice again (see below).

**Every chapter can be played as one lesson**, too. It opens with a few words about the chapter (`OPENINGS` in `chapter_lessons.py`), plays all topics, and closes. A section without an animation is told by Packo. Those sentences are in `lesson_plans/more/` (all sections of our own courses are drawn, so it's empty now): under `# topic`, one line for each section, `number: what he says`. The number is the section of the topic, counted from 0, as in `# nat/2` below.

**A lab is a course of its own** (`netlab`, `infolab` and `seclab` in `COURSES`), with chapters from 1 on and the week of the syllabus in place of a section of the book. Chapter 0 means the whole lab. The tools of the crypto course are its chapter 40. A section of a practical topic can also have `"steps"` (a list of things to do) and `"code"` (lines of a command line: a line that starts with `$ ` is typed by you, the others are answers). What a student should read first stands in `needs.py`.

---

## 1. A lesson with a file of its own

A lesson has **scenes**. A scene has **beats**. A beat is one or two spoken sentences, and what happens on the screen at that moment.

```json
{
  "topic": "encapsulation",
  "title": "Encapsulation",
  "source": "Chapter 1, slide 62",
  "scenes": [
    {
      "title": "Down the layers",
      "stage": "packet",
      "setup": { "devices": [ ... ], "message": "GET /index.html" },
      "beats": [
        {
          "say": "The transport layer adds the first header, with the port numbers.",
          "do": [
            ["go", "source", "transport", "@layer"],
            ["wrap", "ports", "port numbers", "@adds"]
          ]
        }
      ]
    }
  ],
  "remember": ["Every layer adds its own header.", "The receiver takes them off in the opposite order."],
  "mistake": "A router does not open the whole packet. It only reads up to the network header.",
  "check": { "question": "Which header has the port numbers?", "answer": "The transport header." }
}
```

- `say` is read by the voice. Write it the way you would say it.
- `do` is a list of actions. `"@adds"` means: at the moment when the voice says "adds".
  - `"@adds#2"`: the second time the word is said in this beat.
  - `"@adds+0.5"`: half a second later.
  - `"@end"`: when the beat is over. Without an `@`, the action happens at the start.
- `"continues": true` in a scene keeps the picture of the scene before it.
- `"numbers"` (optional) lets a calculator fill in the values, so nothing is worked out by hand. See `lesson_plans/live/tcp_congestion_control.json`.

**A question to click** goes into a beat. The lesson waits there. Every wrong choice says why it is wrong:

```json
{ "say": "Packet 2 is lost. Which packets are sent again?",
  "question": { "answer": 1, "choices": [
    { "text": "Only 2", "why": "That is Selective Repeat." },
    { "text": "2, 3, 4 and 5", "why": "Yes. The receiver threw 3, 4 and 5 away." } ] } }
```

`"answer": 1` is the second choice, because counting starts at 0.

### The stages and their actions

| Stage | What it shows | Its own actions |
|---|---|---|
| `network` | Devices, links, travelling packets, tables, queues, a window, a chart | `send from to label`, `broadcast from label`, `note device text`, `table device title [columns] [rows]`, `row device [cells]`, `mark device row`, `queue device n`, `drop device label`, `cut a b`, `window n`, `round n first`, `slots n`, `rule text`, `chart point`, `threshold n`, `event round text`, `phase from to name`, `inset dup` or `inset timeout` |
| `timeline` | Computers with time going down | `send label {options}`, `ack label {options}`, `window first`, `got label`, `throw label`, `timer host label`, `timeout text`, `stop`, `note host text` (the hosts are 0, 1, 2), `gap pixels`, `flash from to` |
| `packet` | A packet that goes down and up the layers | `go device layer`, `wrap key name`, `unwrap`, `name text`, `read key`, `note device text`, `stray` (it gets stuck on the wire), `lost question`, `home`, `envelope n` |
| `wire` | Packets on a link, as long as they really are | `go row`, `say row text` |
| `bus` | Stations on one cable, signals that collide | `talk station seconds`, `note station text` |
| `board` | Boxes, arrows between them, header fields | `arrow a b label`, `send a b label`, `note box text`, `field name text`, `move box x y`, `shift dx boxes…` (for example a register that shifts) |
| `terminal` | A command line that types by itself: Linux, a router, Python | `type command [prompt]`, `out line`, `mark line kind`, `light line`, `note line text kind`, `clear` |
| `talk` | Packo, large, with a few points beside him | `part number` |
| `table` | A worked example, line by line. Cells that are still to come are soft bars, so the student sees how much is left | `row line`, `cell line column`, `fly line column to-line to-column`, `mark line column kind`, `note line text`, `calc text` |

`show`, `hide` and `light` work on the stages with devices or boxes.

**Packo acts by himself** (`web/player/acting.js`). He bounces a little on every word, looks at whatever happens on the stage, nods at the end of a sentence, and shakes his head at "never". His hands know about 90 words: "everybody" opens his arms, "secret" puts a finger to his lips, "first" shows one finger. A lost packet or a red note makes him start. So you only need to write the big moments. To teach his hands a new word, add it to `HANDS`.

These work on every stage: `mood calm|happy|thinking|surprised|worried|proud`, `wave`, `cheer`, `think`, `shrug`, `point <thing>`, `ask <question>` and `answered`, `compare <big text> <small text>`, `keep <text to remember>`.

### The voice

The voice of a lesson is recorded once and comes with the app, so a lesson starts at once and needs no internet. It is one sound file, exactly as long as the lesson:

```bash
python lesson_player.py record <topic>      # needs the natural voice (Settings > Voice)
python lesson_player.py record              # every lesson whose words have changed
```

If you change a sentence, also in a short lesson, record the lesson again. `python lesson_player.py check` says when you forgot it. If you can't record now, run `python lesson_player.py waiting`: it throws away the recordings that no longer fit, and these lessons play with captions only, until you record them. How a word or a sign is said stands in `spoken.py` ("cwnd" is said "congestion window"), and how a name sounds in `natural_voice.py`.

**Many lessons at once.** One computer needs hours for a whole course. GitHub can do it on twenty computers at the same time: write `teacher` (the voice of the app, only for lessons without a fitting recording) or `packo` (Packo's own voice, Supertonic 3) into `studio/WHO`, and push to the branch `voices`. After about half an hour, the recordings are in that branch. The programs are in `studio/`, the plan for GitHub is `.github/workflows/voices.yml`.

### How to write a good one

1. One question and one example, from the first scene to the last.
2. Start with the problem. The definition comes when the student needs it.
3. One idea in each beat, and something changes on the stage in every beat.
4. No lists of bullets. The stage shows things, labels and numbers.
5. A lecture slide is never the picture.
6. Show the common mistake, and why it is wrong.
7. One question to click in the middle.
8. Take the numbers from a calculator, never from your head.

---

## 2. An animation

One file can have many. Each one starts with its topic, the section of that topic, the stage and a title:

```text
# nat/2 network | A packet leaves the home
node pc laptop .08 .5 | 10.0.0.1
node nat router .5 .5 | NAT router
node web server .92 .5 | 128.119.40.186
link pc nat
link nat web

> Your laptop sends a packet. The source address is private.
send pc nat "from 10.0.0.1"
> The router writes its own address on it, and remembers who sent it.
send nat web "from 138.76.29.7"
```

- `node name icon x y | label`. `x` and `y` go from 0 to 1, from left to right and from top to bottom.
- Lines that start with `>` are the captions. Under each caption are the actions of that moment.
- `## network | Another title` starts a second scene.

The other lines at the top of an animation:

| Line | For the stage | Example |
|---|---|---|
| `host icon \| name` | `timeline` | `host laptop \| Host A` |
| `box name x y w h \| text \| small text` | `board` | `box tcp .5 .3 300 90 \| TCP \| reliable` |
| `grid m x y dx dy w h \| a b c \| d e f` | `board` | A table of boxes `m1`, `m2`, and so on. `_` leaves a place free |
| `row field:bits \| field:bits` | `board` | `row source port:16 \| destination port:16` |
| `table kind \| input \| input {options}` | `table` | `table gcd \| 710 \| 310`: the app's own calculator fills in the columns and lines, so the numbers are always right |
| `columns a \| b`, `cells 1 \| 2` | `table` | A table that you write yourself |
| `set {...}` | all | Any other setting, for example a chart, or `set {"prompt": "R1#"}` for `terminal` |

**When something happens** stands at the end of an action, like in a lesson file: `send a b "data" @arrives` waits for the word "arrives" in the caption, `@data#2` for the second "data", `+0.5` for half a second after the beginning, and `@data+0.5` for both. If nothing moves for more than seven seconds, the check complains.

A worked example looks like this:

```text
# divisibility_gcd/3 table | The gcd of 710 and 310
table gcd | 710 | 310 {"names": ["a", "b", "fits", "left over"]}
> 310 fits 2 times into 710, and 90 is left over.
cell 1 1
cell 1 2
cell 1 3 @fits
cell 1 4 @90
> Everything moves one place to the left.
fly 1 2 2 1
fly 1 4 2 2 @place
```

The options are `names` (your own column names), `only` (the columns to show, `[1, 3]`) and `first` (so many lines).

A command line looks like this. Lines count from 1, and inside a command you write quotation marks as “ and ”, because the normal ones hold the command together:

```text
# openssl_hash/1 terminal | One command, one hash
> First we make a small letter, with one sentence in it.
type "echo “Meet me at the library at 5.” > letter.txt"
> Now the hash. The answer has 64 hex digits.
type "openssl dgst -sha256 letter.txt" @hash
out "SHA2-256(letter.txt)= 8062a49e298a5c22…" @answer
mark 3 good @digits
```

Try every command yourself first, and copy the real answer.

`# go_back_n/3 live 2-3` shows scenes 2 to 3 of the live lesson, so you don't draw the same thing twice. (Counting starts at 0.)

---

## 3. Questions

```text
# cia_triad
? A hacker changes the amount on your bank transfer. Which goal is broken?
+ integrity | Data must not be changed without permission.
- confidentiality | That would be: somebody reads it.
- availability | That would be: the bank cannot be reached.
! Was something read, changed, or switched off?
```

`?` is the question, `+` the right answer, `-` a wrong one, and `!` a hint (you can leave the hint out). After the `|` comes the reason. A good wrong answer is a mistake that students really make, and its reason explains that mistake.

Questions with numbers are Python functions in `practice_networks.py` and `practice_crypto.py`. They make new numbers every time and work out the wrong answers from typical mistakes (bits and bytes mixed up, 1 forgotten, and so on).

---

## 4. Lessons that the AI makes

When a student asks for a lesson about something that isn't in the guide, `own_lessons.py` asks the AI for one. The AI doesn't write code. It fills in a form: the words, and for each animation one of four stages (`network`, `timeline`, `board`, `table`) with its things and actions. Then the program

1. places the devices and boxes itself, so that nothing overlaps,
2. checks every action, sends the mistakes back to the AI once, and leaves out what is still wrong,
3. records the voice on this computer, and saves everything in the data folder (`own_lessons/`).

If fewer than two good animations are left, the student gets a written answer instead.

You can take such a lesson as a first draft for a real one: read it, compare it with the book, and write it as an animation file.
