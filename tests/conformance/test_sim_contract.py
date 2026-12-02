"""Extra contract for SimBackend: stepping, time, reset, load_world."""
import math

import pytest

from robot_body.backend import NotLoaded, SimBackend


def sim_only(backend):
    """Skip a non-sim backend (hardware has its own tests)."""
    if not isinstance(backend, SimBackend):
        pytest.skip("not a SimBackend")


def test_step_returns_dt_and_time_grows(loaded):
    backend, _ = loaded
    sim_only(backend)
    assert backend.sim_time() == 0.0
    assert backend.step(0.25) == 0.25
    assert backend.sim_time() == pytest.approx(0.25)


@pytest.mark.parametrize("dt", [-0.1, math.nan, math.inf])
def test_bad_dt_raises_value_error(loaded, dt):
    backend, _ = loaded
    sim_only(backend)
    with pytest.raises(ValueError):
        backend.step(dt)


def test_reset_returns_to_home_and_zero_time(loaded):
    backend, _ = loaded
    sim_only(backend)
    backend.set_joint_targets({"pan": 1.0, "lift": 0.5})
    backend.step(0.5)
    backend.reset()
    assert backend.sim_time() == 0.0
    assert backend.joint_state() == {"lift": 0.2, "pan": 0.0, "elbow": 0.5}


def test_load_world_twice_resets(case, loaded):
    backend, _ = loaded
    sim_only(backend)
    backend.set_joint_targets({"pan": 1.0})
    backend.step(0.5)
    backend.load_world(case.profile(), case.world)
    assert backend.sim_time() == 0.0
    assert backend.joint_state()["pan"] == 0.0


def test_use_before_load_world_raises_not_loaded(fresh):
    sim_only(fresh)
    for call in (lambda: fresh.step(0.1), fresh.sim_time, fresh.reset,
                 lambda: fresh.set_joint_targets({"pan": 0.0})):
        with pytest.raises(NotLoaded):
            call()
