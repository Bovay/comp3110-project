import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from bugTracker import analyze_bug_fix, find_bug_fix_commits


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


class TestBugTracker(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmpdir.name)
        git(self.repo, "init")
        git(self.repo, "config", "user.name", "Test")
        git(self.repo, "config", "user.email", "test@example.com")

    def tearDown(self):
        self.tmpdir.cleanup()

    def commit(self, filename, lines, message):
        (self.repo / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")
        git(self.repo, "add", filename)
        git(self.repo, "commit", "-m", message)
        return git(self.repo, "rev-parse", "--short=7", "HEAD")

    def test_traces_bug_past_refactor(self):
        bug_intro = self.commit("calc.py", [
            "def greet():",
            "    return 'hi'",
            "",
            "def average(values):",
            "    return sum(values) / len(values)",
        ], "Add greet and average")

        refactor = self.commit("calc.py", [
            "def average(nums):",
            "    return sum(nums) / len(nums)",
            "",
            "def greet():",
            "    return 'hi'",
        ], "Move average and rename param")

        bug_fix = self.commit("calc.py", [
            "def average(nums):",
            "    return sum(nums) / len(nums) if nums else 0.0",
            "",
            "def greet():",
            "    return 'hi'",
        ], "Fix ZeroDivisionError in average")

        fix_shas = [sha for sha, _ in find_bug_fix_commits(self.repo)]
        self.assertIn(bug_fix, fix_shas)

        traces = analyze_bug_fix(self.repo, bug_fix)
        self.assertEqual(len(traces), 1)
        self.assertEqual(traces[0].introducing_commit, bug_intro)
        self.assertEqual(traces[0].blame_commit, refactor)

    def test_ignores_comment_edits(self):
        intro = self.commit("app.py", [
            "# old comment",
            "x = 10",
            "return x - 1",
        ], "Initial")

        fix = self.commit("app.py", [
            "# new comment",
            "x = 10",
            "return x + 1",
        ], "Fix off-by-one bug")

        traces = analyze_bug_fix(self.repo, fix)
        self.assertEqual(len(traces), 1)
        self.assertEqual(traces[0].suspect_code, "return x - 1")
        self.assertEqual(traces[0].introducing_commit, intro)

    def test_stops_at_semantic_edit(self):
        self.commit("math.py", [
            "def area(w, h):",
            "    return w * h",
        ], "Add area")

        bug_intro = self.commit("math.py", [
            "def area(w, h):",
            "    return w + h",
        ], "Refactor area")

        bug_fix = self.commit("math.py", [
            "def area(w, h):",
            "    return w * h",
        ], "Fix area bug")

        traces = analyze_bug_fix(self.repo, bug_fix)
        self.assertEqual(len(traces), 1)
        self.assertEqual(traces[0].introducing_commit, bug_intro)


if __name__ == "__main__":
    unittest.main()
