"""Offline checks for interactive Reflect. No access to accounts or live project files."""
import io
import json
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
import review_pair as pair


class PairTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.rows = ("queue | print | Nightly proposal to shorten print proofs.\n"
                     "current | print | AGENTS.md requires long proofs.\n"
                     "audit | print | Kiosk truncates long proofs.\n"
                     "claude | label | User confirmed a blue label.")
        self.change = dict(action="update", target="shared", evidence=["E1", "E2", "E3"],
                           proposal="Use short proofs.", why="Kiosk truncation")

    def data(self):
        return {"instructions": pair.instructions(self.root), "topics": pair.parse(self.rows)}

    def test_same_input_in_separate_folders(self):
        barrier = threading.Barrier(2)
        calls = []

        def reviewer(prompt, cwd):
            calls.append((prompt, cwd))
            barrier.wait(5)
            return "mock", json.dumps({"print": self.change})

        data = self.data()
        prompt = pair.make_prompt(data)
        with patch.object(pair, "opus", reviewer), patch.object(pair, "sol", reviewer):
            votes = pair.review(prompt, data)
        self.assertEqual([p for p, _ in calls], [prompt, prompt])
        self.assertNotEqual(calls[0][1], calls[1][1])
        body = pair.report(data, votes, "abc")
        self.assertEqual(body.count("Use short proofs."), 1)
        self.assertIn("Both agree", body)

    def test_one_file_two_names_and_no_automatic_file_upload(self):
        (self.root / "AGENTS.md").write_text("Private content from a local file")
        (self.root / "CLAUDE.md").symlink_to("AGENTS.md")
        data = self.data()
        self.assertIn("edit once", pair.destination("shared", data["instructions"]))
        self.assertNotIn("Private content", pair.make_prompt(data))
        with self.assertRaises(ValueError):
            pair.validate(json.dumps({"print": dict(self.change, evidence=["E1", "AGENTS.md"])}), data)

    def test_cannot_cite_other_topics_or_retire_without_current_evidence(self):
        for refs in (["E1", "E4"], ["E2"], ["E1", "E3"], ["E1", "E2", "E4"]):
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                pair.validate(json.dumps({"print": dict(self.change, evidence=refs)}), self.data())

    def test_no_half_review(self):
        out = io.StringIO()
        with patch.object(sys, "stdin", io.StringIO(self.rows)), redirect_stdout(out), \
                patch.object(pair, "opus", return_value=("mock", "{}")), \
                patch.object(pair, "sol", return_value=("mock", "invalid")), self.assertRaises(SystemExit):
            pair.main()
        self.assertEqual(out.getvalue(), "")

    def test_prefixed_assignments_are_blocked(self):
        for key in ("SERVICE_API_KEY", "DB_PASSWORD", "ACCESS_TOKEN", "SECRET_KEY"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                pair.parse(f"claude | print | {key}=synthetic")

    def test_empty_and_sensitive_input(self):
        with patch.object(pair, "review") as review, redirect_stdout(io.StringIO()):
            with patch.object(sys, "stdin", io.StringIO("")):
                pair.main()
            with patch.object(sys, "stdin", io.StringIO("claude | print | token=example")), self.assertRaises(SystemExit):
                pair.main()
            review.assert_not_called()

    def test_no_silent_model_fallback(self):
        reply = {"modelUsage": {"other": {"canonicalModel": "other"}}, "subtype": "success",
                 "is_error": False, "result": "{}"}
        with patch.object(Path, "home", return_value=self.root), \
                patch.object(pair, "run", return_value=(json.dumps(reply), "")), self.assertRaises(ValueError):
            pair.opus("test", self.root)

    def test_verify_sol_header_and_sandbox(self):
        home = self.root / ".codex"
        home.mkdir()
        models = [dict(slug="example-sol", visibility="list", supported_in_api=True, priority=1)]
        (home / "models_cache.json").write_text(json.dumps({"models": models}))
        (home / "config.toml").write_text("")
        (self.root / "reply.json").write_text("{}")
        for header in ["model: other\nsandbox: read-only", "model: example-sol\nsandbox: workspace-write"]:
            results = [("package\nbin\n", ""), ("", header + "\nuser\nmodel: example-sol\nsandbox: read-only")]
            with patch.object(Path, "home", return_value=self.root), \
                    patch.object(pair, "run", side_effect=results), self.assertRaises(ValueError):
                pair.sol("test", self.root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
