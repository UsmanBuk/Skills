#!/usr/bin/env bash
# Start one fresh, read-only agent for a ticket. It gets paths and reads the files itself.
#   fresh.sh plan|review-claude|review-codex|verdict <ticket-folder> <code-folder> [base-commit]
# The answer goes to <ticket-folder>/<role>.md and the agent's log beside it. An answer from an
# earlier run is kept as <role>-1.md, <role>-2.md and so on.
# The prompt is prompts/<role>.md with the paths filled in. Nothing else is added to it.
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
  # FRESH_MODEL=opus is the fallback when Fable is out on every account.
  model="${FRESH_MODEL:-fable}"
  switcher="$HOME/.local/share/ai-limits"
  if [[ $model == *fable* ]]; then
    # A Fable run goes to the account with the most Fable left, as a chat does when it switches.
    # Starting from optimus put every run there until it was full. optimus if nothing can be read.
    profile="$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import autoswitch as a
print(a.next_profile(a.accounts(), None, True) or "")' "$switcher" 2>/dev/null || true)"
  else
    profile="$(python3 "$switcher/autoswitch.py" start optimus --model "$model" 2>/dev/null || true)"
  fi
  if [[ -z $profile || $profile == optimus ]]; then config="$HOME/.claude"; else config="$HOME/.claude-$profile"; fi
  # The agent gets two tools, Read and Bash, and no connectors, so it can't reach Jira, a drive,
  # a browser or another agent. Its shell runs in a sandbox that can't write to the code or the
  # ticket folder. Hooks are off, because a start-up hook's text would end up in the answer.
  # A CLAUDE.local.md in a folder above the code holds that project's credentials, and so does
  # a file only its owner may read (chmod 600: a login file, a token). These agents log in to
  # nothing, so neither Read nor the shell can open one in the code folder or a folder above
  # it, up to the home folder, and a CLAUDE.local.md is not loaded for them.
  settings="$(python3 - "$code" "$ticket" <<'PY'
import json, stat, sys
from pathlib import Path

code, ticket = sys.argv[1:]
folders = [Path(code), *Path(code).parents]
if Path.home() in folders:  # nothing above the home folder is the project's
    folders = folders[:folders.index(Path.home()) + 1]
local_md = [str(folder / "CLAUDE.local.md") for folder in folders
            if (folder / "CLAUDE.local.md").is_file()]
private = set(local_md)
for folder in folders:
    try:
        entries = list(folder.iterdir())
    except OSError:
        continue
    for path in entries:
        if path.name in ("AGENTS.md", "CLAUDE.md"):  # the project's rules, which the agent must read
            continue
        try:
            mode = path.stat().st_mode
        except OSError:
            continue
        if stat.S_ISREG(mode) and not mode & 0o077:
            private.update({str(path), str(path.resolve())})  # a link, and the file it points to
private = sorted(private)
print(json.dumps({
    "disableAllHooks": True,
    "claudeMdExcludes": local_md,
    "permissions": {"deny": [f"Read(/{path})" for path in private]},
    "sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False,
                "failIfUnavailable": True,
                "filesystem": {"denyWrite": [code, ticket], "denyRead": private}},
}))
PY
)"
  CLAUDE_CONFIG_DIR="$config" claude -p "$prompt" --model "$model" --effort "$effort" \
    --permission-mode bypassPermissions --tools Bash Read --strict-mcp-config \
    --settings "$settings" --output-format stream-json --verbose < /dev/null > "$log" 2>&1
  python3 - "$log" > "$out" <<'PY'
import json, sys
result = None
for line in open(sys.argv[1]):
    try:
        entry = json.loads(line)
    except ValueError:
        continue
    if entry.get("type") == "result" and not entry.get("is_error"):
        result = entry.get("result")
if not result:
    sys.exit("fresh.sh: the agent gave no answer; see its log")
print(result)
PY
fi
[[ -s $out ]] || { echo "fresh.sh: $out is empty; see $log" >&2; exit 1; }
echo "$out"
