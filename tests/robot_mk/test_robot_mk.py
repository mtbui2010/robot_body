"""Golden `make -n` tests of mk/robot.mk through the toy robot repo (no docker: DOCKER=echo)."""
from toy_support import make

NO_LAUNCHER = "real robot: no launcher wired yet (needs robot_body HardwareBackend transport); use SIM=<mujoco|issac|symbolic> or make sim"
GOALS = ("run", "terminate", "status", "logs")


def test_no_sim_without_real_hook_stops_at_parse_time_for_every_goal():
    for goal in GOALS:
        out = make(goal)
        assert out.returncode != 0, goal
        assert NO_LAUNCHER in out.stderr, out.stderr
        assert out.stdout == "", f"{goal}: nothing may run, got {out.stdout!r}"


def test_no_sim_with_real_hooks_runs_only_the_hook():
    hooks = {"run": "echo real-start", "terminate": "echo real-stop", "status": "echo real-state", "logs": "echo real-log"}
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
    for sim_goal, goal in (("sim", "run"), ("sim-terminate", "terminate"), ("sim-status", "status"), ("sim-logs", "logs")):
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


def test_terminate_alone_also_refuses_a_foreign_listener(foreign_listener):
    port, proc = foreign_listener
    out = make("terminate", "SIM=mujoco", f"RUN_PORT={port}", dry=False)
    assert out.returncode != 0 and "refused" in out.stdout
    assert proc.poll() is None


def test_a_free_port_is_not_an_error_at_the_terminate_step(free_port):
    out = make("terminate", "SIM=mujoco", f"RUN_PORT={free_port}", dry=False)
    assert out.returncode == 0, out.stdout + out.stderr
