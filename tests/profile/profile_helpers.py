"""Small builders for profile dicts used by the profile tests (data only, no robot names)."""
import copy

SRC = {"source": "sourced", "ref": "tests/profile/helpers.py:1"}  # a valid origin for a sourced fact


def fact(value, source="sourced", ref="tests/profile/helpers.py:1"):
    """One fact in the yaml format {value, source, ref}."""
    return {"value": value, "source": source, "ref": ref}


def joint(name, lower=-1.0, upper=1.0, home=0.0, kind="revolute", unit="rad"):
    """One joint dict with limits and home as sourced facts."""
    return {"name": name, "kind": kind, "unit": unit,
            "lower": fact(lower), "upper": fact(upper), "home": fact(home)}


def good_profile():
    """A small valid profile: one revolute and one prismatic joint."""
    return copy.deepcopy({
        "name": "demo",
        "extends": None,
        "joints": [joint("a"), joint("b", 0.0, 0.5, 0.1, kind="prismatic", unit="m")],
        "poses": {"folded": {"a": 0.5}},
        "cameras": [{"name": "cam", "topic": fact("/cam/image"), "size_wh": fact([64, 48])}],
        "contract": {"joint_states_topic": fact("/joint_states")},
        "ports": {"slot": fact(0)},
        "capabilities": ["camera"],
    })
