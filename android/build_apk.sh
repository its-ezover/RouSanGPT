#!/usr/bin/env bash
# Builds the APK on this computer:   bash android/build_apk.sh 3.2.0        (the version that Android shows)
#
# You don't have to: GitHub builds it after every push (see README.md). Here you need Java 17 or 21, Python 3.13 and the
# Android SDK. Gradle, and everything for the app itself, is downloaded the first time (about 1 GB).
set -euo pipefail
cd "$(dirname "$0")"

missing=0
need() { echo "  - $1"; missing=1; }
java -version 2>&1 | grep -qE 'version "(17|21)' || need "Java 17 or 21   (Arch: sudo pacman -S jdk21-openjdk, then: sudo archlinux-java set java-21-openjdk)"
command -v python3.13 > /dev/null || need "Python 3.13   (it must be this one, like in the app. For example: pip install uv && uv python install 3.13 --default)"
SDK="${ANDROID_HOME:-$HOME/Android/Sdk}"
[ -d "$SDK" ] || need "the Android SDK   (install Android Studio and open it once)"
if [ "$missing" = 1 ]; then
    echo "This is missing. The easier way: push to GitHub and download the APK there (README.md)."
    exit 1
fi
export ANDROID_HOME="$SDK"

FOLDER="$HOME/.rousangpt-android-key"
if [ -f "$FOLDER/rousangpt.p12" ]; then
    ANDROID_KEY_FILE="$FOLDER/rousangpt.p12"
    ANDROID_KEY_PASSWORD="$(cat "$FOLDER/password.txt")"
    export ANDROID_KEY_FILE ANDROID_KEY_PASSWORD
else
    echo "Without your key (make_key.sh) this is only a test version: a later one can't replace it."
fi

python3.13 collect.py
./gradlew assembleRelease "-PappVersion=${1:-0.1.0}"
mkdir -p out
cp app/build/outputs/apk/release/app-release.apk out/RouSanGPT.apk
echo
echo "Done: $(pwd)/out/RouSanGPT.apk ($(du -m out/RouSanGPT.apk | cut -f1) MB)"
echo "Copy it to your phone and open it there."
