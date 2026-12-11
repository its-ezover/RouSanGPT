import agent
import video_tools


def read_question():
    """Read what the student types. /paste for multi-line text, /voice for the microphone."""
    first = input("You: ")
    if first.strip().lower() == "/paste":
        print("Paste your text now, then type /end on a new line and press Enter.")
        lines = []
        while True:
            line = input()
            if line.strip().lower() == "/end":
                break
            lines.append(line)
        return "\n".join(lines)
    if first.strip().lower() == "/voice":
        from voice import record_until_enter, transcribe
        text = transcribe(record_until_enter())
        print("  You said:", text)
        if not text or text == "[no speech]":
            return ""
        return text
    return first


def show_plan(plan):
    print(f"\n  Video plan: {plan['video_title']}")
    for n, scene in enumerate(plan["scenes"], start=1):
        print(f"    {n}. {scene['title']}  ({scene['picture']})")
    if plan.get("question"):
        print(f"    Question at the end: {plan['question']}")


def approve_plans(session, result):
    """A video plan (plan step F1): make it, or change it, until the student decides."""
    while result.get("plans"):
        plan = result["plans"][-1]
        show_plan(plan)
        answer = input("\n  Make it? (y / type a change / Enter to skip): ").strip()
        if not answer:
            return
        if answer.lower() in ("y", "yes", "make it", "ok"):
            print("  (making the video: two to four minutes...)", flush=True)
            made = video_tools.render_draft(plan["draft_id"], on_status=lambda m: print(f"  ({m})", flush=True))
            print("\nRouSanGPT:", made.get("error") or f"Your video is ready: {made['saved_to']}\n")
            return
        print("\n  (changing the plan...)", flush=True)
        result = session.ask(f"Change the video plan: {answer}\n\n(video plan draft_id {plan['draft_id']})")
        print("\nRouSanGPT:", result["reply"])


print(f"Slides: {len(agent.SOURCES['slides'])} | Homework files: "
      f"{len(agent.SOURCES['homework'])} | Books/other: {len(agent.SOURCES['other'])}")
print(f"Answer-key files hidden from the tutor: {len(agent.SOURCES['answers'])}")
print("\nRouSanGPT is ready!")
print("Type your question and press Enter.")
print("  /paste  - for text with several lines")
print("  /voice  - to ask with your microphone")
print("  quit    - to exit (or press Ctrl+C)")
print("Wait for the next 'You:' before typing again.\n")

session = agent.Session()
try:
    while True:
        question = read_question()
        if question.strip().lower() == "quit":
            print("Bye!")
            break
        if not question.strip():
            continue
        print("\n  (thinking...)", flush=True)
        try:
            result = session.ask(question)
            print("\nRouSanGPT:", result["reply"])
            if result["tools"]:
                print("\nTools used:", ", ".join(result["tools"]))
            print("\nSearched in:")
            for s in result["sources"]:
                print(f"  - [{s['kind']}] {s['source']} - {s['location']}")
            print()
            approve_plans(session, result)
        except Exception as e:
            print("\nSomething went wrong:", str(e)[:200], "\n")
except (KeyboardInterrupt, EOFError):
    print("\nBye!")