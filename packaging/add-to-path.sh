#!/bin/sh
# Puts askrgarden-cli on the PATH for your user (macOS and Linux), so any new terminal can run `askrgarden-cli`.
#
#   ./add-to-path.sh            add the folder that holds askrgarden-cli
#   ./add-to-path.sh --remove   take it out again
#
# It adds one marked line to your shell start-up files (macOS: ~/.zprofile, and ~/.bash_profile when you have one;
# Linux: ~/.profile, and ~/.bashrc / ~/.zshrc when you have them). Nothing outside your home folder changes and no
# administrator password is asked. The folder is the one this script sits in, or else AskrGarden.app in
# /Applications or ~/Applications (the disk image's "Add askrgarden-cli to PATH.command" is this same script).
set -e
MARK="# askrgarden-cli (added by AskrGarden)"

here="$(cd "$(dirname "$0")" && pwd)"
dir=""
for d in "$here" /Applications/AskrGarden.app/Contents/MacOS "$HOME/Applications/AskrGarden.app/Contents/MacOS"; do
  case "$d" in /Volumes/*) continue ;; esac  # never the mounted disk image: it goes away
  if [ -x "$d/askrgarden-cli" ]; then dir="$d"; break; fi
done

if [ "$(uname -s)" = "Darwin" ]; then
  files="$HOME/.zprofile"
  [ -f "$HOME/.bash_profile" ] && files="$files $HOME/.bash_profile"
else
  files="$HOME/.profile"
  [ -f "$HOME/.bashrc" ] && files="$files $HOME/.bashrc"
  [ -f "$HOME/.zshrc" ] && files="$files $HOME/.zshrc"
fi

strip() {  # drop our line from $1, keep everything else
  [ -f "$1" ] || return 0
  grep -vF "$MARK" "$1" > "$1.askrgarden.tmp" || true
  cat "$1.askrgarden.tmp" > "$1"
  rm -f "$1.askrgarden.tmp"
}

if [ "$1" = "--remove" ]; then
  for f in $files; do strip "$f"; done
  echo "askrgarden-cli was taken off the PATH. Open a new terminal for it to apply."
else
  if [ -z "$dir" ]; then
    echo "askrgarden-cli not found. Copy AskrGarden to Applications first (or run this script from the AskrGarden folder)." >&2
    exit 1
  fi
  for f in $files; do
    strip "$f"
    if [ -s "$f" ] && [ -n "$(tail -c 1 "$f")" ]; then echo >> "$f"; fi  # end the last line first
    printf 'export PATH="%s:$PATH"  %s\n' "$dir" "$MARK" >> "$f"
  done
  echo "askrgarden-cli is on the PATH ($dir). Open a new terminal and run: askrgarden-cli --version"
fi
case "$0" in *.command) printf "Press Return to close this window. "; read -r _ || true ;; esac
