"""Fixtures for the hardware tests: a duck-typed profile and a FakeTransport (never a real link)."""
import pytest
from hw_support import make_profile  # helpers live in hw_support.py, not here (conftest names clash)

from robot_body.backend.hardware import HardwareBackend
from robot_body.backend.transport import FakeTransport


@pytest.fixture
def transport():
    """A fake transport with every joint at home."""
    return FakeTransport(state={"j1": 0.0, "j2": 0.0})


@pytest.fixture
def hw(transport):
    """A connected, still DISARMED backend with a 1 s watchdog."""
    b = HardwareBackend(make_profile(), transport, watchdog_s=1.0)
    b.connect()
    return b
