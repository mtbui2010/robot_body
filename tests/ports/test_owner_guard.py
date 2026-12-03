"""`owner kill --ask`: the run guard (describe the holder, ask on a tty, never kill without a yes)."""
import os
import pty
import stat
import subprocess
import sys
import time

import pytest

from robot_body.ports import owner

LISTEN = """
import socket, time
s = socket.socket()
s.bind(("127.0.0.1", 0))
s.listen()
print(s.getsockname()[1], flush=True)
while True:
    time.sleep(0.1)
"""
CID = "ab" * 32  # a fake 64-hex docker container id


@pytest.fixture
def listener():
    """A harmless listener on a free port; returns (port, process)."""
    proc = subprocess.Popen([sys.executable, "-c", LISTEN], stdout=subprocess.PIPE, text=True)
    yield int(proc.stdout.readline()), proc
    proc.kill()
    proc.wait(timeout=10)


def run_plain(port, *flags, env=None):
    """Run `kill --ask` without a tty (stdin is a pipe, stderr captured)."""
    full_env = {**os.environ, "YES": ""}
    full_env.update(env or {})
    return subprocess.run([sys.executable, "-m", "robot_body.ports.owner", "kill", "--port",
                           str(port), "--ask", "--grace", "1", *flags], capture_output=True,
                          text=True, timeout=60, env=full_env, stdin=subprocess.DEVNULL)


def run_tty(port, answer):
    """Run `kill --ask` with stdin and stderr on a pty and type `answer`; returns (rc, stdout)."""
    master, slave = pty.openpty()
    proc = subprocess.Popen([sys.executable, "-m", "robot_body.ports.owner", "kill", "--port",
                             str(port), "--ask", "--grace", "1"], stdin=slave, stderr=slave,
                            stdout=subprocess.PIPE, text=True, env={**os.environ, "YES": ""})
    os.close(slave)
    os.write(master, answer.encode())
    out = proc.communicate(timeout=60)[0]
    os.close(master)
    return proc.returncode, out


def test_no_listener_is_silent_and_succeeds():
    out = run_plain(1)  # nothing listens on port 1
    assert out.returncode == 0 and out.stdout == "" and out.stderr == ""


def test_without_a_tty_it_describes_and_never_kills(listener):
    port, proc = listener
    out = run_plain(port)
    assert out.returncode == 1
    assert f"pid {proc.pid}" in out.stdout and "make terminate %d" % port in out.stdout
    assert "YES=1" in out.stdout
    time.sleep(0.3)
    assert proc.poll() is None


def test_yes_flag_and_yes_env_stop_without_asking(listener):
    port, proc = listener
    assert run_plain(port, "--yes").returncode == 0
    assert proc.wait(timeout=10) == -15
    port, proc = listener
    for value in ("1", "TRUE"):
        port2 = subprocess.Popen([sys.executable, "-c", LISTEN], stdout=subprocess.PIPE, text=True)
        number = int(port2.stdout.readline())
        out = run_plain(number, env={"YES": value})
        assert out.returncode == 0, out.stdout + out.stderr
        assert port2.wait(timeout=10) == -15


def test_tty_answer_s_stops_the_listener(listener):
    port, proc = listener
    rc, out = run_tty(port, "S\n")
    assert rc == 0, out
    assert proc.wait(timeout=10) == -15


def test_tty_answer_y_stops_the_listener(listener):
    port, proc = listener
    assert run_tty(port, "y\n")[0] == 0
    assert proc.wait(timeout=10) == -15


def test_tty_enter_cancels_with_exit_4_and_kills_nothing(listener):
    port, proc = listener
    rc, out = run_tty(port, "\n")
    assert rc == 4 and "cancelled by the user" in out
    time.sleep(0.3)
    assert proc.poll() is None


def test_tty_other_answer_cancels(listener):
    port, proc = listener
    assert run_tty(port, "no\n")[0] == 4
    assert proc.poll() is None


def test_plain_kill_is_unchanged_and_never_asks(listener):
    port, proc = listener
    out = subprocess.run([sys.executable, "-m", "robot_body.ports.owner", "kill", "--port",
                          str(port)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0 and proc.wait(timeout=10) == -15


def make_fake_docker(tmp_path, body):
    """A `docker` script on a private dir; returns the dir to put on PATH."""
    script = tmp_path / "docker"
    script.write_text("#!/bin/sh\n" + body + "\n")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(tmp_path)


def test_container_name_from_cgroup_and_docker_ps(tmp_path, monkeypatch):
    cgroup = tmp_path / "cgroup"
    cgroup.write_text("0::/system.slice/docker-%s.scope\n" % CID)
    bin_dir = make_fake_docker(tmp_path, "echo '%s my_sim_container'; echo 'ff other'" % CID)
    monkeypatch.setenv("PATH", bin_dir + os.pathsep + os.environ["PATH"])
    assert owner.container_of(1, cgroup_file=str(cgroup)) == "my_sim_container"


def test_container_old_style_cgroup_path(tmp_path, monkeypatch):
    cgroup = tmp_path / "cgroup"
    cgroup.write_text("12:cpu:/docker/%s\n" % CID)
    bin_dir = make_fake_docker(tmp_path, "echo '%s named'" % CID)
    monkeypatch.setenv("PATH", bin_dir + os.pathsep + os.environ["PATH"])
    assert owner.container_of(1, cgroup_file=str(cgroup)) == "named"


def test_container_falls_back_to_short_id_when_docker_fails(tmp_path, monkeypatch):
    cgroup = tmp_path / "cgroup"
    cgroup.write_text("0::/docker/%s\n" % CID)
    bin_dir = make_fake_docker(tmp_path, "exit 1")
    monkeypatch.setenv("PATH", bin_dir)  # only the failing fake docker is found
    assert owner.container_of(1, cgroup_file=str(cgroup)) == CID[:12]


def test_container_is_none_outside_docker_and_without_cgroup(tmp_path):
    cgroup = tmp_path / "cgroup"
    cgroup.write_text("0::/user.slice/session-1.scope\n")
    assert owner.container_of(1, cgroup_file=str(cgroup)) is None
    assert owner.container_of(1, cgroup_file=str(tmp_path / "missing")) is None


def test_block_format_for_a_listener(listener, tmp_path):
    port, proc = listener
    cgroup = tmp_path / "cgroup"
    cgroup.write_text("0::/docker/%s\n" % CID)
    block = owner.describe_listener(port, proc.pid, cgroup_file=str(cgroup))
    lines = block.splitlines()
    assert lines[0].startswith(f"port {port}: pid {proc.pid} user ")
    assert "process " in lines[0]
    assert lines[1].startswith("  command: ") and len(lines[1]) <= 12 + 100
    assert lines[2].startswith("  container: ")
