#!/usr/bin/env bash
# Check every skill against the Agent Skills spec (https://agentskills.io/specification)
# with the reference validator, each SKILL.md against its size limit (check-size.sh), every
# skill file for a fixed model version (check-models.sh), and the plugin manifest with Claude
# Code if it is installed.
set -euo pipefail
shopt -s nullglob
cd "$(dirname "${BASH_SOURCE[0]}")/.."

fail=0
skills=(skills/*/ codex/skills/*/)
for dir in "${skills[@]}"; do
  uvx --quiet --from skills-ref==0.1.1 agentskills validate "$dir" || fail=1
done
echo "checked ${#skills[@]} skill(s)"

scripts/check-size.sh || fail=1
scripts/check-models.sh || fail=1

if command -v claude > /dev/null; then
  claude plugin validate . --strict || fail=1
fi
exit "$fail"
