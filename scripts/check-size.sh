#!/usr/bin/env bash
# Fail when a skill's SKILL.md is over its size limit, so a skill can't keep growing: to add
# something, take something out. Sizes are in bytes.
#   check-size.sh            checks the files as they are on disk (validate.sh and CI run this)
#   check-size.sh --staged   checks what is about to be committed (the pre-commit hook runs this),
#                            so another chat's unfinished edits can't block your commit
set -euo pipefail
shopt -s nullglob
cd "$(dirname "${BASH_SOURCE[0]}")/.."

DEFAULT=16000
# Longer skills get their own limit, set a little above their size on 2026-12-13.
declare -A LIMIT=([leader]=22000 [workflow]=18000)

if [[ ${1:-} == --staged ]]; then
  mapfile -t files < <(git ls-files ':(glob)skills/*/SKILL.md' ':(glob)codex/skills/*/SKILL.md')
else
  files=(skills/*/SKILL.md codex/skills/*/SKILL.md)
fi

fail=0
for file in "${files[@]}"; do
  name="$(basename "$(dirname "$file")")"
  if [[ ${1:-} == --staged ]]; then size="$(git cat-file -s ":$file")"; else size="$(wc -c < "$file")"; fi
  limit="${LIMIT[$name]:-$DEFAULT}"
  if ((size > limit)); then
    echo "$file is $size bytes, over its limit of $limit." >&2
    echo "  Take something out before you add: merge rules that say the same thing, cut a story" >&2
    echo "  down to its rule, or move detail to a file beside SKILL.md. Raise the limit in" >&2
    echo "  scripts/check-size.sh only on the owner's word." >&2
    fail=1
  fi
done
exit "$fail"
