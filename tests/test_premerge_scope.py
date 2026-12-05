from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "premerge_scope.py"


class PremergeScopeTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.repo = Path(workspace.name)
        self.git("init", "--quiet", "--initial-branch=agent/integration")
        self.git("config", "user.name", "Scope Tests")
        self.git("config", "user.email", "scope-tests@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.autocrlf", "false")
        self.write("outside.txt")
        self.write(
            "L3-8-example.md",
            "# Example\n\n## Owns (the only files you may touch)\n\n"
            "`src/widget.py` (paint only, including `src/notes-only.py` "
            "(nested `src/nested-note.py`)),\n"
            "`src/settings_qt/**`, `tests/test_*.py`\n\n"
            "## Do\n\nSee `docs/reference.md`.\n",
        )
        self.commit()
        self.git("switch", "--quiet", "-c", "test-branch")

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.repo, check=True, capture_output=True, text=True,
        )

    def write(self, filename, content="test file\n"):
        path = self.repo / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def commit(self):
        self.git("add", "--all")
        self.git("commit", "--quiet", "-m", "Test fixture")

    def check_scope(self, *args, task_file="L3-8-example.md"):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "test-branch", task_file, *args],
            cwd=self.repo, capture_output=True, text=True,
        )

    def test_in_scope_paths_pass(self):
        for path in (
            "src/widget.py", "src/settings_qt/direct.py", "src/settings_qt/panels/nested.py",
            "tests/test_widget.py", "docs/evidence/L3-8/nested/proof.txt",
        ):
            self.write(path)
        self.commit()

        result = self.check_scope()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "scope OK (5 files)\n")

    def test_mixed_case_task_id_allows_its_evidence_directory(self):
        self.write("docs/evidence/A1a/proof.txt")
        self.commit()
        self.write("A1a-theme-core.md", "## Owns\n\n`src/theme.py`\n")

        result = self.check_scope(task_file="A1a-theme-core.md")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "scope OK (1 files)\n")

    def test_lists_every_out_of_scope_path(self):
        violations = (
            "docs/evidence/L3-80/proof.txt", "docs/reference.md", "file with spaces.txt",
            "src/nested-note.py", "src/notes-only.py", "src/settings_qt_backup/other.py",
            "tests/test_helpers/nested.py",
        )
        for path in (*violations, "src/widget.py"):
            self.write(path)
        self.commit()

        result = self.check_scope()

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout.splitlines(), list(violations))

    def test_custom_base_uses_the_merge_base(self):
        self.git("switch", "--quiet", "-c", "custom-base")
        self.write("outside.txt", "base-only change\n")
        self.commit()
        self.git("switch", "--quiet", "test-branch")
        self.write("src/widget.py")
        self.commit()

        result = self.check_scope("--base", "custom-base")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "scope OK (1 files)\n")

    def test_rename_checks_the_original_path(self):
        (self.repo / "src").mkdir()
        self.git("mv", "outside.txt", "src/widget.py")
        self.commit()

        result = self.check_scope()

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, "outside.txt\n")
