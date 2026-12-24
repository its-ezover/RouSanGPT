#!/usr/bin/env bash
# Installs the test build in a running Android (GitHub's emulator, or your phone on a USB cable), lets the app check itself
# (phone/phone_check.py), and takes pictures of the screen.      bash android/tests/on_emulator.sh app-debug.apk [folder]
set -uo pipefail
APK="$1"
OUT="${2:-android-check}"
APP=com.ezover.rousangpt.app
mkdir -p "$OUT"

picture() { adb exec-out screencap -p > "$OUT/$1.png" || true; }
lines() { adb logcat -d -v brief -s python.stdout:V python.stderr:V RouSanGPT:V AndroidRuntime:E DEBUG:F; }

adb install -r "$APK" || exit 1
adb shell pm grant "$APP" android.permission.RECORD_AUDIO
adb logcat -G 8M || true
adb logcat -c || true
adb shell am start -W -n "$APP/com.ezover.rousangpt.MainActivity" --ez check true

for second in $(seq 1 420); do
    sleep 1
    [ "$second" = 5 ] && picture start
    case "$(lines)" in
        *"CHECK DONE"*) break ;;
        *"RouSanGPT could not start"* | *"FATAL EXCEPTION"*) echo "The app could not start."; break ;;
    esac
done
picture end
adb shell input keyevent KEYCODE_BACK      # nothing is open: the app goes to the background, and comes back as it was
sleep 2
adb shell am start -W -n "$APP/com.ezover.rousangpt.MainActivity"
sleep 3
picture again

adb logcat -d > "$OUT/log.txt"
lines | sed -E 's/^.\/(python\.std(out|err)|RouSanGPT) *\( *[0-9]+\): //' | tee "$OUT/checks.txt" | grep -E "CHECK|could not|Traceback|Error" || true
grep -q "CHECK DONE" "$OUT/checks.txt" || { echo "FAIL: the checks did not reach the end. The last lines:"; tail -60 "$OUT/checks.txt"; exit 1; }
if grep -q "CHECK FAIL" "$OUT/checks.txt"; then
    echo "FAIL: see the lines with CHECK FAIL."
    exit 1
fi
echo "All checks in Android passed."
