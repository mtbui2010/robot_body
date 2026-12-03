"""Arm kinematics over a MuJoCo model: tool pose (forward), inverse kinematics, straight-line paths.

Engine and numpy load on first use, so this import costs nothing. Units: rad, m, quaternion
(x, y, z, w); poses are in the model's world frame. See docs/kinematics.md.
"""
from .chain import Chain, IKError
from .path import linear_path

# the public names
__all__ = ["Chain", "IKError", "linear_path"]
