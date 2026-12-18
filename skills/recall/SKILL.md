---
name: recall
description: Add a Memory folder to the project that opens Claude Code's auto-memory, and show or search that memory. Use when the user types /recall (alone or with find), asks for a Memory folder in the project, or asks what Claude remembers about this project. In Codex or another agent, use it when the project's instructions say to read Claude's memory before starting.
---

# Recall

Claude Code keeps each project's auto-memory outside the project: a `MEMORY.md` index and one
note per file, in a folder under `~/.claude/projects/`. Worktrees and subfolders of a repository
share the repository's folder. `scripts/recall.py`, in this skill's folder, shows that memory and
links it into the project. It needs Python 3 and nothing else.

When the user types /recall with nothing after it, or asks for the Memory folder: run `link`,
then show the memory. If the link is already there, `link` says so and changes nothing; in a
subfolder it says where to run it instead. With `find <words>`, search. Show the user what the
script printed. When you only need to read the memory (instructions say to before starting),
show it and add no link.

- `recall.py link --to <memory folder>` adds a `Memory` link in the current folder that opens the
  memory folder, and adds `/Memory` to `.git/info/exclude`, so the link is never committed. Run it
  in the folder where chats start (a repository's top folder). It refuses in a repository
  subfolder and when something called `Memory` is already there.
- `recall.py --to <memory folder>` prints the `MEMORY.md` index and the note count.
- `recall.py find <words>` searches the notes of every project (all words, any case).

In Claude Code, `--to` is the memory directory your own instructions name (the persistent memory
path). If they name none, auto-memory is off: say so and stop. Elsewhere, leave `--to` out and the
script works the folder out, from a subfolder or a worktree too.

The notes belong to Claude Code. From Codex or another agent, read them and don't edit them.

The Claude Code plugin also adds the link by itself when a chat starts in a repository's top
folder (`recall.py hook`, a start-up hook; `RECALL_AUTO_LINK=0` turns it off). With other
installs it has to be registered by hand (see the repository's README).
