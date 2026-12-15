#!/usr/bin/env bash
# Start one fresh, read-only agent for a ticket. It gets paths and reads the files itself.
#   fresh.sh plan|review-claude|review-codex|verdict <ticket-folder> <code-folder> [base-commit]
# The answer goes to <ticket-folder>/<role>.md and the agent's log beside it. An answer from an
# earlier run is kept as <role>-1.md, <role>-2.md and so on.
# The prompt is prompts/<role>.md with the paths filled in. Nothing else is added to it.
# A Claude run that hits a usage limit starts again on the next account, then on Opus.
# A Claude run on Fable has no advisor tool. A run on Opus keeps the advisor that the settings name.
# A review or a verdict judges the commit the code folder is on when it starts, so the script
# stops if anything there is uncommitted. Before a verdict it runs check-done.py on done.md.
set -euo pipefail
role="$1" ticket="$(realpath "$2")" code="$(realpath "$3")" base="${4:-}"
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case "$role" in
  plan)                  template=plan    tool=claude effort=xhigh ;;
  review-claude)         template=review  tool=claude effort=high ;;
  review-codex)          template=review  tool=codex  effort=high ;;
  verdict)               template=verdict tool=claude effort=high ;;
  *) echo "fresh.sh: unknown role $role" >&2; exit 2 ;;
esac
[[ -f $ticket/ticket.md ]] || { echo "fresh.sh: no ticket.md in $ticket" >&2; exit 2; }
[[ $template == plan || -n $base ]] || { echo "fresh.sh: $role needs the base commit" >&2; exit 2; }

commit=""
if [[ $template != plan ]]; then
  [[ -z "$(git -C "$code" status --porcelain --untracked-files=no)" ]] ||
    { echo "fresh.sh: $code has uncommitted changes, and $role would judge them as part of the commit. Commit them, then start it again." >&2; exit 2; }
  commit="$(git -C "$code" rev-parse HEAD)"
fi
if [[ $template == verdict ]]; then
  # Exit 3 means it found no table to check: the verdict still runs.
  "$here/check-done.py" "$ticket" "$code" "$base" "$commit" >&2 || [[ $? == 3 ]] || exit 1
fi

out="$ticket/$role.md" log="$ticket/$role.log"
prompt="$(sed -e "s|{TICKET}|$ticket|g" -e "s|{CODE}|$code|g" -e "s|{BASE}|$base|g" -e "s|{HEAD}|$commit|g" "$here/prompts/$template.md")"
if [[ -e $out ]]; then
  n=1; while [[ -e $ticket/$role-$n.md ]]; do n=$((n + 1)); done
  mv "$out" "$ticket/$role-$n.md"
  [[ ! -e $log ]] || mv "$log" "$ticket/$role-$n.log"
fi
cd "$code"

if [[ $tool == codex ]]; then
  # The native binary and its flags are the ones the machine instructions give.
  { read -r root; read -r bin; } < <("$HOME/.local/bin/codex-native")
  env -u CODEX_MANAGED_BY_BUN -u CODEX_MANAGED_BY_PNPM -u CODEX_MANAGED_BY_VITE_PLUS \
    CODEX_MANAGED_PACKAGE_ROOT="$root" CODEX_MANAGED_BY_NPM=1 \
    "$bin" exec --skip-git-repo-check -s read-only -c model_reasoning_effort="$effort" \
    -C "$code" -o "$out" "$prompt" < /dev/null > "$log" 2>&1
else
  # FRESH_MODEL names the model for this run. Without it the run is on Fable, with two exceptions
  # below that move it to Opus.
  model="${FRESH_MODEL:-fable}"
  switcher="$HOME/.local/share/ai-limits"
  # The accounts with room for a model, emptiest first, as a chat picks one when it switches.
  # Opus runs keep optimus first. Nothing is printed when the usage can't be read.
  accounts_for() {
    python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import autoswitch as a
fable = "fable" in sys.argv[2]
accs = a.accounts()
room = sorted((n in a.LAST, a.used(accs.get(n), fable), i, n) for i, n in enumerate(a.ORDER))
names = [r[3] for r in room if r[1] < a.THRESHOLD]
if not fable and "optimus" in names:
    names.remove("optimus"); names.insert(0, "optimus")
print(" ".join(names) or "none")' "$switcher" "$1" 2>/dev/null || true
  }
  accounts="$(accounts_for "$model")"
  if [[ -z ${FRESH_MODEL:-} && $accounts == none ]]; then
    echo "fresh.sh: Fable is out on every account, so $role runs on Opus. Say so in your report." >&2
    model=opus accounts="$(accounts_for opus)"
  elif [[ -z ${FRESH_MODEL:-} && $role == plan && $accounts != *" "* && -n $accounts ]]; then
    # Fable is the tightest limit. The last account with any left is kept for the leader's own
    # chat, the reviews and the verdict, so the plan runs on Opus.
    echo "fresh.sh: one account has Fable left ($accounts), kept for the leader, the reviews and the verdict, so the plan runs on Opus. Say so in your report." >&2
    model=opus accounts="$(accounts_for opus)"
  fi
  # Usage not readable: one run on optimus, as before.
  [[ -n $accounts && $accounts != none ]] || accounts=optimus
  # The agent gets two tools, Read and Bash, and no connectors, so it can't reach Jira, a drive,
  # a browser or another agent. Its shell runs in a sandbox that can't write to the code or the
  # ticket folder. Hooks are off, because a start-up hook's text would end up in the answer.
  settings="$(python3 - "$code" "$ticket" <<'PY'
import json, sys

code, ticket = sys.argv[1:]
print(json.dumps({
    "disableAllHooks": True,
    "sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False,
                "failIfUnavailable": True, "filesystem": {"denyWrite": [code, ticket]}},
}))
PY
)"
  # One run on an account. Exit 0: the answer is in $out. Exit 75: the account hit its usage
  # limit, so the next account can try. Anything else is a failure.
  run_on() {
    local config="$HOME/.claude-$1"
    [[ $1 != optimus ]] || config="$HOME/.claude"
    local env=(CLAUDE_CONFIG_DIR="$config")
    # A Fable run gets no advisor. Its only allowed advisor is Fable itself, which sees the same
    # conversation and took 38% of these runs' Fable (December 2026). An Opus run keeps it.
    [[ $model != *fable* ]] || env+=(CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1)
    env "${env[@]}" claude -p "$prompt" --model "$model" --effort "$effort" \
      --permission-mode bypassPermissions --tools Bash Read --strict-mcp-config \
      --settings "$settings" --output-format stream-json --verbose < /dev/null > "$log" 2>&1 || true
    python3 - "$log" > "$out" <<'PY'
import json, re, sys
result = limit = None
for line in open(sys.argv[1], errors="replace"):
    try:
        entry = json.loads(line)
    except ValueError:
        continue
    if not isinstance(entry, dict) or entry.get("type") != "result":
        continue
    text = entry.get("result") or ""
    if not entry.get("is_error"):
        result = text
    elif entry.get("api_error_status") == 429 or re.search(r"hit your .{0,24}limit", text):
        limit = text
if result:
    print(result)
elif limit:
    print(f"fresh.sh: {limit.split('. ')[0]}", file=sys.stderr)
    sys.exit(75)
else:
    sys.exit("fresh.sh: the agent gave no answer; see its log")
PY
  }
  status=75
  while [[ $status == 75 ]]; do
    for account in $accounts; do
      status=0; run_on "$account" || status=$?
      [[ $status == 75 ]] || break
      echo "fresh.sh: $account is at its usage limit for $model." >&2
    done
    # Every account refused Fable: one more round on Opus.
    [[ $status == 75 && $model == *fable* && -z ${FRESH_MODEL:-} ]] || break
    echo "fresh.sh: Fable is out on every account, so $role runs on Opus. Say so in your report." >&2
    model=opus accounts="$(accounts_for opus)"
    [[ -n $accounts && $accounts != none ]] || accounts=optimus
  done
  if [[ $status == 75 ]]; then
    rm -f "$out"
    echo "fresh.sh: every account is at its usage limit. Tell the leader, who waits for the reset." >&2
  fi
  [[ $status == 0 ]] || exit "$status"
fi
[[ -s $out ]] || { echo "fresh.sh: $out is empty; see $log" >&2; exit 1; }
echo "$out"
