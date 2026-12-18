#!/usr/bin/env python3
"""recall: see Claude Code's auto-memory for your projects.

  recall                       show this project's memory index (MEMORY.md)
  recall find WORDS            search the memory notes of every project
  recall link [--to DIR]       add a git-ignored Memory link to this folder
  recall hook                  Claude Code SessionStart hook: link a repository's top folder

--to names the memory folder (in Claude Code, the one the chat's instructions name). Without it,
recall works the folder out from Claude Code's naming rule.
"""
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
LINK = "Memory"


def projects_dir():
    if os.environ.get("RECALL_PROJECTS_DIR"):
        return Path(os.environ["RECALL_PROJECTS_DIR"])
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    return (Path(config).expanduser() if config else HOME / ".claude") / "projects"


PROJECTS = projects_dir()


def encode(path):
    # Claude Code names a project's folder after its path, every non-alphanumeric character turned into "-".
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


def memory_dir(path, projects=None):
    return (projects or PROJECTS) / encode(path) / "memory"


def git(*args, cwd):
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    except OSError:  # no git on this machine
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def main_checkout(cwd):
    """The repository folder Claude Code keys memory on: the main checkout, also from a worktree."""
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=cwd)
    if common and Path(common).name == ".git":
        return Path(common).parent
    top = git("rev-parse", "--show-toplevel", cwd=cwd)
    return Path(top) if top else None


def find_project(cwd):
    """Where this folder's Claude memory lives: here and up to the repo root, then the repo's main
    checkout (for worktrees), then the folders above, stopping below the home folder."""
    top = git("rev-parse", "--show-toplevel", cwd=cwd)
    up = [cwd, *cwd.parents]
    if top:
        inside = up[: up.index(Path(top)) + 1] if Path(top) in up else [cwd]
        main = main_checkout(cwd)
        above = [p for p in up if p not in inside]
        candidates = inside + ([main] if main else []) + above
    else:
        candidates = up
    candidates = [c for c in candidates if c == cwd or c not in (HOME, *HOME.parents)]
    found = [c for c in candidates if memory_dir(c).is_dir()]
    # A chat started in a subfolder leaves an empty memory folder there; prefer the nearest one with notes.
    return next((c for c in found if any(memory_dir(c).glob("*.md"))), found[0] if found else None)


def show(to=None):
    if to:
        mem, project = to, "this project"
    else:
        cwd = Path.cwd()
        project = find_project(cwd)
        if not project:
            print(f"No Claude memory for this folder yet. It would live in:\n  {memory_dir(cwd)}")
            return 1
        mem = memory_dir(project)
    notes = sorted(p for p in mem.glob("*.md") if p.name != "MEMORY.md")
    print(f"Memory for {project} ({len(notes)} notes)\n  {mem}\n")
    index = mem / "MEMORY.md"
    print(index.read_text() if index.is_file() else "(no MEMORY.md index yet)")
    return 0


def project_name(folder):
    """The path a memory folder belongs to, from the working folder its chat transcripts record."""
    for transcript in sorted(folder.glob("*.jsonl")):
        with transcript.open("rb") as f:
            head = f.read(65536).decode(errors="replace")
        for m in re.finditer(r'"cwd":\s*("(?:[^"\\]|\\.)*")', head):
            path = json.loads(m.group(1))
            if encode(path) == folder.name:
                return "~" + path[len(str(HOME)):] if path.startswith(str(HOME) + os.sep) else path
    return folder.name


def description(text):
    m = re.search(r"^description:\s*(.+)$", text, re.M)
    return m.group(1).strip().strip("\"'").replace('\\"', '"') if m else ""


def find(words):
    if not words:
        print("usage: recall find WORDS")
        return 2
    words = [w.lower() for w in words]
    found = 0
    for mem in sorted(PROJECTS.glob("*/memory")):
        hits = []
        for note in sorted(mem.glob("*.md")):
            if note.name == "MEMORY.md":
                continue
            text = note.read_text(errors="replace")
            if all(w in text.lower() for w in words):
                line = next((l.strip() for l in text.splitlines()
                             if words[0] in l.lower() and not l.startswith(("name:", "description:"))), "")
                hits.append((note.name, description(text), line))
        if hits:
            print(f"\n{project_name(mem.parent)}  ({mem})")
            for name, desc, line in hits:
                print(f"  {name}: {desc}")
                if line and line not in desc:
                    print(f"      … {line[:160]}")
            found += len(hits)
    print(f"\n{found} note(s) found" if found else "No notes found.")
    return 0 if found else 1


def settings(cwd):
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude").expanduser()
    for path in (cwd / ".claude/settings.local.json", cwd / ".claude/settings.json", config / "settings.json"):
        try:
            data = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            yield path, data


def moved_memory(cwd):
    """The settings file that moves Claude Code's memory folder, if any: recall can't follow that."""
    return next((path for path, data in settings(cwd) if "autoMemoryDirectory" in data), None)


def link(to=None, quiet=False, projects=None):
    say = (lambda *a: None) if quiet else print
    cwd = Path.cwd()
    top = git("rev-parse", "--show-toplevel", cwd=cwd)
    if top and Path(top) != cwd:
        say(f"Run recall link in the repository's top folder instead:\n  {top}")
        return 1
    if to is None:
        moved = moved_memory(cwd)
        if moved:
            say(f"{moved} moves Claude's memory (autoMemoryDirectory). "
                "Run recall link --to <that memory folder>.")
            return 1
        to = memory_dir(main_checkout(cwd) or cwd, projects)
    here = cwd / LINK
    if here.is_symlink() and here.resolve() == to.resolve():
        say(f"Already set up: {here} -> {to}")
        return 0
    if here.exists() or here.is_symlink():
        say(f"{here} already exists and is not this project's memory link. Nothing changed.")
        return 1
    to.mkdir(parents=True, exist_ok=True)
    try:
        here.symlink_to(to.resolve(), target_is_directory=True)
    except OSError as e:  # Windows without symlink rights, a read-only folder
        say(f"Could not make the link: {e}")
        return 1
    say(f"Linked {here} -> {to}")
    if top:
        exclude = Path(git("rev-parse", "--path-format=absolute", "--git-path", "info/exclude", cwd=cwd))
        lines = exclude.read_text().splitlines() if exclude.is_file() else []
        if "/" + LINK not in lines:
            exclude.parent.mkdir(parents=True, exist_ok=True)
            with exclude.open("a") as f:
                f.write(f"\n# Claude memory link (local only)\n/{LINK}\n")
        say(f"Hidden from git through {exclude} (never committed)")
    return 0


def hook():
    """SessionStart: link the memory of a repository whose top folder a Claude Code chat starts in.
    Never fails the chat and prints nothing; skips headless runs, other agents, subfolders, the home
    folder, a moved or disabled memory, paths long enough for Claude Code to shorten the folder name,
    and everything when RECALL_AUTO_LINK=0."""
    try:
        data = json.load(sys.stdin)
        if data.get("source") == "startup" and not data.get("model"):
            return 0  # a headless run (claude -p): Claude Code names the model only for a chat
        # Claude Code keeps a chat's transcript in <config>/projects/<folder>/; other agents (Codex) don't.
        transcript = Path(data.get("transcript_path") or "")
        if os.environ.get("RECALL_AUTO_LINK") == "0" or transcript.parent.parent.name != "projects":
            return 0
        projects = transcript.parent.parent
        cwd = Path(data.get("cwd") or os.getcwd())
        main = main_checkout(cwd)
        top = git("rev-parse", "--show-toplevel", cwd=cwd)
        if (not main or not top or Path(top) != cwd or cwd == HOME or len(encode(main)) > 200
                or os.environ.get("CLAUDE_CODE_DISABLE_AUTO_MEMORY") or os.environ.get("CLAUDE_CODE_PROJECT_DIR_NAME")
                or moved_memory(cwd) or any(s.get("autoMemoryEnabled") is False for _, s in settings(cwd))):
            return 0
        os.chdir(cwd)
        link(quiet=True, projects=projects)
    except Exception:  # a start-up hook must never get in the way of the chat
        pass
    return 0


def main(argv):
    to = None
    if "--to" in argv:
        i = argv.index("--to")
        if i + 1 >= len(argv) or not Path(argv[i + 1]).expanduser().is_absolute():
            print("usage: --to needs the memory folder's full path")
            return 2
        to = Path(argv[i + 1]).expanduser()
        argv = argv[:i] + argv[i + 2:]
    if not argv:
        return show(to)
    cmd, rest = argv[0], argv[1:]
    if cmd == "find":
        return find(rest)
    if cmd == "link":
        return link(to)
    if cmd == "hook":
        return hook()
    print(__doc__.strip())
    return 0 if cmd in ("help", "-h", "--help") else 2


if __name__ == "__main__":
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # quiet exit when piped into head
    sys.exit(main(sys.argv[1:]))
