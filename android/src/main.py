"""RouSanGPT for Android: the screens (made with Flet).

A calm chat layout: a big greeting on an empty chat, your messages in soft
bubbles, the tutor's answers as plain full-width text, a rounded message box at
the bottom, and a side menu with your chats and the settings.

Try it on the PC first:   flet run          (from the android folder)
Make the APK:             flet build apk    (or: bash build_apk.sh)
"""
import json
import threading

import flet as ft

import chat_store
import gemini_models
import gemini_rest
import quiz_rules
import materials
import mobile_agent

KEY = "rousangpt.gemini_key"           # where things are saved on the phone
OLD_CHAT = "rousangpt.chat"            # the single saved chat of version 1.0
LANG = "rousangpt.language"
LANGUAGES = {"auto": "Auto", "english": "English", "arabic": "عربي"}
SUGGESTIONS = [
    ("🧮", "Subnet 192.168.1.0/26"),
    ("🔐", "Explain the Playfair cipher"),
    ("📝", "Give me a quiz on TCP"),
    ("🔑", "Find 7⁻¹ mod 26 step by step"),
    ("📡", "شو الفرق بين TCP و UDP؟"),
]

# Warm neutral colours (light and dark) with RouSanGPT's indigo as the accent.
# This Flet version cannot name every Material 3 colour, so: CARD (the message box,
# suggestion chips) lives in secondary_container, and BUBBLE (your messages) in
# surface_variant, which Flutter uses for SURFACE_CONTAINER_HIGHEST.
ACCENT, ACCENT_DARK = "#4F5BD5", "#8C95F0"
LIGHT = ft.ColorScheme(
    primary=ACCENT, on_primary="#FFFFFF",
    surface="#F8F7F4", on_surface="#1F1E1C", on_surface_variant="#6B6862",
    secondary_container="#FFFFFF", on_secondary_container="#1F1E1C", surface_variant="#ECEAE4",
    outline="#8A8780", outline_variant="#DEDBD3")
DARK = ft.ColorScheme(
    primary=ACCENT_DARK, on_primary="#14152B",
    surface="#1F1E1C", on_surface="#ECEAE4", on_surface_variant="#A9A69F",
    secondary_container="#2A2926", on_secondary_container="#ECEAE4", surface_variant="#353430",
    outline="#8A8780", outline_variant="#3D3C38")
CARD = ft.Colors.SECONDARY_CONTAINER
SERIF = "serif"          # Android's built-in serif font, for the big titles


def logo(size):
    """The one-colour logo (assets/logo.png is white), tinted with the accent colour."""
    return ft.Image(src="logo.png", width=size, height=size, color=ft.Colors.PRIMARY,
                    color_blend_mode=ft.BlendMode.SRC_IN)


def main(page: ft.Page):
    page.title = "RouSanGPT"
    page.theme_mode = ft.ThemeMode.SYSTEM
    page.theme = ft.Theme(color_scheme=LIGHT, use_material3=True)
    page.dark_theme = ft.Theme(color_scheme=DARK, use_material3=True)
    page.bgcolor = ft.Colors.SURFACE
    page.padding = 0

    store = page.client_storage
    chats = chat_store.ChatStore()
    # the models: the key on this phone, kept next to the chats, checked in the background
    gemini_models.configure(lambda: store.get(KEY) or "", file=chat_store._data_dir() / "gemini_models.json")
    gemini_models.keep_up_to_date(gemini_rest.RestClient(lambda: store.get(KEY) or ""))
    # open the course materials in the background, so the first question is fast
    threading.Thread(target=materials.warm_up, daemon=True).start()

    # the chat on screen: its id in the history (None until the first question),
    # its title, the Gemini session, and the messages shown (for saving)
    state = {"chat_id": None, "title": "", "session": None, "shown": [], "busy": False}

    # version 1.0 kept one chat in client_storage: move it into the history once
    if store.contains_key(OLD_CHAT):
        try:
            old = json.loads(store.get(OLD_CHAT))
            first = next((m["text"] for m in old["shown"] if m["mine"]), "Earlier chat")
            chats.save(None, chat_store.make_title(first), old["shown"], old["contents"],
                       old.get("model_index", 0))
        except Exception as e:
            print("  (could not move the old chat:", e, ")")
        store.remove(OLD_CHAT)

    def toast(text):
        page.open(ft.SnackBar(ft.Text(text), behavior=ft.SnackBarBehavior.FLOATING))

    def muted(text, size=13, **kw):
        return ft.Text(text, size=size, color=ft.Colors.ON_SURFACE_VARIANT, **kw)

    # ---------------- screen 1: the API key ----------------
    def show_key_screen(e=None):
        key_box = ft.TextField(label="Gemini API key", password=True, can_reveal_password=True,
                               value=store.get(KEY) or "", border_radius=14,
                               bgcolor=CARD,
                               border_color=ft.Colors.OUTLINE_VARIANT)
        message = muted("")
        busy = ft.ProgressRing(width=16, height=16, stroke_width=2, visible=False)

        def save(e):
            key = (key_box.value or "").strip()
            busy.visible, message.value = True, "Testing the key..."
            page.update()
            ok, text = gemini_rest.test_key(key)
            busy.visible, message.value = False, text
            page.update()
            if ok:
                store.set(KEY, key)
                show_chat_screen()

        back = [ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: show_chat_screen())] \
            if store.get(KEY) else []
        page.controls.clear()
        page.appbar = None
        page.drawer = None
        page.add(ft.SafeArea(ft.Container(ft.Column([
            ft.Row(back),
            ft.Container(height=24),
            logo(88),
            ft.Text("RouSanGPT", size=32, font_family=SERIF),
            muted("Your tutor for Computer Networks and Cryptography",
                  text_align=ft.TextAlign.CENTER),
            ft.Container(height=12),
            key_box,
            ft.FilledButton("Continue", on_click=save, width=1000, height=48,
                            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=14))),
            ft.Row([busy, message], alignment=ft.MainAxisAlignment.CENTER, wrap=True),
            ft.TextButton("Get a free key at aistudio.google.com",
                          on_click=lambda e: page.launch_url("https://aistudio.google.com/apikey")),
            muted("The key is saved only on this phone.", size=12),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12,
            scroll=ft.ScrollMode.AUTO), padding=24, expand=True), expand=True))
        page.update()

    # ---------------- screen 2: the chat ----------------
    def show_chat_screen():
        messages = ft.ListView(expand=True, spacing=18, auto_scroll=True,
                               padding=ft.padding.symmetric(horizontal=16, vertical=12))
        title = ft.Text("RouSanGPT", size=16, weight=ft.FontWeight.W_500, max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS)
        body = ft.Container(expand=True)        # the welcome, or the messages
        thinking_text = muted("Thinking...")
        thinking = ft.Row([ft.ProgressRing(width=14, height=14, stroke_width=2,
                                           color=ft.Colors.PRIMARY), thinking_text], spacing=10)

        # ----- the message box -----
        language = {"value": store.get(LANG) or "auto"}
        language_label = ft.Text(LANGUAGES[language["value"]], size=13)

        def pick_language(value):
            language["value"] = value
            language_label.value = LANGUAGES[value]
            store.set(LANG, value)
            page.update()

        language_button = ft.PopupMenuButton(
            content=ft.Container(ft.Row([ft.Icon(ft.Icons.TRANSLATE, size=16), language_label],
                                        spacing=6, tight=True),
                                 padding=ft.padding.symmetric(horizontal=10, vertical=6),
                                 border_radius=14, border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT)),
            items=[ft.PopupMenuItem(text=label, on_click=lambda e, v=v: pick_language(v))
                   for v, label in LANGUAGES.items()],
            tooltip="Reply language")

        def on_typing(e):
            ready = bool((question.value or "").strip()) and not state["busy"]
            if send_button.disabled == ready:
                send_button.disabled = not ready
                page.update()

        question = ft.TextField(
            hint_text="Ask RouSanGPT...", multiline=True, min_lines=1, max_lines=6,
            shift_enter=True, border=ft.InputBorder.NONE, text_size=16, dense=True,
            content_padding=ft.padding.only(left=4, top=8, bottom=4),
            on_change=on_typing, on_submit=lambda e: send(question.value))
        send_button = ft.IconButton(
            ft.Icons.ARROW_UPWARD_ROUNDED, on_click=lambda e: send(question.value),
            tooltip="Send", disabled=True, icon_size=20,
            style=ft.ButtonStyle(
                shape=ft.CircleBorder(), padding=8,
                bgcolor={ft.ControlState.DISABLED: ft.Colors.SURFACE_CONTAINER_HIGHEST,
                         ft.ControlState.DEFAULT: ft.Colors.PRIMARY},
                icon_color={ft.ControlState.DISABLED: ft.Colors.OUTLINE,
                            ft.ControlState.DEFAULT: ft.Colors.ON_PRIMARY}))
        composer = ft.Container(
            ft.Column([question, ft.Row([language_button, ft.Container(expand=True), send_button])],
                      spacing=4, tight=True),
            bgcolor=CARD, border_radius=26,
            border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
            padding=ft.padding.only(left=14, right=8, top=6, bottom=8),
            margin=ft.margin.only(left=10, right=10, bottom=10, top=4),
            shadow=ft.BoxShadow(blur_radius=12, color=ft.Colors.with_opacity(0.06, ft.Colors.BLACK)))

        # ----- messages -----
        def copy(text):
            page.set_clipboard(text)
            toast("Copied")

        def user_message(text):
            return ft.Row([ft.Container(
                ft.Text(text, size=16, selectable=True),
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, border_radius=20,
                padding=ft.padding.symmetric(horizontal=16, vertical=10),
                margin=ft.margin.only(left=56))],
                alignment=ft.MainAxisAlignment.END, wrap=True)

        def tutor_message(text, footer=""):
            actions = ft.Row([
                ft.IconButton(ft.Icons.CONTENT_COPY_ROUNDED, icon_size=16, tooltip="Copy",
                              icon_color=ft.Colors.ON_SURFACE_VARIANT,
                              on_click=lambda e: copy(text)),
                muted(footer, size=11, expand=True, max_lines=2)], spacing=0)
            return ft.Column([
                ft.Markdown(text, selectable=True, extension_set=ft.MarkdownExtensionSet.GITHUB_WEB,
                            code_theme=ft.MarkdownCodeTheme.ATOM_ONE_DARK,
                            on_tap_link=lambda e: page.launch_url(e.data)),
                actions], spacing=0)

        def add(text, mine, footer="", save=True):
            show_messages()
            messages.controls.append(user_message(text) if mine else tutor_message(text, footer))
            if save:
                state["shown"].append({"text": text, "mine": mine, "footer": footer})

        def welcome():
            chips = [ft.Container(
                ft.Row([ft.Text(emoji, size=16), ft.Text(text, size=14)], tight=True, spacing=8),
                padding=ft.padding.symmetric(horizontal=14, vertical=10), border_radius=16,
                bgcolor=CARD,
                border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
                on_click=lambda e, t=text: send(t), ink=True)
                for emoji, text in SUGGESTIONS]
            note = ([muted(f"📚 Your course materials are on this phone "
                           f"({materials.count():,} pieces: {materials.summary()}).",
                           size=12, text_align=ft.TextAlign.CENTER)]
                    if materials.available() else [])
            return ft.Container(ft.Column([
                logo(64),
                ft.Text("What are we studying today?", size=28, font_family=SERIF,
                        text_align=ft.TextAlign.CENTER),
                muted("Networks and cryptography, in English or Arabic.",
                      text_align=ft.TextAlign.CENTER),
                ft.Container(height=8),
                ft.Row(chips, wrap=True, spacing=8, run_spacing=8,
                       alignment=ft.MainAxisAlignment.CENTER),
                ft.Container(height=4),
                *note,
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER, spacing=12, scroll=ft.ScrollMode.AUTO),
                padding=24, expand=True, alignment=ft.alignment.center)

        def show_messages():
            if body.content is not messages:
                body.content = messages

        def save_chat():
            try:
                s = state["session"]
                state["chat_id"] = chats.save(state["chat_id"], state["title"], state["shown"],
                                              s.contents, s.model_index, s.quiz)
                refresh_list()
            except Exception as e:
                print("  (could not save the chat:", e, ")")

        # ----- the side menu -----
        chat_list = ft.Column(spacing=2)
        search = ft.TextField(hint_text="Search chats", prefix_icon=ft.Icons.SEARCH, dense=True,
                              border_radius=14, filled=True, border=ft.InputBorder.NONE,
                              fill_color=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                              content_padding=ft.padding.symmetric(vertical=10),
                              on_change=lambda e: (refresh_list(), page.update()))

        def refresh_list():
            chat_list.controls.clear()
            words = (search.value or "").lower().split()
            items = [c for c in chats.list() if all(w in c["title"].lower() for w in words)]
            if not items:
                chat_list.controls.append(ft.Container(
                    muted("No chats found." if words else "No chats yet."), padding=12))
            for c in items:
                current = c["id"] == state["chat_id"]
                chat_list.controls.append(ft.Container(
                    ft.Column([ft.Text(c["title"], size=15, max_lines=1,
                                       overflow=ft.TextOverflow.ELLIPSIS),
                               muted(chat_store.when(c["updated"]), size=11)], spacing=1),
                    padding=ft.padding.symmetric(horizontal=12, vertical=8), border_radius=12,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST if current else None, ink=True,
                    on_click=lambda e, i=c["id"]: open_chat(i),
                    on_long_press=lambda e, c=c: chat_options(c)))

        def open_menu(e=None):
            page.open(drawer)

        def close_menu():
            if drawer.open:
                page.close(drawer)

        def chat_options(c):
            def act(f):
                page.close(sheet)
                f(c)
            sheet = ft.BottomSheet(ft.Container(ft.Column([
                ft.Text(c["title"], weight=ft.FontWeight.W_500, max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS),
                ft.ListTile(leading=ft.Icon(ft.Icons.EDIT_OUTLINED), title=ft.Text("Rename"),
                            on_click=lambda e: act(rename_chat)),
                ft.ListTile(leading=ft.Icon(ft.Icons.DELETE_OUTLINE, color=ft.Colors.ERROR),
                            title=ft.Text("Delete", color=ft.Colors.ERROR),
                            on_click=lambda e: act(delete_chat)),
            ], tight=True, spacing=4), padding=20))
            page.open(sheet)

        def confirm(heading, text, button, on_yes):
            def yes(e):
                page.close(dialog)
                on_yes()
                refresh_list()
                page.update()
            dialog = ft.AlertDialog(title=ft.Text(heading), content=ft.Text(text), actions=[
                ft.TextButton("Cancel", on_click=lambda e: page.close(dialog)),
                ft.FilledButton(button, on_click=yes)])
            page.open(dialog)

        def rename_chat(c):
            box = ft.TextField(value=c["title"], autofocus=True, border_radius=12)

            def done(e):
                new = (box.value or "").strip()
                page.close(dialog)
                if new:
                    chats.rename(c["id"], new)
                    if c["id"] == state["chat_id"]:
                        state["title"] = title.value = new
                refresh_list()
                page.update()
            box.on_submit = done
            dialog = ft.AlertDialog(title=ft.Text("Rename chat"), content=box, actions=[
                ft.TextButton("Cancel", on_click=lambda e: page.close(dialog)),
                ft.FilledButton("Save", on_click=done)])
            page.open(dialog)

        def delete_chat(c):
            def gone():
                chats.delete(c["id"])
                if c["id"] == state["chat_id"]:
                    new_chat()
            confirm("Delete chat?", c["title"], "Delete", gone)

        def delete_all(e):
            def gone():
                chats.delete_all()
                new_chat()
            confirm("Delete all chats?", "This cannot be undone.", "Delete all", gone)

        def menu_row(icon, text, on_click):
            return ft.Container(ft.Row([ft.Icon(icon, size=20), ft.Text(text, size=15)], spacing=12),
                                padding=ft.padding.symmetric(horizontal=12, vertical=10),
                                border_radius=12, ink=True, on_click=on_click)

        drawer = ft.NavigationDrawer(bgcolor=ft.Colors.SURFACE, controls=[ft.SafeArea(ft.Container(
            ft.Column([
                ft.Row([logo(30),
                        ft.Text("RouSanGPT", size=22, font_family=SERIF)], spacing=10),
                ft.Container(height=4),
                ft.Container(search, border_radius=14, clip_behavior=ft.ClipBehavior.ANTI_ALIAS),
                menu_row(ft.Icons.ADD_CIRCLE_OUTLINE, "New chat", lambda e: new_chat()),
                ft.Container(muted("Recents", size=12, weight=ft.FontWeight.W_500),
                             padding=ft.padding.only(left=12, top=8)),
                chat_list,
                ft.Divider(color=ft.Colors.OUTLINE_VARIANT),
                menu_row(ft.Icons.KEY_OUTLINED, "Gemini API key", show_key_screen),
                menu_row(ft.Icons.DELETE_SWEEP_OUTLINED, "Delete all chats", delete_all),
            ], spacing=6, scroll=ft.ScrollMode.AUTO),
            padding=ft.padding.symmetric(horizontal=12, vertical=16)))])

        # ----- opening chats -----
        def new_chat():
            if state["busy"]:
                return toast("Please wait for the answer first.")
            state.update(chat_id=None, title="", shown=[],
                         session=mobile_agent.Session(store.get(KEY)))
            title.value = "RouSanGPT"
            messages.controls.clear()
            body.content = welcome()
            refresh_list()
            close_menu()
            page.update()

        def open_chat(chat_id):
            if state["busy"]:
                return toast("Please wait for the answer first.")
            data = chats.load(chat_id)
            close_menu()
            if data is None or not data["shown"]:
                return new_chat()
            session = mobile_agent.Session(store.get(KEY))
            session.contents = data["contents"]
            session.quiz.update(quiz_rules.restore_state(data.get("quiz")))
            session.shown = [("", m["text"]) for m in data["shown"] if not m["mine"]]   # (its last answers)
            state.update(chat_id=chat_id, title=data["title"], shown=[], session=session)
            title.value = data["title"]
            messages.controls.clear()
            for m in data["shown"]:
                add(m["text"], m["mine"], m.get("footer", ""))
            refresh_list()
            page.update()

        # ----- sending a question -----
        def set_status(text):
            thinking_text.value = text
            page.update()

        def send(text):
            text = (text or "").strip()
            if not text or state["busy"]:
                return
            question.value = ""
            if not state["title"]:
                state["title"] = title.value = chat_store.make_title(text)
            add(text, mine=True)
            thinking_text.value = "Thinking..."
            messages.controls.append(thinking)
            state["busy"], send_button.disabled = True, True
            page.update()
            session = state["session"]

            def work():
                try:
                    reply, tools, model = session.ask(text, language["value"], on_status=set_status)
                    footer = ("🧮 " + ", ".join(tools) + "  ·  " if tools else "") + model
                    messages.controls.remove(thinking)
                    add(reply or "(empty answer, please ask again)", mine=False, footer=footer)
                except Exception as ex:
                    if thinking in messages.controls:
                        messages.controls.remove(thinking)
                    add(f"⚠️ {ex}", mine=False, save=False)
                finally:
                    save_chat()                # the question is kept even if it failed
                    state["busy"] = False
                    send_button.disabled = not (question.value or "").strip()
                    page.update()

            threading.Thread(target=work, daemon=True).start()

        page.controls.clear()
        page.drawer = drawer
        page.appbar = ft.AppBar(
            leading=ft.IconButton(ft.Icons.MENU_ROUNDED, tooltip="Chats", on_click=open_menu),
            title=title, center_title=True, bgcolor=ft.Colors.SURFACE, elevation=0,
            actions=[ft.IconButton(ft.Icons.EDIT_SQUARE, tooltip="New chat",
                                   on_click=lambda e: new_chat())])
        page.add(ft.SafeArea(ft.Column([body, composer], expand=True, spacing=0), expand=True))

        # open the latest chat, or a new one
        latest = chats.list()
        if latest:
            open_chat(latest[0]["id"])
        else:
            new_chat()
        page.update()

    if store.get(KEY):
        show_chat_screen()
    else:
        show_key_screen()


ft.app(target=main, assets_dir="assets")
