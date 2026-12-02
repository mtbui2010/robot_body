"""`make test` must run pytest (unittest discover skipped every pytest-style test without a word)."""
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def dry(target):
    """Output of `make -n TARGET` (nothing runs)."""
    return subprocess.run(["make", "-n", target], cwd=ROOT, capture_output=True, text=True)


class MakeTargets(unittest.TestCase):
    def test_test_target_runs_pytest_and_not_unittest_discover(self):
        text = dry("test").stdout
        self.assertIn("-m pytest", text)
        self.assertNotIn("unittest", text)

    def test_ci_target_exists_and_runs_the_tests(self):
        out = dry("ci")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("-m pytest", out.stdout)


if __name__ == "__main__":
    unittest.main()
