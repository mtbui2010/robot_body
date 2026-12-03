"""The verdict tool must never harm the run it watches: broken log, big output, slow start, Ctrl-C."""
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from robot_body.ports import relay

BODY = Path(__file__).resolve().parents[2]  # the folder that holds robot_body/

# a foreground server that opens its port only after `delay` seconds, serves briefly, then ends
SERVER = """
import sys, threading, time, http.server
port, delay = int(sys.argv[1]), float(sys.argv[2])
print("fg starting", flush=True)
time.sleep(delay)
server = http.server.ThreadingHTTPServer(("127.0.0.1", port), http.server.SimpleHTTPRequestHandler)
print("fg listening", flush=True)
threading.Timer(3, server.shutdown).start()
server.serve_forever()
print("last words", flush=True)
"""


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Faults(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "server.py").write_text(SERVER)
        self.port = free_port()

    def command(self, log, spec, run):
        """The verdict tool around a shell command that first writes `spec` like the inner make."""
        (self.dir / "spec").write_text(spec)
        script = 'cat "%s" > "$ROBOT_RUN_SPEC"; %s' % (self.dir / "spec", run)
        return [sys.executable, "-m", "robot_body.ports.verdict", "--robot", "toy", "--mode", "m",
                "--log", str(log), "--", "bash", "-c", script]

    def foreground(self, log, delay=0, timeout=20):
        spec = ("check=http http://127.0.0.1:%d/\nstart=fg starting\nafter=fg listening\n"
                "timeout=%s\n" % (self.port, timeout))
        run = '"%s" "%s" %d %s' % (sys.executable, self.dir / "server.py", self.port, delay)
        done = subprocess.run(self.command(log, spec, run), env=dict(os.environ, PYTHONPATH=str(BODY)),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
        return done.stdout

    def test_a_log_that_cannot_be_written_does_not_stop_the_run(self):
        (self.dir / "file").write_text("")
        output = self.foreground(self.dir / "file" / "run.log")  # a folder that cannot exist
        self.assertIn("RUNNING toy m", output)
        self.assertIn("last words", output)
        self.assertNotIn("Traceback", output)

    def test_the_log_keeps_the_running_line(self):
        log = self.dir / "run.log"
        self.foreground(log)
        text = log.read_text()
        self.assertIn("RUNNING toy m", text)
        self.assertLess(text.index("RUNNING toy m"), text.index("last words"))

    def test_a_slow_server_is_announced_after_the_timeout_line(self):
        output = self.foreground(self.dir / "run.log", delay=3, timeout=1)
        self.assertLess(output.index("did not answer within"), output.index("RUNNING toy m"))

    def test_ctrl_c_ends_the_wait_for_the_ports(self):
        spec = "check=tcp 127.0.0.1 %d\ntimeout=120\n" % self.port
        child = subprocess.Popen(self.command(self.dir / "run.log", spec, "echo started"),
                                 env=dict(os.environ, PYTHONPATH=str(BODY)), start_new_session=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(child.kill)
        time.sleep(2)
        os.killpg(child.pid, signal.SIGINT)  # what a terminal does on Ctrl-C
        output = child.communicate(timeout=30)[0]
        self.assertIn("FAILED toy m: stopped by the user", output)
        self.assertEqual(child.returncode, 130)

    def test_the_copy_in_the_log_is_bounded(self):
        log = self.dir / "big.log"
        with mock.patch.object(relay, "LOG_LIMIT", 2000):
            run = relay.Relay(["head", "-c", "100000", "/dev/zero"], dict(os.environ), str(log))
            while run.process.poll() is None:
                run.pump(0.1)
            run.close()
        self.assertLess(log.stat().st_size, 8000)
        self.assertIn(b"no longer copied", log.read_bytes())


if __name__ == "__main__":
    unittest.main()
