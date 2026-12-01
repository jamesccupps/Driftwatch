"""tools/: the review bundle covers every changed file."""
import importlib.util
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("review_bundle", HERE.parent / "tools" / "review_bundle.py")
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)


class ReviewBundleTest(unittest.TestCase):
    def test_nothing_changed_is_left_out(self):
        """A changed file outside the listed groups gets its own section (second outside review, 1.4.1)."""
        changed = ["driftwatch.py", "tests/test_update.py", "pyproject.toml", "Driftwatch.cmd", "new_module.py",
                   "release-notes/v1.4.1.md", "packaging/build_windows.py", "toolsets/x.py", ""]
        self.assertEqual(rb.uncovered(changed), ["Driftwatch.cmd", "new_module.py", "pyproject.toml",
                                                 "release-notes/v1.4.1.md", "toolsets/x.py"])
        self.assertEqual(rb.uncovered(["driftwatch.py", "reviews/gemini-1.4.1.md", "site/index.html"]), [])


if __name__ == "__main__":
    unittest.main()
