#!/usr/bin/env python3
"""Report borrowed skills whose upstream folder has changed since they were copied.

A borrowed skill has a SOURCE.md with a line
`Source: https://github.com/<owner>/<repo>/(tree|blob)/<commit>/<path>`.
For each one, list the upstream commits that touched that skill's folder after <commit>.
Read only: it never changes a skill.

Usage: check-upstream.py <skills-folder>...
Auth: GITHUB_TOKEN, else `gh auth token`, else unauthenticated (60 API calls an hour).
"""

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path, PurePosixPath
from urllib.parse import quote

SOURCE = re.compile(
    r"^Source:\s*https://github\.com/([^/\s]+)/([^/\s]+)/(tree|blob)/([0-9a-f]{40})/(\S+)",
    re.MULTILINE,
)


def github_token() -> str | None:
    if token := os.environ.get("GITHUB_TOKEN"):
        return token
    try:
        result = subprocess.run(
            ["gh", "auth", "token"], capture_output=True, text=True, timeout=10, check=True
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() or None


def get(path: str, token: str | None):
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(f"https://api.github.com{path}", headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def main(folders: list[str]) -> int:
    token = github_token()
    pinned_dates: dict[tuple[str, str, str], str] = {}
    changed: list[str] = []
    problems: list[str] = []
    unchanged = 0

    for folder in folders:
        for source in sorted(Path(folder).glob("*/SOURCE.md")):
            name = source.parent.name
            match = SOURCE.search(source.read_text())
            if not match:
                problems.append(f"{name}: SOURCE.md has no GitHub link with a commit")
                continue
            owner, repo, kind, sha, path = match.groups()
            if kind == "blob":
                path = str(PurePosixPath(path).parent)
            try:
                key = (owner, repo, sha)
                if key not in pinned_dates:
                    commit = get(f"/repos/{owner}/{repo}/commits/{sha}", token)
                    pinned_dates[key] = commit["commit"]["committer"]["date"]
                since = quote(pinned_dates[key])
                commits = get(
                    f"/repos/{owner}/{repo}/commits?path={quote(path)}&since={since}&per_page=100",
                    token,
                )
            except (urllib.error.URLError, KeyError, ValueError) as error:
                problems.append(f"{name}: could not check ({error})")
                continue
            newer = [c for c in commits if c["sha"] != sha]
            if newer:
                latest = newer[0]["commit"]["committer"]["date"][:10]
                changed.append(
                    f"{name} ({owner}/{repo}): {len(newer)} commit(s), latest {latest}. "
                    f"https://github.com/{owner}/{repo}/commits/HEAD/{path}"
                )
            else:
                unchanged += 1

    print("Borrowed agent skills (check-upstream)")
    if changed:
        print("  Changed upstream since they were copied:")
        print("\n".join(f"    - {line}" for line in changed))
    if problems:
        print("  Could not check:")
        print("\n".join(f"    - {line}" for line in problems))
    print(f"  {unchanged} unchanged upstream.")
    return 1 if problems else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
