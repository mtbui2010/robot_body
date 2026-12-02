"""Action servers without ROS: named joint actions, their goals and their results.

A robot repo declares its actions as ActionSpec (a name and the joints a goal moves, in goal field
order). The ROS door (an rclpy ActionServer per spec, in the robot repo's container) turns a
message into `runner.start(name, values)`, waits on `goal.done`, and turns `runner.result(goal)`
back into the message result. This file knows no message type and no action name.
"""
from dataclasses import dataclass

# goal state -> the action result status the ROS door reports
STATUS = {"succeeded": "succeeded", "canceled": "canceled", "aborted": "aborted"}


class ActionsError(ValueError):
    """The action table is wrong (unknown action or unknown joint)."""


@dataclass(frozen=True)
class ActionSpec:
    """One action: the joints its goal moves (goal field order) and its motion defaults."""

    name: str  # the key the door starts it by (not a ROS name)
    joints: tuple  # joint names, in the order the goal lists its values
    default_scale: float = 1.0  # speed scale used when the goal asks for 0 ("server default")
    tolerance: float | None = None  # reach band; None = the manager's default


@dataclass(frozen=True)
class ActionResult:
    """What a finished (or refused) goal reports."""

    success: bool  # True only for a goal that reached its target
    status: str  # succeeded | canceled | aborted
    message: str  # the reason when not successful, "ok" otherwise
    final: list  # joint positions in spec order when the goal ended


class ActionRunner:
    """Starts goals by action name and builds results; shares one MotionManager."""

    def __init__(self, manager, specs):
        self._manager = manager  # the motion layer that owns the goals
        self._specs = {spec.name: spec for spec in specs}  # by action name
        self._check_joints()  # a table that names a joint the robot lacks is a bug, found at start

    def _check_joints(self):
        """Raise ActionsError for a spec joint that is not a joint of the profile."""
        # probe through the manager: it knows the profile joints
        for spec in self._specs.values():
            try:
                self._manager.positions(spec.joints)
            except KeyError as error:
                joint = error.args[0]  # the name the manager did not know
                raise ActionsError(f"action {spec.name!r}: unknown joint {joint}") from error

    def _spec(self, name):
        """The spec of an action; ActionsError when there is none."""
        if name not in self._specs:  # the door asked for an action nobody declared
            raise ActionsError(f"no such action {name!r}")
        return self._specs[name]

    def start(self, name, values, scale=0.0):
        """Begin the goal; `scale` 0 means the spec default. GoalRefused when the goal is wrong."""
        spec = self._spec(name)
        speed = spec.default_scale if scale <= 0 else scale  # 0 (or less) = the server default
        return self._manager.submit(spec.joints, values, scale=speed, tolerance=spec.tolerance)

    def cancel(self, goal):
        """Stop a running goal where it is."""
        self._manager.cancel(goal)

    def result(self, goal):
        """The result of an ended goal (positions in spec order)."""
        positions = [goal.final.get(name) for name in goal.joints]  # where the joints ended
        return ActionResult(goal.state == "succeeded", STATUS.get(goal.state, "aborted"),
                            goal.message, positions)

    def refuse(self, name, reason):
        """The result for a goal that never started: failed, with the reason, current positions."""
        spec = self._spec(name)
        return ActionResult(False, "aborted", reason, self._manager.positions(spec.joints))
