#!/usr/bin/env python3
"""Add the MCP servers in mcp/servers.json to Claude Code and Codex on this machine.

    scripts/mcp-setup.py            say what it would do
    scripts/mcp-setup.py --apply    do it

It only adds. A server whose name is already configured is left as it is, and named if it
differs from the list. Nothing is removed, and no login or key is set up.

A local server is an npm package at a pinned version, installed into
~/.local/share/mcp-servers (MCP_DIR changes that). A package already there at that version
is not installed again, and other packages in that folder are left alone.

CLAUDE_CONFIG_DIR and CODEX_HOME are honoured the way the tools honour them. CODEX_BIN
names the Codex binary when it is not `codex`. Needs Python 3.11 or later.
"""
import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MCP_DIR = Path(os.environ.get("MCP_DIR") or Path.home() / ".local/share/mcp-servers")
CODEX = os.environ.get("CODEX_BIN") or "codex"
failed = []


def run(*command):
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        failed.append(command[0])
        print(f"      FAILED: {(result.stderr or result.stdout).strip()[-300:]}")


def launch(server):
    """How to start the server: a url and the key's variable, or a command and its arguments."""
    if "url" in server:
        return {"url": server["url"], "key": server.get("bearer_token_env")}
    return {"command": str(MCP_DIR / "node_modules/.bin" / server["bin"]), "args": server.get("args", [])}


def claude_servers():
    path = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home()) / ".claude.json"
    servers = json.loads(path.read_text()).get("mcpServers", {}) if path.is_file() else {}
    found = {}
    for name, entry in servers.items():
        auth = (entry.get("headers") or {}).get("Authorization", "")
        key = auth[9:-1] if auth.startswith("Bearer ${") and auth.endswith("}") else auth or None
        found[name] = ({"url": entry.get("url"), "key": key} if "url" in entry
                       else {"command": entry.get("command"), "args": entry.get("args") or []})
    return found


def codex_servers():
    path = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "config.toml"
    servers = tomllib.loads(path.read_text()).get("mcp_servers", {}) if path.is_file() else {}
    return {name: ({"url": entry.get("url"), "key": entry.get("bearer_token_env_var")} if "url" in entry
                   else {"command": entry.get("command"), "args": entry.get("args") or []})
            for name, entry in servers.items()}


def claude_add(name, want):
    if "url" in want:
        entry = {"type": "http", "url": want["url"]}
        if want["key"]:
            entry["headers"] = {"Authorization": "Bearer ${%s}" % want["key"]}
    else:
        entry = {"type": "stdio", **want}
    run("claude", "mcp", "add-json", "-s", "user", name, json.dumps(entry))


def codex_add(name, want):
    if "url" in want:
        key = ["--bearer-token-env-var", want["key"]] if want["key"] else []
        run(CODEX, "mcp", "add", name, "--url", want["url"], *key)
    else:
        run(CODEX, "mcp", "add", name, "--", want["command"], *want["args"])


def main():
    apply = "--apply" in sys.argv[1:]
    servers = json.loads((REPO / "mcp/servers.json").read_text())["servers"]
    tools = []
    for label, binary, have, add in (("claude", "claude", claude_servers, claude_add),
                                     ("codex", CODEX, codex_servers, codex_add)):
        if shutil.which(binary):
            tools.append((label, have(), add))
        else:
            print(f"{label}: not installed, skipped")
    changes = 0
    for name, server in servers.items():
        print(name)
        if "package" in server:
            manifest = MCP_DIR / "node_modules" / server["package"] / "package.json"
            current = json.loads(manifest.read_text()).get("version") if manifest.is_file() else None
            if current != server["version"]:
                pinned = f"{server['package']}@{server['version']}"
                if not shutil.which("npm"):
                    print(f"  skipped: it needs {pinned} and npm is not installed")
                    continue
                print(f"  install {pinned} into {MCP_DIR}" + (f" (it has {current})" if current else ""))
                changes += 1
                if apply:
                    MCP_DIR.mkdir(parents=True, exist_ok=True)
                    run("npm", "install", "--prefix", str(MCP_DIR), "--save-exact", pinned)
        want = launch(server)
        for label, have, add in tools:
            if name not in have:
                print(f"  {label}: add")
                changes += 1
                if apply:
                    add(name, want)
            elif have[name] != want:
                print(f"  {label}: already there and different from the list, left as it is")
        key = server.get("bearer_token_env")
        if key and not os.environ.get(key):
            print(f"  note: {key} is not set in this shell; the server reads its key from it")
    print(f"\n{changes} change(s){' applied' if apply else '; dry run, rerun with --apply'}")
    if failed:
        sys.exit(f"{len(failed)} command(s) failed")


if __name__ == "__main__":
    main()
