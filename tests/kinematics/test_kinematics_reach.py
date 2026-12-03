"""solve() must find poses far from its start: every pose below exists by construction."""
import pytest

pytest.importorskip("mujoco", reason="mujoco is not installed here")

import mujoco  # noqa: E402
import numpy as np  # noqa: E402
from arm7_world import BENT, JOINTS, LIMITS, MJCF, TOOL_POS, TOOL_QUAT  # noqa: E402

from robot_body.kinematics import Chain, IKError  # noqa: E402

SAMPLES = 600  # joint values drawn over the whole of every range


def test_poses_from_anywhere_in_the_joint_ranges_are_found():
    model = mujoco.MjModel.from_xml_path(str(MJCF))
    chain = Chain(model, "link7", JOINTS, tool_pos=TOOL_POS, tool_quat=TOOL_QUAT)
    rng = np.random.default_rng(3)
    missed = []
    for index in range(SAMPLES):
        wanted = {n: float(rng.uniform(*LIMITS[n])) for n in JOINTS}
        pos, quat = chain.forward({**BENT, **wanted})
        try:
            chain.solve(BENT, pos, quat)
        except IKError:
            missed.append(index)
    assert missed == [], f"{len(missed)} of {SAMPLES} reachable poses not found"
