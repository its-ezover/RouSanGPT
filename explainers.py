"""The two explainer tools the AI uses for course pictures and animations.

The kinds come from crypto_visuals.py and net_visuals.py (see visual_kit.py). Two
tools for all of them keep the request to the AI small; their descriptions list
every kind with the inputs it needs.
"""
import crypto_visuals  # noqa: F401  (registers the cryptography kinds)
import cipher_steps  # noqa: F401  (AES, modes, PRNGs, RC4, RSA: chapters 6 to 9)
import net_visuals  # noqa: F401  (registers the networking kinds)
import hierarchy_visuals  # noqa: F401  (anything built in levels)
import visual_kit as vk


def _run(kind, inputs, name, save):
    try:
        visual = vk.build(kind, inputs)
    except (ValueError, ZeroDivisionError, OverflowError) as e:
        return {"error": str(e)}
    return save(visual, name or str(kind))


def draw_explainer(kind: str, inputs: list[str], name: str = "") -> dict:
    return _run(kind, inputs, name, vk.save_still)


def animate_explainer(kind: str, inputs: list[str], name: str = "") -> dict:
    return _run(kind, inputs, name, vk.save_animation)


_COMMON = """
kind: one of the kinds below. inputs: text values, written exactly (numbers as
text). Give [] to show the lecture slides' own example for that kind. name: a short
file name without spaces (optional). Every number and letter in the picture is
calculated by the course tools, so it is always right; the result also says what it
shows, to explain it to the student step by step.

Computer Networks kinds:
{net}

Cryptography kinds:
{crypto}"""

_DRAW = (
    "Draw a course picture in the style of the lecture slides: step tables, timing\n"
    "diagrams, charts, cipher pictures and bit-level pictures, for Computer Networks and\n"
    "Cryptography. Use it whenever a picture helps explain a calculation, an algorithm,\n"
    "a protocol in action or a cipher (and for cryptography, instead of a\n"
    "message-sequence diagram).")
_ANIMATE = (
    "Make an ANIMATION (a short silent video) of a course picture: the same kinds as\n"
    "draw_explainer, built step by step (table rows one by one, packets moving, letters\n"
    "encrypted one at a time, a chart growing). Use it when the student wants to SEE\n"
    "the process happen.\n\nkind, inputs and name: exactly as in draw_explainer (its description lists\n"
    "every kind and the inputs it needs; [] shows the slides' own example).")


def descriptions(subject="both"):
    """The two tools' descriptions with the kinds of one subject ('networks', 'crypto' or
    'both'). The list of kinds is long, so it is only in the first one."""
    def kinds(course):
        return vk.kinds_text(course) if subject in (course, "both") else "(not sent now: call more_tools_needed)"
    return {"draw_explainer": _DRAW + _COMMON.format(net=kinds("networks"), crypto=kinds("crypto")),
            "animate_explainer": _ANIMATE}


draw_explainer.__doc__ = descriptions()["draw_explainer"]
animate_explainer.__doc__ = descriptions()["animate_explainer"]

EXPLAINER_TOOLS = [draw_explainer, animate_explainer]
