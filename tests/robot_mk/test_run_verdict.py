"""mk/run_verdict.mk with real make and real processes: the last line of `make run` is RUNNING or FAILED."""
import os
import socket
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

BODY = Path(__file__).resolve().parents[2]  # the folder that holds mk/ and robot_body/

# a robot Makefile with one fake mode per case; SERVE starts a short-lived listener in the background
MAKEFILE = """
SHELL := /bin/bash
RUN_ROBOT = toy
include %(body)s/mk/run_verdict.mk
ifndef RUN_VERDICT_WRAP
PORT ?= 1
SERVE = setsid nohup %(python)s -m http.server $(PORT) --bind 127.0.0.1 > server.log 2>&1 &
FG = %(python)s -u fg.py $(PORT)
define RUN_SPEC
robot=toy
mode=$(MODE)
api=http://127.0.0.1:$(PORT)
check=http http://127.0.0.1:$(PORT)/
log=server.log
stop=make terminate $(PORT)
timeout=$(if $(TIMEOUT),$(TIMEOUT),20)
$(if $(filter fg,$(MODE)),start=fg starting)
$(if $(filter fg,$(MODE)),after=fg listening)
endef
MODE ?= ok
.PHONY: run step
step:
\t@if [ "$(MODE)" = install ]; then echo "install failed: no such package"; exit 1; fi
run: step
\t@case "$(MODE)" in \\
\t  ok) $(SERVE) echo $$! > pid ;; \\
\t  dead) echo "started (not really)" ;; \\
\t  fg) $(FG) ;; \\
\t  fgdie) echo "fg starting"; exit 0 ;; \\
\tesac
$(RUN_VERDICT_WRITE)
endif
"""

# a foreground server that announces itself, serves for a moment, then dies with an error
FOREGROUND = """
import sys, threading, http.server
print("fg starting")
server = http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), http.server.SimpleHTTPRequestHandler)
print("fg listening")
threading.Timer(3, server.shutdown).start()
server.serve_forever()
print("fg failed: the robot cable fell out")
sys.exit(3)
"""


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class RunVerdict(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        values = {"body": BODY, "python": sys.executable}
        (self.dir / "Makefile").write_text(MAKEFILE % values)
        (self.dir / "fg.py").write_text(textwrap.dedent(FOREGROUND))
        self.addCleanup(self.stop_server)

    def stop_server(self):
        pid_file = self.dir / "pid"
        if pid_file.exists():
            os.kill(int(pid_file.read_text()), 15)

    def make(self, *words):
        env = {k: v for k, v in os.environ.items()
               if k not in ("MAKEFLAGS", "MAKELEVEL", "ROBOT_RUN_SPEC", "SIM", "RUN_VERDICT")}
        env["PYTHONPATH"] = str(BODY)
        done = subprocess.run(["make", "PORT=%d" % free_port(), *words], cwd=str(self.dir), env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
        return done.returncode, done.stdout

    def verdicts(self, output):
        return [line for line in output.splitlines()
                if line.startswith(("RUNNING ", "FAILED ", "FINISHED "))]

    def last_line(self, output):
        """The last line that is not make's own error line."""
        lines = [x for x in output.splitlines() if x.strip() and not x.startswith("make: ***")]
        return lines[-1]

    def test_a_server_that_answers_is_running(self):
        code, output = self.make("run", "MODE=ok")
        self.assertEqual(code, 0, output)
        self.assertTrue(self.last_line(output).startswith("RUNNING toy ok: API http://127.0.0.1:"), output)
        self.assertIn("log server.log", self.last_line(output))
        self.assertIn("stop: make terminate", self.last_line(output))

    def test_a_start_that_leaves_no_listener_fails_after_the_wait(self):
        code, output = self.make("run", "MODE=dead", "TIMEOUT=1")
        self.assertNotEqual(code, 0, output)
        self.assertTrue(self.last_line(output).startswith("FAILED toy dead: "), output)
        self.assertNotIn("RUNNING", output)

    def test_an_earlier_step_that_fails_is_named_and_the_log_exists(self):
        code, output = self.make("run", "MODE=install")
        self.assertNotEqual(code, 0, output)
        line = self.last_line(output)
        self.assertTrue(line.startswith("FAILED toy "), output)
        self.assertIn("install failed: no such package", line)
        log = Path(line.split("log ", 1)[1].split(",")[0])
        self.assertIn("install failed", log.read_text())

    def test_a_refusal_while_make_reads_the_file_also_gets_a_verdict(self):
        makefile = self.dir / "Makefile"
        early = "ifndef RUN_VERDICT_WRAP\n$(error refused: no launcher)\nPORT ?= 1"
        makefile.write_text(makefile.read_text().replace("ifndef RUN_VERDICT_WRAP\nPORT ?= 1", early))
        code, output = self.make("run")
        self.assertNotEqual(code, 0, output)
        self.assertIn("refused: no launcher", self.last_line(output))
        self.assertTrue(self.last_line(output).startswith("FAILED toy real: "), output)

    def test_a_foreground_server_is_announced_while_it_runs_and_its_death_fails(self):
        code, output = self.make("run", "MODE=fg")
        self.assertNotEqual(code, 0, output)
        found = self.verdicts(output)
        self.assertEqual([x.split()[0] for x in found], ["RUNNING", "FAILED"], output)
        self.assertLess(output.index("RUNNING"), output.index("cable fell out"))
        self.assertIn("cable fell out", found[1])

    def test_a_foreground_server_that_ends_before_it_answers_fails(self):
        code, output = self.make("run", "MODE=fgdie", "TIMEOUT=1")
        self.assertNotEqual(code, 0, output)
        self.assertNotIn("RUNNING", output)

    def test_a_dry_run_and_the_switch_off_are_not_wrapped(self):
        for words in (("-n", "run"), ("run", "MODE=dead", "RUN_VERDICT=0")):
            code, output = self.make(*words)
            self.assertEqual(code, 0, output)
            self.assertEqual(self.verdicts(output), [])


if __name__ == "__main__":
    unittest.main()
