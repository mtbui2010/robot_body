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
        self.assertIn("8211", out.stdout)
        self.assertIn("52", out.stdout)

    def test_show_is_deterministic(self):
        first = run("show", "--slot", "0", "--distro", "humble").stdout
        self.assertEqual(first, run("show", "--slot", "0", "--distro", "humble").stdout)

    def test_show_field(self):
        out = run("show", "--slot", "0", "--distro", "jazzy", "--field", "api")
        self.assertEqual(out.stdout.strip(), "8201")

    def test_show_mode_moves_the_sim_port(self):
        # mujoco 8201, issac 8202, symbolic 8203 (slot 0), whatever the distro
        got = [run("show", "--slot", "0", "--distro", "jazzy", "--mode", m, "--field", "api").stdout.strip()
               for m in ("mujoco", "issac", "symbolic")]
        self.assertEqual(got, ["8201", "8202", "8203"])

    def test_show_unknown_mode_fails(self):
        self.assertNotEqual(run("show", "--slot", "0", "--distro", "jazzy", "--mode", "gazebo").returncode, 0)

    def test_show_real_field(self):
        # the real robot's API port: one per slot, the same on every distro
        for distro in ("humble", "jazzy"):
            out = run("show", "--slot", "1", "--distro", distro, "--field", "real")
            self.assertEqual(out.stdout.strip(), "8210")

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
            ["make", "-n", "-f", "mk/sim_ctl.mk", target, "ROBOT=demo", "SIM=mujoco",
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
        self.assertIn("8201", text)  # slot 0 humble API port

    def test_jazzy_port(self):
        text = self.dry("terminate", "ROS_DISTRO=jazzy").stdout
        self.assertIn("8201", text)

    def test_status_and_logs_use_container(self):
        for target in ("status", "logs"):
            self.assertIn("demo_box", self.dry(target).stdout)

    def test_missing_container_is_an_error(self):
        out = subprocess.run(["make", "-n", "-f", "mk/sim_ctl.mk", "run", "ROS_DISTRO=humble"],
                             cwd=ROOT, capture_output=True, text=True)
        self.assertNotEqual(out.returncode, 0)


if __name__ == "__main__":
    unittest.main()
