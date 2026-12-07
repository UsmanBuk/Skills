#!/usr/bin/env bash
# Print the card a Claude Code chat is showing under its last reply: the one
# headed "Heads up", with the choices "1: Learn more  2: Knew this already
# 0: Dismiss". Prints nothing when the chat shows no card.
#
#   headsup.sh <tmux session>
#
# The card is on the chat's screen and in no transcript, so a leader that reads
# only transcripts and reports never sees it. This reads it without typing into
# the chat: the heading, the line, when it was shown, and the explanation behind
# "Learn more".
#
# Claude Code keeps a record of each running chat in <config dir>/sessions/<pid>.json
# (its session id and tmux pane), and each session's card in
# <config dir>/plugins/store/cc-plugin-you-should-know_*.json. Neither file is
# documented and both may change. When the card is not found there, this reads
# the line off the screen instead and says so. Config dirs searched: ~/.claude*
# and $CLAUDE_CONFIG_DIR. Codex chats have no cards.
# Tested on Claude Code 2.1.337.
set -euo pipefail

[[ $# -eq 1 ]] || { echo "usage: headsup.sh <tmux session>" >&2; exit 2; }
pane=$(tmux display-message -p -t "=$1:" '#{pane_id}')
[[ -n $pane ]] || { echo "headsup: no tmux session $1" >&2; exit 1; }   # not "no card"
screen=$(tmux capture-pane -p -t "=$1:")

PANE=$pane SCREEN=$screen python3 - << 'PY'
import glob, json, os, re, sys, time

pane, screen = os.environ["PANE"], os.environ["SCREEN"]
dirs = set(glob.glob(os.path.expanduser("~/.claude*")))
if os.environ.get("CLAUDE_CONFIG_DIR"):
    dirs.add(os.environ["CLAUDE_CONFIG_DIR"])


def load(path):
    with open(path) as f:
        return json.load(f)


shown, problems = False, []
for cfg in sorted(dirs):
    for record in glob.glob(f"{cfg}/sessions/*.json"):
        try:
            chat = load(record)
            # one pane can hold more than one chat record, so check them all
            if not chat["tmux"].endswith("." + pane) or not os.path.exists(f"/proc/{chat['pid']}"):
                continue
            session = chat["sessionId"]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
        stores = glob.glob(f"{cfg}/plugins/store/cc-plugin-you-should-know_*.json")
        if not stores:
            problems.append(f"no card file under {cfg}/plugins/store")
        for store in stores:
            try:
                entries = [e for e in load(store)["sessions"] if e["id"] == session]
            except (OSError, ValueError, KeyError, TypeError):
                problems.append(f"could not read {store}")
                continue
            for entry in entries:
                view = entry.get("view")
                if not isinstance(view, dict) or not view.get("line"):
                    continue
                print(f"{entry.get('tag') or 'Card'} · {view['line']}")
                if isinstance(view.get("shownAt"), (int, float)):
                    print("shown " + time.strftime("%Y-%m-%d %H:%M", time.localtime(view["shownAt"] / 1000)))
                if view.get("explanation"):
                    print("\n" + view["explanation"].strip())
                shown = True

if not shown:
    # Read the screen: the card's text sits above its line of choices.
    lines = screen.splitlines()
    choices = [i for i, line in enumerate(lines)
               if re.fullmatch(r"\s*1: Learn more\s+2: Knew this already\s+0: Dismiss\s*", line)]
    card, i = [], choices[-1] - 1 if choices else -1
    while i >= 0 and lines[i].strip() not in ("", "[-]"):
        card.insert(0, lines[i].strip())
        i -= 1
    if card:
        print(" ".join(card))
        print("(read off the screen: the explanation was not found in Claude Code's files)")
    for problem in sorted(set(problems)):
        print(f"headsup: {problem}; read the screen instead", file=sys.stderr)
PY
