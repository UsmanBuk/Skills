#!/usr/bin/env bash
# Print the text typed but not sent in a tmux chat's input box. Prints nothing
# when the box is clear.
#
#   unsent.sh <tmux session>
#
# Claude Code and Codex draw their placeholder, and the next prompt they suggest,
# in dim text. A plain capture shows that as if the user had typed it, so this
# reads the colour codes and leaves dim text out.
#
# The input box is taken to be the last line that starts with the prompt mark.
# When a menu or a permission question has replaced the box, this prints
# "(no input box on screen)" or an earlier message, so the answer is "not clear":
# keys typed then would answer the question. Look at the screen.
# Tested on Claude Code 2.1.332 and Codex 0.172.0.
set -euo pipefail

[[ $# -eq 1 ]] || { echo "usage: unsent.sh <tmux session>" >&2; exit 2; }
esc=$'\e' nbsp=$'\xc2\xa0'
screen=$(tmux capture-pane -e -p -t "=$1:")   # a missing session stops here, not "clear"
line=$(grep -aE "^(${esc}\[[0-9;]*m)*(❯|›)" <<< "$screen" | tail -n 1 || true)
# a menu or a permission question has replaced the box: keys typed now would answer it
[[ -n $line ]] || { echo "(no input box on screen)"; exit 0; }
sed -E "s/${esc}\[2m[^${esc}]*//g; s/${esc}\[[0-9;]*m//g; s/^(❯|›)//; s/${nbsp}/ /g; s/^ +//; s/ +$//" <<< "$line"
