"""Chain: the tool pose of one limb of a MuJoCo model, and the joint values that reach a pose.

A Chain keeps its own MjData and only reads the model, so a caller's simulation state is never
touched; one lock makes it safe to call from several threads. Joints outside the chain (a lift,
a waist) keep the values the caller gives. Collisions are NOT checked.
"""
import math
import threading

from .rotation import finite_numbers, multiply, rotate, rotation_vector, unit_quaternion
from .solver import damped_least_squares

POSITION_TOLERANCE = 1e-4  # m: a solution is at most this far from the wanted position
ANGLE_TOLERANCE = 1e-3  # rad: and at most this far from the wanted orientation
RESTARTS = 60  # more tries when the first one gets stuck (an unreachable pose pays for all)


class IKError(RuntimeError):
    """No joint values inside the limits reach the pose (not a ValueError: the input was fine)."""

    def __init__(self, message, position_error=None, angle_error=None):
        super().__init__(message)  # the log line
        self.position_error = position_error  # m left at the best try, None when not measured
        self.angle_error = angle_error  # rad left at the best try


def _engine():
    """Import the MuJoCo engine and numpy on first use (kept lazy on purpose)."""
    import mujoco  # noqa: PLC0415  (lazy: the base package must import without the engine)
    import numpy  # noqa: PLC0415
    return mujoco, numpy


def _one_value_joint(mujoco, model, name):
    """The engine id of a hinge or slide joint; ValueError for any other name."""
    joint = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, name)
    if joint < 0:  # the engine says -1 for an unknown name
        raise ValueError(f"unknown joint {name!r}")
    kinds = (int(mujoco.mjtJoint.mjJNT_HINGE), int(mujoco.mjtJoint.mjJNT_SLIDE))
    if int(model.jnt_type[joint]) not in kinds:  # free and ball joints hold several numbers
        raise ValueError(f"joint {name!r} is not a hinge or slide joint")
    return joint


def _ancestors(model, body):
    """The body and every body above it: only their joints move it."""
    found = {body}  # the body's own joint moves it
    while body > 0:  # body 0 is the world
        body = int(model.body_parentid[body])
        found.add(body)
    return found


class Chain:
    """The joints `joints` moving a tool fixed on `body` at (tool_pos, tool_quat)."""

    def __init__(self, model, body, joints, tool_pos=(0, 0, 0), tool_quat=(0, 0, 0, 1)):
        mujoco, np = _engine()
        self.model = model  # read only
        self.joints = tuple(joints)  # the keys of every solution, in this order
        self.tool_pos = finite_numbers(tool_pos, 3, "tool_pos")  # in the body frame
        self.tool_quat = unit_quaternion(tool_quat)  # tool orientation in the body frame
        self._body = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, body)  # the last link
        if self._body < 0:  # a typo is refused here, not at the first move
            raise ValueError(f"unknown body {body!r}")
        ids = [_one_value_joint(mujoco, model, name) for name in self.joints]
        if not ids or len(set(ids)) != len(ids):  # an empty or repeated list is a config bug
            raise ValueError(f"chain joints must be a non-empty list without repeats: {joints}")
        above = _ancestors(model, self._body)  # bodies between the tool and the world
        idle = [n for n, j in zip(self.joints, ids) if int(model.jnt_bodyid[j]) not in above]
        if idle:  # such a joint could never help to reach a pose
            raise ValueError(f"joints that do not move body {body!r}: {idle}")
        self._qpos = np.array([model.jnt_qposadr[j] for j in ids])  # where each value lives
        self._dof = np.array([model.jnt_dofadr[j] for j in ids])  # its column in the jacobian
        limited = np.array([bool(model.jnt_limited[j]) for j in ids])
        ranges = np.array([model.jnt_range[j] for j in ids])  # (low, high) per chain joint
        self._lower = np.where(limited, ranges[:, 0], -np.inf)  # unlimited joints are free
        self._upper = np.where(limited, ranges[:, 1], np.inf)
        self._data = mujoco.MjData(model)  # private scratch state
        self._lock = threading.Lock()  # one user of the scratch state at a time

    # ----- state -----
    def _qpos_of(self, q):
        """A full qpos: the model's reference pose with the caller's joint values written in."""
        mujoco, np = _engine()
        qpos = np.array(self.model.qpos0)  # a copy; joints not in q stay at the reference
        for name, value in q.items():  # any joint of the model, not only the chain
            joint = _one_value_joint(mujoco, self.model, name)
            number = finite_numbers((value,), 1, f"joint {name!r}")[0]  # no nan, no text
            qpos[self.model.jnt_qposadr[joint]] = number
        return qpos

    def within_limits(self, q):
        """A copy of q with the chain joints clipped into their limits (a measured value may sit
        a hair outside); chain joints missing from q get the model's reference value."""
        values = self._qpos_of(q)[self._qpos].clip(self._lower, self._upper)
        return {**q, **dict(zip(self.joints, (float(v) for v in values)))}

    def _tool_pose(self):
        """(pos, quat) of the tool from the scratch state (call with the lock held)."""
        body_pos = self._data.xpos[self._body]  # world position of the last link
        w, x, y, z = (float(v) for v in self._data.xquat[self._body])  # engine order is wxyz
        body_quat = (x, y, z, w)
        offset = rotate(body_quat, self.tool_pos)  # tool offset turned into the world frame
        pos = tuple(float(p) + o for p, o in zip(body_pos, offset))
        return pos, multiply(body_quat, self.tool_quat)

    def forward(self, q):
        """(position, quaternion) of the tool for the joint values q = {joint: value}."""
        mujoco, _ = _engine()
        qpos = self._qpos_of(q)  # validated before the lock is taken
        with self._lock:
            self._data.qpos[:] = qpos
            mujoco.mj_kinematics(self.model, self._data)  # body poses only, no physics
            return self._tool_pose()

    # ----- inverse -----
    def _evaluator(self, qpos, pos, quat):
        """evaluate(values) -> (6 errors, 6xN jacobian) of the tool against (pos, quat)."""
        mujoco, np = _engine()
        jac_pos, jac_rot = np.zeros((3, self.model.nv)), np.zeros((3, self.model.nv))

        def evaluate(values):  # one try of the solver
            self._data.qpos[:] = qpos
            self._data.qpos[self._qpos] = values  # only the chain joints change
            mujoco.mj_kinematics(self.model, self._data)
            mujoco.mj_comPos(self.model, self._data)  # the jacobian needs this too
            tool_pos, tool_quat = self._tool_pose()
            mujoco.mj_jac(self.model, self._data, jac_pos, jac_rot,
                          np.array(tool_pos), self._body)
            # position and rotation still missing, both in the world frame like the jacobian
            error = np.concatenate([np.subtract(pos, tool_pos), rotation_vector(tool_quat, quat)])
            return error, np.vstack([jac_pos[:, self._dof], jac_rot[:, self._dof]])

        return evaluate

    def _seeds(self, start, restarts):
        """The start values first, then the same random ones every run, ever farther away."""
        _, np = _engine()
        yield start  # the nearby answer wins when it exists
        rng = np.random.default_rng(0)  # fixed seed: the same question, the same answer
        low = np.where(np.isfinite(self._lower), self._lower, start - math.pi)
        high = np.where(np.isfinite(self._upper), self._upper, start + math.pi)
        for k in range(1, restarts + 1):
            # a point on the way to random values: near the start first, anywhere in the second
            # half; never clipped, so the tries do not pile up on the joint limits
            share = min(1.0, 2.0 * k / restarts)
            yield start + (rng.uniform(low, high) - start) * share

    def solve(self, q_start, pos, quat, restarts=RESTARTS):
        """{chain joint: value} that puts the tool at (pos, quat), searched from q_start.

        A restart may give a solution far from q_start; pass restarts=0 to forbid that.
        ValueError: bad input. IKError: no solution found inside the joint limits."""
        _, np = _engine()
        pos, quat = finite_numbers(pos, 3, "position"), unit_quaternion(quat)
        qpos = self._qpos_of(q_start)
        best = (math.inf, math.inf, math.inf)  # (error norm, metres, radians) of the best try

        def is_close(error):  # each tolerance in its own unit
            return (np.linalg.norm(error[:3]) <= POSITION_TOLERANCE
                    and np.linalg.norm(error[3:]) <= ANGLE_TOLERANCE)

        with self._lock:
            evaluate = self._evaluator(qpos, pos, quat)  # writes the scratch state only
            for seed in self._seeds(qpos[self._qpos].clip(self._lower, self._upper), restarts):
                values, error = damped_least_squares(
                    evaluate, seed, self._lower, self._upper, is_close)
                if is_close(error):  # first good answer
                    return {name: float(v) for name, v in zip(self.joints, values)}
                # remember how close the best failed try came, for the message
                miss = tuple(float(np.linalg.norm(e)) for e in (error, error[:3], error[3:]))
                best = min(best, miss)
        raise IKError(f"no joint values reach position {pos} quaternion {quat}: best try is "
                      f"{best[1]:.4f} m and {best[2]:.4f} rad off", best[1], best[2])
