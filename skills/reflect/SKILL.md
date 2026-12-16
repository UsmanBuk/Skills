---
name: reflect
description: Use when the user says "reflect", runs /reflect, asks to capture lessons or wrap up a session, tidy CLAUDE.md or AGENTS.md, or review nightly proposals. Reuse completed overnight Opus and Sol reports, run paired checks on new evidence and ask before applying changes.
---

# Reflect

Keep the few lessons that change future work. Empty is a valid outcome.

**Start here.** On /reflect or “reflect”, check this project's nightly queue first unless the user limited the scope. In a fresh morning chat, show the pending review. Reuse saved paired results. Run the interactive Opus and Sol check only for new session evidence, new TIDY findings or older unpaired proposals. Never spawn reviewers from another reviewer.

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

If the directory or `MEMORY.md` is missing, create it only when applying an approved memory. Start the index with a
`# Project Memory` heading and add sections as entries need them.

`MEMORY.md` is the entrypoint — read it first, both to dedup against what already exists and
to match the section structure (## User, ## Feedback, ## Project Expectations, ## References,
## Patterns to Remember, etc.). Topic files hold the detail; the index just points to them.

Also read the project's own instruction files before proposing anything: `CLAUDE.md`,
`AGENTS.md`, `CLAUDE.local.md` and any docs folder (e.g. `.project/docs/`, `docs/`) that exist.

## Nightly queue

This section applies only on a machine that has the nightly job, which is not part of this
skill. Without it there is no queue: skip to the pass.

At 23:15 UK `~/.claude/reflect/run.sh` collects filtered interactive Claude, Codex and
Gemini messages from the last 24 hours per project. Opus and Sol independently review
the same evidence. The job saves nonempty comparisons in
`~/.local/share/claude-reflect/pending/<project>/<date>.md` for approval.

Run `python3 ~/.claude/reflect/projects.py queue-key "$PWD"` from the project directory.
Use exactly that key for `<project>`. Never guess from a folder name. Empty output means skip the queue. Report a
failed lookup as unchecked. Read only this project's pending folder and rejection file.
Check `~/.local/share/claude-reflect/failures/<project>.txt` for an incomplete run.
Use pasted reports directly when supplied.

- A first line of `<!-- reflect-pair-v1: Opus + Sol -->` means both reviews finished.
  Recheck against current memory, instructions and files, then go straight to step 5.
  Never send that report through the pair again. A grouped item may have one reviewer
  or conflicting proposals. Keep that distinction and merge equivalent wording.
- Older reports lack that marker. Run the pair on their unresolved proposals only.
  Skip empty reports. Keep each file and item number attached to the result.
- Merge duplicates across dates. Show unresolved choices first. A queue-only request
  needs no fresh session sweep. When the user also requests a session pass, review
  only the additional evidence and return one combined list.

When the user turns a queued proposal down, append one line to
`~/.local/share/claude-reflect/rejected/<project>.md`: the date, the target file or slug, what
it proposed in a few words, and his reason. The nightly pass reads that file and won't propose
the same thing again. After he has decided on every item in a file, delete that file so the
hook stops reminding. Never close an undecided item.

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
| Durable, always-on instruction | Shared rules in **AGENTS.md** and **CLAUDE.md**. Scope tool-specific rules to Codex in AGENTS.md or Claude in CLAUDE.md. Personal guidance goes in CLAUDE.local.md | Keep one rule with a pointer where needed. Edit a shared symlink target once |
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

### Opus and Sol check (interactive only)

For new session evidence, unpaired legacy proposals or fresh TIDY findings only, follow [the paired review instructions](pair.md).
Run the helper from the project root. Substitute real evidence for the example and wait for both results.

```bash
python3 "${CLAUDE_SKILL_DIR}/review_pair.py" <<'REFLECT_INPUT'
claude | proof-size | User chose a small proof because the kiosk is narrow.
current | proof-size | AGENTS.md still specifies full size.
REFLECT_INPUT
```

Use only sanitised evidence suitable for both providers. No raw transcripts, secrets, private client data or personal details. If nothing can be sent, say why the pair did not run. A failed or partial run must be labelled incomplete. Never present it as agreement.

### 5. Propose, then apply

Combine the completed reviews into one short list before writing anything — the memory is curated and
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

> **1. Update the shared proof rule · Opus and Sol agree**
>
> AGENTS.md still requires full-size proofs. CLAUDE.md links to that file.
> Replace the old line once with “Use a small proof for kiosk checks because the viewport is narrow.”
>
> Apply this change?
