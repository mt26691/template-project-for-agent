"""scripts/check and scripts/setup: an unconfigured project can never look green."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "scripts/tests").mkdir(parents=True)
        (self.root / ".claude").mkdir()
        for name in ("check", "setup", "kb.py"):
            shutil.copy(REPO / "scripts" / name, self.root / "scripts" / name)
        # A stand-in, so this test does not run itself.
        (self.root / "scripts/tests/test_stub.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test(self): pass\nunittest.main()\n")

    def run_in(self, state, script, *args):
        (self.root / ".claude/project-state").write_text(state + "\n")
        return subprocess.run([str(self.root / "scripts" / script), *args], capture_output=True, text=True)

    def project(self, name, body):
        path = self.root / "scripts/project" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)

    def test_missing_project_scripts_are_fine_only_in_the_template(self):
        for script in ("check", "setup"):
            self.assertEqual(self.run_in("template", script).returncode, 0)
            run = self.run_in("active", script)
            self.assertEqual(run.returncode, 1)
            self.assertIn(f"scripts/project/{script} is missing", run.stderr)

    def test_project_check_decides_and_gets_the_arguments(self):
        self.project("check", 'echo "args: $*"\n')
        run = self.run_in("active", "check", "--full")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("args: --full", run.stdout)
        self.project("check", "exit 3\n")
        self.assertEqual(self.run_in("active", "check").returncode, 1)

    def test_one_failing_template_test_fails_the_check(self):
        (self.root / "scripts/tests/test_red.py").write_text("raise SystemExit('this one is red')\n")
        run = self.run_in("template", "check")
        self.assertEqual(run.returncode, 1)
        self.assertIn("this one is red", run.stdout)

    def test_git_hook_environment_does_not_reach_the_tests(self):
        """In a git hook, GIT_DIR made the tests commit to the real repo."""
        (self.root / "scripts/tests/test_env.py").write_text(
            "import os\nraise SystemExit(', '.join(k for k in os.environ if k in ('GIT_DIR', 'GIT_INDEX_FILE')))\n")
        (self.root / ".claude/project-state").write_text("template\n")
        run = subprocess.run([str(self.root / "scripts/check")], capture_output=True, text=True,
                             env={**os.environ, "GIT_DIR": "/nowhere", "GIT_INDEX_FILE": "/nowhere/index"})
        self.assertNotIn("GIT_", run.stdout)

    def test_broken_knowledge_base_fails_the_check(self):
        (self.root / "backlog").mkdir()
        (self.root / "backlog/T-0001-a.md").write_text("nothing")
        self.assertEqual(self.run_in("template", "check").returncode, 1)


if __name__ == "__main__":
    unittest.main()
