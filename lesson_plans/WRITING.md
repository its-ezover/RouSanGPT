# How to write a lesson plan's narration

The narration is read aloud, word for word, over a picture. The listener is a student who
meets the topic for the first time, cannot stop the voice, and reads English as a second
language. **Teach it. Do not summarise the textbook.** `aes_subbytes.json`,
`extended_euclid_inverse.json` and `finite_fields_gf_2n.json` (in `drafts/`) show the style.

## Each scene
1. **Start from a problem or a question**, not from a definition. ("But where do the numbers
   in that table come from?")
2. **Give one small, concrete case first**, with real names and numbers, then the general rule.
3. **Say why** each thing is done, and what would go wrong without it.
4. **Explain a term in everyday words the moment it is first used.** Never use a term the video
   has not explained, and never a formula without saying what it does.
5. **Work things out.** Never only give a result: say the steps that lead to it.
6. **One idea a sentence**, 8 to 16 words, 30 at the very most. Short, plain verbs. No lists of
   more than three things in one sentence, no semicolons, no brackets.
7. Scenes follow from each other: a scene starts from what the one before it left open.
8. About 6 to 11 sentences a scene. A video has 5 to 9 scenes, the last is `Summary: ...`
   (3 or 4 sentences and its own 3 or 4 bullets: the ideas to keep, not leftovers of examples).

An everyday comparison is welcome when it is exact; say it in one sentence and go on.

## The picture and the words belong together
- The words must tell what is on the screen, in the same order.
- `anim_message_exchange:<name>`: one arrow is drawn for each message (video_tools.SEQUENCES and
  course_sequences.py). Tell every arrow, in order, with the arrow's own words, one sentence each.
  Say general remarks before the first arrow or after the last one.
- `explainer:hierarchy`: one level is drawn at a time, from the top. Tell the levels in order.
- `anim_explainer:<kind>` (tables worked out row by row): at Detailed the app itself says the
  rows between your sentences, so write what the table is for, what its columns mean and the
  rule, then the result in a last sentence that names the numbers of the result. Do not start
  that sentence with a word that points back ("That", "It", "So").
- `course_slide`: use the slide's own words for what you point at, so the right line is lit.
- `none`: 2 to 4 bullets, each at most 45 characters, each told by a sentence, in order.

## What must stay true
- Every fact and number comes from the old narration, the slide, or the calculator. Add no new
  fact unless you are certain of it and it is standard textbook knowledge. Never invent numbers:
  an example's sums must be right.
- `{name}` is a calculator's value: keep using it, never write its number out by hand.
- Each `must_say` pattern (a regular expression) must still be found in the scene's narration.
- Never say anything of `never_say`. The prediction must be answerable and must not be answered
  before its scene. Nothing about the video itself ("this slide", "row 3", "the box").
