"""Tests for recall.py, each in a scratch home folder: python3 -m unittest test_recall (from scripts/)."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("recall.py")


def enc(path):
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


class Recall(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name).resolve()
        self.projects = self.home / ".claude/projects"
        self.repo = self.home / "code/shop"
        self.repo.mkdir(parents=True)
        self.git("init", "-q", cwd=self.repo)
        self.git("commit", "-q", "--allow-empty", "-m", "start", cwd=self.repo)
        self.memory = self.projects / enc(self.repo) / "memory"

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args, cwd):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                       cwd=cwd, check=True, capture_output=True, env=self.env())

    def env(self, **extra):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("CLAUDE_", "RECALL_", "GIT_"))}
        env.update(HOME=str(self.home), GIT_CONFIG_NOSYSTEM="1", **extra)
        return env

    def run_recall(self, *args, cwd=None, stdin=None, **env):
        r = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd or self.repo, input=stdin,
                           capture_output=True, text=True, env=self.env(**env))
        return r.returncode, r.stdout

    def note(self, folder, name, text):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text)

    def exclude_lines(self):
        return (self.repo / ".git/info/exclude").read_text().splitlines().count("/Memory")

    def test_link_at_top_is_hidden_from_git_and_repeatable(self):
        code, out = self.run_recall("link")
        self.assertEqual(code, 0, out)
        self.assertEqual((self.repo / "Memory").resolve(), self.memory)
        self.assertEqual(self.exclude_lines(), 1)
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.repo, capture_output=True,
                                text=True, env=self.env()).stdout
        self.assertEqual(status, "")
        code, out = self.run_recall("link")
        self.assertEqual(code, 0)
        self.assertIn("Already set up", out)
        self.assertEqual(self.exclude_lines(), 1)

    def test_link_from_another_profile_matches_existing_link(self):
        self.run_recall("link")
        profile = self.home / ".claude-work"
        profile.mkdir()
        (profile / "projects").symlink_to(self.projects)
        code, out = self.run_recall("link", CLAUDE_CONFIG_DIR=str(profile))
        self.assertEqual(code, 0, out)
        self.assertIn("Already set up", out)

    def test_link_refused_in_subfolder(self):
        sub = self.repo / "src"
        sub.mkdir()
        code, out = self.run_recall("link", cwd=sub)
        self.assertEqual(code, 1)
        self.assertFalse((sub / "Memory").exists())
        self.assertIn(str(self.repo), out)

    def test_worktree_links_the_main_checkouts_memory(self):
        tree = self.home / "code/shop-feature"
        self.git("worktree", "add", "-q", str(tree), cwd=self.repo)
        code, out = self.run_recall("link", cwd=tree)
        self.assertEqual(code, 0, out)
        self.assertEqual((tree / "Memory").resolve(), self.memory)
        self.assertFalse((self.projects / enc(tree)).exists())

    def test_link_to_names_the_folder(self):
        custom = self.home / "elsewhere/memory"
        code, out = self.run_recall("link", "--to", str(custom))
        self.assertEqual(code, 0, out)
        self.assertEqual((self.repo / "Memory").resolve(), custom)
        self.assertEqual(self.run_recall("link", "--to", "relative/memory")[0], 2)

    def test_existing_memory_folder_is_left_alone(self):
        (self.repo / "Memory").mkdir()
        code, out = self.run_recall("link")
        self.assertEqual(code, 1)
        self.assertFalse((self.repo / "Memory").is_symlink())

    def test_moved_memory_setting_stops_a_guess(self):
        self.note(self.repo / ".claude", "settings.json", json.dumps({"autoMemoryDirectory": "~/m"}))
        code, out = self.run_recall("link")
        self.assertEqual(code, 1)
        self.assertIn("autoMemoryDirectory", out)
        self.assertFalse((self.repo / "Memory").exists())

    def test_plain_folder_links_without_git(self):
        plain = self.home / "notes"
        plain.mkdir()
        code, out = self.run_recall("link", cwd=plain, PATH="/nonexistent")
        self.assertEqual(code, 0, out)
        self.assertEqual((plain / "Memory").resolve(), self.projects / enc(plain) / "memory")

    def test_show_from_subfolder_and_worktree(self):
        self.note(self.memory, "MEMORY.md", "- [Proof](proof.md) — kiosk proof size\n")
        self.note(self.memory, "proof.md", "---\nname: proof\ndescription: Kiosk proof is small\n---\nSmall.\n")
        sub = self.repo / "src"
        sub.mkdir()
        tree = self.home / "code/shop-feature"
        self.git("worktree", "add", "-q", str(tree), cwd=self.repo)
        for cwd in (self.repo, sub, tree):
            code, out = self.run_recall(cwd=cwd)
            self.assertEqual(code, 0, out)
            self.assertIn("kiosk proof size", out)
            self.assertIn("(1 notes)", out)
        code, out = self.run_recall(cwd=self.home / "code")
        self.assertEqual(code, 1)

    def test_find_labels_projects_from_transcripts(self):
        self.note(self.memory, "proof.md", "---\nname: proof\ndescription: Kiosk proof is small\n---\nSmall.\n")
        self.note(self.memory.parent, "chat.jsonl",
                  json.dumps({"type": "mode"}) + "\n" + json.dumps({"type": "user", "cwd": str(self.repo)}) + "\n")
        code, out = self.run_recall("find", "KIOSK", "small")
        self.assertEqual(code, 0, out)
        self.assertIn("~/code/shop", out)
        self.assertIn("proof.md: Kiosk proof is small", out)
        self.assertEqual(self.run_recall("find", "absent")[0], 1)

    def hook(self, cwd, headless=False, **env):
        data = {"cwd": str(cwd), "transcript_path": str(self.projects / enc(cwd) / "s.jsonl"), "source": "startup"}
        if not headless:
            data["model"] = "a-model"
        return self.run_recall("hook", cwd=self.home, stdin=json.dumps(data), **env)

    def test_hook_links_a_repository_top_folder_quietly(self):
        self.assertEqual(self.hook(self.repo), (0, ""))
        self.assertEqual((self.repo / "Memory").resolve(), self.memory)
        self.assertEqual(self.hook(self.repo), (0, ""))
        self.assertEqual(self.exclude_lines(), 1)

    def test_hook_skips_what_it_cannot_link_safely(self):
        sub = self.repo / "src"
        sub.mkdir()
        plain = self.home / "notes"
        plain.mkdir()
        for cwd in (sub, plain, self.home):
            self.assertEqual(self.hook(cwd), (0, ""))
            self.assertFalse((cwd / "Memory").exists(), cwd)
        self.assertEqual(self.hook(self.repo, headless=True), (0, ""))
        self.assertEqual(self.hook(self.repo, RECALL_AUTO_LINK="0"), (0, ""))
        codex = {"cwd": str(self.repo), "source": "startup", "model": "m",
                 "transcript_path": str(self.home / ".codex/sessions/2026/12/18/rollout.jsonl")}
        self.assertEqual(self.run_recall("hook", cwd=self.home, stdin=json.dumps(codex)), (0, ""))
        self.assertFalse((self.home / ".codex/sessions/2026/12").exists())
        self.assertEqual(self.hook(self.repo, CLAUDE_CODE_DISABLE_AUTO_MEMORY="1"), (0, ""))
        self.note(self.repo / ".claude", "settings.local.json", json.dumps({"autoMemoryEnabled": False}))
        self.assertEqual(self.hook(self.repo), (0, ""))
        self.assertFalse((self.repo / "Memory").exists())
        self.assertEqual(self.run_recall("hook", stdin="not json"), (0, ""))


if __name__ == "__main__":
    unittest.main()
