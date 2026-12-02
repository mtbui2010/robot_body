"""Helpers of the conformance suite (Case, needs); a named module so two conftest.py files never clash."""
import pytest
from simple_profile import make_profile


class Case:
    """How to build one backend and the profile/world to load into it."""

    def __init__(self, name, make, world=None, with_camera=False):
        self.name, self.make, self.world, self.with_camera = name, make, world, with_camera

    def profile(self):
        """The profile this case loads."""
        return make_profile(with_camera=self.with_camera)


def needs(backend, capability):
    """Skip a test when the backend lacks a capability (the only allowed skip)."""
    if capability not in backend.capabilities:
        pytest.skip(f"needs {capability}")
