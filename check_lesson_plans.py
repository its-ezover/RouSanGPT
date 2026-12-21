"""Shows a lesson plan as the student hears it, and what is wrong with it.

    python check_lesson_plans.py dns nat          each scene's sentences, with the step each one draws
    python check_lesson_plans.py --problems       only the problems, of every plan
    python check_lesson_plans.py --problems dns   ... or of these

No AI, no internet, nothing is rendered. Exit code 1 when a plan has problems.
"""
import contextlib
import io
import sys


def look(plan, name, show):
    import lesson_plans as L
    import plan_router
    import video_beats
    import video_rules
    import video_tools
    wrong = []
    plan = plan_router.concrete(plan, strict=False)
    plan = plan.model_copy(update={"key": L.remember(plan)})
    board = video_tools.built_step_by_step(L.write_board(plan, plan.topic, "", "detailed"))
    scenes = []
    for k, (scene, planned) in enumerate(zip(board.scenes, plan.scenes)):
        last = k == len(board.scenes) - 1
        wrong += [(k + 1, x) for x in L.hard_to_follow(planned, last)]
        for pattern in L.scene_patterns(plan, k):
            if not L.re.search(pattern, planned.narration, L.re.I):
                wrong.append((k + 1, f"must_say not said: {pattern}"))
        beats = video_tools._fixed_beats(scene, "detailed", planned.points) or []
        steps = video_beats.scene_steps(scene, "detailed")["steps"]
        told = {b.step for b in beats}
        if planned.picture.startswith("anim_message_exchange"):
            wrong += [(k + 1, f"no sentence tells the arrow: {steps[i]}") for i in range(len(steps)) if i not in told]
        scenes.append(scene.model_copy(update={"beats": beats, "narration": " ".join(b.sentence for b in beats)}))
        if show:
            print(f"\n## {k + 1} {scene.title}   [{planned.picture}] {scene.bullets}")
            for b in beats:
                print(f"   {b.sentence}" + (f"      <- {steps[b.step][:70]}" if b.step >= 0 else ""))
    board = board.model_copy(update={"scenes": scenes})
    fixed, left = video_tools.without_wrong_numbers(board, plan, "", plan.topic)
    kept = {b.sentence for s in fixed.scenes for b in s.beats}
    wrong += [(k + 1, f"a number nothing gives: {b.sentence[:90]}") for k, s in enumerate(scenes) for b in s.beats
              if b.sentence not in kept]
    wrong += [(k, f"{rule}: {text}") for k, rule, text in video_rules.check_video(fixed, plan, "", plan.topic)]
    return wrong


def main(args):
    import lesson_plans as L
    only = [a for a in args if not a.startswith("-")]
    show, bad, quiet = "--problems" not in args, 0, io.StringIO()
    for file, plan, _ in L.all_plans(True):
        if only and file.stem not in only:
            continue
        if show:
            print(f"\n==== {file.stem}: {plan.topic}")
        with contextlib.redirect_stdout(sys.stdout if show else quiet):
            wrong = look(plan, file.stem, show)
        bad += bool(wrong)
        for k, text in wrong:
            print(f"!! {file.stem} scene {k}: {text}")
    print(f"\n{bad} plans with problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
