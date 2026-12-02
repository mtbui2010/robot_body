"""FakeBackend records its calls so other tests can assert on them."""
from robot_body.backend.fake import FakeBackend
from simple_profile import make_profile


def test_calls_are_recorded_in_order():
    backend = FakeBackend()
    backend.load_world(make_profile(), None)
    backend.set_joint_targets({"pan": 0.5})
    backend.step(0.1)
    backend.reset()
    backend.close()
    kinds = [c if isinstance(c, str) else c[0] for c in backend.calls]
    assert kinds == ["load_world", "targets", "step", "reset", "close"]
