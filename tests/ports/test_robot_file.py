"""`ports check --robot-file` reads the slot from a profile whose slot is a fact {value, source, ref}."""
import unittest
from pathlib import Path

from tests.ports.test_cli import run  # shared CLI runner

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "profiles"  # profile fixtures


class RobotFileSlotTest(unittest.TestCase):
    def test_fact_slot_in_a_profile_is_accepted(self):
        # the fixture stores the slot as a sourced fact, like every other profile value
        result = run("check", "--robot-file", str(FIXTURES / "aiworker.yaml"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_two_profiles_on_distinct_slots_are_accepted(self):
        # kcare is slot 0 and aiworker is slot 1: no clash
        result = run("check", "--robot-file", str(FIXTURES / "kcare.yaml"),
                     "--robot-file", str(FIXTURES / "aiworker.yaml"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
