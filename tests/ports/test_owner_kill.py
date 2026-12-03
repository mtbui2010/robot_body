"""`owner kill --port P`: stop whatever listens on the port (SIGTERM, then SIGKILL after the grace)."""
import socket
import subprocess
import sys
import time

import pytest

LISTEN = """
import signal, socket, sys, time
if sys.argv[1:2] == ["ignore"]:  # this listener survives SIGTERM
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
s = socket.socket()
s.bind(("127.0.0.1", 0))
s.listen()
print(s.getsockname()[1], flush=True)
while True:
    time.sleep(0.1)
"""


def kill(*args):
    """Run the kill subcommand; returns the finished process."""
    return subprocess.run([sys.executable, "-m", "robot_body.ports.owner", "kill", *args],
                          capture_output=True, text=True, timeout=60)


@pytest.fixture
def listener():
    """Factory: start a listener (optionally ignoring SIGTERM); returns (port, process)."""
    procs = []

    def start(*flags):
        proc = subprocess.Popen([sys.executable, "-c", LISTEN, *flags],
                                stdout=subprocess.PIPE, text=True)
        procs.append(proc)
        return int(proc.stdout.readline()), proc
    yield start
    for proc in procs:
        proc.kill()
        proc.wait(timeout=10)


def test_kill_stops_a_listener_with_sigterm(listener):
    port, proc = listener()
    out = kill("--port", str(port))
    assert out.returncode == 0, out.stdout + out.stderr
    assert proc.wait(timeout=10) == -15  # died of SIGTERM
    assert str(proc.pid) in out.stdout


def test_kill_escalates_to_sigkill_after_the_grace(listener):
    port, proc = listener("ignore")
    start = time.time()
    out = kill("--port", str(port), "--grace", "1")
    assert out.returncode == 0, out.stdout + out.stderr
    assert proc.wait(timeout=10) == -9  # SIGTERM was ignored: SIGKILL
    assert time.time() - start >= 1


def test_kill_on_a_free_port_says_so_and_succeeds():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    out = kill("--port", str(port))
    assert out.returncode == 0 and "nothing listening" in out.stdout


def test_dry_run_reports_and_sends_nothing(listener):
    port, proc = listener()
    out = kill("--port", str(port), "--dry-run")
    assert out.returncode == 0 and str(proc.pid) in out.stdout and "would" in out.stdout
    time.sleep(0.3)
    assert proc.poll() is None  # still alive


def test_kill_needs_a_port():
    assert kill().returncode == 2
