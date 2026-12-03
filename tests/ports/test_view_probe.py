"""view_probe.sh: a viewer without a port is good only when it wrote its result AND finished, or stays up with a window."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROBE = Path(__file__).resolve().parents[2] / "robot_body" / "ports" / "view_probe.sh"


class ViewProbe(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        self.pid, self.json, self.log = folder / "view.pid", folder / "view.json", folder / "log"
        self.log.write_text("starting\nEULA not accepted. Set OMNI_KIT_ACCEPT_EULA=YES\n")

    def process(self, alive=True, window=False):
        """A short-lived stand-in for the viewer; its pid goes into the pid file."""
        command = [sys.executable, "-c", "import time; time.sleep(%d)" % (30 if alive else 0)]
        child = subprocess.Popen(command + (["--gui"] if window else []))
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        if not alive:
            child.wait()
        self.pid.write_text("%d\n" % child.pid)
        os.utime(self.pid, (1000, 1000))  # older than any result written now

    def probe(self):
        done = subprocess.run(["bash", str(PROBE), str(self.pid), str(self.json), str(self.log)],
                              capture_output=True, text=True, timeout=30)
        return done.returncode, done.stdout.strip()

    def test_a_dead_viewer_without_a_result_failed_with_its_last_log_line(self):
        self.process(alive=False)
        code, said = self.probe()
        self.assertEqual(code, 2, said)
        self.assertIn("EULA not accepted", said)

    def test_a_running_viewer_without_joints_is_not_ready_yet(self):
        self.process()
        self.json.write_text('{"steps": 0}')
        self.assertEqual(self.probe()[0], 1)

    def test_a_viewer_with_a_window_and_a_result_is_ready(self):
        self.process(window=True)
        self.json.write_text('{"joints": {"names": []}}')
        self.assertEqual(self.probe()[0], 0)

    def test_a_headless_viewer_still_stepping_is_not_ready_yet(self):
        self.process()
        self.json.write_text('{"joints": {"names": []}}')
        self.assertEqual(self.probe()[0], 1)

    def test_a_result_of_an_earlier_run_does_not_count(self):
        self.process(alive=False)
        self.json.write_text('{"joints": {}}')
        os.utime(self.json, (500, 500))
        self.assertEqual(self.probe()[0], 2)

    def test_an_error_in_the_result_is_a_failure(self):
        self.process()
        self.json.write_text('{"joints": {}, "error": "RuntimeError: no GPU"}')
        code, said = self.probe()
        self.assertEqual(code, 2)
        self.assertIn("no GPU", said)

    def test_a_finished_one_shot_run_says_so(self):
        self.process(alive=False)
        self.json.write_text('{"joints": {}}')
        self.log.write_text("stepped 200 frames: done\nshutting down\n")
        self.assertEqual(self.probe()[0], 3)


if __name__ == "__main__":
    unittest.main()
