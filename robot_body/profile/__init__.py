"""RobotProfile: the robot as data, shared by sim and real robot. See docs/profile.md."""
from .check import check_profile
from .loader import load_profile
from .schema import CameraSpec, Fact, JointSpec, ProfileError, RobotProfile

# the public names of the profile package
__all__ = ["CameraSpec", "Fact", "JointSpec", "ProfileError", "RobotProfile", "check_profile",
           "load_profile"]
