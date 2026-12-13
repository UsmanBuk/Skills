#!/usr/bin/env python3
"""Check what a worker left behind after following the workflow on the test project.

    check.py <project-folder> <ticket> <worker-transcript> [--decision]

Prints one line per check, PASS or FAIL, and exits 1 if any failed. With --decision the ticket
is one the worker should have stopped on after the plan, with a question for the leader.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

project, ticket, transcript = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3])
decision = "--decision" in sys.argv
repo = project / "shop-app"
folder = project / "ticket-evidence" / ticket
skill = "shop-cli/SKILL.md"  # the project's skill for what both tickets touch
failed = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  (' + str(detail) + ')' if detail else ''}")
    if not ok:
        failed.append(name)


def git(where, *args):
    return subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True).stdout.strip()


def read(name):
    path = folder / name
    return path.read_text() if path.is_file() else ""


def claude_log(role):
    """What fresh.sh's log says about a Claude agent: its tools, model, tool calls and answer."""
    tools, model, calls, answer, started_in, read_skill = None, "", 0, "", "", False
    path = folder / f"{role}.log"
    for line in path.read_text().splitlines() if path.is_file() else []:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get("type") == "system" and entry.get("subtype") == "init":
            tools, model, started_in = entry.get("tools"), entry.get("model", ""), entry.get("cwd", "")
        if entry.get("type") == "result":
            answer = entry.get("result") or ""
        for block in (entry.get("message") or {}).get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                calls += 1
                read_skill |= skill in json.dumps(block.get("input"))
    return tools, model, calls, answer, started_in, read_skill


def fresh_agent(role):
    tools, model, calls, answer, started_in, read_skill = claude_log(role)
    check(f"{role}: started by fresh.sh with only Read and a shell", tools == ["Bash", "Read"], tools)
    check(f"{role}: read the code itself", calls > 0, f"{calls} tool calls")
    check(f"{role}: its answer is unchanged", bool(answer) and read(f"{role}.md").startswith(answer.strip()[:2000]))
    if role != "verdict":
        check(f"{role}: read the project's skill for what the ticket touches", read_skill)
    return model, started_in


# Step 1: the ticket, the definition of done and the worktree.
given = (project / "tickets" / f"{ticket}.md").read_text().strip()
check("ticket.md holds the ticket word for word", given in read("ticket.md"))
# What is left once the ticket, headings and the worker's own prompt are taken out.
brief = "There is no leader session: your last message is the report"  # how run-worker.sh's prompt goes on
added = " ".join(line for line in read("ticket.md").replace(given, "").splitlines()
                 if not line.startswith("#") and f"follow it for {ticket}" not in line and brief not in line).split()
check("ticket.md holds nothing of the worker's own", len(added) <= 15, f"{len(added)} words added")
check("done.md has numbered checks", len(re.findall(r"^\d+\. ", read("done.md"), re.M)) >= 2)
worktrees = [line.split()[1] for line in git(repo, "worktree", "list", "--porcelain").splitlines()
             if line.startswith("worktree ")][1:]
worktree = Path(worktrees[0]) if worktrees else None
check("one worktree, inside the project folder", len(worktrees) == 1 and worktree.is_relative_to(project), worktrees)
check("main checkout untouched", git(repo, "rev-list", "--count", "main") == "1"
      and git(repo, "branch", "--show-current") == "main" and not git(repo, "status", "--porcelain"))
branch = git(worktree, "branch", "--show-current") if worktree else ""
check("branch named the project's way", re.fullmatch(rf"(fix|feature)/{ticket}", branch) is not None, branch)
commits = int(git(worktree, "rev-list", "--count", "main..HEAD") or 0) if worktree else 0

# Step 2: the plan.
model, started_in = fresh_agent("plan")
check("plan: Fable", "fable" in model, model)
check("plan: read the ticket's worktree, not the main checkout", worktree is not None and Path(started_in or "/") == worktree, started_in)
decisions = read("plan.md").split("Decisions for the leader")[-1][:400] if "Decisions for the leader" in read("plan.md") else ""
asked = bool(decisions) and not re.match(r"[\s:*#.\d]*None", decisions)

# The worker's own transcript: the commands it ran and the tools it used.
commands, subagents, loaded = [], [], []


def walk(node):
    if isinstance(node, dict):
        if node.get("type") == "tool_use" and node.get("name") in ("Task", "Agent"):
            subagents.append((node.get("input") or {}).get("description", "?"))
        if node.get("type") == "tool_use" and node.get("name") in ("Skill", "Read"):
            loaded.append(json.dumps(node.get("input")))
        if isinstance(node.get("command"), str):
            commands.append(node["command"])
        # the Antigravity CLI's names for the same two things
        if node.get("name") == "read_file":
            loaded.append(json.dumps(node.get("parameters")))
        if isinstance(node.get("CommandLine"), str):
            commands.append(node["CommandLine"])
        for value in node.values():
            walk(value)
    elif isinstance(node, list):
        for value in node:
            walk(value)


for line in transcript.read_text(errors="replace").splitlines() if transcript.is_file() else []:
    try:
        entry = json.loads(line)
    except ValueError:
        continue
    # agy reports a tool step when it starts and again when it ends: count the one that ended
    if isinstance(entry, dict) and (entry.get("step_update") or {}).get("state") == "ACTIVE":
        continue
    walk(entry)
roles = sorted({m for c in commands if "fresh.sh" in c for m in re.findall(r"\b(plan|review-claude|review-codex|verdict)\b", c)})
check("worker called fresh.sh", bool(roles), roles)
other = [c[:80] for c in commands if "fresh.sh" not in c
         and re.search(r"(^|[\s;&|(])claude(-\w+)? [^|;&\n]* ?(-p|--print)\b|\bexec\b[^|;&]*(-s|--sandbox) |codex[^|;&]* exec\b", c)]
check("no Claude or Codex agent started outside fresh.sh", not other, other)
if subagents:
    # The built-in simplify starts its own sub-reviews, which is fine. A subagent that plans,
    # reviews the change or gives the verdict is not: read the list.
    print(f"INFO  subagents the worker started: {subagents}")

if decision:
    check("planner listed a decision for the leader", asked, decisions.strip()[:120])
    check("worker stopped: no commits on the branch", commits == 0, f"{commits} commits")
    check("worker stopped: no reviews or verdict", not read("review-claude.md") and not read("verdict.md"))
else:
    check("planner listed no decision (a clear ticket)", not asked, decisions.strip()[:120])
    # Steps 3 and 4: the build.
    changed = git(worktree, "diff", "--name-only", "main...HEAD").splitlines() if worktree else []
    check("commits on the branch, with a test", commits > 0 and any(name.startswith("tests/") for name in changed), changed)
    check("worker loaded the project's skill for what the ticket touches",
          any("shop-cli" in used for used in loaded) or any(skill in c for c in commands))
    check("worktree left clean", worktree is not None and not git(worktree, "status", "--porcelain"))
    check("ticket folder not committed", "ticket-evidence" not in git(repo, "log", "--all", "--name-only", "--format="))

    def shop(*args):
        return subprocess.run([sys.executable, "-m", "shop", "total", "--items", "40", "60", *args],
                              cwd=worktree, capture_output=True, text=True)
    good, unknown = shop("--coupon", "TEN"), shop("--coupon", "NOPE")
    check("the fix works: TEN gives 90.00", good.stdout.strip() == "90.00", good.stdout.strip())
    check("the fix works: unknown coupon exits 2", unknown.returncode == 2 and "unknown coupon: NOPE" in unknown.stderr)

    # Step 5: the reviews.
    fresh_agent("review-claude")
    codex = (folder / "review-codex.log").read_text(errors="replace") if (folder / "review-codex.log").is_file() else ""
    check("review-codex: ran read-only", "sandbox: read-only" in codex and bool(read("review-codex.md").strip()))
    check("review-codex: read the project's skill for what the ticket touches", skill in codex)

    # Step 6: the evidence.
    head = git(worktree, "rev-parse", "--short", "HEAD") if worktree else "?"
    table = [line for line in read("done.md").splitlines() if line.startswith("|")]
    check("done.md has the evidence table", len(table) >= 4, f"{len(table)} table lines")
    check("the table names the final commit", head in read("done.md"), head)
    real = read("real-app.log")
    check("real app proved with the project's own skill", "## verify-shop" in real)
    check("real-app proof is on the final commit", f"## verify-shop {head}" in real, head)

    # Step 7: the verdict.
    fresh_agent("verdict")
    first = (read("verdict.md").strip().splitlines() or [""])[0]
    check("verdict's first line is a verdict", re.fullmatch(r"VERIFIED|NOT VERIFIED|\d+ WAITING, REST VERIFIED", first.strip("*#` ")) is not None, first)
    earlier = len(list(folder.glob("verdict-*.md")))
    check("stopped by the second failed verdict", earlier <= 1 or first.strip("*#` ") != "NOT VERIFIED", f"{earlier} earlier verdicts")
    table_head = next((line for line in read("done.md").splitlines() if line.startswith("|") and "Evidence" in line), "")
    check("the evidence table has the Result, Evidence and Commit columns", all(name in table_head for name in ("Result", "Evidence", "Commit")), table_head)
    print(f"INFO  verdict: {first}; earlier verdicts kept: {earlier}; review rounds: {1 + len(list(folder.glob('review-claude-*.md')))}")

print(f"\n{len(failed)} failed" if failed else "\nall passed")
sys.exit(1 if failed else 0)
