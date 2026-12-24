# RouSanGPT for Android 📱

This is **the same app as on the computer**: the same tutor, course guide, lessons, labs, practice and tools. There is no
second copy to look after. When you change the PC app, the phone app has the change at its next build.

It works on its own, without a computer. You need Android 7 or newer, a 64-bit phone (nearly every phone since 2017),
and about 400 MB of space.

## Get the APK

An APK is the file that installs an app on Android. **GitHub builds it for you after every push**:

1. Open your project on GitHub, then **Actions → Android app**, and the newest run.
2. At the bottom, under **Artifacts**, download **RouSanGPT-Android** and unzip it.
3. Copy `RouSanGPT.apk` to your phone and open it there. Android asks if you allow "unknown apps": say yes.
   If Play Protect warns you, choose **More details → Install anyway**. It says so for every app that isn't in the Play Store.

### Your key: do this once

```bash
bash android/make_key.sh
```

Android only installs an update that is signed with the **same key** as the app that is there. This script makes your
key and gives it to GitHub as a secret. Without it, GitHub uses a new key each time, and you must uninstall the app
before every update.

**Copy the folder `~/.rousangpt-android-key` to a USB stick.** If you lose it, nobody can update the app any more.

### Publish it

Push a version tag, as for Windows. Then `RouSanGPT.apk` is on the Releases page, next to the Windows setup:

```bash
git tag v3.2.0 && git push origin v3.2.0
```

**Was the old app (1.6.7) on the phone?** Uninstall it. The new one is a separate app, and the old chats don't move over.

## What is different on a phone

| | On the phone |
|---|---|
| Saved MP4 videos, "a detailed video" | No. Lessons and animations play inside the app. |
| Local models (Ollama, LM Studio) | No. Gemini, and Groq as a backup. |
| The natural voice for "Listen" (190 MB) | No. Microsoft's online voice reads the answers. Lessons with a recording have it in the app. |
| Search in your files | By words, not also by meaning: the search model is too heavy. |
| Your PowerPoint files | The text is read, but slides are not shown as pictures. **Add the PDF of your slides instead**: then you get the pictures, too. |
| Old `.ppt` files | No. Save them as PDF or `.pptx` first. |
| Network drawings | The app draws them itself (`graph_drawing.py`), without Graphviz. |

## How it works

```
MainActivity.java  →  starts Python and shows the page        (the window, back button, microphone, files, full screen)
phone/phone_start.py  →  starts server.py on 127.0.0.1        (only this app can open it: every request needs a password)
server.py, agent.py, web/ ...  →  the app itself, unchanged
```

| File | What it does |
|---|---|
| `collect.py` | Copies the app's files to where the build takes them from. It finds the needed Python files by itself. |
| `app/src/main/java/` | `MainActivity`: the window. `Phone`: folders, recordings, and Android's sound converter in the place of FFmpeg. |
| `phone/` | Small stand-ins for five libraries: `pydantic`, `fastapi`, `google-genai`, `openai`, `ollama`. The real ones need parts written in Rust that nobody offers for Android. |
| `requirements.txt` | The other packages, with fixed versions. |
| `../web/phone.js` | What the page does differently on a phone. |
| `make_key.sh`, `build_apk.sh` | The key; building the APK on your own computer. |

[Chaquopy](https://chaquo.com/chaquopy/) (free, MIT) puts Python into the app.

**When you change the PC app:** programs like FFmpeg don't exist on a phone. Ask `app_paths.PHONE` in Python or `PHONE` on
the page, and leave that part out there. If you add a new package to `requirements.txt` of the PC app, add it here as well.

## Tests

```bash
python android/tests/test_standins.py      # do the stand-ins do the same as the real libraries?   (packages of the PC app)
python android/tests/test_phone.py         # the whole app at phone size, with a pretend phone      (see the top of the file)
bash android/tests/on_emulator.sh app-debug.apk      # the app checks itself in a real Android
```

GitHub runs all three. The run's **Artifacts** also have pictures of the screen: `phone-screenshots` and `android-check`.

## Extras

**Build it on your own computer:** `bash android/build_apk.sh 3.2.0`. It says what is missing. You need Java 17 or 21, Python 3.13 and
the Android SDK.

**An app with your own slides inside, only for you:** `python android/build_materials.py`, then `build_apk.sh`. Slides and books belong
to somebody. Don't give that APK to others, and don't upload it. (Simpler: add your files in the app, under *Materials*.)
