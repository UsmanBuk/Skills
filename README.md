# skills

Agent skills I write or adapt and use in Claude Code, Codex CLI and any other agent
that reads `skills/<name>/SKILL.md`. Each skill follows the
[Agent Skills spec](https://agentskills.io/specification).

## Skills

In [`skills/`](skills), for Claude Code and Codex:

- [`leader`](skills/leader/SKILL.md): lead other agent sessions from one chat. When
  to hand work off, how to brief a worker, how to watch it, how to verify its result,
  and how to have it clean up before you clear its chat. For chats that run in tmux
  (Claude Code, Codex or the Antigravity CLI) it has three scripts: a roll call, a
  check that a chat's input box is clear before you type into it, and a reader for the
  "Heads up" card a Claude Code worker is showing.
  A Claude Code start-up hook tells a chat it is the leader.
- [`update`](skills/update/SKILL.md): type `update` into a leader chat and
  get a short status: the decisions that need you first, each with a recommendation, then
  one line per worker and what finished since the last update. Its script reads each
  worker's state, last message and last reply without typing into any chat. It uses two
  of the `leader` skill's scripts, so install both.
- [`workflow`](skills/workflow/SKILL.md): how a worker takes one ticket from pick-up to
  a verified change: a fresh planner, a build with tests, a clean-up, two independent
  reviews, evidence, then an independent verdict. A small ticket the leader marks light
  skips the planner and one review. The worker and the fresh agents read
  the project's own skills. [`evals/`](skills/workflow/evals) runs the whole flow on a
  throwaway project and checks the result. Its scripts start Codex through my machine's
  launcher (`~/.local/bin/codex-native`); point them at your own `codex`.
- [`gauntlet`](skills/gauntlet/SKILL.md): verify a finished code change with the full
  check stack (tests, types, lint, changed-line coverage, review).
- [`create-verification-skill`](skills/create-verification-skill/SKILL.md) and
  [`maintain-verification-skill`](skills/maintain-verification-skill/SKILL.md): give a
  project its own skill for driving the app the way a user does, and keep it honest.
- [`agent-evaluation`](skills/agent-evaluation/SKILL.md): prove that a change to a prompt,
  a model or an agent made it better: real cases, a baseline, repeated runs, regressions
  listed. With it, five skills for the evals themselves:
  [`eval-audit`](skills/eval-audit/SKILL.md) (can an existing eval be trusted),
  [`write-code-eval`](skills/write-code-eval/SKILL.md) (a check in code),
  [`write-judge-prompt`](skills/write-judge-prompt/SKILL.md) and
  [`validate-evaluator`](skills/validate-evaluator/SKILL.md) (a judge model, checked
  against a person's labels) and [`error-discovery`](skills/error-discovery/SKILL.md)
  (find the failure modes by reviewing real outputs). The last three need a person to label.
- [`worktree-db`](skills/worktree-db/SKILL.md): give a git worktree its own database,
  Docker Compose project and ports, and clean them up safely. The worktree itself comes
  from the tool; this covers what the built-in worktrees leave shared.
- [`deslop`](skills/deslop/SKILL.md) and [`unslop`](skills/unslop/SKILL.md): remove
  AI slop from code and AI tells from writing.
- [`write-like-me`](skills/write-like-me/SKILL.md): draft a message in my own voice, from
  recent samples of my writing in Slack and Gmail. It is written for me: to use it, change
  the name, the Slack member id and the fallback profile to yours.
- [`reflect`](skills/reflect/SKILL.md) combines independent Opus and Sol reviews and
  asks before changing memory, `AGENTS.md`, `CLAUDE.md` or other files. On my machine
  a separate nightly job reviews filtered Claude, Codex and Gemini messages. In the
  morning Claude Code reuses those results and checks new evidence separately.
  See [paired review](skills/reflect/pair.md) for local requirements.
- [`plain`](skills/plain/SKILL.md): write or rewrite text in the manner of Simplified
  Technical English (ASD-STE100), on request: short active sentences, one name per thing.
- [`recall`](skills/recall/SKILL.md): see Claude Code's memory for a project. `/recall` adds a
  `Memory` folder to the project that opens the memory notes (a link, kept out of git) and shows
  the index; `/recall find <words>` searches every project's notes. Codex can use it to read the
  same notes. With the plugin, a start-up hook adds the link by itself (below).

In [`codex/skills/`](codex/skills), for Codex only, because Claude Code has its own
version of each or is the tool being called:

- [`fable-review`](codex/skills/fable-review/SKILL.md): have Codex ask
  Claude to review its work, and check that a full review came back.
- [`simplify`](codex/skills/simplify/SKILL.md): simplify code without changing what it
  does. Claude Code has its own `/simplify`.
- [`context7-docs`](codex/skills/context7-docs/SKILL.md): look up current library docs
  through the Context7 MCP before using a library.
- [`karpathy-guidelines`](codex/skills/karpathy-guidelines/SKILL.md): guidelines against
  common LLM coding mistakes. Claude Code has the plugin.

### Credits

`create-verification-skill`, `maintain-verification-skill`, `deslop` and `unslop` are by
Lauren Tan ([poteto/plugins](https://github.com/poteto/plugins)), MIT; each folder keeps
its licence or source note. Parts of `gauntlet` are adapted from
[AmazingAng/old-coder](https://github.com/AmazingAng/old-coder), MIT.
`eval-audit`, `write-code-eval`, `write-judge-prompt`, `validate-evaluator` and
`error-discovery` are by Hamel Husain and Shreya Shankar
([ai-evals-course/evals-skills](https://github.com/ai-evals-course/evals-skills)),
Apache-2.0, unchanged. `agent-evaluation` is by Arjun Prabhulal
([arjunprabhulal/agent-skills](https://github.com/arjunprabhulal/agent-skills)), MIT,
unchanged.
`karpathy-guidelines` is by Forrest Chang
([forrestchang/andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills)), MIT.

### Leader start-up hook

`skills/leader/scripts/session-start.sh` is a Claude Code SessionStart hook that tells
an interactive chat it is the leader, so you don't have to type `/leader`. Register it
in `~/.claude/settings.json`, with the path your install method gave the skill:

```json
{ "hooks": { "SessionStart": [ { "hooks": [
  { "type": "command", "command": "bash ~/.claude/skills/leader/scripts/session-start.sh" }
] } ] } }
```

Add part of a model id as an argument (`session-start.sh opus`) and only chats on that
model lead. Start a worker with `LEADER_ROLE=worker` in its environment and the hook
stays quiet for it. A chat that a roll call enrolled is told it is that leader's
worker instead, including after `/clear`. Headless runs (`claude -p`) never get the note.

### Recall start-up hook

The Claude Code plugin turns on a start-up hook (`hooks/hooks.json`) that adds the `Memory` link
when a chat starts in a repository's top folder, so you don't have to type `/recall`. It prints
nothing and never stops a chat. It leaves alone headless runs (`claude -p`), other agents, a
subfolder, a folder that isn't a repository, the home folder, a `Memory` that is already there, and
memory that is turned off or moved by `autoMemoryDirectory`. To turn it off, set
`RECALL_AUTO_LINK=0`, for example under `env` in `~/.claude/settings.json`.

With any other install method, register it yourself, with the path your install gave the skill:

```json
{ "hooks": { "SessionStart": [ { "hooks": [
  { "type": "command", "command": "python3 ~/.claude/skills/recall/scripts/recall.py hook" }
] } ] } }
```

## Install

With the [`skills` CLI](https://github.com/vercel-labs/skills), which asks which
skills and which agents you want:

```bash
npx skills add UsmanBuk/skills
```

Add `--skill <name>` for one skill, or `-a codex` to target one agent. The list it
shows includes the Codex-only skills: leave those out for any other agent.

As a Claude Code plugin:

```
/plugin marketplace add UsmanBuk/skills
/plugin install usmanbuk@usmanbuk-skills
```

As Codex plugins, from the same manifest. `usmanbuk` is the `skills/` folder and
`usmanbuk-codex` is the `codex/skills/` folder:

```bash
codex plugin marketplace add UsmanBuk/skills
codex plugin add usmanbuk@usmanbuk-skills
codex plugin add usmanbuk-codex@usmanbuk-skills
```

Or copy a skill folder by hand into `~/.claude/skills/` for Claude Code or
`~/.agents/skills/` for Codex.

Use one method per machine. Codex lists a skill twice if it finds it in two
places.

## MCP servers

[`mcp/servers.json`](mcp/servers.json) lists the MCP servers I use in every project, and
`scripts/mcp-setup.py` adds them to Claude Code (user scope) and Codex:

- `context7`: current library docs. Its key is read from `CONTEXT7_API_KEY`; the list
  holds only that name.
- `microsoft-learn`, `aws-knowledge`: the official Microsoft and AWS docs.
- `grep-app`: search across public GitHub code.
- `playwright`, `chrome-devtools`: drive a browser.
- `atlassian`: Jira and Confluence. You log in the first time a chat uses it.

```bash
scripts/mcp-setup.py            # says what it would do
scripts/mcp-setup.py --apply    # does it
```

It only adds: a server you already have under the same name is left as it is, nothing is
removed, and no login or key is set up. The last three are npm packages at pinned
versions, installed into `~/.local/share/mcp-servers` (set `MCP_DIR` to change that), so
they need Node. It needs Python 3.11 or later.

Two things it leaves to you. On a machine with no Chrome, `playwright` needs
`--browser chromium`. Codex asks before each `grep-app` call, so a read-only `codex exec`
refuses it until that server has `default_tools_approval_mode = "approve"` in
`~/.codex/config.toml`.

## Add a skill

```bash
scripts/new-skill.sh my-skill          # creates skills/my-skill/SKILL.md
scripts/new-skill.sh my-skill codex    # creates codex/skills/my-skill/SKILL.md
scripts/validate.sh                    # checks every skill against the spec
scripts/sync.sh                        # links every skill into the Claude Code and Codex folders
```

`validate.sh` needs [uv](https://docs.astral.sh/uv/). It runs on every push and
pull request too.

Each `SKILL.md` has a size limit, so a skill can't keep growing: 16,000 bytes, or the
skill's own figure in `scripts/check-size.sh` (`leader` 22,000, `workflow` 18,000). Over the
limit, `validate.sh` fails and the pre-commit hook that `sync.sh` turns on refuses the commit.
To add something, take something out: merge rules that say the same thing, cut a story down
to its rule, or move detail to a file beside `SKILL.md`.

A skill names no fixed model version, so it picks up the newest model by itself and no job
has to keep it current. Use the tool's floating name (`fable`, `opus`, `sonnet`, `haiku` in
Claude Code) or name no model, so the tool's own default applies (Codex reads
`~/.codex/config.toml`). `scripts/check-models.sh` looks for a model ID (`claude-fable-5-2`) or
a name with a version (Fable 5.2) in every skill file; `validate.sh` and the pre-commit hook
run it.

A skill copied from elsewhere keeps a `SOURCE.md` whose `Source:` line links the
upstream folder or file at a commit. `scripts/check-upstream.py <skills-folder>...`
lists the copied skills whose upstream changed after that commit. It only reports;
updating a skill is up to you.

`sync.sh` replaces any skill of the same name in `~/.claude/skills` and
`~/.agents/skills` (Codex reads the second one) with a symlink into this repo, so an
edit here is live at once. A skill in `skills/` goes to both tools and a skill in
`codex/skills/` goes to Codex only. It also links skills from `private-skills/`, which
is git-ignored, for skills that stay on your own machine. `targets.conf` limits a skill
in `skills/` or `private-skills/` to one tool, or to none.

The spec rules that trip people up:

- `name` is lowercase letters, digits and hyphens, 64 characters at most, and
  equal to the folder name.
- `description` is 1024 characters at most. Say what the skill does and when
  the agent should use it, because the agent reads only this line when it
  decides whether to load the skill.
- Keep `SKILL.md` under 500 lines. Put long material in `references/`, code in
  `scripts/` and templates in `assets/`, and link to them from `SKILL.md`.

## Layout

```
skills/<name>/SKILL.md        one folder per skill, for Claude Code and Codex
codex/skills/<name>/SKILL.md  skills for Codex only
private-skills/<name>/        your own unpublished skills (git-ignored)
targets.conf                  which tools sync.sh links a skill into, where the folder doesn't say
skills.sh.json                tells the skills CLI to look in codex/skills/ too
.claude-plugin/               plugin manifest, read by both Claude Code and Codex
mcp/servers.json              the MCP servers scripts/mcp-setup.py adds to both tools
scripts/                      new-skill.sh, validate.sh, check-size.sh, check-models.sh, sync.sh, check-upstream.py, mcp-setup.py
.githooks/                    pre-commit: runs check-size.sh and check-models.sh on what is being committed
.github/workflows/            runs validate.sh in CI
```

## License

MIT. See [LICENSE](LICENSE).
