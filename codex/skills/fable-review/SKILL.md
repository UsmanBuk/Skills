---
name: fable-review
description: Use the latest Claude Fable for code review and verification. Use this skill when the user asks to ask Claude, get a Claude review, use Claude for verification, invoke Fable, compare another review with Claude, or diagnose an incomplete Claude CLI review. Check the exact model that ran and require a complete verdict.
---

# Claude Fable review

Use Claude as an independent reviewer, then verify its claims against the
repository before reporting or implementing them. Use the latest released
Fable unless the user requests a specific version.

## Preflight

1. Read the repository's own agent and project instructions first.
2. For the first review in a session, check the latest Fable version and exact
   model ID in [Anthropic's model guide](https://code.claude.com/docs/en/model-config#work-with-fable).
   This file names no version on purpose, so it can't go out of date. If the
   guide is unavailable, run the probe below once with `--model fable` and take
   the `canonicalModel` it reports as the full ID, but only if that has the
   form `claude-fable-<major>-<minor>`. If it has any other form, stop and
   report what came back. Disclose that you could not confirm the ID is the
   latest.
3. Follow local account selection instructions first. Use the selected Claude
   launcher in every command below. Check `claude --version` and `claude auth
   status`. Report only authentication method/provider and login state.
   Never print tokens or credential values.

Set `FABLE_MODEL` to the chosen full ID for the probe, review and any retry.
The `fable` alias can point to an older model through a gateway or local
override, so it is only the fallback above.

```bash
FABLE_MODEL=<the full ID>
```

Run a low-cost probe for each new model, account or provider. In a fresh
shell, set `FABLE_MODEL` again before running the command.

```bash
timeout --signal=TERM --kill-after=10s 60s \
  claude --print --safe-mode --model "${FABLE_MODEL:?}" --effort low \
  --no-session-persistence --tools "" --output-format json \
  "Reply exactly FABLE_OK. Do not use tools." </dev/null
```

Require `result` to be `FABLE_OK`, `subtype` to be `success` and `is_error` to
be false. For both the probe and the review, check that the main model's
`modelUsage` entry has the exact expected `canonicalModel` and provider.
Ignore known helper calls such as Haiku. Reject missing or ambiguous evidence
and report any fallback separately. A family prefix match is insufficient.

## Prepare the review input

Prefer supplying a frozen patch directly on stdin. This avoids plugin, hook,
workspace, and database side effects while ensuring Claude reviews exactly the
intended scope.

- For committed work, use the exact commit patch (`git show --stat --patch
  <sha>`).
- For uncommitted work, include `git diff --no-ext-diff`, the staged diff, and
  the contents of every relevant untracked file. `git diff` alone omits
  untracked files.
- Include the task intent, authoritative constraints, and the areas Claude
  should assess. Do not include secrets or client data that is outside the
  review scope.
- Tell Claude: "Return the final review in this turn; do not announce a plan."

## Invoke the substantive review

Pass the same full model ID even when the user's default is Fable.

```bash
timeout --signal=TERM --kill-after=10s 300s \
  claude --print --safe-mode --model "${FABLE_MODEL:?}" --effort medium \
  --no-session-persistence --tools "" --output-format json
```

Pass the review prompt and complete patch on stdin. Allow 180–300 seconds for a
real review; 30–60 second timeouts can terminate a healthy agentic review before
it produces a verdict. Poll long-running commands frequently enough to keep the
user informed.

This command, with `--tools ""`, is for a review of a patch you pipe in: Claude
sees only that text. When Claude must read the repository itself, such as a
plan, or a verdict checked against evidence files, start it in the repository
with read-only tools: `cd <repo> && claude --print --safe-mode --model "${FABLE_MODEL:?}"
--effort medium --no-session-persistence --tools "Read,Grep,Glob"
--output-format json < prompt.md`. Add `--add-dir <folder>` only for a folder it
must read that holds no secrets. Reading files takes longer, so run it in the
background, not under the 300-second limit. Besides the checks below, reject
the result if `num_turns` is 1, because then it read no file, and read
`permission_denials` for a refused read it needed. The "tools disabled" retry
below applies only to patch reviews.

Use high effort only when the user requests it or the review genuinely needs
the extra reasoning time. Medium effort is the reliable default for code
review.

## Accept or retry the result

A completed process is not automatically a completed review. Accept the result
only when all of these hold:

- structured output reports success without an error;
- the review's own `modelUsage` passes the exact model and provider checks above;
- the visible result contains a verdict or findings, not just hidden reasoning;
  and
- the response addresses the requested review dimensions.

A response such as "I'll review this patch, starting with..." is incomplete,
even if the API ended normally. Retry once with the patch supplied directly,
safe mode, tools disabled, and an explicit same-turn final-answer instruction.
Do not describe an opening-only response as a successful review.

If the process times out, distinguish a caller timeout from authentication,
connectivity, or installation failure by checking CLI debug/session evidence
without exposing credentials.

## Triage Claude's findings

Claude's output is review input, not ground truth.

1. Verify each claimed issue against the actual repository and project scope.
2. Separate confirmed defects from incorrect assumptions and optional
   hardening.
3. Do not implement review suggestions unless the user requested fixes or the
   active task already authorizes them.
4. Report the exact canonical model ID, whether the review completed, confirmed findings, and
   any rejected findings with a short reason.

## Persistent default model

Only change persistent Claude configuration when the user requests a new
default. Use `fable` for a rolling default or the full ID for a requested pin.
Preserve unrelated settings, validate the JSON and repeat the probe without
`--model`. Report any mismatch with the intended version.
