#!/usr/bin/env bash
# Makes the key that signs your app. Do this ONCE:   bash android/make_key.sh
#
# Android only installs an update when it is signed with the same key as the app that is there. So the key is made once and
# then kept: in the folder ~/.rousangpt-android-key on this computer, and as a secret on GitHub, where the APK is built.
# KEEP A COPY of that folder (a USB stick). It is never part of the project, and nobody else may have it.
set -euo pipefail
FOLDER="$HOME/.rousangpt-android-key"
KEY="$FOLDER/rousangpt.p12"
WORD="$FOLDER/password.txt"

if [ -f "$KEY" ]; then
    echo "You have a key already: $KEY (it stays as it is)."
else
    command -v openssl > /dev/null || { echo "Please install openssl first."; exit 1; }
    mkdir -p "$FOLDER"
    chmod 700 "$FOLDER"
    umask 077
    openssl rand -hex 24 > "$WORD"
    PART="$(mktemp -d)"
    trap 'rm -rf "$PART"' EXIT
    openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 36500 -subj "/CN=RouSanGPT" -keyout "$PART/key.pem" -out "$PART/cert.pem" 2> /dev/null
    openssl pkcs12 -export -inkey "$PART/key.pem" -in "$PART/cert.pem" -name rousangpt -out "$KEY" -passout "file:$WORD"
    echo "Your key is ready: $KEY"
fi

if ! command -v gh > /dev/null; then
    echo "Next: install the GitHub program 'gh', run 'gh auth login', and run this script again. Then GitHub gets the key, too."
    exit 0
fi
cd "$(dirname "$0")"
base64 < "$KEY" | tr -d '\n' | gh secret set ANDROID_KEY
gh secret set ANDROID_KEY_PASSWORD < "$WORD"
echo "GitHub has it now, as a secret. From the next build on, every APK is signed with your key."
echo "Please copy the folder $FOLDER to a USB stick."
