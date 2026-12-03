"""Golden `make -n` tests of mk/robot.mk through the toy robot repo (no docker: DOCKER=echo)."""
from toy_support import make

NO_LAUNCHER = "real robot: no launcher wired yet (needs robot_body HardwareBackend transport); use SIM=<mujoco|issac|symbolic> or make sim"
GOALS = ("run", "status", "logs")  # terminate is separate: `make terminate PORT=n`, see below


def test_no_sim_without_real_hook_stops_at_parse_time_for_every_goal():
    for goal in GOALS:
        out = make(goal)
        assert out.returncode != 0, goal
        assert NO_LAUNCHER in out.stderr, out.stderr
        assert out.stdout == "", f"{goal}: nothing may run, got {out.stdout!r}"


def test_no_sim_with_real_hooks_runs_only_the_hook():
    hooks = {"run": "echo real-start", "status": "echo real-state", "logs": "echo real-log"}
    for goal, cmd in hooks.items():
        out = make(goal, f"REAL_{goal.upper()}={cmd}")
        assert out.returncode == 0, out.stderr
        assert out.stdout == cmd + "\n"  # no docker, no port tool, only the robot repo's own command


def test_a_hook_that_is_missing_names_only_its_own_goal():
    out = make("status", "REAL_RUN=echo real-start")  # run is wired, status is not
    assert out.returncode != 0 and NO_LAUNCHER in out.stderr


def test_ros_distro_alone_never_selects_a_sim():
    out = make("run", "ROS_DISTRO=jazzy")
    assert out.returncode != 0 and NO_LAUNCHER in out.stderr and out.stdout == ""
    out = make("run", "ROS_DISTRO=jazzy", "REAL_RUN=echo real-start")
    assert out.stdout == "echo real-start\n"


def test_sim_mujoco_run_is_terminate_then_ensure_then_start_with_the_profile_ports():
    out = make("run", "SIM=mujoco")
    assert out.returncode == 0, out.stderr
    lines = out.stdout.splitlines()
    pos = {word: next(i for i, line in enumerate(lines) if word in line) for word in ("terminate --port", "inspect", "exec -d")}
    assert pos["terminate --port"] < pos["inspect"] < pos["exec -d"]
    assert "--port 8221" in out.stdout and "--marker 'ROBOT_BODY_SIM=toy-humble'" in out.stdout  # slot 2, humble
    start = lines[pos["exec -d"]]
    assert "-e ROS_DOMAIN_ID=71" in start and start.endswith("toy_sim_humble toy-serve --mode mujoco"), start


def test_sim_goal_means_the_default_sim_and_same_commands_as_explicit_sim():
    for sim_goal, goal in (("sim", "run"), ("sim-status", "status"), ("sim-logs", "logs")):
        assert make(sim_goal).stdout == make(goal, "SIM=mujoco").stdout, sim_goal
        assert make(sim_goal).stdout != ""


def test_sim_goal_with_explicit_sim_uses_that_sim():
    out = make("sim", "SIM=issac")
    assert out.stdout.endswith("toy_sim_humble toy-serve --mode issac\n"), out.stdout


def test_jazzy_sim_uses_its_own_port_domain_and_container():
    out = make("run", "SIM=mujoco", "ROS_DISTRO=jazzy")
    assert "--port 8221" in out.stdout and "ROS_DOMAIN_ID=72" in out.stdout and "toy_sim_jazzy" in out.stdout


def test_status_and_logs_name_the_container():
    assert "toy_sim_humble" in make("status", "SIM=mujoco").stdout
    assert "logs --tail 100 toy_sim_humble" in make("logs", "SIM=mujoco").stdout


def test_bad_sim_lists_the_valid_modes_and_runs_nothing():
    for goal in ("run", "sim"):
        out = make(goal, "SIM=bogus")
        assert out.returncode != 0 and out.stdout == ""
        assert "unknown SIM=bogus" in out.stderr and "mujoco issac symbolic" in out.stderr, out.stderr


def test_bad_ros_distro_with_a_sim_lists_the_valid_distros():
    out = make("run", "SIM=mujoco", "ROS_DISTRO=bogus")
    assert out.returncode != 0 and out.stdout == ""
    assert "unknown ROS_DISTRO=bogus" in out.stderr and "humble jazzy" in out.stderr, out.stderr


def test_own_mode_uses_the_robot_repos_targets_and_no_container_tool():
    for goal in GOALS:
        out = make(goal, "SIM=symbolic")
        assert out.returncode == 0, out.stderr
        assert out.stdout == f'echo "toy symbolic {goal}"\n', out.stdout


def test_a_foreign_listener_on_the_api_port_stops_the_sim_and_is_never_killed(foreign_listener):
    port, proc = foreign_listener
    out = make("run", "SIM=mujoco", f"RUN_PORT={port}", dry=False)
    assert out.returncode != 0
    assert "refused" in out.stdout and "exec" not in out.stdout  # no container call after the refusal
    assert proc.poll() is None  # the foreign process is still alive


# `make terminate PORT=n` (owner rule): stops WHATEVER listens on n, ignoring SIM, ROS_DISTRO and REAL_TERMINATE.
def test_terminate_without_port_exits_2_and_kills_nothing(foreign_listener):
    port, proc = foreign_listener
    for args in (("terminate",), ("terminate", "SIM=mujoco", f"RUN_PORT={port}"), ("sim-terminate",)):
        out = make(*args, dry=False)
        assert out.returncode == 2 and "usage: make terminate <port> [<port>...]" in out.stderr, (args, out.stderr)
        assert proc.poll() is None  # nothing was stopped


def test_terminate_stops_a_foreign_listener_on_that_port_in_every_mode(foreign_listener):
    port, proc = foreign_listener
    out = make("terminate", f"PORT={port}", "SIM=bogus", "ROS_DISTRO=bogus", "REAL_TERMINATE=false", dry=False)
    assert out.returncode == 0, out.stdout + out.stderr  # SIM / ROS_DISTRO / REAL_TERMINATE are ignored
    assert proc.wait(timeout=10) == -15


def test_sim_terminate_is_the_same_command(foreign_listener):
    port, proc = foreign_listener
    out = make("sim-terminate", f"PORT={port}", dry=False)
    assert out.returncode == 0 and proc.wait(timeout=10) == -15, out.stdout + out.stderr


def test_terminate_on_a_free_port_is_not_an_error(free_port):
    out = make("terminate", f"PORT={free_port}", dry=False)
    assert out.returncode == 0 and "nothing listening" in out.stdout, out.stdout + out.stderr


def test_terminate_needs_no_launcher_and_no_container_tool():
    out = make("terminate", "PORT=1")  # dry run: no REAL_TERMINATE, no docker, no simctl
    assert out.returncode == 0, out.stderr
    assert "robot_body.ports.owner kill --port " in out.stdout
    assert "docker" not in out.stdout and "echo exec" not in out.stdout and "inspect" not in out.stdout


# positional ports: `make terminate 8202 8209` (PORT=<n> stays as an alias)
def test_terminate_takes_positional_ports_in_order(foreign_listener):
    port, proc = foreign_listener
    out = make("terminate", str(port), "SIM=bogus", dry=False)
    assert out.returncode == 0 and proc.wait(timeout=10) == -15, out.stdout + out.stderr


def test_terminate_with_several_ports_handles_each_one(foreign_listener, free_port):
    port, proc = foreign_listener
    out = make("terminate", str(free_port), str(port), dry=False)
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.index(f"port {free_port}") < out.stdout.index(f"port {port}")  # in the order given
    assert proc.wait(timeout=10) == -15


def test_terminate_refuses_bad_ports_before_killing_anything(foreign_listener):
    port, proc = foreign_listener
    for bad in ("0", "65536", "99999999999999999999"):
        out = make("terminate", str(port), bad, dry=False)
        assert out.returncode == 2 and "nothing was stopped" in out.stderr, (bad, out.stderr)
        assert proc.poll() is None  # the valid port was not touched either


def test_terminate_with_a_non_number_goal_is_an_error():
    for extra in ("abc", "8201x", "run"):
        out = make("terminate", extra)
        assert out.returncode != 0 and "terminate takes port numbers" in out.stderr, (extra, out.stderr)


def test_a_typo_goal_is_still_an_error_no_catch_all_rule():
    out = make("instal")
    assert out.returncode != 0 and "No rule to make target" in out.stderr


def test_a_number_alone_is_not_a_goal_without_terminate():
    out = make("8201")
    assert out.returncode != 0 and "No rule to make target" in out.stderr


def test_run_does_not_need_port_and_keeps_its_own_ours_only_terminate():
    out = make("run", "SIM=mujoco")
    assert "ports.owner terminate --port" in out.stdout and "owner kill" not in out.stdout


def test_port_is_not_read_for_goals_other_than_terminate():
    """A repo's PORT may be computed late (from the SIM): `make terminate` reads it, every other goal must not."""
    lazy = "PORT=$(error PORT was read too early)"
    out = make("help", "SIM=bogus", lazy)
    assert "unknown SIM=bogus" in out.stderr and "read too early" not in out.stderr, out.stderr


def test_a_default_port_of_the_repo_is_never_a_terminate_port(tmp_path):
    """A repo's own `PORT ?= n` default must not leak into `make terminate`: only a port the user gave counts."""
    import subprocess
    import sys
    from toy_support import TOY
    wrapper = tmp_path / "Makefile"
    wrapper.write_text(f"PORT ?= 8287\ninclude {TOY}/Makefile\n")  # the repo's default, as kcare and aiworker have it
    base = ["make", "-f", str(wrapper), "DOCKER=echo", f"PY={sys.executable}"]
    bare = subprocess.run(base + ["terminate"], cwd=TOY, capture_output=True, text=True, timeout=60)
    assert bare.returncode == 2 and "usage: make terminate" in (bare.stdout + bare.stderr), bare.stdout + bare.stderr
    given = subprocess.run(base + ["-n", "terminate", "8286"], cwd=TOY, capture_output=True, text=True, timeout=60)
    assert "8286" in given.stdout and "8287" not in given.stdout, given.stdout
