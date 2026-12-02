"""Ports command line and the mk fragment dry run."""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # repo root


def run(*args):
    """Run `python -m robot_body.ports ARGS` in the repo root."""
    return subprocess.run([sys.executable, "-m", "robot_body.ports", *args], cwd=ROOT,
                          capture_output=True, text=True)


class PortsCli(unittest.TestCase):
    def test_show_slot1_jazzy(self):
        out = run("show", "--slot", "1", "--distro", "jazzy")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("8012", out.stdout)
        self.assertIn("52", out.stdout)

    def test_show_is_deterministic(self):
        first = run("show", "--slot", "0", "--distro", "humble").stdout
        self.assertEqual(first, run("show", "--slot", "0", "--distro", "humble").stdout)

    def test_show_field(self):
        out = run("show", "--slot", "0", "--distro", "jazzy", "--field", "api")
        self.assertEqual(out.stdout.strip(), "8002")

    def test_show_bad_distro_fails(self):
        self.assertNotEqual(run("show", "--slot", "0", "--distro", "iron").returncode, 0)

    def test_check_registry_has_no_clash(self):
        self.assertEqual(run("check").returncode, 0)

    def test_check_assign_clash_fails(self):
        out = run("check", "--assign", "a=0", "--assign", "b=0")
        self.assertNotEqual(out.returncode, 0)


class MkFragment(unittest.TestCase):
    def dry(self, target, *extra):
        return subprocess.run(
            ["make", "-n", "-f", "mk/sim_ctl.mk", target, "ROBOT=demo", "SIM=fake",
             "ROS_DISTRO=humble", "SIM_CONTAINER=demo_box", *extra],
            cwd=ROOT, capture_output=True, text=True)

    def test_run_order_terminate_ensure_start(self):
        text = self.dry("run").stdout
        self.assertIn("demo_box", text)
        lines = text.splitlines()
        first = lambda word: next(i for i, line in enumerate(lines) if word in line)
        self.assertLess(first("terminate"), first("ensure"))
        self.assertLess(first("ensure"), first("start"))

    def test_terminate_uses_the_tested_decision(self):
        text = self.dry("terminate").stdout
        self.assertIn("robot_body.ports.owner", text)
        self.assertIn("8001", text)  # slot 0 humble API port

    def test_jazzy_port(self):
        text = self.dry("terminate", "ROS_DISTRO=jazzy").stdout
        self.assertIn("8002", text)

    def test_status_and_logs_use_container(self):
        for target in ("status", "logs"):
            self.assertIn("demo_box", self.dry(target).stdout)

    def test_missing_container_is_an_error(self):
        out = subprocess.run(["make", "-n", "-f", "mk/sim_ctl.mk", "run", "ROS_DISTRO=humble"],
                             cwd=ROOT, capture_output=True, text=True)
        self.assertNotEqual(out.returncode, 0)


if __name__ == "__main__":
    unittest.main()
