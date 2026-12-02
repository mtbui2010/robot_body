"""Shared sim-service core: the loop step, the contract read from the profile, timed goals."""
from . import contract
from .actions import ActionResult, ActionRunner, ActionSpec, ActionsError
from .contract import ServiceError
from .core import ServiceCore
from .loop import run_loop
from .motion import Goal, GoalRefused, MotionManager
from .ros_port import RosPort

# the doors (ROS, HTTP) live outside this package
__all__ = ["ActionResult", "ActionRunner", "ActionSpec", "ActionsError", "Goal", "GoalRefused",
           "MotionManager", "RosPort", "ServiceCore", "ServiceError", "contract", "run_loop"]
