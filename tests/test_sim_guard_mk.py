"""mk/sim_guard.mk: run one action in a container only when it is running (dry run, DOCKER=echo, no docker)."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAKEFILE = """DOCKER = echo
SIM_CONTAINER = demo_sim
SCENE_CALL = $(DOCKER) exec $(SIM_CONTAINER) run.sh
include {mk}
stop:
\t@$(call SIM_GUARDED,stop,demo is not running: nothing to stop)
"""


def dry(tmp_path):
    """`make -n stop` of a tiny Makefile that includes the fragment."""
    (tmp_path / "Makefile").write_text(MAKEFILE.format(mk=ROOT / "mk" / "sim_guard.mk"))
    return subprocess.run(["make", "-n", "stop"], cwd=tmp_path, capture_output=True, text=True)


def test_guard_prints_the_inspect_test_the_call_and_the_fallback_message(tmp_path):
    out = dry(tmp_path)
    assert out.returncode == 0, out.stderr
    assert out.stdout == ("if [ \"$(echo container inspect -f '{{.State.Status}}' demo_sim 2>/dev/null)\" = running ]; "
                          "then echo exec demo_sim run.sh stop; else echo \"demo is not running: nothing to stop\"; fi\n")


def test_guard_runs_the_fallback_when_the_container_is_not_running(tmp_path):
    (tmp_path / "Makefile").write_text(MAKEFILE.format(mk=ROOT / "mk" / "sim_guard.mk"))
    out = subprocess.run(["make", "stop", "DOCKER=false"], cwd=tmp_path, capture_output=True, text=True)  # false: inspect says nothing
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "demo is not running: nothing to stop"
