"""linear_path: joint waypoints that move the tool on a straight line while it turns by slerp.

The whole path is computed before anything moves: one unreachable waypoint, or one joint that
leaps between neighbours (a flip near a singular pose or a limit), refuses the whole line.
"""
import math

from .chain import IKError
from .rotation import finite_numbers, rotation_vector, slerp, unit_quaternion

MAX_JOINT_STEP = 0.2  # rad or m a joint may change from one waypoint to the next


def _positive(value, what):
    """A finite number above zero; ValueError otherwise."""
    number = finite_numbers((value,), 1, what)[0]
    if number <= 0:  # a zero step would never arrive
        raise ValueError(f"{what} must be above 0, got {value!r}")
    return number


def _count(distance, step):
    """Pieces of at most `step` that cover `distance` (float noise adds no piece)."""
    return math.ceil(distance / step - 1e-6)


def linear_path(chain, q_start, pos, quat, step_m=0.005, step_rad=0.05,
                max_joint_step=MAX_JOINT_STEP):
    """[{chain joint: value}, ...] from q_start (not included) to the tool pose (pos, quat).

    Neighbour waypoints are at most step_m apart and turn at most step_rad; the last one is the
    target. ValueError: bad input. IKError: a waypoint is unreachable or a joint jumps."""
    pos, quat = finite_numbers(pos, 3, "position"), unit_quaternion(quat)
    step_m, step_rad = _positive(step_m, "step_m"), _positive(step_rad, "step_rad")
    max_joint_step = _positive(max_joint_step, "max_joint_step")
    current = chain.within_limits(q_start)  # the previous waypoint plus the other joints
    start_pos, start_quat = chain.forward(current)  # where the line begins
    angle = math.hypot(*rotation_vector(start_quat, quat))  # total turn of the tool
    # enough pieces for both the distance and the turn
    count = max(1, _count(math.dist(start_pos, pos), step_m), _count(angle, step_rad))
    path = []
    for index in range(1, count + 1):  # the start itself is not repeated
        part = index / count  # share of the line done
        point = tuple(a + (b - a) * part for a, b in zip(start_pos, pos))
        try:  # from the previous waypoint only: a restart would be a jump anyway
            waypoint = chain.solve(current, point, slerp(start_quat, quat, part), restarts=0)
        except IKError as error:  # say where on the line it stopped
            raise IKError(f"waypoint {index}/{count} is unreachable: {error}",
                          error.position_error, error.angle_error) from error
        # the joint that moved most since the previous waypoint
        name = max(waypoint, key=lambda joint: abs(waypoint[joint] - current[joint]))
        jump = abs(waypoint[name] - current[name])
        if jump > max_joint_step:  # between two such points the arm would leave the line
            raise IKError(f"joint jump at waypoint {index}/{count}: {name} moves {jump:.3f} "
                          f"(limit {max_joint_step})")
        path.append(waypoint)
        current.update(waypoint)  # the next search starts here
    return path
