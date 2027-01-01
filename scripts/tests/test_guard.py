import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GUARD = Path(__file__).resolve().parents[2] / ".claude/hooks/guard.py"
sys.path.insert(0, str(GUARD.parent))

from guard import check_text  # noqa: E402

BLOCK = [
    "git push --force",
    "git push -f origin x",
    "git -C . push --force",
    "git push origin main",
    "git push origin HEAD:main",
    "git commit --no-verify",
    "git commit -n -m x",
    "cd app && git commit --no-verify",
    # beyond the table in the spec
    "git push origin x -f",
    "git push -uf origin x",
    "git push origin +x",
    "git push origin x:refs/heads/main",
    "git push origin :main",
    "git push origin --delete main",
    "git push -u origin master",
    "git push --all",
    "git push --mirror origin",
    "git push --force-with-lease origin main",
    "git -c a.b=c push --force",
    "git commit -am x --no-verify",
    "git commit -nm x",
    "git commit -anm x",
    "git add . ; GIT_EDITOR=vi git commit --no-verify",
    "if true; then git push --force; fi",
    "(git push --force)",
    "x=$(git push --force)",
    "sudo -E git push --force",
    "timeout 30 git push --force",
    "/usr/bin/git push --force",
    "bash -lc 'git push --force'",
    "git push \\\n  --force",
    "git status # it's fine\ngit push --force",
    "cat <<'EOF' > x && git push --force\nit's text\nEOF",
    "git push origin main 2>&1 | tail -3",
]
ALLOW = [
    "git push -u origin feat/F-001-x",
    "git push --force-with-lease origin feat/F-001-x",
    'git commit -m "explain why --force is blocked"',
    'echo "git push --force"',
    # beyond the table in the spec
    "git push origin feat/main",
    "git push origin main:backup",
    "git push --tags",
    "git push origin v1.0.0",
    "git push -o ci.skip origin feat/x",
    "git commit -m '--no-verify is blocked'",
    "git commit -m --no-verify",
    "git commit -mn",
    "git commit -uno -m x",
    "git commit -am 'news: main is protected' -- -n",
    "git commit -m \"$(cat <<'EOF'\nDon't use git push --force\ngit commit --no-verify\nEOF\n)\"",
    "cat > notes.md <<EOF\ngit push origin main\nEOF",
    "git log -n 5",
    "git log --grep='push --force'",
    "grep -rn 'git push --force' docs",
    "git status # git push --force",
    "rm -f x && git push origin feat/x 2>&1",
    "echo git push --force",
    "",
]
ON_MAIN_ONLY = ["git push", "git push origin", "git push origin HEAD", "git push -u origin @", "git push 2>&1"]

# Started on feat/x
GOES_TO_MAIN = [
    "git switch main && git push",
    "git checkout main && git merge --no-ff feat/x && git push",
    "git checkout -q main; git push origin HEAD",
    "git switch -c feat/y && git switch main && git push",
]
# Started on main
LEAVES_MAIN = [
    "git switch -c feat/y && git push -u origin HEAD",
    "git checkout -b feat/y && git commit -am x && git push",
    "git checkout -b feat/y origin/main && git push -u origin @",
    "git switch feat/y && git push",
]
STAYS_ON_MAIN = [
    "git checkout -- file && git push",
    "git checkout feat/x -- file && git push",
    "git checkout . && git push",
    'git push -u origin "$(git branch --show-current)"',
    "git push -u origin $(git branch --show-current)",
    "git push origin `git rev-parse --abbrev-ref HEAD`",
    'git push origin "HEAD:$(git rev-parse --abbrev-ref HEAD)"',
    'cd "$(git rev-parse --show-toplevel)" && git push',
    "cd $(git rev-parse --show-toplevel) && git push",
    'cd "$NOT_SET_ANYWHERE" && git push',
]


class Guard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.repos = {}
        for branch in ("main", "feat/x"):
            cls.repos[branch] = str(Path(folder.name) / branch.replace("/", "-"))
            subprocess.run(["git", "init", "-q", "-b", branch, cls.repos[branch]], check=True)

    def assertBlocked(self, command, branch):
        self.assertIsNotNone(check_text(command, self.repos[branch]), "was allowed")

    def assertAllowed(self, command, branch):
        self.assertIsNone(check_text(command, self.repos[branch]))

    def test_blocks(self):
        for command in BLOCK:
            with self.subTest(command):
                self.assertBlocked(command, "feat/x")

    def test_allows(self):
        for command in ALLOW:
            with self.subTest(command):
                self.assertAllowed(command, "feat/x")

    def test_plain_push_depends_on_the_branch(self):
        for command in ON_MAIN_ONLY:
            with self.subTest(command):
                self.assertBlocked(command, "main")
                self.assertAllowed(command, "feat/x")

    def test_follows_a_switch_in_the_same_command(self):
        for command in GOES_TO_MAIN:
            with self.subTest(command):
                self.assertBlocked(command, "feat/x")
        for command in LEAVES_MAIN:
            with self.subTest(command):
                self.assertAllowed(command, "main")

    def test_values_that_only_the_shell_knows(self):
        for command in STAYS_ON_MAIN:
            with self.subTest(command):
                self.assertBlocked(command, "main")
                self.assertAllowed(command, "feat/x")

    def test_follows_cd_and_dash_c(self):
        for command in (f"cd {self.repos['main']} && git push", f"git -C {self.repos['main']} push"):
            with self.subTest(command):
                self.assertBlocked(command, "feat/x")
        self.assertAllowed(f"cd {self.repos['feat/x']} && git push", "main")

    def test_as_a_hook(self):
        """Exit 2 with a reason blocks the command, exit 0 lets it through."""
        for command, code, reason in (("git push --force", 2, "guard: Force push"), ("git status", 0, "")):
            event = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": self.repos["feat/x"]}
            run = subprocess.run([sys.executable, str(GUARD)], input=json.dumps(event), capture_output=True, text=True)
            self.assertEqual(run.returncode, code)
            self.assertTrue(run.stderr.startswith(reason) if reason else not run.stderr, run.stderr)


if __name__ == "__main__":
    unittest.main()
