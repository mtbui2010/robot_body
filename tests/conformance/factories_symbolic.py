"""Registers SymbolicBackend in the shared conformance suite (owned by the symbolic stream)."""
import sys
from pathlib import Path

from case_support import Case

sys.path.insert(0, str(Path(__file__).parent.parent / "symbolic"))  # the tiny world lives there
from tiny_world import TinyWorld  # noqa: E402

from robot_body.backend.symbolic import SymbolicBackend  # noqa: E402


def make_backend():
    """A SymbolicBackend that names its example skill for the capability tests."""
    backend = SymbolicBackend()
    backend.example_skill = "move"
    return backend


CASES = [Case("symbolic", make_backend, world=TinyWorld)]  # world as a factory callable
