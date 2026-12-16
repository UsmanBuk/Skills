#!/usr/bin/env python3
"""Independently review a sanitised Reflect digest. Output proposals only."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib

HERE = Path(__file__).resolve().parent
KEY = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}")
SOURCES = {"claude", "codex", "gemini", "queue", "audit"}
TARGETS = {
    "shared": "AGENTS.md + CLAUDE.md (one shared rule, link from the other)",
    "claude": "CLAUDE.md (Claude only)",
    "agents": "AGENTS.md (Codex only)",
    "decision": "Decisions",
    "checkpoint": "Checkpoints",
    "skill": "Skill proposal",
    "hook": "Hook proposal",
}
CREDENTIAL = re.compile(
    r"(?i)\b(?:[\w.-]+[_-])?(?:password|passwd|secret(?:[_ -]?key)?|token|api[_ -]?key|access[_ -]?key|authorization|cookie)[\"']?\s*[:=]|\bbearer\s+\S+|"
    r"-----BEGIN [^\n]*PRIVATE KEY|\b(?:github_pat_|AIza|ya29\.)\S{12,}|://[^/\s]+:[^/\s]+@"
)
SENSITIVE = re.compile(r"(?i)\b(?:[\w.+-]+@[\w.-]+\.\w+|(?:sk-|ghp_|xox[baprs]-)\S+)|/home/[^/\s]+/")


def safe(text):
    if CREDENTIAL.search(text) or SENSITIVE.search(text) or "\0" in text:
        raise ValueError("Sensitive-looking input or output. Omit it and run again.")
    return text


def parse(raw):
    safe(raw)
    if len(raw) > 24000:
        raise ValueError("Split the digest into smaller batches.")
    topics = {}
    for n, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        parts = [s.strip() for s in line.split("|", 2)]
        if len(parts) != 3 or parts[0] not in SOURCES | {"current", "rejected"}:
            raise ValueError(f"Expected source | topic | text on line {n}.")
        source, key, text = parts
        if not KEY.fullmatch(key) or not text or len(text) > 1500:
            raise ValueError(f"Check topic and text on line {n}.")
        topics.setdefault(key, {})[f"E{n}"] = [source, text]
    if len(topics) > 25:
        raise ValueError("Use at most 25 topics per batch.")
    for key, entries in topics.items():
        if not any(row[0] in SOURCES for row in entries.values()):
            raise ValueError("Missing conversation evidence for a topic.")
    return topics


def instructions(root):
    # Never import whole files into another provider. The caller supplies reviewed excerpts.
    files = {name: "[present, see topic excerpts]" for name in ("AGENTS.md", "CLAUDE.md")
             if (root / name).is_file()}
    if len(files) == 2 and (root / "AGENTS.md").samefile(root / "CLAUDE.md"):
        files["CLAUDE.md"] = "[same file as AGENTS.md]"
    return files


def make_prompt(data):
    payload = safe(json.dumps(data, ensure_ascii=False, sort_keys=True))
    if len(payload) > 85000:
        raise ValueError("Too much context. Use fewer topics.")
    return (HERE / "prompt.txt").read_text() + "\nINPUT\n" + payload


def run(argv, cwd, prompt="", env=None):
    proc = subprocess.run(argv, cwd=cwd, env=env, input=prompt, text=True,
                          capture_output=True, timeout=300)
    if proc.returncode:
        raise ValueError(f"{Path(argv[0]).name} failed (exit {proc.returncode}). No complete review.")
    return proc.stdout, proc.stderr


def opus(prompt, cwd):
    switch = Path.home() / ".local/share/ai-limits/autoswitch.py"
    profile = "optimus"
    if switch.is_file():
        profile = run(["python3", switch, "start", "optimus", "--model", "opus"], cwd)[0].strip()
    if not re.fullmatch("[a-z0-9_-]+", profile):
        raise ValueError("No Claude profile selected.")
    launcher = "claude" if profile == "optimus" else "claude-" + profile
    env = os.environ.copy()
    # This is a fresh headless call even when the parent chat uses a named profile.
    if profile == "optimus":
        env.pop("CLAUDE_CONFIG_DIR", None)
    result = run([launcher, "--print", "--safe-mode", "--model", "opus", "--tools", "",
                  "--no-session-persistence", "--output-format", "json"], cwd, prompt, env)[0]
    reply = json.loads(result)
    models = {m["canonicalModel"] for m in reply["modelUsage"].values()
              if "haiku" not in m["canonicalModel"]}
    if (reply["subtype"] != "success" or reply["is_error"] or len(models) != 1
            or not next(iter(models)).startswith("claude-opus-")):
        raise ValueError("Could not verify Opus. No complete review.")
    return models.pop(), reply["result"]


def sol(prompt, cwd):
    home = Path.home() / ".codex"
    models = json.loads((home / "models_cache.json").read_text())["models"]
    choices = [m for m in models if m["slug"].endswith("-sol") and m["visibility"] == "list"
               and m["supported_in_api"]]
    if not choices:
        raise ValueError("No selectable Sol model. No complete review.")
    name = min(choices, key=lambda m: m["priority"])["slug"]
    package, binary = run([Path.home() / ".local/bin/codex-native"], cwd)[0].splitlines()
    env = os.environ.copy()
    for manager in ("BUN", "PNPM", "VITE_PLUS"):
        env.pop("CODEX_MANAGED_BY_" + manager, None)
    env.update(CODEX_MANAGED_PACKAGE_ROOT=package, CODEX_MANAGED_BY_NPM="1", CODEX_HOME=str(home))
    out = cwd / "reply.json"
    cmd = [binary, "exec", "--skip-git-repo-check", "-s", "read-only", "--ephemeral",
           "--ignore-user-config", "--color", "never", "-m", name, "-o", out]
    effort = tomllib.loads((home / "config.toml").read_text()).get("model_reasoning_effort")
    if effort:
        cmd.extend(["-c", "model_reasoning_effort=" + json.dumps(effort)])
    _, log = run(cmd + ["-"], cwd, prompt, env)
    header = log.split("\nuser\n", 1)[0].splitlines()
    if f"model: {name}" not in header or "sandbox: read-only" not in header:
        raise ValueError("Could not verify read-only Sol. No complete review.")
    return name, out.read_text()


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate keys in reviewer response.")
    return obj


def validate(raw, data):
    topics = data["topics"]
    result = json.loads(safe(raw.strip().removeprefix("```json").removesuffix("```")),
                        object_pairs_hook=unique)
    safe(json.dumps(result, ensure_ascii=False))
    if not isinstance(result, dict):
        raise ValueError("Review must be an object.")
    for key, item in result.items():
        fields = {"action", "target", "evidence", "why", "proposal"}
        if key not in topics or not isinstance(item, dict) or set(item) != fields:
            raise ValueError("Invalid topic or review fields.")
        refs = item["evidence"]
        allowed = {name: ["current", text] for name, text in data["instructions"].items()
                   if not text.startswith("[present,") and not text.startswith("[same file")}
        allowed.update(topics[key])
        if (item["action"] not in ("new", "update", "retire", "conflict")
                or not isinstance(item["target"], str) or item["target"] not in TARGETS
                or not isinstance(refs, list)
                or not all(isinstance(r, str) and r in allowed for r in refs)
                or not all(isinstance(t, str) and t.strip() and len(t) <= 900 and len(t.splitlines()) == 1
                           for t in (item["proposal"], item["why"]))):
            raise ValueError(f"Invalid proposal for {key}.")
        sources = {allowed[r][0] for r in refs}
        if not sources & SOURCES or (item["action"] in ("retire", "update") and "current" not in sources):
            raise ValueError(f"Insufficient evidence for {key}.")
    return result


def review(prompt, data):
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(2) as pool:
        jobs = {}
        for label, method in (("Opus", opus), ("Sol", sol)):
            folder = Path(tmp) / label
            folder.mkdir()
            jobs[label] = pool.submit(method, prompt, folder)
        results = {}
        for label, job in jobs.items():
            model, raw = job.result()
            results[label] = validate(raw, data)
            print(f"{label} completed ({model}), {len(results[label])} proposals", file=sys.stderr)
        return results


def destination(target, docs):
    if target == "shared":
        if docs.get("CLAUDE.md") == "[same file as AGENTS.md]":
            return "AGENTS.md and CLAUDE.md share one file (edit once)"
        if len(docs) == 1:
            return f"{next(iter(docs))} (shared rule, reference it from the other file)"
    return TARGETS[target]


def report(data, pair, digest, demo=False):
    lines = []
    for key, entries in data["topics"].items():
        votes = {label: findings[key] for label, findings in pair.items() if key in findings}
        if not votes:
            continue
        choices = list(votes.values())
        destinations = {(v["action"], v["target"]) for v in choices}
        wordings = {v["proposal"] for v in choices}
        if any(v["action"] == "conflict" for v in choices) or len(destinations) > 1:
            status = "Decision needed"
        elif len(choices) == 1:
            status = next(iter(votes)) + " only — verify evidence"
        elif len(wordings) == 1:
            status = "Both agree"
        else:
            status = "Both proposed this action — compare wording"
        lines.extend([f"## {key} · {status}", ""])
        if len(destinations) == 1:
            action, target = next(iter(destinations))
            lines.extend([f"**{action.title()}** · {destination(target, data['instructions'])}", ""])
        if len(wordings) == 1:
            lines.extend([f"    Proposal — {choices[0]['proposal']}", ""])
        for label, vote in votes.items():
            if len(destinations) > 1:
                lines.extend([f"**{label}** · {vote['action']} · {destination(vote['target'], data['instructions'])}", ""])
            if len(wordings) > 1:
                lines.extend([f"    {label} — {vote['proposal']}", ""])
            lines.extend([f"    {label} ({', '.join(vote['evidence'])}) — {vote['why']}", ""])
        for ref, (source, text) in entries.items():
            lines.extend([f"    {ref} · {source} — {' '.join(text.split())}", ""])
    if not lines:
        return ""
    title = "Reflect · fictional demo" if demo else "Reflect · local review"
    return "\n".join([f"# {title}", "", f"Batch `{digest}` · Opus and Sol · proposals only",
                      "", "Check the evidence before approving anything. No changes have been applied.", ""] + lines)


def main():
    try:
        topics = parse(sys.stdin.read(24001))
        if not topics:
            print("No evidence supplied. Neither reviewer ran.")
            return
        data = {"instructions": instructions(Path.cwd()), "topics": topics}
        prompt = make_prompt(data)
        pair = review(prompt, data)
        digest = hashlib.sha256(prompt.encode()).hexdigest()[:16]
        print(report(data, pair, digest) or "Opus and Sol found nothing to propose.")
    except subprocess.TimeoutExpired:
        sys.exit("Review timed out. No complete pair.")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"Incomplete review. {exc}")


if __name__ == "__main__":
    main()
