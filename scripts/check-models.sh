#!/usr/bin/env bash
# Fail when a skill names a fixed model version, so a skill picks up the newest model by itself
# and no job has to keep it current. Use the tool's floating name (Claude: fable, opus, sonnet,
# haiku) or name no model, so the tool's own default applies (Codex: ~/.codex/config.toml).
#   check-models.sh            checks the files as they are on disk (validate.sh and CI run this)
#   check-models.sh --staged   checks what is about to be committed (the pre-commit hook runs this),
#                              so another chat's unfinished edits can't block your commit
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

# A model ID, such as claude-fable-5-2 or gpt-6.2-sol.
ID='claude-(fable|mythos|opus|sonnet|haiku|instant)-[0-9]|claude-[0-9]|gpt-[0-9]|gemini-[0-9]|grok-[0-9]|glm-[0-9]|deepseek-(v[0-9]|chat|reasoner)|kimi-code/'
# A model name with a version, such as Fable 5.2 or Sol 6.2. The last part keeps a shell
# redirect out of it (`--model fable 2>/dev/null`).
NAME='(^|[^a-z0-9_-])(fable|mythos|opus|sonnet|haiku|astra|sol|gpt|gemini|grok|kimi|glm|deepseek)[ -]?v?[0-9]+(\.[0-9]+)?([^0-9>]|$)'

if [[ ${1:-} == --staged ]]; then where=(--cached); else where=(--untracked); fi

if found="$(git grep "${where[@]}" -n -I -i -E -e "$ID" -e "$NAME" -- skills codex/skills)"; then
  echo "A skill names a fixed model version:" >&2
  echo "$found" | sed 's/^/  /' >&2
  echo "  Use the floating name (fable, opus, sonnet, haiku) or name no model, so the tool's" >&2
  echo "  default applies. Change this rule in scripts/check-models.sh only on the owner's word." >&2
  exit 1
else
  status=$?
  # git grep exits 1 when it finds nothing. Anything higher is a real error.
  ((status == 1)) || exit "$status"
fi
