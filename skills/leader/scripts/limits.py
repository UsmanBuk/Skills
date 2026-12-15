#!/usr/bin/env python3
"""How much room each account has before its usage limit, and when a full one resets.

  limits.py                one line per account, in the order to use them: the most room first,
                           and an account the launcher keeps for last after all the others
  limits.py --line         the same in one line, for an update
  limits.py --wait [fable|codex|gemini]
                           wait until a Claude account has room (for Fable, or the Codex or
                           Gemini account), then print it and exit. Run it in the background.

Reads the local usage dashboard (LIMITS_URL, default http://127.0.0.1:8787/api/usage).
An account is full at 95%, where a chat's launcher moves it to another account. The launcher's
switcher (autoswitch.py, beside the last reading) names in LAST the accounts it uses only when
every other one is full, however much room they have; they are listed last and marked.
An account the dashboard can't read now (an idle one's login lapses) shows its last
reading, as the launcher uses it; with none, it is listed as not read and never as having room.
"""
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

URL = os.environ.get("LIMITS_URL", "http://127.0.0.1:8787/api/usage")
LAST_GOOD = Path(os.environ.get("LIMITS_LAST_GOOD", Path.home() / ".local/share/ai-limits/last_good.json"))
FULL = 95
WORKERS = ("claude", "codex", "antigravity")  # the tools a worker chat runs in


def kept_for_last():
    sys.path.insert(0, str(LAST_GOOD.parent))
    try:
        from autoswitch import LAST
    except Exception:  # no switcher on this machine, or an older one
        return set()
    return set(LAST)


LAST = kept_for_last()


def read():
    with urllib.request.urlopen(URL, timeout=20) as resp:
        accounts = json.load(resp)["accounts"]
    now = datetime.now(timezone.utc)
    try:
        last_good = json.loads(LAST_GOOD.read_text())
    except (OSError, ValueError):
        last_good = {}
    for account in accounts:
        account["read"] = "now"
        if account.get("status") != "ok":
            old = last_good.get(account["name"], {}).get("limits")
            account["limits"] = old or []
            account["read"] = "old" if old else "no"
        for limit in account["limits"]:
            reset = limit.get("resets_at")
            limit["reset"] = datetime.fromisoformat(reset) if reset else None
            # A reading from before the limit's reset is out of date: it is empty again.
            past = limit["reset"] is not None and limit["reset"] < now
            limit["percent"] = 0 if past else limit.get("percent") or 0
            # The Google plan's other pool (Claude inside Antigravity) is not what a Gemini worker uses.
            if account["tool"] == "antigravity" and "Gemini" not in limit["label"]:
                limit["model"] = limit["label"]
        general = [l for l in account["limits"] if not l.get("model")]
        fable = [l for l in account["limits"] if l.get("model") == "Fable"]
        if account["tool"] == "antigravity" and not general:
            account["read"] = "no"  # no Gemini reading (agy on a Cloud login has no plan): never "has room"
        account["used"] = max((l["percent"] for l in general), default=0) if account["read"] != "no" else 100
        account["fable_used"] = max(account["used"], fable[0]["percent"]) if fable else None
    return accounts


def when(reset):
    if reset is None:
        return ""
    local = reset.astimezone()
    day = "" if local.date() == datetime.now().astimezone().date() else local.strftime("%a %d %b ")
    return f" until {day}{local:%H:%M}"


def full_limit(account):
    """The limit that makes this account full."""
    worst = max(account["limits"], key=lambda l: l["percent"] if not l.get("model") else -1)
    return f"{account['name']} ({worst['label']}{when(worst['reset'])})"


def summary(accounts):
    agents = [a for a in accounts if a["tool"] in WORKERS]
    room = sorted((a for a in agents if a["used"] < FULL), key=lambda a: (a["name"] in LAST, a["used"]))
    full = [full_limit(a) for a in agents if a["used"] >= FULL and a["read"] != "no"]
    fable = [a["name"] for a in agents if a["fable_used"] is not None and a["fable_used"] < FULL]
    return room, full, fable


def main():
    args = sys.argv[1:]
    try:
        accounts = read()
    except (OSError, ValueError, KeyError) as err:
        if "--wait" not in args:
            sys.exit(f"limits.py: no usage reading from {URL} ({err})")
        accounts = []

    if "--wait" in args:
        want = (args[args.index("--wait") + 1:] or ["claude"])[0]
        deadline = time.time() + 12 * 3600
        while True:
            for a in sorted(accounts, key=lambda a: (a["name"] in LAST, a["used"])):
                used = a["fable_used"] if want == "fable" else a["used"]
                tool = {"codex": "codex", "gemini": "antigravity"}.get(want, "claude")
                if a["tool"] == tool and used is not None and used < FULL:
                    print(f"{a['name']} has room for {want}: {used:.0f}% used")
                    return
            if time.time() > deadline:
                sys.exit(f"limits.py: no account has had room for {want} in 12 hours")
            time.sleep(float(os.environ.get("LIMITS_POLL", 300)))
            try:
                accounts = read()
            except (OSError, ValueError, KeyError):
                pass

    room, full, fable = summary(accounts)
    if "--line" in args:
        parts = ["most room: " + ", ".join(f"{a['name']} {100 - a['used']:.0f}%{' (use last)' * (a['name'] in LAST)}" for a in room[:3])] if room else ["no account has room"]
        if full:
            parts.append("full: " + ", ".join(full))
        parts.append("Fable left on: " + (", ".join(fable) or "none"))
        print("Limits: " + " · ".join(parts))
        return
    for a in sorted(accounts, key=lambda a: (a["tool"] not in WORKERS, a["name"] in LAST, a["used"])):
        limits = " · ".join(f"{l['label']} {l['percent']:.0f}%{when(l['reset'])}" for l in a["limits"])
        note = {"now": "", "old": "  (last reading)", "no": ("  " if limits else "") + "not read"}[a["read"]]
        note += "  (use last)" * (a["name"] in LAST)
        print(f"{a['tool']:<12}{a['name']:<10}{a.get('plan') or '':<14}room {100 - a['used']:>3.0f}%   {limits}{note}")
    print("Fable left on: " + (", ".join(fable) or "none"))
    if full:
        print("Full: " + ", ".join(full))


if __name__ == "__main__":
    main()
