#!/usr/bin/env python3
"""Collect the facts for a leader's update. It only reads: it types into no chat.

usage: update.py [leader tmux session]

Run it from the leader's own tmux pane, or name the leader's session. For each worker
that a roll call enrolled under this leader it prints:

  - its number, its tmux session and its state. A Claude Code chat's state comes from
    the record Claude Code keeps of each running chat: busy (in a turn), idle (waiting
    for input) or shell (its turn is over and a background command it started is still
    running, usually a wait). Any other chat (Codex) has no such record, so its state
    is whatever its screen shows;
  - its input box, when it is not clear: text someone typed and did not send, or no box
    at all because a menu or a question has replaced it;
  - its "Heads up" card, when it shows one;
  - for a Claude Code chat, the last message it got and its last reply, with the path
    of the transcript they came from;
  - for any other chat, and for one with no input box, the last lines of its screen.

Its last line is the accounts' usage limits, from limits.py in the leader skill, when the
machine has a usage dashboard.

The input box and the card come from unsent.sh and headsup.sh in the leader skill.
Claude Code's chat records (<config dir>/sessions/<pid>.json) are undocumented and may
change. Tested on Claude Code 2.1.340 and Codex 0.174.0.
"""
import glob
import json
import os
import subprocess
import sys
import time
from datetime import datetime

HERE = os.path.dirname(os.path.realpath(__file__))
HOME = os.path.expanduser("~")
LEADER_SCRIPTS = (f"{HERE}/../../leader/scripts", f"{HOME}/.claude/skills/leader/scripts",
                  f"{HOME}/.agents/skills/leader/scripts")


def tmux(*args):
    return subprocess.run(["tmux", *args], capture_output=True, text=True).stdout.rstrip("\n")


def leader_script(name, session):
    """What one of the leader skill's scripts prints, or None when the skill is not installed."""
    for folder in LEADER_SCRIPTS:
        if os.path.exists(f"{folder}/{name}"):
            return subprocess.run(["bash", f"{folder}/{name}", session],
                                  capture_output=True, text=True).stdout.strip()
    return None


def ago(seconds):
    minutes = int(seconds // 60)
    return f"{minutes} min" if minutes < 120 else f"{minutes // 60} h"


def clock(stamp):
    """A transcript's UTC time as local time, with the date when it is not today."""
    when = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone()
    return when.strftime("%H:%M" if when.date() == datetime.now().date() else "%d %b %H:%M")


def clip(text, head, tail):
    text = text.strip()
    return text if len(text) <= head + tail else f"{text[:head]}\n[...]\n{text[len(text) - tail:]}"


def show(label, text):
    print(f"  {label}:")
    for line in text.splitlines():
        print(f"    {line}")


def claude_chats():
    """The interactive Claude Code chat in each tmux pane: pane id -> (its record, its config dir)."""
    dirs = set(glob.glob(f"{HOME}/.claude*"))
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        dirs.add(os.environ["CLAUDE_CONFIG_DIR"])
    chats = {}
    for cfg in sorted(dirs):
        for path in glob.glob(f"{cfg}/sessions/*.json"):
            try:
                with open(path) as f:
                    chat = json.load(f)
                # a worker's own headless agents (entrypoint sdk-cli) share its pane
                if chat["entrypoint"] == "cli" and os.path.exists(f"/proc/{chat['pid']}"):
                    chats[chat["tmux"].rsplit(".", 1)[1]] = (chat, cfg)
            except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
                continue
    return chats


def last_turns(cfg, session_id):
    """The transcript's path, then (time, text) of the last message the chat got and of its last reply."""
    paths = glob.glob(f"{cfg}/projects/*/{session_id}.jsonl")
    if not paths:
        return None, None, None
    with open(paths[0], "rb") as f:  # a long chat's transcript passes 100 MB: read its end
        f.seek(max(0, os.path.getsize(paths[0]) - 20_000_000))
        lines = f.read().decode("utf-8", "replace").splitlines()
    got = said = None
    for line in reversed(lines):
        if got and said:
            break
        try:
            entry = json.loads(line)
            content = entry["message"]["content"]
        except (ValueError, KeyError, TypeError):
            continue  # the cut first line of the tail, or an entry that is not a message
        # not messages: a subagent's lines, the tool's own notes, the summary a compaction leaves
        if entry.get("isSidechain") or entry.get("isMeta") or entry.get("isCompactSummary"):
            continue
        if isinstance(content, str):
            text = content
        else:  # tool calls and tool results have no text parts
            text = "\n".join(p["text"] for p in content if isinstance(p, dict) and p.get("type") == "text")
        text = text.strip()
        if entry.get("type") == "assistant" and text and not said:
            said = (entry.get("timestamp"), text)
        # a line that starts with "<" is a note from the tool (a command's output, a finished task)
        elif entry.get("type") == "user" and text and not text.startswith("<") and not got:
            got = (entry.get("timestamp"), text)
    return paths[0], got, said


def worker(number, session, pane, command, chats):
    chat, cfg = chats.get(pane, (None, None))
    if chat:
        since = ago(time.time() - chat.get("statusUpdatedAt", 0) / 1000)
        print(f"\nW{number} {session} · Claude Code · {chat.get('status')} for {since}")
    else:
        print(f"\nW{number} {session} · {command} · no Claude Code record, its state is on its screen")

    box = leader_script("unsent.sh", session)
    if box is None:
        print("  input box and card not checked: the leader skill's scripts were not found")
    elif box.startswith("(no input box"):
        print("  no input box: a menu or a question is on its screen")
    elif box:
        print(f"  typed and not sent: {box}")
    card = leader_script("headsup.sh", session) if chat else None
    if card:
        show("card", card)

    if chat:
        path, got, said = last_turns(cfg, chat.get("sessionId"))
        print(f"  transcript: {path or 'not found'}")
        if got:
            show(f"last message it got ({clock(got[0])})", clip(got[1], 500, 0))
        if said:
            show(f"its last reply ({clock(said[0])})", clip(said[1], 400, 1200))
    if not chat or (box or "").startswith("(no input box"):
        screen = tmux("capture-pane", "-p", "-J", "-S", "-100", "-t", f"={session}:")
        show("screen", "\n".join([line.rstrip() for line in screen.splitlines() if line.strip()][-40:]))


def main():
    if len(sys.argv) > 1:
        me = sys.argv[1]
    elif os.environ.get("TMUX_PANE"):
        me = tmux("display-message", "-p", "-t", os.environ["TMUX_PANE"], "#{session_name}")
    else:
        sys.exit("update: run this inside the leader's tmux pane, or name the leader's tmux session")
    panes = tmux("list-panes", "-a", "-F",
                 "#{session_name}\t#{pane_id}\t#{pane_current_command}\t#{@worker_of}\t#{@worker_no}")
    if me not in [row.split("\t")[0] for row in panes.splitlines()]:
        sys.exit(f"update: no tmux session {me}")
    # the roll call leaves the project folder on the leader's session
    root = tmux("show-options", "-qv", "-t", f"={me}:", "@leads") or os.getcwd()
    print(f"leader: {me}   project: {root}   now: {datetime.now():%H:%M}")

    workers = sorted((int(number), session, pane, command)
                     for session, pane, command, leader, number
                     in (row.split("\t") for row in panes.splitlines())
                     if leader == me and number.isdigit())
    if not workers:
        print(f"\nno workers are enrolled under {me}")
    chats = claude_chats()
    for number, session, pane, command in workers:
        worker(number, session, pane, command, chats)
    for folder in LEADER_SCRIPTS:
        if os.path.exists(f"{folder}/limits.py"):
            limits = subprocess.run([sys.executable, f"{folder}/limits.py", "--line"],
                                    capture_output=True, text=True).stdout.strip()
            if limits:
                print(f"\n{limits}")
            break


if __name__ == "__main__":
    main()
