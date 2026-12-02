"""`make terminate` must stop only the process `make run` started, never a process that reused its pid."""
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def make(target, run_root, *extra):
    """Run one make target of the base Makefile with its run dir under a temp path."""
    return subprocess.run(["make", target, f"RUN_ROOT={run_root}", *extra], cwd=ROOT,
                          capture_output=True, text=True, timeout=30)


def alive(pid):
    """True while the pid is a running (non-zombie) process."""
    stat = Path(f"/proc/{pid}/stat")
    return stat.exists() and stat.read_text().rsplit(") ", 1)[1][0] != "Z"


def wait_dead(pid, seconds=5):
    """Poll until the pid is gone; True when it ended in time."""
    end = time.time() + seconds
    while time.time() < end:
        if not alive(pid):
            return True
        time.sleep(0.05)
    return False


def test_terminate_spares_a_process_that_only_reused_the_pid(tmp_path):
    """A pid file that names a live but different process (wrong start stamp) is dropped, not killed."""
    other = subprocess.Popen(["sleep", "60"])  # a process that is not ours
    try:
        (tmp_path / ".app.pid").write_text(f"{other.pid} 1\n")  # same pid, a start stamp that cannot match
        out = make("terminate", tmp_path)
        assert out.returncode == 0, out.stderr
        assert alive(other.pid), "terminate killed a process it did not start"
        assert "not the process" in out.stdout
        assert not (tmp_path / ".app.pid").exists()  # the stale record is removed
    finally:
        other.kill()
        other.wait()


def test_terminate_stops_the_process_that_run_started(tmp_path):
    """`make run` records pid and start stamp; `make terminate` then stops exactly that process."""
    out = make("run", tmp_path, "RUN_CMD=sleep 60")
    assert out.returncode == 0, out.stderr
    pid = int((tmp_path / ".app.pid").read_text().split()[0])
    assert alive(pid)
    out = make("terminate", tmp_path)
    assert out.returncode == 0, out.stderr
    assert wait_dead(pid), "terminate did not stop the process run started"
