"""MotionManager: timed, smooth joint goals for the action servers. Pure python, no ROS, no engine.

A goal moves some joints from where they are to a target along a smoothstep curve; its duration
comes from the profile's `max_velocity` facts (a joint without one is refused, never guessed).
The service core calls `update(dt, state)` once per tick; the doors (ROS action servers, which run
in other threads) call `submit` and `cancel`, so every public method takes one lock.
"""
import math
import threading

from ..backend.base import clip_to_limits

FINISHED = ("succeeded", "aborted", "canceled")  # states a goal never leaves
DEFAULT_TOLERANCE = 0.02  # rad or m: how close the real joint must get to call a goal reached
DEFAULT_SETTLE_S = 3.0  # sim seconds a joint may take after the curve ends to reach the target


class GoalRefused(ValueError):
    """The goal is wrong (count, number, joint, missing velocity fact); nothing was started."""


def smoothstep(fraction):
    """0 at 0, 1 at 1, zero speed at both ends (the curve the first sim used)."""
    s = min(max(fraction, 0.0), 1.0)  # outside the curve the ends hold
    return s * s * (3.0 - 2.0 * s)


class Goal:
    """One joint motion and its outcome; `done` is set once the state is final."""

    def __init__(self, goal_id, joints, start, target, duration, tolerance):
        self.id = goal_id  # unique per manager, for logs
        self.joints = tuple(joints)  # joint names, in the order the caller gave them
        self.start, self.target = dict(start), dict(target)  # {joint: position} at begin and end
        self.duration, self.tolerance = duration, tolerance  # curve length in s; reach band
        self.state, self.message = "running", ""  # running | succeeded | aborted | canceled
        self.elapsed = 0.0  # sim seconds since the goal began
        self.feedback = dict(start)  # latest positions, for action feedback
        self.final = {}  # positions when the goal ended
        self.done = threading.Event()  # waiters (the action server threads) block on this

    def finish(self, state, message, positions):
        """Record the outcome once; a goal that already ended keeps its first outcome."""
        if self.state in FINISHED:  # never overwrite an outcome
            return
        self.state, self.message = state, message
        self.final = {name: positions[name] for name in self.joints}  # where the joints really are
        self.done.set()  # wake the thread that waits for the result

    def curve_target(self):
        """Where the curve says the joints should be now."""
        fraction = 1.0 if self.duration <= 0 else self.elapsed / self.duration
        weight = smoothstep(fraction)  # 0..1 along the curve
        return {name: self.start[name] + (self.target[name] - self.start[name]) * weight
                for name in self.joints}

    def worst_error(self, positions):
        """The largest distance between a joint and its final target."""
        return max(abs(positions[name] - self.target[name]) for name in self.joints)


class MotionManager:
    """Owns the running goals of one robot; the core feeds it the state every tick."""

    def __init__(self, profile, tolerance=DEFAULT_TOLERANCE, settle_s=DEFAULT_SETTLE_S):
        self._profile = profile  # joints, limits and max_velocity come only from here
        self._tolerance, self._settle_s = tolerance, settle_s  # defaults for every goal
        self._lock = threading.Lock()  # doors and the tick run in different threads
        self._goals = []  # running goals, oldest first
        self._state = {joint.name: float(joint.home.value) for joint in profile.joints}
        self._holds = {}  # {joint: position} to command once, after a cancel
        self._count = 0  # goal ids

    def observe(self, state):
        """Remember the latest joint state (the core calls this before any goal can start)."""
        with self._lock:
            self._state = dict(state)

    def positions(self, joints):
        """The last observed position of each joint, in the given order."""
        with self._lock:
            return [self._state[name] for name in joints]

    def submit(self, joints, values, scale=1.0, tolerance=None):
        """Start a goal; raises GoalRefused when it cannot be served. A running goal on any of the
        same joints is aborted (preempted)."""
        target = self._clean_target(joints, values)  # clipped by the profile limits
        speeds = self._speeds(joints, scale)  # profile max_velocity times the scale
        with self._lock:
            start = {name: self._state[name] for name in joints}  # from where the joints are
            duration = max(abs(target[name] - start[name]) / speeds[name] for name in joints)
            self._preempt(set(joints))  # one goal per joint at a time
            self._count += 1
            band = self._tolerance if tolerance is None else tolerance
            goal = Goal(self._count, joints, start, target, duration, band)
            self._goals.append(goal)
            return goal

    def _clean_target(self, joints, values):
        """{joint: clipped target}; GoalRefused for a wrong count, non-number or unknown joint."""
        known = set(self._profile.names())
        unknown = [name for name in joints if name not in known]
        if unknown:  # name them all so the action table can be fixed in one go
            raise GoalRefused(f"unknown joint(s): {', '.join(unknown)}")
        if len(values) != len(joints):  # a goal field is missing or extra
            raise GoalRefused(f"expected {len(joints)} values, got {len(values)}")
        try:
            numbers = [float(value) for value in values]
        except (TypeError, ValueError) as error:
            raise GoalRefused(f"goal values must be numbers: {error}") from error
        if not all(math.isfinite(number) for number in numbers):  # nan would poison the curve
            raise GoalRefused(f"goal values must be finite, got {list(values)!r}")
        return clip_to_limits(self._profile, dict(zip(joints, numbers)))

    def _speeds(self, joints, scale):
        """{joint: speed} = max_velocity * scale; GoalRefused when a joint has no max_velocity."""
        if not (math.isfinite(scale) and scale > 0):  # the caller resolves "0 = default" first
            raise GoalRefused(f"speed scale must be > 0, got {scale!r}")
        if scale > 1.0:  # the profile max_velocity is a cap: the body never exceeds it
            raise GoalRefused(f"speed scale must be <= 1 (max_velocity is the cap), got {scale!r}")
        speeds = {}
        for name in joints:
            fact = self._profile.joint(name).max_velocity
            if fact is None or not fact.value:  # never guess a speed
                raise GoalRefused(f"joint {name!r} has no max_velocity in the profile")
            speeds[name] = float(fact.value) * scale
        return speeds

    def _preempt(self, joints):
        """Abort running goals that share a joint with `joints` (caller holds the lock)."""
        for goal in list(self._goals):
            if joints & set(goal.joints):  # a joint cannot follow two goals
                goal.finish("aborted", "preempted by a newer goal", self._state)
                self._goals.remove(goal)

    def cancel(self, goal):
        """Stop the goal where its joints are now and hold them there."""
        with self._lock:
            if goal not in self._goals:  # already over: nothing to stop
                return
            self._holds.update({name: self._state[name] for name in goal.joints})
            goal.finish("canceled", "canceled by the client", self._state)
            self._goals.remove(goal)

    def on_servo(self, joints):
        """A streamed servo command took these joints: goals using them are aborted."""
        taken = set(joints)
        with self._lock:
            for goal in list(self._goals):
                if taken & set(goal.joints):  # the policy owns the joint now
                    goal.finish("aborted", "overridden by a servo command", self._state)
                    self._goals.remove(goal)

    def update(self, dt, state):
        """Advance every goal by dt sim seconds; returns {joint: target} to command next."""
        with self._lock:
            self._state = dict(state)
            targets, self._holds = dict(self._holds), {}  # cancels hold first
            for goal in list(self._goals):
                goal.elapsed += dt
                targets.update(goal.curve_target())  # the curve, also while settling
                goal.feedback = {name: state[name] for name in goal.joints}
                if self._judge(goal, state):  # reached or given up
                    self._goals.remove(goal)
            return targets

    def _judge(self, goal, state):
        """Finish the goal when the curve is over and the joints arrived or the time ran out."""
        if goal.elapsed < goal.duration:  # still moving along the curve
            return False
        error = goal.worst_error(state)
        if error <= goal.tolerance:  # arrived
            goal.finish("succeeded", "ok", state)
            return True
        if goal.elapsed > goal.duration + self._settle_s:  # the joint will not get there
            goal.finish("aborted", f"target not reached: {error:.3f} off after "
                        f"{self._settle_s:g} s of settling", state)
            return True
        return False
