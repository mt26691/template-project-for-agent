"""Each test runs a copy of kb.py in its own empty project."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def task(ident="T-0001", **changes):
    meta = {"id": ident, "feature": "none", "title": "A task", "status": "todo",
            "depends_on": "[]", "paths": f'["src/{ident}/**"]', **changes}
    return "---\n" + "\n".join(f"{k}: {v}" for k, v in meta.items()) + "\n---\n## Goal\n\n## Log\n"


def feature(ident="F-001", **changes):
    meta = {"id": ident, "title": "A feature", "status": "draft", "ui": "false", **changes}
    return "---\n" + "\n".join(f"{k}: {v}" for k, v in meta.items()) + "\n---\n"


def adr(ident="0001", **changes):
    meta = {"id": ident, "title": "A choice", "status": "accepted",
            "supersedes": "none", "superseded_by": "none", **changes}
    return "---\n" + "\n".join(f"{k}: {v}" for k, v in meta.items()) + "\n---\n"


class KbCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "scripts").mkdir()
        shutil.copy(REPO / "scripts/kb.py", self.root / "scripts/kb.py")
        shutil.copytree(REPO / "docs/templates", self.root / "docs/templates")
        self.write(".claude/project-state", "active\n")

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def kb(self, *args):
        run = subprocess.run([sys.executable, str(self.root / "scripts/kb.py"), *args],
                             capture_output=True, text=True)
        self.assertNotIn("Traceback", run.stderr)
        return run

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                        *args], check=True, capture_output=True)

    def assertProblem(self, *words):
        run = self.kb("check")
        self.assertEqual(run.returncode, 1, run.stdout)
        for word in words:
            self.assertIn(word, run.stderr)

    def assertClean(self):
        run = self.kb("check")
        self.assertEqual(run.returncode, 0, run.stderr)


class New(KbCase):
    def test_ids_count_up_and_slugs_are_ascii(self):
        self.assertEqual(self.kb("new", "feature", "Tải ảnh lên: Đẹp!").stdout.strip(),
                         "docs/product/F-001-tai-anh-len-dep.md")
        self.assertEqual(self.kb("new", "feature", "Second").stdout.strip(), "docs/product/F-002-second.md")
        self.assertEqual(self.kb("new", "task", "Do it", "--feature", "F-001").stdout.strip(),
                         "backlog/T-0001-do-it.md")
        self.assertEqual(self.kb("new", "adr", "Use C# here").stdout.strip(), "docs/adr/0001-use-c-here.md")

    def test_long_titles_are_cut_between_words(self):
        for title, slug in (("abcd " * 12, "-".join(["abcd"] * 10)), ("x" * 49 + " y", "x" * 49), ("x" * 60, "x" * 50)):
            self.assertRegex(self.kb("new", "feature", title).stdout, rf"/F-\d+-{slug}\.md\n")

    def test_new_feature_and_adr_are_valid_and_new_task_asks_for_paths(self):
        self.kb("new", "feature", 'Say "hi": now # ok')
        self.kb("new", "adr", "Use X", "--feature", "F-001")
        self.assertClean()
        self.assertIn('Say "hi": now # ok', self.kb("board").stdout)
        self.kb("new", "task", "Do it", "--feature", "F-001")
        self.assertProblem("backlog/T-0001-do-it.md", "empty `paths`")

    def test_ids_on_other_branches_are_taken(self):
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "start")
        self.git("switch", "-q", "-c", "feat/F-001-first")
        self.kb("new", "feature", "First")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "first")
        self.git("switch", "-q", "main")
        self.assertEqual(self.kb("new", "feature", "Second").stdout.strip(), "docs/product/F-002-second.md")

    def test_rejects_unknown_feature_and_empty_slug(self):
        self.assertEqual(self.kb("new", "task", "Do it", "--feature", "F-009").returncode, 1)
        self.assertEqual(self.kb("new", "task", "???").returncode, 1)


class Check(KbCase):
    def test_empty_project_is_clean(self):
        self.assertClean()

    def test_valid_project_is_clean(self):
        self.write("docs/product/F-001-a.md", feature(status="building", ui="true"))
        self.write("design/F-001-a/notes.md", "x")
        self.write("docs/tech-design/F-001-a.md", "---\nfeature: F-001\ntitle: A\n---\n[adr](../adr/0002-b.md#why)\n")
        self.write("docs/adr/0001-a.md", adr(status="superseded", superseded_by="0002"))
        self.write("docs/adr/0002-b.md", adr("0002", supersedes="0001"))
        self.write("backlog/T-0001-a.md", task(status="in_progress", feature="F-001"))
        self.write("backlog/T-0002-b.md", task("T-0002", status="in_review", depends_on="\n  - T-0001"))
        self.assertClean()

    def test_frontmatter(self):
        self.write("backlog/T-0001-a.md", "# no frontmatter\n")
        self.assertProblem("backlog/T-0001-a.md", "has no frontmatter")
        self.write("backlog/T-0001-a.md", task().replace("title: A task\n", ""))
        self.assertProblem("has no `title`")
        self.write("backlog/T-0001-a.md", task().replace("title: A task", "what is this"))
        self.assertProblem("cannot be read", "what is this")
        self.write("backlog/T-0001-a.md", task(paths="src/**"))
        self.assertProblem("`paths` that is not a list")
        self.write("backlog/T-0001-a.md", task(paths='["src/*.{ts,tsx}"]'))
        self.assertProblem("braces are literal")
        self.write("backlog/T-0001-a.md", task(feature="[F-001]", status="[todo]"))
        self.assertProblem("has a list in `feature`", "has a list in `status`")
        self.assertEqual(self.kb("board").returncode, 0)

    def test_file_name_and_id_must_agree(self):
        self.write("backlog/notes.md", task())
        self.assertProblem("backlog/notes.md", "Rename it")
        (self.root / "backlog/notes.md").unlink()
        self.write("backlog/T-0002-a.md", task("T-0001"))
        self.assertProblem("file name says T-0002")

    def test_duplicate_id(self):
        self.write("backlog/T-0001-a.md", task())
        self.write("backlog/T-0001-b.md", task(paths='["other/**"]'))
        self.assertProblem("same ID as backlog/T-0001-a.md")

    def test_unknown_status(self):
        self.write("backlog/T-0001-a.md", task(status="doing"))
        self.assertProblem("unknown status `doing`", "in_progress")

    def test_missing_feature_and_dependency(self):
        self.write("backlog/T-0001-a.md", task(feature="F-007", depends_on="[T-0009]"))
        self.assertProblem("F-007", "depends on T-0009")

    def test_dependency_cycle(self):
        self.write("backlog/T-0001-a.md", task(depends_on="[T-0002]"))
        self.write("backlog/T-0002-b.md", task("T-0002", depends_on="[T-0003]"))
        self.write("backlog/T-0003-c.md", task("T-0003", depends_on="[T-0001]"))
        self.assertProblem("T-0001 -> T-0002 -> T-0003 -> T-0001")

    def test_broken_link(self):
        self.write("docs/knowledge/gotchas.md", "[a](gone.md) [b](https://x.example/y.md) `[c](code.md)`\n"
                                                "```\n[d](fenced.md)\n```\n<!-- [e](comment.md) -->\n[f](#here)\n")
        self.assertProblem("docs/knowledge/gotchas.md links to `gone.md`")
        for word in ("y.md", "code.md", "fenced.md", "comment.md", "#here"):
            self.assertNotIn(word, self.kb("check").stderr)

    def test_link_forms(self):
        self.write("app/(auth)/page.tsx", "")
        self.write("docs/knowledge/gotchas.md", "[p](../../app/(auth)/page.tsx)\n[q](<../../app/(auth)/page.tsx> 't')\n"
                                                "- a list\n\n  ```\n  [d](fenced.md)\n  ```\n"
                                                "[x]: done on 1.2\n[^1]: ./footnote\n[ok]: ../../app 'title'\n")
        self.assertClean()
        self.write("docs/knowledge/gotchas.md", "[spec][s] [p](../(auth)/gone.tsx)\n\n[s]: ./gone.md\n")
        self.assertProblem("`./gone.md`", "`../(auth)/gone.tsx`")

    def test_overlapping_paths_only_matter_for_active_tasks(self):
        self.write("backlog/T-0001-a.md", task(status="in_progress", paths='["src/**", "x.md"]'))
        self.write("backlog/T-0002-b.md", task("T-0002", paths='["src/api/*.py"]'))
        self.assertClean()
        for status in ("in_progress", "in_review"):
            self.write("backlog/T-0002-b.md", task("T-0002", status=status, paths='["src/api/*.py"]'))
            self.assertProblem("both active", "src/api/*.py")
        self.write("backlog/T-0002-b.md", task("T-0002", status="in_progress", paths='["srcs/api/*.py"]'))
        self.assertClean()

    def test_superseded_adr(self):
        self.write("docs/adr/0001-a.md", adr(status="superseded"))
        self.assertProblem("names no replacement")
        self.write("docs/adr/0001-a.md", adr(status="superseded", superseded_by="0002"))
        self.write("docs/adr/0002-b.md", adr("0002"))
        self.assertProblem("docs/adr/0002-b.md does not link back")
        self.write("docs/adr/0001-a.md", adr(superseded_by="0002"))
        self.write("docs/adr/0002-b.md", adr("0002", supersedes="0001"))
        self.assertProblem("Set its status to superseded")

    def test_one_adr_can_replace_two(self):
        self.write("docs/adr/0001-a.md", adr(status="superseded", superseded_by="0003"))
        self.write("docs/adr/0002-b.md", adr("0002", status="superseded", superseded_by="0003"))
        self.write("docs/adr/0003-c.md", adr("0003", supersedes="[0001, 0002]"))
        self.assertClean()
        self.write("docs/adr/0003-c.md", adr("0003", supersedes="[0001]"))
        self.assertProblem("docs/adr/0003-c.md does not link back to docs/adr/0002-b.md", "can also be a list")

    def test_ui_feature_needs_design(self):
        self.write("docs/product/F-001-a.md", feature(ui="true", status="approved"))
        self.assertClean()
        self.write("docs/product/F-001-a.md", feature(ui="true", status="building"))
        self.assertProblem("design/F-001-<slug>/ does not exist")


class Board(KbCase):
    def test_shows_ready_waiting_and_blocked(self):
        self.write("docs/product/F-001-a.md", feature(status="building"))
        self.write("backlog/T-0001-a.md", task(status="done", feature="F-001"))
        self.write("backlog/T-0002-b.md", task("T-0002", depends_on="[T-0001]", title="Ready one"))
        self.write("backlog/T-0003-c.md", task("T-0003", depends_on="[T-0001, T-0002]", title="Waiting one"))
        self.write("backlog/T-0004-d.md", task("T-0004", status="blocked") + "- started\n- needs an API key\n")
        out = self.kb("board").stdout
        self.assertIn("F-001 building: A feature (1/1 tasks done)", out)
        self.assertRegex(out, r"READY.*\n  T-0002 Ready one\n")
        self.assertIn("T-0003 Waiting one <- needs T-0002 (todo)", out)
        self.assertIn("T-0004 A task: needs an API key", out)

    def test_shows_features_on_unmerged_branches(self):
        def commit(message):
            self.git("add", "-A")
            self.git("commit", "-q", "-m", message)

        self.write("docs/product/F-001-a.md", feature(title="Known"))
        self.git("init", "-q", "-b", "main")
        commit("start")
        for ident, status in (("F-001", "building"), ("F-002", "accepted")):
            self.git("switch", "-q", "-c", f"feat/{ident}-x", "main")
            self.write(f"docs/product/{ident}-a.md", feature(ident, status=status))
            commit(ident)
        self.git("branch", "chore/F-003-not-a-feature")
        self.git("update-ref", "refs/remotes/origin/feat/F-002-x", "feat/F-002-x")
        self.git("switch", "-q", "main")
        out = self.kb("board").stdout
        self.assertIn("OPEN BRANCHES\n  F-001 building: A feature (feat/F-001-x)\n"
                      "  F-002 accepted: A feature (feat/F-002-x)\n", out)
        # only the remote copy is left, as in a fresh clone
        self.git("branch", "-D", "feat/F-002-x", "chore/F-003-not-a-feature")
        self.assertIn("F-002 accepted: A feature (feat/F-002-x)", self.kb("board").stdout)
        # merged for real, and squashed: both are finished
        self.git("merge", "-q", "--no-ff", "-m", "merge", "origin/feat/F-002-x")
        self.write("docs/product/F-001-a.md", feature(status="accepted"))
        commit("squash")
        self.assertNotIn("OPEN BRANCHES", self.kb("board").stdout)

    def test_stays_under_30_lines_and_survives_bad_files(self):
        self.write(".claude/project-state", "template\n")
        statuses = ["todo", "in_progress", "in_review", "blocked", "done"]
        for n in range(1, 61):
            needs = "[T-0001]" if n % 2 else "[]"
            self.write(f"backlog/T-{n:04d}-x.md", task(f"T-{n:04d}", status=statuses[n % 5], depends_on=needs))
            self.write(f"docs/product/F-{n:03d}-x.md", feature(f"F-{n:03d}"))
        self.write("backlog/T-0099-bad.md", "nothing here")
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "start")
        self.git("switch", "-q", "-c", "feat/many")
        for n in range(61, 70):
            self.write(f"docs/product/F-{n:03d}-x.md", feature(f"F-{n:03d}"))
        self.write("docs/product/F-070-x.md", "---\nid: F-070\nstatus: draft\n---\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "many")
        self.git("switch", "-q", "main")
        run = self.kb("board")
        self.assertEqual(run.returncode, 0)
        self.assertLess(len(run.stdout.splitlines()), 30)
        self.assertIn("OPEN BRANCHES (showing 2 of 10)", run.stdout)
        self.assertIn("/kickoff", run.stdout)
        self.assertIn("kb.py check", run.stdout)


class Scope(KbCase):
    def setUp(self):
        super().setUp()
        self.write("backlog/T-0001-a.md", task(paths='["src/upload/**", "app/[id]/*.ts"]'))
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "start")
        self.git("switch", "-q", "-c", "task")
        self.write("src/upload/deep/a.py", "x")
        self.write("app/[id]/page.ts", "x")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "work")

    def scope(self):
        return self.kb("scope", "T-0001", "--base", "main", "--head", "task")

    def test_inside_paths(self):
        self.assertEqual(self.scope().returncode, 0, self.scope().stderr)

    def test_commits_on_base_do_not_count(self):
        self.git("switch", "-q", "main")
        self.write("other.txt", "x")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "other")
        self.assertEqual(self.scope().returncode, 0, self.scope().stderr)

    def test_outside_paths(self):
        self.write("src/uploads.py", "x")
        self.write("app/[id]/deep/page.ts", "x")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "more")
        run = self.scope()
        self.assertEqual(run.returncode, 1)
        self.assertIn("src/uploads.py", run.stderr)
        self.assertIn("app/[id]/deep/page.ts", run.stderr)
        self.assertNotIn("a.py", run.stderr)

    def test_bad_ref_and_unknown_task(self):
        self.assertEqual(self.kb("scope", "T-0001", "--base", "nope", "--head", "task").returncode, 1)
        self.assertEqual(self.kb("scope", "T-0009", "--base", "main", "--head", "task").returncode, 1)


if __name__ == "__main__":
    unittest.main()
