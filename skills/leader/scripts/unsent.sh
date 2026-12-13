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
#
# The Antigravity CLI (agy) marks its box with a plain ">", which starts a quoted
# line in the other tools, so ">" counts only in a pane that runs agy (under that
# name or as gemini). Its menus mark the chosen row with ">" too, and its panels
# (/help, /usage, /skills) open under a box that stays drawn. Both read as "not clear".
# Tested on Claude Code 2.1.332, Codex 0.172.0 and agy 1.5.30.
set -euo pipefail

[[ $# -eq 1 ]] || { echo "usage: unsent.sh <tmux session>" >&2; exit 2; }
esc=$'\e' nbsp=$'\xc2\xa0'
screen=$(tmux capture-pane -e -p -t "=$1:")   # a missing session stops here, not "clear"
mark='❯|›' agy=
case $(tmux display-message -p -t "=$1:" '#{pane_current_command}') in agy | gemini) mark='>' agy=1 ;; esac
line=$(grep -naE "^(${esc}\[[0-9;]*m)*(${mark})" <<< "$screen" | tail -n 1 || true)
# a menu or a permission question has replaced the box: keys typed now would answer it
[[ -n $line ]] || { echo "(no input box on screen)"; exit 0; }
text=$(sed -E "s/^[0-9]+://; s/${esc}\[2m[^${esc}]*//g; s/${esc}\[[0-9;]*m//g; s/^(${mark})//; s/${nbsp}/ /g; s/^ +//; s/ +$//" <<< "$line")
if [[ -n $agy ]]; then
  below=$(tail -n "+$((${line%%:*} + 1))" <<< "$screen" | sed -E "s/${esc}\[[0-9;]*m//g" | grep -av '^[[:space:]]*$' || true)
  foot=$(tail -n 1 <<< "$below" | sed -E 's/^ +//')
  # agy's hint in an empty box is not dim, and spaces typed there don't show. While no turn
  # runs, its last line says this only when nothing is typed and no menu is open.
  [[ $foot == '? for shortcuts'* ]] && exit 0
  # While a turn runs it doesn't say. Then a box with no text is clear when nothing is under
  # it but rules, a line for each background task ("● [12:00:00] cmd running") and the status line.
  if [[ -z $text ]]; then
    more=$(sed '$d' <<< "$below" | grep -avE '^(─| )*$|^ *● \[[0-9:]+\] ' || true)
    [[ -z $more && ($foot == 'esc to cancel'* || $foot == 'Press up to edit queued messages'*) ]] && exit 0
    echo "(no input box on screen)"; exit 0
  fi
fi
printf '%s\n' "$text"
