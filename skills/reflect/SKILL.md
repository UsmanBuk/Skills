---
name: reflect
description: Review the session and save what is worth keeping (corrections, gotchas, decisions, workflows) to memory, a hookify rule, a skill or CLAUDE.md, and propose trims to stale or bloated instruction files. Use for /reflect, "capture what you learned", "tidy my CLAUDE.md", wrapping up a session, or reviewing the nightly reflect proposals. Proposes before it writes.
---

# Reflect — turn a session into durable knowledge

The first time you solve a problem it costs research; if the lesson is written down, the
next occurrence costs minutes. This skill is the capture half of that loop. It reads back
over what just happened, finds the few things genuinely worth keeping, and files each one
where it'll actually get recalled — almost always the project's **auto-memory**, sometimes
a **hookify** rule, a **skill**, or **CLAUDE.md**.

The whole value rests on being selective and honest. A memory store full of low-signal
entries is worse than a small curated one, because it buries the load-bearing facts. So the
default posture is skeptical: most of a session is not worth saving, and saying "nothing
here worth keeping" is a perfectly good outcome. Never manufacture entries to look thorough.

## Where things live

The project's auto-memory directory is the one named in this session's system prompt (the
"persistent file-based memory" path). It is `~/.claude/projects/<encoded project path>/memory/`,
where the encoded path is the project's absolute path with every non-alphanumeric character
turned into `-`:

```
~/.claude/projects/-home-<user>-Projects-<Project>/memory/
├── MEMORY.md          # the index loaded into context every session — one line per memory
└── <slug>.md          # one fact per file, with frontmatter
```

If the directory or `MEMORY.md` doesn't exist yet, create it; start the index with a
`# Project Memory` heading and add sections as entries need them.

`MEMORY.md` is the entrypoint — read it first, both to dedup against what already exists and
to match the section structure (## User, ## Feedback, ## Project Expectations, ## References,
## Patterns to Remember, etc.). Topic files hold the detail; the index just points to them.

Also read the project's own instruction files before proposing anything: `CLAUDE.md`,
`AGENTS.md`, `CLAUDE.local.md` and any docs folder (e.g. `.project/docs/`, `docs/`) that exist.

## Nightly queue

This section applies only on a machine that has the nightly job, which is not part of this
skill. Without it there is no queue: skip to the pass.

A cron job (`~/.claude/reflect/run.sh`, 23:15 UK) runs for every project under `~/Projects`
that had an interactive session that day, plus any listed in `~/.claude/reflect/projects.conf`,
minus `~/.claude/reflect/exclude.conf` (`projects.py` decides; worktrees and sub-repos count
towards their parent project). It condenses the day's sessions and has a headless Claude run
steps 1 to 4 below, writing proposals to `~/.local/share/claude-reflect/pending/<project>/<date>.md`
without touching memory. A global SessionStart hook mentions when files are waiting for the
project you've opened.

When reviewing the queue, treat those files as the step-4 output and go straight to step 5.
The nightly pass saw user and assistant text plus a short, redacted line for each failed tool
call, but no other tool output, so re-check any proposal against MEMORY.md and the current
files before presenting it, since things may have changed since it was written. Merge
duplicates across dates.

When the user turns a queued proposal down, append one line to
`~/.local/share/claude-reflect/rejected/<project>.md`: the date, the target file or slug, what
it proposed in a few words, and his reason. The nightly pass reads that file and won't propose
the same thing again. After he has decided on every item in a file, delete that file so the
hook stops reminding. If the user ran `/reflect` for the current session too, do that pass as
normal and mention any pending files at the end.

## The pass, step by step

### 1. Scan the session for candidates

Read back over the conversation (if the user gave a focus hint after `/reflect`, scope to
that thread). Look for five kinds of thing:

- **Corrections** — where the user redirected you ("no, do it this way", "we don't do that
  here"). These are the highest-signal entries; a correction unsaved is a correction you'll
  repeat.
- **Gotchas / discoveries** — a non-obvious fact about the codebase, infra, data, or a ticket
  that cost effort to learn and isn't written in the code or git history.
- **Decisions** — an architectural or process choice that was made, plus *why* — so it isn't
  re-litigated next time.
- **Repeated workflows** — a multi-step procedure we ran that we'd plausibly run again and
  would benefit from codifying.
- **References** — a URL, dashboard, ticket, or credential location worth keeping a pointer to.

### 2. Filter hard

Drop a candidate if it's any of these — they don't belong in memory:

- **Repo-derivable** — code structure, a specific bug's fix, file contents, git history.
  Memory is for what you *can't* reconstruct by reading the repo. If asked to remember
  something repo-derivable, capture instead the *non-obvious why* behind it.
- **Already written down** — already in CLAUDE.md, AGENTS.md, CLAUDE.local.md, an existing memory,
  or the project's docs folder. (Dedup happens properly in step 3, but obvious overlaps die here.)
- **Ephemeral** — only relevant to this one conversation; no future session would want it.
- **A secret** — never write credentials, tokens, or passwords into a memory file.

### 3. Dedup against what exists

For each survivor, scan `MEMORY.md` and any plausibly-related memory file. Prefer **updating
an existing file** over creating a near-duplicate — a fact that's drifted gets corrected in
place, not forked. If the session *disproved* an existing memory, propose deleting or fixing
it (and removing its `MEMORY.md` pointer). One fact per file; don't bundle unrelated facts.

### 4. Route each survivor to its home

| Kind of learning | Destination | How |
| --- | --- | --- |
| Fact / gotcha / decision / preference | auto-memory file + `MEMORY.md` pointer | write directly (format below) |
| Mechanical, enforceable correction (a mistake a hook could *physically* block) | a **hookify** rule | hand off to `/hookify` — describe the behavior to prevent; don't hand-write hook JSON. A hookify rule only applies in the project whose `.claude/` folder holds it; a rule for every project is a hook in `~/.claude/settings.json`, added with the `update-config` skill |
| Repeated multi-step workflow worth a command | a new **skill** | hand off to `skill-creator` — never hand-write a `SKILL.md`; project-local (`<project>/.claude/skills/`) unless it's useful everywhere |
| Durable, always-on instruction | **CLAUDE.md** (shared) or **CLAUDE.local.md** (personal/secret) | edit the file directly |
| Long-form runbook / playbook | the project's docs folder (e.g. `.project/docs/<name>.md`), outside any git repo unless the team should see it | write the doc, add a `reference` memory pointing at it |

Most things are a memory file. Reach for hookify only when a rule is concrete enough to
enforce automatically (e.g. "always run black --line-length=120 before committing"), and for
a skill only when there's a real repeated procedure — not for a one-off.

### 4b. Check the instruction files

The files an agent reads at the start of every session decay quietly: a fact goes stale, the
same rule gets written in two places, a status file turns into a diary. Nobody notices until
an agent acts on the stale line, and every extra line costs context in every session. So each
interactive pass also looks over these files and proposes how to keep them short, current and
useful to an agent:

- the always-loaded instructions: `CLAUDE.md`, `AGENTS.md`, `CLAUDE.local.md` (the project's,
  plus any nested ones the session worked under) and `MEMORY.md`;
- the current-work tracker, if the project has one (`TASKS.md`, `TODO.md`, or whatever status
  file the instructions say to read first).

Read each file fresh from disk first. The copy loaded into this session may be hours old,
and proposing a fix for something already fixed wastes the user's attention. When an index
line in `MEMORY.md` looks wrong, read the memory file behind it too. Then `wc -c` each file
and note any that a single Read reports as truncated, because agents then act on part of it
without knowing.

Look for these, in order of how much damage they do:

1. **Stale or contradicted.** A line that the session, another instruction file, a memory or
   the disk contradicts: a retired tool described as live, a path, skill, hook, line
   reference or command that no longer exists. Check the disk (`ls`, `grep`) rather than
   trusting the text. An old date on its own is not a finding; it only matters when
   something contradicts the line.
2. **Said twice.** The same rule or fact in two files, or a copy of something the harness
   already supplies (a list of skills or tools). Keep it in the one file where it belongs and
   leave a pointer in the other. A memory that only repeats a rule already in an
   always-loaded instruction file counts: the instruction file wins.
3. **History in a state file.** Tracker lines that say what happened instead of what is true
   now: dated narrative, test counts, review findings, session names, hashes of merged work.
   Propose moving them word for word into a history file and rewriting the status as current
   state. If the tracker has no "rewrite the line, don't append" rule, propose adding one,
   since without it the file grows back.
4. **Not earning its place.** A line that would not change what an agent does: an explanation
   of the obvious, structure the repo already shows, a vague instruction where an exact
   command, path or id would do, or a rule with no reason attached (propose adding the reason
   in a clause, so the agent can judge the cases the rule didn't foresee).

What good looks like for an agent: one home per fact with pointers elsewhere; current state,
not history; the exact commands, paths and ids it cannot work out for itself; each rule with
its reason; how to verify the work is done; nothing the harness already provides.

Keep this step honest and small:

- Give evidence for every item: the line, and what contradicts or duplicates it.
- Propose the exact edit. Text that records something (history, a decision, a how-to) and
  sits in a file that is not in git is moved, not deleted, and the proposal says where it
  goes. A line that is simply false, or a pointer to something retired, can just be removed.
- Never quote a secret's value; refer to it by its heading or line number. If a line looks
  like a stray secret, ask what it is instead of proposing to move it.
- Don't propose reformatting, reordering or rewording for taste. If the files are in good
  shape, say so in one line.
- At most five items, the ones with the most effect. A long list doesn't get read. If more
  were verified, add one "also seen" line naming them.
- If the user turns an item down for a reason that will last ("keep that section"), offer to save
  it as a feedback memory so the same trim isn't proposed again.

The unattended nightly pass skips this sweep, because it would repeat itself every night.
There, propose an instruction-file fix only when the day's sessions directly exposed one.

### 5. Propose, then apply

Present the candidates as a short list before writing anything — the memory is curated and
the user wants the final say. For each item show: **what** it captures, **why** it's worth
keeping, its **destination**, and the **exact content** that'll be written. Then write only
what's approved. Memory files you write directly; hookify rules and skills you hand off to
their own tools. Close by confirming what landed where.

List the instruction-file items from step 4b in their own group after the session items,
labelled `TIDY` and numbered on from the session items. Each one names the file and the kind
of problem, then gives `What`, `Evidence` and `Edit` lines. They need the same approval before
anything is changed.

If after filtering there's nothing worth keeping and the instruction files need nothing,
say so in one line and stop.

## Memory file format

Match the existing entries exactly so new ones are indistinguishable from hand-written ones.

```markdown
---
name: <short-kebab-case-slug>
description: <one-line summary — this is what's scanned during recall, make it specific>
metadata:
  type: user | feedback | project | reference
---

<the fact in plain prose.>
```

- For **feedback** and **project** types, follow the fact with `**Why:**` and
  `**How to apply:**` lines — the why is what makes the entry act on rather than just read.
- Link related memories with `[[their-slug]]`. Link liberally; a `[[slug]]` that doesn't
  exist yet is fine — it marks a memory worth writing later.
- Pick `type` deliberately: **user** = who the user is; **feedback** = how you should work
  (corrections/confirmed approaches); **project** = ongoing work/constraints not in the code;
  **reference** = a pointer to an external resource.
- Convert relative dates to absolute (e.g. "today" → the actual date).

Then add one line to `MEMORY.md` under the matching section, never the content itself:

```markdown
- [Title](slug.md) — short hook describing why it matters
```

## Guardrails

- **Propose before writing.** The curated index is the point; don't bypass the user's say.
- **One fact per file**, and update-in-place beats duplicate.
- **No secrets in memory** — credential *locations* can go in CLAUDE.local.md, never values.
- **Don't reinvent tools** — hookify and skill-creator own their formats; hand off to them.
- **Stay honest** — empty is a valid result. Don't pad the list to seem productive.

## Example proposal

```
From this session, 3 worth keeping (1 update, 1 new, 1 handoff):

1. UPDATE  project_migration_019_revid_too_long.md
   What: PROD still blocked; DEV+UAT fixed by widening alembic_version to varchar(64).
   Why:  The existing memory predates the UAT fix — correct it in place.

2. NEW  feedback_propose_before_writing_memory.md  (type: feedback)
   What: Always show proposed memory writes before applying them.
   Why:  User curates memory and wants the final say.

3. HOOKIFY  (no memory file)
   What: Nudge "/reflect?" when the user says "that worked" / "it's fixed".
   Why:  Cheap reminder to capture while context is fresh — route to /hookify.

Instruction files, 1 worth tidying:

4. TIDY  AGENTS.md §11 (stale)
   What: "Fall back to the secondary account when a limit is hit" describes a manual step.
   Evidence: the global CLAUDE.md says account switching has been automatic since 2026-11-13.
   Edit: replace the three bullets with one line pointing at that section.

Apply all / pick a subset / edit any?
```
