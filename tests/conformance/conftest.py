"""Conformance fixtures: one list of backend factories; a backend joins by adding one entry."""
import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))  # let factories_*.py import the helpers

from robot_body.backend.fake import FakeBackend  # noqa: E402
from simple_profile import make_profile  # noqa: E402


class Case:
    """How to build one backend and the profile/world to load into it."""

    def __init__(self, name, make, world=None, with_camera=False):
        self.name, self.make, self.world, self.with_camera = name, make, world, with_camera

    def profile(self):
        """The profile this case loads."""
        return make_profile(with_camera=self.with_camera)


def builtin_cases():
    """Cases for the backends that live in this stream."""
    return [Case("fake", FakeBackend),
            Case("fake_camera", lambda: FakeBackend(with_camera=True), with_camera=True)]


def extra_cases():
    """Cases other streams add through tests/conformance/factories_*.py (a CASES list)."""
    found = []
    for path in sorted(Path(__file__).parent.glob("factories_*.py")):
        found += importlib.import_module(path.stem).CASES  # each module exports CASES
    return found


CASES = builtin_cases() + extra_cases()


@pytest.fixture(params=CASES, ids=[c.name for c in CASES])
def case(request):
    """One backend case per test run."""
    return request.param


@pytest.fixture
def fresh(case):
    """A new backend that has not loaded a world yet."""
    backend = case.make()
    yield backend
    backend.close()


@pytest.fixture
def loaded(case, fresh):
    """The backend after load_world, with its profile: (backend, profile)."""
    profile = case.profile()
    fresh.load_world(profile, case.world)
    return fresh, profile


def needs(backend, capability):
    """Skip a test when the backend lacks a capability (the only allowed skip)."""
    if capability not in backend.capabilities:
        pytest.skip(f"needs {capability}")
