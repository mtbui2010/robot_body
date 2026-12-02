"""Gaps of mk/robot.mk reported by a robot-repo author (red tests first); toy robot + small Makefiles written per test."""
import subprocess
import sys

import pytest
from toy_support import ROOT, TOY, make

NO_LAUNCHER_PREFIX = "real robot: no launcher wired yet (needs robot_body HardwareBackend transport); use SIM=<"


def make_file(makefile, *args, dry=True):
    """Run make on a Makefile written by a test (it includes mk/robot.mk by absolute path)."""
    cmd = ["make", "-f", str(makefile), *(["-n"] if dry else []), *args, "DOCKER=echo", f"PY={sys.executable}"]
    return subprocess.run(cmd, cwd=makefile.parent, capture_output=True, text=True, timeout=60)


def write_robot_makefile(tmp_path, body="", head=""):
    """A minimal robot Makefile (modes mujoco + symbolic) with extra lines before and after the include."""
    text = f"ROBOT = t\nSIM_MODES = mujoco symbolic\nSIM_OWN_MODES = symbolic\n{head}\ninclude {ROOT}/mk/robot.mk\n{body}\n"
    path = tmp_path / "Makefile"
    path.write_text(text)
    return path


def test_no_sim_refusal_lists_the_robots_sim_modes():
    out = make("run")
    assert "use SIM=<mujoco|issac|symbolic> or make sim" in out.stderr, out.stderr


@pytest.mark.parametrize("goal", ["help", "run", "sim", "status"])
def test_invalid_sim_is_reported_for_any_goal_and_never_reaches_the_container_branch(tmp_path, goal):
    mk = write_robot_makefile(tmp_path, body="help:\n\t@echo help\n")  # no SIM_CONTAINER on purpose
    out = make_file(mk, goal, "SIM=x")
    assert out.returncode != 0
    assert "unknown SIM=x: valid: mujoco symbolic" in out.stderr, out.stderr
    assert "SIM_CONTAINER" not in out.stderr and out.stdout == ""


def test_sim_container_is_required_only_for_a_valid_container_mode(tmp_path):
    mk = write_robot_makefile(tmp_path, body="help:\n\t@echo help\n")
    assert "SIM_CONTAINER is not set" in make_file(mk, "run", "SIM=mujoco").stderr  # container mode needs it
    assert make_file(mk, "run", "SIM=symbolic").returncode == 2  # own mode: stops later for its missing targets
    assert "SIM_CONTAINER" not in make_file(mk, "run", "SIM=symbolic").stderr
    assert make_file(mk, "help").returncode == 0  # no SIM: nothing about containers


def test_sim_ctl_keeps_the_callers_body_dir(tmp_path):
    mk = write_robot_makefile(tmp_path, head="SIM_CONTAINER = c\nBODY_DIR = /callers/own/dir\n",
                              body="show:\n\t@echo BODY=$(BODY_DIR)\n")
    out = make_file(mk, "show", "SIM=mujoco", dry=False)
    assert out.returncode == 0, out.stderr
    assert "BODY=/callers/own/dir" in out.stdout


def test_toy_robot_finds_robot_body_through_robot_body_dir():
    lines = (TOY / "Makefile").read_text().splitlines()
    assert any(line.startswith("ROBOT_BODY_DIR") for line in lines)
    assert not any(line.startswith("BODY_DIR") for line in lines)


def test_real_recipe_is_echoed_not_hidden():
    out = make("run", "REAL_RUN=echo real-start", dry=False)
    assert out.stdout == "echo real-start\nreal-start\n", out.stdout  # command line, then its output


def test_multi_line_real_hook_prints_like_a_plain_recipe(tmp_path):
    plain_recipe = "\techo one\n\techo two three\n\tif true; then echo four; fi\n"
    block = "define REAL_RUN\necho one\necho two three\nif true; then echo four; fi\nendef\n"
    mk = write_robot_makefile(tmp_path, head=block, body="plain:\n" + plain_recipe)
    hook, plain = make_file(mk, "run"), make_file(mk, "plain")
    assert hook.returncode == 0 and plain.returncode == 0, hook.stderr + plain.stderr
    assert hook.stdout == plain.stdout and hook.stdout.count("\n") >= 3, (hook.stdout, plain.stdout)
    real = make_file(mk, "run", dry=False)
    assert real.stdout.splitlines()[-1] == "four" and "echo one" in real.stdout


def test_real_status_and_logs_run_when_set_and_refuse_when_unset():
    for goal, other in (("status", "LOGS"), ("logs", "STATUS")):
        ok = make(goal, f"REAL_{goal.upper()}=echo hook-{goal}", dry=False)
        assert ok.returncode == 0 and ok.stdout.endswith(f"hook-{goal}\n"), ok.stdout
        bad = make(goal, "REAL_RUN=echo r", "REAL_TERMINATE=echo t", f"REAL_{other}=echo x")
        assert bad.returncode != 0 and NO_LAUNCHER_PREFIX in bad.stderr and bad.stdout == "", bad.stderr


def test_backslash_continuation_in_a_real_hook_value_prints_like_a_plain_recipe(tmp_path):
    # a value given as text (command line or $(value)) keeps its backslash-newline; make itself folds it inside `define`
    mk = write_robot_makefile(tmp_path, body="plain:\n\techo one\n\techo two \\\n\t  three\n")
    hook = make_file(mk, "run", "REAL_RUN=echo one\necho two \\\n  three")
    assert hook.stdout == make_file(mk, "plain").stdout and "\\\n" in hook.stdout, hook.stdout
    assert make_file(mk, "run", "REAL_RUN=echo one\necho two \\\n  three", dry=False).stdout.endswith("two three\n")
