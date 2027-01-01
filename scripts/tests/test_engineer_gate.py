"""The gate runs against a real temporary git repo with a real worktree."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATE = Path(__file__).resolve().parents[2] / ".claude/hooks/engineer_gate.py"


class Gate(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.main = Path(folder.name).resolve() / "repo"
        self.tree = self.main / ".claude/worktrees/agent-1"
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.main)], check=True)
        (self.main / ".gitignore").write_text(".claude/worktrees/\n")
        self.set_check("exit 0", self.main)
        self.git(self.main, "worktree", "add", "-q", "-b", "task/T-0001-x", str(self.tree))

    def git(self, where, *args):
        subprocess.run(["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                       check=True, capture_output=True)

    def set_check(self, body, where=None):
        where = where or self.tree
        (where / "scripts").mkdir(exist_ok=True)
        (where / "scripts/check").write_text("#!/bin/sh\n" + body + "\n")
        (where / "scripts/check").chmod(0o755)
        self.git(where, "add", "-A")
        self.git(where, "commit", "-q", "-m", "check")

    def report(self, status="DONE", worktree=None):
        return (f"All good.\n\nSTATUS: {status}\nBRANCH: task/T-0001-x\nWORKTREE: {worktree or self.tree}\n"
                "EVIDENCE: ran it\nNOTES: none")

    def gate(self, message, code=None, **event):
        command = [sys.executable, str(GATE)] if code is None else [sys.executable, "-c", code]
        run = subprocess.run(command, input=json.dumps({"last_assistant_message": message, **event}),
                             capture_output=True, text=True, cwd=GATE.parent)
        # Exit 0 and nothing on stderr: other codes are not reliable for this event.
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        return json.loads(run.stdout) if run.stdout else None

    def assertBlocked(self, decision, *words):
        self.assertIsNotNone(decision, "the gate let the engineer stop")
        self.assertEqual(decision["decision"], "block")
        for word in words:
            self.assertIn(word, decision["reason"])

    def test_green_committed_work_passes(self):
        self.assertIsNone(self.gate(self.report()))
        self.assertIsNone(self.gate(self.report().replace("STATUS:", "**STATUS:**").replace(
            f"WORKTREE: {self.tree}", f"- **WORKTREE:** `{self.tree}`")))

    def test_red_check_blocks_even_when_it_says_no_such_file(self):
        self.set_check("echo \"FileNotFoundError: No such file or directory: 'x'\"; exit 1")
        self.assertBlocked(self.gate(self.report()), "./scripts/check failed", "No such file", "STATUS: BLOCKED")

    def test_blocked_is_always_a_way_out(self):
        self.set_check("exit 1")
        self.assertIsNone(self.gate(self.report("BLOCKED")))
        quoted = "The gate said:\n> STATUS: BLOCKED is allowed\n\nI fixed it.\n" + self.report()
        self.assertBlocked(self.gate(quoted), "./scripts/check failed")

    def test_incomplete_report_blocks(self):
        for message in ("", "Done!", "STATUS: DONE", self.report("DONE | BLOCKED")):
            with self.subTest(message):
                self.assertBlocked(self.gate(message), "STATUS, BRANCH, WORKTREE")

    def test_wrong_worktree_blocks(self):
        self.assertBlocked(self.gate(self.report(worktree=self.main)), "main checkout")
        self.assertBlocked(self.gate(self.report(worktree="/nowhere")), "not a git checkout")

    def test_uncommitted_work_blocks(self):
        (self.tree / "new.txt").write_text("x")
        self.assertBlocked(self.gate(self.report()), "Uncommitted changes")

    def test_missing_check_blocks(self):
        self.git(self.tree, "rm", "-q", "scripts/check")
        self.git(self.tree, "commit", "-q", "-m", "remove")
        self.assertBlocked(self.gate(self.report()), "could not run the check")

    def test_slow_check_blocks_before_the_hook_times_out(self):
        self.set_check("echo started; sleep 30 & wait")
        code = "import engineer_gate as g; g.LIMIT_SECONDS = 0.5; g.main()"
        self.assertBlocked(self.gate(self.report(), code=code), "no result after 0.5 seconds", "started")

    def test_reads_the_report_from_a_handback_call(self):
        transcript = self.main.parent / "agent.jsonl"
        calls = [{"type": "tool_use", "name": "SubagentHandback", "input": {"message": m}}
                 for m in ("first try", self.report())]
        transcript.write_text("".join(json.dumps({"message": {"content": [c]}}) + "\n" for c in calls))
        self.assertIsNone(self.gate("Report delivered.", agent_transcript_path=str(transcript)))
        self.set_check("exit 1")
        self.assertBlocked(self.gate("Report delivered.", agent_transcript_path=str(transcript)),
                           "./scripts/check failed")


if __name__ == "__main__":
    unittest.main()
