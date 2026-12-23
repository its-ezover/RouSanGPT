# Lessons that wait

Network Security (NES 453, 23 topics) and the Network Security Lab (NES 456, 17 topics) were taken out of the
course guide on 2026-12-23. Nothing is lost: everything that belongs to them is in this folder, in the same
places as in the app. The folder is not part of the installed program, and the app never looks into it.

| Here | Goes back to |
|---|---|
| `course_map.json` | the topics, into `topics` of the `course_map.json` of the app |
| `lesson_plans/drafts`, `lesson_plans/films`, `lesson_plans/questions`, `lesson_plans/live` | the same folder of the app |
| `web/guide/firewall.js` | the lab "Build a firewall": its rules into `netsim.js`, the rest into `lab2.js` |
| `tests/test_firewall.js` | `tests/test_labs.js` |

The lists in the code (`COURSES`, `CODES`, `LABS`, `SECRETS`, `_NAMED` and `_NOT_HERE` in `course_map.py`, the sentences in
`course_guide.py`, `chapter_lessons.py` and `short_lessons.py`, `needs.py`, `EVERYDAY` in `topic_pack.py`) are easiest to
bring back with git: `git diff v3.0.1 -- course_map.py course_guide.py chapter_lessons.py short_lessons.py needs.py topic_pack.py`
shows what was there.
