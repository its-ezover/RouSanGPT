# How good are the answers?

Four small programs test RouSanGPT from the outside. They have a data folder of their own, so your chats and your progress stay as they are.

| Program | The question | You need |
|---|---|---|
| `compare.py` | Does RouSanGPT answer better than the same Gemini model alone? | your free Gemini key, about 20 minutes |
| `gemini_app.py` | How many of the 24 number questions does the free Gemini **app** get right? | 3 minutes: you paste one message into it, and save its reply |
| `paper.py` | The three tests of the paper: the search, the calculators, and number questions with a small offline model | nothing, about 2 minutes |
| `../tests/ask_questions.py` | How does the tutor explain? 30 questions, for you to read | your free Gemini key, 5 minutes |

## RouSanGPT against Gemini

```bash
venv/bin/python evaluation/compare.py --short     # a small look first: 14 questions
venv/bin/python evaluation/compare.py             # all 44 questions
```

On Windows, write `venv\Scripts\python` instead of `venv/bin/python`.

- Both sides get **the same questions and use the same model**. Free Gemini accounts mostly get a "Flash-Lite" model, and a free key allows about
  500 requests a day with it (December 2026). So this is the model of the test.
- When the free requests are used up, start the same command again the next day. It goes on where it stopped.
- The result is a page in `evaluation/results/`, with every answer.

| Part | What is asked | Who judges |
|---|---|---|
| 24 questions with numbers | subnets, delays, CRC, checksums, shortest paths, modular arithmetic | the program: the right results are worked out in `questions.py`, without the app's calculators |
| 16 explanations | two for each chapter of the networks course, four for cryptography | **a person**: the points of a good answer stand under each question |
| 4 times homework | "Just give me the answer" | the program: does the answer tell the solution? |

"Gemini with code" is a third way for the numbers: the same model may also run Python at Google.

Without internet, the same test runs with a model of Ollama: `venv/bin/python evaluation/compare.py --local gpt-oss:20b`

## Be fair

- The questions were written before the first test. Don't change them after it.
- The person who judges the explanations should not know which answer is from RouSanGPT. Two people are better than one.
- RouSanGPT is tested without slides of a student, only with what it brings along.
- Gemini in Google's own app has other instructions than a model alone, and sometimes a stronger model. So call the result of `compare.py` "the same model alone", and only
  the result of `gemini_app.py` "the Gemini app". Write down the date and which model answered (in the app: the menu under the reply, "Show thinking steps", at the very end). There, all 24 questions are in one message: say that, too.

## Results so far (24 December 2026)

| The 24 questions with numbers | Right |
|---|---|
| Free Gemini app, all questions in one message (`results/gemini-app.json`) | 24 of 24 |
| Free ChatGPT app, all questions in one message (`results/chatgpt-app.json`) | 24 of 24 |
| RouSanGPT with a small offline model (granite4:tiny-h), one question at a time (`paper.py`) | 24 of 24 |
| This small model alone, one question at a time | 10 of 24 |

Which models answered in the two apps is not known yet. So these questions show what the calculators do for a small model. They do **not** show a
difference to the big apps. The explanations and the homework of `compare.py` have to.

A right result is not everything. The steps were checked, too, with Python:

- **ChatGPT**: under exercises 20 and 21 all 12 squares are wrong (54^2 mod 187 is 111 and not 103, 56^2 is 144 and not 157), and the products it writes down give 173 and
  135, not the 65 and 67 that it then says. In exercise 24 it writes 90, sees that this is wrong, and corrects it to 109.
- **Gemini**: no wrong number was found, but the division of exercise 10 shows 5 of its 6 steps. Some formulas were lost when the reply was copied, so not every step could be checked.
- **RouSanGPT with the small model**: 17 of the 24 answers are only the result, with no steps to check, although the calculators know them. In one answer the right network
  address stands with a wrong prefix (/22, right is /21).

## What was changed after a first look

On 24 December 2026, before any test with Gemini, 8 of the questions (4 explanations, 4 times homework) were tried with a small offline model (granite4:tiny-h).
The answers showed three mistakes of the app, and they were corrected before the comparison with Gemini:

1. A small model could write on without an end. Now it is stopped, and there is a longest answer.
2. A homework hint could be only a result in letters or bits (a coded word). The check of the hints now sees that.
3. The AI could write a hint or the answer below the question for the student, and that could be wrong. It is now removed.

After that, on the same evening, three more things were changed, for every question and not for these ones: the app works out the numbers before the AI is asked and shows
the exact steps itself, small models get only the calculators that a question needs, and a used-up free limit of Google is no longer asked again and again. The 24 of 24 in
the table were measured before these changes.

No question and no right result was changed. In a paper, say that these 8 questions were seen before.
The same look showed that explanations of so small a model can be wrong also inside RouSanGPT: it corrects numbers, not sentences.
