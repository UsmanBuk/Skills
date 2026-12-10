#!/usr/bin/env python3
"""Check a ticket's evidence table before the verdict agent starts. No model: it takes a second.

    check-done.py <ticket-folder> <code-folder> <base-commit> <commit>

fresh.sh runs this before a verdict, with the commit the verdict will judge. It reads every
table in done.md that has an Evidence column, takes the rows that start with a line number, and
reports only what a verdict fails on sight:

  - a row whose commit is too old: it is after the base commit, it is not <commit> and does not
    contain it, and a file that is not Markdown differs between the two. Evidence made on the
    base commit or before it shows how things were, so it is left alone;
  - a row with no evidence at all, or whose only evidence is the plan, a review, a verdict or
    the report, none of which the verdict agent reads.

A row with a cell that starts "Waits:" is listed and not checked. When a line has several rows,
one good row is enough. Everything else is the verdict agent's to judge.

Exit 0: nothing found. Exit 1: faults, one per line. Exit 3: no table with an Evidence column,
and fresh.sh starts the verdict anyway.
"""
import functools
import re
import subprocess
import sys
from pathlib import Path

folder, code, base, head = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
NOT_READ = re.compile(r"(^|/)(plan|report|review-(claude|codex)|verdict)(-\d+)?\.(md|log)$")
SHA = re.compile(r"\b[0-9a-f]{7,40}\b")


def git(*args):
    return subprocess.run(["git", "-C", code, *args], capture_output=True, text=True)


def cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


@functools.lru_cache(None)
def too_old(commit):
    """The files that make evidence from this commit too old, or [] when it still counts."""
    def within(older, newer):
        return git("merge-base", "--is-ancestor", older, newer).returncode == 0
    if head.startswith(commit) or within(commit, base) or within(head, commit):
        return []
    diff = git("diff", "--name-only", commit, head)
    if diff.returncode:  # not a commit in this repo: a date or a run number that looks like one
        return []
    return [name for name in diff.stdout.split("\n") if name and not name.endswith(".md")]


def fault_in(row):
    """What is wrong with one row, or None."""
    evidence = row.get("evidence", "")
    if evidence.strip("`*. ").lower() in ("", "none", "n/a", "-", "—"):
        return "has no evidence"
    names = {name.split("::")[0].split(":")[0].strip(".").rstrip("/") for name in re.split(r"[\s`,;()]+", evidence)}
    saved = [name for name in names if name and (folder / name).is_file()]
    if saved and all(NOT_READ.search(name) for name in saved):
        return f"its only evidence is {saved[0]}, which the verdict agent does not read"
    stale = [(commit, too_old(commit)) for commit in SHA.findall(row.get("commit", ""))]
    if stale and all(files for _, files in stale):
        commit, files = stale[0]
        more = f" and {len(files) - 3} more" if len(files) > 3 else ""
        return (f"its evidence is from {commit}, and these have changed since: {', '.join(files[:3])}{more}. "
                "Run the check again and put the new commit in the row")
    return None


done = folder / "done.md"
lines = done.read_text(errors="replace").splitlines() if done.is_file() else []
rows = {}  # a line number, or a range of them such as 2-9 -> its rows
for i, line in enumerate(lines):
    if not (line.startswith("|") and i + 1 < len(lines) and re.match(r"\|[\s:|-]*-{2}", lines[i + 1])):
        continue
    # "Evidence file" and "Commit it ran on" are the same columns as "Evidence" and "Commit".
    header = [next((column for column in ("evidence", "commit") if column in name.lower()), name) for name in cells(line)]
    if "evidence" not in header:
        continue
    for body in lines[i + 2:]:
        if not body.startswith("|"):
            break
        number = re.match(r"\**(\d+(\s*[-–]\s*\d+)?)", cells(body)[0])
        if number:  # a row with no line number is a note, not a line of the definition of done
            rows.setdefault(number.group(1), []).append(dict(zip(header, cells(body))))
if not rows:
    print("check-done.py: done.md has no table with an Evidence column, so nothing was checked")
    sys.exit(3)

faults, waiting = [], []
for label, candidates in rows.items():
    if any(re.match(r"\W*waits\b", cell, re.I) for row in candidates for cell in row.values()):
        waiting.append(label)
        continue
    found = [fault_in(row) for row in candidates]
    if all(found):
        faults.append(f"line {label}: {found[-1]}")

if waiting:
    print(f"waiting, not checked: {', '.join(waiting)}")
if faults:
    print(f"check-done.py: the verdict was not started. {len(faults)} row(s) of done.md would fail it at {head[:8]}:")
    print("\n".join(f"  {fault}" for fault in faults))
    print("Fix each row, then start the verdict again. A line that needs a merge, a release, the leader's word\n"
          "or another ticket gets a result that starts 'Waits:' and says what for.\n"
          f"Step 6 of {Path(__file__).resolve().parent / 'SKILL.md'} has the table's rules.")
    sys.exit(1)
print(f"check-done.py: {len(rows)} lines checked at {head[:8]}, nothing found")
