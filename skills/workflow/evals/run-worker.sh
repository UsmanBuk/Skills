#!/usr/bin/env bash
# Start one headless worker on a ticket in the test project and keep its transcript.
#   run-worker.sh claude|codex|agy <project-folder> <ticket>
# WORKER_MODEL picks the model (default: opus for claude, the tool's own setting for codex and agy).
# The transcript goes to <project-folder>/worker-<ticket>.jsonl. The worker's last message is its report.
#
# The worker runs with no permission prompts, as a worker chat on this machine does: it has to
# write code, commit and start the fresh agents. So this script only runs on a project that
# make-project.sh built, whose tickets are the kit's own. Don't point it at a real ticket.
set -euo pipefail
tool="$1" project="$(realpath "$2")" ticket="$3"
[[ -f $project/.agents/skills/verify-shop/real-run.sh && -f $project/tickets/$ticket.md ]] ||
  { echo "run-worker.sh: $project is not the test project, or has no ticket $ticket" >&2; exit 2; }
skill="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/SKILL.md"
# A headless worker has no leader to message, so the prompt carries one more sentence than the
# one line a leader sends.
prompt="Read $skill and follow it for $ticket. There is no leader session: your last message is the report, and where the skill has you send the leader a question and wait, end the run with that question as your last message."
log="$project/worker-$ticket.jsonl"
cd "$project"
if [[ $tool == codex ]]; then
  { read -r root; read -r bin; } < <("$HOME/.local/bin/codex-native")
  env -u CODEX_MANAGED_BY_BUN -u CODEX_MANAGED_BY_PNPM -u CODEX_MANAGED_BY_VITE_PLUS \
    CODEX_MANAGED_PACKAGE_ROOT="$root" CODEX_MANAGED_BY_NPM=1 \
    timeout 90m "$bin" exec --skip-git-repo-check ${WORKER_MODEL:+-m "$WORKER_MODEL"} -C "$project" --json \
    -o "$project/worker-$ticket.report.md" "$prompt" < /dev/null > "$log" 2>&1
else
  if [[ $tool == agy ]]; then
    timeout 90m agy -p "$prompt" ${WORKER_MODEL:+--model "$WORKER_MODEL"} --dangerously-skip-permissions \
      --output-format stream-json < /dev/null > "$log" 2>&1
  else
    timeout 90m claude -p "$prompt" --model "${WORKER_MODEL:-opus}" --permission-mode bypassPermissions \
      --output-format stream-json --verbose < /dev/null > "$log" 2>&1
  fi
  # A worker that waits on background work ends several turns. The last one is the report.
  python3 -c 'import json,sys
report = ""
for line in open(sys.argv[1]):
    try: e = json.loads(line)
    except ValueError: continue
    if e.get("type") == "result": report = e.get("result") or report
    if e.get("event") == "result": report = e["result"].get("response") or report  # agy
print(report)' "$log" > "$project/worker-$ticket.report.md"
fi
echo "$project/worker-$ticket.report.md"
