#!/usr/bin/env bash
# Start one fresh, read-only agent for a ticket. It gets paths and reads the files itself.
#   fresh.sh plan|review-claude|review-codex|verdict <ticket-folder> <code-folder> [base-commit]
# The answer goes to <ticket-folder>/<role>.md and the agent's log beside it. An answer from an
# earlier run is kept as <role>-1.md, <role>-2.md and so on.
# The prompt is prompts/<role>.md with the paths filled in. Nothing else is added to it.
# A Claude run that hits a usage limit starts again on the next account. When Fable is out, the
# plan runs on Codex's newest Astra at extra high on sentinal, and so do the Claude review and the
# verdict unless a Codex chat started this script (its work keeps a check from Claude). Opus is
# the last fallback: for those two after a Codex chat, when sentinal is full, or when Codex fails.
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
  [[ ! -e $ticket/$role-codex.log ]] || mv "$ticket/$role-codex.log" "$ticket/$role-$n-codex.log"
fi
cd "$code"

# One Codex run, read-only. $1 is the model (empty: Codex's own setting), $2 the effort, $3 the
# Codex home (empty: the caller's, ~/.codex unless an nhs chat started this). The native binary
# and its flags are the ones the machine instructions give.
run_codex() {
  local model_args=() home=() root bin
  [[ -z $1 ]] || model_args=(-m "$1")
  [[ -z ${3:-} ]] || home=(CODEX_HOME="$3")
  { read -r root; read -r bin; } < <("$HOME/.local/bin/codex-native")
  env -u CODEX_MANAGED_BY_BUN -u CODEX_MANAGED_BY_PNPM -u CODEX_MANAGED_BY_VITE_PLUS \
    CODEX_MANAGED_PACKAGE_ROOT="$root" CODEX_MANAGED_BY_NPM=1 "${home[@]}" \
    "$bin" exec --skip-git-repo-check -s read-only -c model_reasoning_effort="$2" "${model_args[@]}" \
    -C "$code" -o "$out" "$prompt" < /dev/null > "$log" 2>&1
}

if [[ $tool == codex ]]; then
  run_codex "" "$effort"
else
  # FRESH_MODEL names the model for this run. Without it the run is on Fable, with two exceptions
  # below that move it off Fable (off_fable).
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
  # The nearest agent among the processes above this script: codex, claude or nothing. Both run
  # under a launcher's name (sentinal, nhs; tom, madara): Codex from its npm package's vendor
  # folder, Claude Code from its versions folder.
  agent_above() {
    local pid=$PPID stat comm exe
    while (( pid > 1 )); do
      read -r stat 2>/dev/null < "/proc/$pid/stat" || return 0
      comm="$(cat "/proc/$pid/comm" 2>/dev/null)" exe="$(readlink "/proc/$pid/exe" 2>/dev/null)" || true
      exe="${exe% (deleted)}"
      if [[ $comm == codex || ${exe##*/} == codex || $exe == */@openai/codex-*/vendor/* ]]; then echo codex; return 0; fi
      if [[ $comm == claude || $exe == */claude/versions/* ]]; then echo claude; return 0; fi
      read -r _ pid _ <<< "${stat##*) }"
    done
  }
  # Found now, before the shell that started a background run can end. With no agent above,
  # a Codex shell's CODEX_SESSION_ID says a Codex chat started it.
  builder="$(agent_above)"
  [[ -n $builder || -z ${CODEX_SESSION_ID:-} ]] || builder=codex
  # "full" when sentinal is at the switch cutoff. Nothing when it has room or can't be read.
  sentinal_full() {
    python3 -c 'import json, sys, urllib.request; sys.path.insert(0, sys.argv[1]); import autoswitch as a
with urllib.request.urlopen(a.DASHBOARD, timeout=20) as resp:
    acc = next(x for x in json.load(resp)["accounts"] if x["tool"] == "codex" and x["name"] == "sentinal")
if acc["status"] == "ok" and max([l["percent"] or 0 for l in acc["limits"]], default=0) >= a.THRESHOLD:
    print("full")' "$switcher" 2>/dev/null || true
  }
  # The newest Astra (Codex's top tier) in Codex's own model list, so no model name is written
  # here. Nothing when the list can't be read, and Codex then uses its own setting.
  newest_astra() {
    python3 -c 'import json, re, sys
found = []
for m in json.load(open(sys.argv[1]))["models"]:
    v = re.fullmatch(r".*?(\d+(?:\.\d+)*)-astra", m.get("slug", ""))
    if v and m.get("visibility") == "list":
        found.append((tuple(map(int, v[1].split("."))), m["slug"]))
print(max(found)[1] if found else "")' "$HOME/.codex/models_cache.json" 2>/dev/null || true
  }
  # Fable is out for this run ($1 says why). The plan goes to Astra on sentinal, and so do the
  # review and the verdict unless a Codex chat built the change. Exit 0: the answer is in $out.
  # Otherwise the run goes on to Opus.
  off_fable() {
    if [[ $role == plan || $builder != codex ]]; then
      if [[ -n $(sentinal_full) ]]; then
        echo "fresh.sh: sentinal (Codex) is at its usage limit too." >&2
      else
        local astra; astra="$(newest_astra)"
        echo "fresh.sh: $1, so $role runs on Codex ${astra:-(its own model)} at extra high on sentinal. Say so in your report." >&2
        if run_codex "$astra" xhigh "$HOME/.codex" && [[ -s $out ]]; then return 0; fi
        mv -f "$log" "$ticket/$role-codex.log"; rm -f "$out"
        echo "fresh.sh: the Codex run gave no answer (see $role-codex.log)." >&2
      fi
    fi
    echo "fresh.sh: $1, so $role runs on Opus. Say so in your report." >&2
    model=opus accounts="$(accounts_for opus)"
    [[ -n $accounts && $accounts != none ]] || accounts=optimus
    return 1
  }
  accounts="$(accounts_for "$model")"
  status=75  # 0 once the answer is in $out
  if [[ -z ${FRESH_MODEL:-} && $accounts == none ]]; then
    if off_fable "Fable is out on every account"; then status=0; fi
  elif [[ -z ${FRESH_MODEL:-} && $role == plan && $accounts != *" "* && -n $accounts ]]; then
    # Fable is the tightest limit. The last account with any left is kept for the leader's own
    # chat, the reviews and the verdict, so the plan moves off Fable.
    if off_fable "one account has Fable left ($accounts), kept for the leader, the reviews and the verdict"; then status=0; fi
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
  while [[ $status == 75 ]]; do
    for account in $accounts; do
      status=0; run_on "$account" || status=$?
      [[ $status == 75 ]] || break
      echo "fresh.sh: $account is at its usage limit for $model." >&2
    done
    # Every account refused Fable: Codex or one more round on Opus.
    [[ $status == 75 && $model == *fable* && -z ${FRESH_MODEL:-} ]] || break
    if off_fable "Fable is out on every account"; then status=0; fi
  done
  if [[ $status == 75 ]]; then
    rm -f "$out"
    echo "fresh.sh: every account is at its usage limit. Tell the leader, who waits for the reset." >&2
  fi
  [[ $status == 0 ]] || exit "$status"
fi
[[ -s $out ]] || { echo "fresh.sh: $out is empty; see $log" >&2; exit 1; }
echo "$out"
