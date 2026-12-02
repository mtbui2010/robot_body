"""MuJoCoBackend.attach against the REAL engine (skipped where the `mujoco` package is absent)."""
import sys
from pathlib import Path

import pytest

pytest.importorskip("mujoco", reason="mujoco is not installed here: these tests only run in a container with it")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "conformance"))  # simple_profile helper
from simple_profile import make_profile  # noqa: E402

from robot_body.backend.mujoco import MuJoCoBackend  # noqa: E402

DEMO = Path(__file__).resolve().parents[1] / "fixtures" / "mjcf" / "demo.xml"  # tiny test world


def test_attach_wraps_a_host_owned_model_and_follows_its_physics():
    import mujoco
    model = mujoco.MjModel.from_xml_path(str(DEMO))  # the host builds and steps the world itself
    data = mujoco.MjData(model)
    sim = MuJoCoBackend()
    sim.attach(make_profile(), model, data)
    sim.set_joint_targets({"pan": 9.0})  # beyond the limit: clipped to 1.5
    assert data.ctrl[model.actuator("act_pan").id] == 1.5
    for _ in range(3000):  # the host steps; the backend only looks
        mujoco.mj_step(model, data)
    assert sim.joint_state()["pan"] == pytest.approx(1.5, abs=0.02)
    assert sim.sim_time() == pytest.approx(data.time)
    assert sim.step(1.0) == 0.0  # the backend never steps an attached world
