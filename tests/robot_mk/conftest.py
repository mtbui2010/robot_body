"""Fixtures for the mk/robot.mk tests: a listener that holds a port, and a free port."""
import socket
import subprocess
import sys

import pytest


@pytest.fixture
def foreign_listener():
    """A process (not started by us as a sim) that listens on a free port; yields (port, process)."""
    code = ("import socket,sys;s=socket.socket();s.bind(('127.0.0.1',0));s.listen();"
            "print(s.getsockname()[1],flush=True);sys.stdin.read()")
    proc = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    port = int(proc.stdout.readline())  # printed once it listens
    yield port, proc
    proc.stdin.close()
    proc.wait(timeout=10)


@pytest.fixture
def free_port():
    """A port number nobody listens on right now."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]
