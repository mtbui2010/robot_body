"""A tiny in-test symbolic world (same shape as symbolic_robot's robot: call, snapshot, reset)."""
from dataclasses import dataclass, field


@dataclass
class TinyResult:
    """What one skill call returns (ok, msg, duration_s, like symbolic_robot's Result)."""
    ok: bool
    msg: str = ""
    duration_s: float = 0.0
    data: dict = field(default_factory=dict)


class TinyWorld:
    """One cup that `move` and `pick` change; `move` takes 2 s, `pick` 1 s."""

    DURATIONS = {"move": 2.0, "pick": 1.0}

    def __init__(self):
        self.reset()

    def reset(self):
        """Back to the start: cup on the table, robot at the door."""
        self.robot_at, self.cup_at = "door", "table"

    def call(self, skill, **args):
        """Run one skill; unknown skills return ok=False (never raise)."""
        if skill not in self.DURATIONS:
            return TinyResult(False, f"unknown skill {skill!r}")
        if skill == "move":
            self.robot_at = args.get("target", "table")
        if skill == "pick":
            self.cup_at = "gripper"
        return TinyResult(True, "done", self.DURATIONS[skill])

    def snapshot(self):
        """The world as plain JSON-able data."""
        return {"cup": {"cls": "cup", "at": self.cup_at}, "robot": {"at": self.robot_at}}
