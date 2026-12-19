import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from lineTracker import run_line_tracker


class TestLineTracker(unittest.TestCase):
    def track(self, old_lines, new_lines):
        with tempfile.TemporaryDirectory() as tmpdir:
            old_path = Path(tmpdir) / "old.py"
            new_path = Path(tmpdir) / "new.py"
            old_path.write_text("\n".join(old_lines), encoding="utf-8")
            new_path.write_text("\n".join(new_lines), encoding="utf-8")
            return run_line_tracker(old_path, new_path)

    def test_unchanged_and_deleted(self):
        old_lines = ["line 1", "line to delete", "line 3"]
        new_lines = ["line 1", "line 3"]
        self.assertEqual(self.track(old_lines, new_lines), {1: 1, 2: -1, 3: 2})

    def test_variable_rename(self):
        old_lines = ["def calc():", "    x = 10", "    return x"]
        new_lines = ["def calc():", "    y = 10", "    return y"]
        self.assertEqual(self.track(old_lines, new_lines), {1: 1, 2: 2, 3: 3})

    def test_moved_block(self):
        old_lines = ["# func A", "def a():", "    pass", "", "# func B", "def b():", "    pass"]
        new_lines = ["# func B", "def b():", "    pass", "", "# func A", "def a():", "    pass"]
        mapping = self.track(old_lines, new_lines)
        self.assertEqual(mapping[2], 6)
        self.assertEqual(mapping[6], 2)

    def test_split_and_merge(self):
        split_map = self.track(
            ["def foo(a, b, c, d):", "    return a + b + c + d"],
            ["def foo(", "    a, b,", "    c, d", "):", "    return a + b + c + d"],
        )
        self.assertEqual(split_map, {1: 1, 2: 5})

        merge_map = self.track(["a = 1", "b = 2", "c = 3"], ["a = 1; b = 2; c = 3"])
        self.assertEqual(merge_map, {1: 1, 2: 1, 3: 1})

    def test_empty_files(self):
        self.assertEqual(self.track([], ["print('hi')"]), {})
        self.assertEqual(self.track(["print('hi')"], []), {1: -1})


if __name__ == "__main__":
    unittest.main()
