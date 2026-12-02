"""Review findings of round 1 for terminate-by-port: launch token, unreadable owner, kill errors."""
import contextlib
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from robot_body.ports import owner
from robot_body.ports.owner import LAUNCH_KEY, may_terminate, terminate_by_port

MARK = "ROBOT_BODY_SIM=demo"
ROOT = Path(__file__).resolve().parents[2]
LISTENER = ("import socket,sys,time;s=socket.socket();s.bind(('127.0.0.1',0));s.listen(1);"
            "print(s.getsockname()[1],flush=True);time.sleep(60)")  # throw-away listener


@contextlib.contextmanager
def listener(env_extra=None, extra_args=()):
    """A throw-away listener on a free localhost port; yields (port, pid). Killed on exit."""
    env = dict(os.environ)
    env.pop("ROBOT_BODY_SIM", None)  # start from a clean environment
    env.update(env_extra or {})
    proc = subprocess.Popen([sys.executable, "-c", LISTENER, *extra_args], env=env,
                            stdout=subprocess.PIPE, text=True)
    try:
        yield int(proc.stdout.readline()), proc.pid
    finally:
        proc.kill()
        proc.wait()


class LaunchToken(unittest.TestCase):
    def test_token_is_required_next_to_the_marker(self):
        cmd = ["sim", MARK, LAUNCH_KEY + "=abc"]
        self.assertTrue(may_terminate(cmd, MARK, token="abc"))
        self.assertFalse(may_terminate(["sim", MARK], MARK, token="abc"))
        self.assertFalse(may_terminate(cmd, MARK, token="other"))
        self.assertFalse(may_terminate(cmd, MARK, token=""))

    def test_marker_only_as_an_argument_of_a_foreign_listener_is_refused(self):
        with listener(extra_args=[MARK]) as (port, pid):
            text = terminate_by_port(port, MARK, dry_run=True, token="secret")
        self.assertTrue(text.startswith("refused"), text)

    def test_marker_only_inherited_in_the_environment_is_refused(self):
        with listener({"ROBOT_BODY_SIM": "demo"}) as (port, pid):
            text = terminate_by_port(port, MARK, dry_run=True, token="secret")
        self.assertTrue(text.startswith("refused"), text)

    def test_listener_with_marker_and_token_in_its_own_environment_is_ours(self):
        with listener({"ROBOT_BODY_SIM": "demo", LAUNCH_KEY: "secret"}) as (port, pid):
            text = terminate_by_port(port, MARK, dry_run=True, token="secret")
        self.assertEqual(text, "would stop pid %d on port %d" % (pid, port))

    def test_missing_or_empty_token_file_refuses(self):
        with TemporaryDirectory() as folder:
            missing = Path(folder) / "none.token"
            self.assertEqual(owner.read_token(missing), None)
            empty = Path(folder) / "empty.token"
            empty.write_text("\n", encoding="utf-8")
            self.assertEqual(owner.read_token(empty), None)

    def test_new_token_files_differ_and_are_private(self):
        with TemporaryDirectory() as folder:
            first, second = Path(folder) / "a.token", Path(folder) / "b.token"
            owner.write_new_token(first)
            owner.write_new_token(second)
            self.assertNotEqual(owner.read_token(first), owner.read_token(second))
            self.assertEqual(first.stat().st_mode & 0o077, 0)  # not readable by others

    def test_cli_refuses_when_the_token_file_is_missing(self):
        with listener({"ROBOT_BODY_SIM": "demo"}) as (port, pid):
            out = subprocess.run(
                [sys.executable, "-m", "robot_body.ports.owner", "terminate", "--port", str(port),
                 "--marker", MARK, "--token-file", "/nonexistent/none.token", "--dry-run"],
                cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn("token", out.stdout)


class UnreadableOwner(unittest.TestCase):
    def test_taken_port_with_unreadable_owner_is_not_nothing_listening(self):
        original = owner._listening_inodes
        owner._listening_inodes = lambda port: {"999999999"}  # a socket no readable process holds
        try:
            found = owner.lookup_listener(8001)
            text = terminate_by_port(8001, MARK, dry_run=True)
        finally:
            owner._listening_inodes = original
        self.assertEqual(found, (None, []))
        self.assertTrue(text.startswith("unknown owner"), text)

    def test_cli_exit_code_for_an_unknown_owner_is_distinct_and_non_zero(self):
        original = owner.terminate_by_port
        owner.terminate_by_port = lambda *args, **kwargs: "unknown owner: port 1 is taken"
        try:
            code = owner.main(["terminate", "--port", "1", "--marker", MARK])
        finally:
            owner.terminate_by_port = original
        self.assertEqual(code, 3)

    def test_a_kill_that_is_not_permitted_is_reported_not_raised(self):
        def deny(pid, sig):
            raise PermissionError(1, "Operation not permitted")
        text = terminate_by_port(8001, MARK, lookup=lambda port: (4242, ["sim", MARK]), kill=deny)
        self.assertTrue(text.startswith("refused"), text)
        self.assertIn("4242", text)


class MkFragmentToken(unittest.TestCase):
    def dry(self, target):
        return subprocess.run(
            ["make", "-n", "-f", "mk/sim_ctl.mk", target, "ROBOT=demo", "ROS_DISTRO=humble",
             "SIM_CONTAINER=demo_box", "SIM_CMD=serve"], cwd=ROOT, capture_output=True, text=True).stdout

    def test_terminate_passes_the_token_file(self):
        self.assertIn("--token-file", self.dry("terminate"))

    def test_start_makes_a_new_token_and_hands_it_to_the_sim(self):
        text = self.dry("start")
        self.assertIn("newtoken", text)
        self.assertIn(LAUNCH_KEY, text)


if __name__ == "__main__":
    unittest.main()
