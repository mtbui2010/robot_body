"""Quaternion math in the wire order (x, y, z, w). Pure python: no numpy, no engine."""
import math

ZERO_LENGTH = 1e-9  # shorter than this a quaternion or axis has no direction


def finite_numbers(values, count, what):
    """`values` as a tuple of `count` finite floats; ValueError names `what` otherwise."""
    try:  # anything iterable of number-likes is fine
        numbers = tuple(float(v) for v in values)
    except (TypeError, ValueError):  # not a sequence, or an item that is not a number
        raise ValueError(f"{what}: need {count} numbers, got {values!r}") from None
    # a string would pass float() digit by digit, so it is refused by type
    if isinstance(values, str) or len(numbers) != count or not all(map(math.isfinite, numbers)):
        raise ValueError(f"{what}: need {count} finite numbers, got {values!r}")
    return numbers


def unit_quaternion(quat):
    """The quaternion scaled to length 1; a zero or malformed one is refused."""
    numbers = finite_numbers(quat, 4, "quaternion")
    length = math.hypot(*numbers)
    if length < ZERO_LENGTH:  # (0,0,0,0) is no rotation at all
        raise ValueError(f"quaternion: zero length {quat!r}")
    return tuple(v / length for v in numbers)


def multiply(a, b):
    """Hamilton product a*b: rotate by b first, then by a."""
    ax, ay, az, aw = a  # outer rotation
    bx, by, bz, bw = b  # inner rotation
    return (aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def conjugate(q):
    """The inverse of a unit quaternion."""
    return (-q[0], -q[1], -q[2], q[3])


def rotate(q, vector):
    """The vector turned by the unit quaternion q."""
    turned = multiply(multiply(q, (*vector, 0.0)), conjugate(q))  # q v q^-1
    return turned[:3]


def rotation_vector(current, target):
    """Axis times angle (world frame) that turns `current` into `target` the short way."""
    x, y, z, w = multiply(target, conjugate(current))
    if w < 0:  # q and -q are one orientation: take the arc below 180 degrees
        x, y, z, w = -x, -y, -z, -w
    sine = math.hypot(x, y, z)  # sine of half the angle
    if sine < ZERO_LENGTH:  # (almost) no rotation: the limit of angle/sine is 2
        return (2.0 * x, 2.0 * y, 2.0 * z)
    scale = 2.0 * math.atan2(sine, w) / sine  # angle divided by the axis length
    return (x * scale, y * scale, z * scale)


def slerp(start, end, fraction):
    """The orientation at `fraction` (0..1) of the short constant-speed arc from start to end."""
    vector = rotation_vector(start, end)
    angle = math.hypot(*vector)  # the whole turn
    if angle < ZERO_LENGTH:  # nothing to turn
        return tuple(end)
    sine = math.sin(fraction * angle / 2.0) / angle  # half angle of the partial turn, per axis
    part = (vector[0] * sine, vector[1] * sine, vector[2] * sine,
            math.cos(fraction * angle / 2.0))
    return multiply(part, start)  # world-frame turn applied on top of the start
