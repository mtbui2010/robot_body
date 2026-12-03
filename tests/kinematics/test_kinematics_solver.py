"""The damped least squares loop on a made-up linear problem (no engine, needs numpy)."""
import pytest

np = pytest.importorskip("numpy")

from robot_body.kinematics.solver import damped_least_squares  # noqa: E402


def linear_problem(target):
    """error = target - A q for a 2x3 matrix A (one redundant joint)."""
    matrix = np.array([[1.0, 0.0, 1.0], [0.0, 1.0, 0.0]])
    return lambda q: (np.asarray(target) - matrix @ q, matrix)


def close(error):
    return float(np.linalg.norm(error)) < 1e-6


def test_converges_to_the_target():
    q, error = damped_least_squares(linear_problem([0.4, -0.2]), np.zeros(3),
                                    np.full(3, -1.0), np.full(3, 1.0), close)
    assert close(error)
    assert q[0] + q[2] == pytest.approx(0.4, abs=1e-5)


def test_a_joint_at_its_limit_hands_the_work_to_the_others():
    q, error = damped_least_squares(linear_problem([0.8, 0.0]), np.zeros(3),
                                    np.array([-1.0, -1.0, -1.0]), np.array([0.1, 1.0, 1.0]), close)
    assert close(error)
    assert q[0] <= 0.1 + 1e-12 and q[2] == pytest.approx(0.7, abs=1e-4)


def test_unreachable_target_stops_inside_the_limits_with_the_error_left():
    q, error = damped_least_squares(linear_problem([0.0, 5.0]), np.zeros(3),
                                    np.full(3, -1.0), np.full(3, 1.0), close)
    assert q[1] == pytest.approx(1.0)
    assert float(error[1]) == pytest.approx(4.0)
