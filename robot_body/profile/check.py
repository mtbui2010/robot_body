"""check_profile: the rules a profile must keep. Returns reasons; [] means the profile is ok."""
from __future__ import annotations

import math

from ..capabilities import KNOWN_CAPABILITIES
from .schema import KIND_UNIT, SOURCES, UNITS, Fact, JointSpec, RobotProfile


def check_profile(profile: RobotProfile) -> list[str]:
    """All broken rules as strings like 'joint X: reason' (empty list = ok)."""
    reasons: list[str] = []
    if not profile.joints:  # a robot without joints cannot be clipped or ordered
        reasons.append("profile: no joints")
    reasons += _duplicate_names(profile)
    reasons += [f"capabilities: unknown name {name!r} (allowed: {', '.join(sorted(KNOWN_CAPABILITIES))})"
                for name in sorted(profile.capabilities - KNOWN_CAPABILITIES)]
    for spec in profile.joints:
        reasons += _check_joint(spec)
    reasons += _check_poses(profile)
    for cam in profile.cameras:
        reasons += _check_facts(f"camera {cam.name}", {"topic": cam.topic, "size_wh": cam.size_wh})
    reasons += _check_facts("contract", dict(profile.contract))
    reasons += _check_facts("ports", dict(profile.ports))
    return reasons


def _duplicate_names(profile: RobotProfile) -> list[str]:
    """One reason per joint name that appears more than once."""
    seen: set[str] = set()
    out: list[str] = []
    for name in profile.names():
        if name in seen:
            out.append(f"joint {name}: duplicate name")
        seen.add(name)
    return out


def _check_facts(owner: str, facts: dict[str, Fact]) -> list[str]:
    """Every fact needs a known source; sourced needs a ref, assumed needs a note (also in ref)."""
    out: list[str] = []
    for key, fact in facts.items():
        if not fact.source:
            out.append(f"{owner}: {key}: missing source (sourced or assumed)")
        elif fact.source not in SOURCES:
            out.append(f"{owner}: {key}: unknown source {fact.source!r}")
        elif not str(fact.ref or "").strip():
            what = "a ref" if fact.source == "sourced" else "a note in ref"
            out.append(f"{owner}: {key}: {fact.source} fact needs {what}")
    return out


def _is_number(value) -> bool:
    """True for a finite int or float (bool is not a number here)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check_joint(spec: JointSpec) -> list[str]:
    """Rules of one joint: unit, kind, facts, limits order, home inside limits."""
    owner = f"joint {spec.name}"
    out = _check_units(owner, spec) + _check_facts(owner, spec.facts())
    low, high, home = spec.lower.value, spec.upper.value, spec.home.value
    for key in ("lower", "upper", "home"):
        if not _is_number(spec.facts()[key].value):
            out.append(f"{owner}: {key} must be a finite number")
    if _is_number(low) and _is_number(high) and low >= high:
        out.append(f"{owner}: lower {low} must be below upper {high}")
    elif all(_is_number(v) for v in (low, high, home)) and not low <= home <= high:
        out.append(f"{owner}: home {home} outside limits [{low}, {high}]")
    for key in ("max_velocity", "max_step"):
        fact = spec.facts().get(key)
        if fact is not None and fact.value is not None and not (_is_number(fact.value) and fact.value > 0):
            out.append(f"{owner}: {key} must be a positive number or unknown")
    return out


def _check_units(owner: str, spec: JointSpec) -> list[str]:
    """Unit and kind must be known and agree (revolute = rad, prismatic = m)."""
    out: list[str] = []
    if spec.unit not in UNITS:
        out.append(f"{owner}: unknown unit {spec.unit!r} (allowed: {', '.join(UNITS)})")
    if spec.kind not in KIND_UNIT:
        out.append(f"{owner}: unknown kind {spec.kind!r} (allowed: {', '.join(KIND_UNIT)})")
    elif spec.unit in UNITS and KIND_UNIT[spec.kind] != spec.unit:
        out.append(f"{owner}: kind {spec.kind} needs unit {KIND_UNIT[spec.kind]}, got {spec.unit}")
    return out


def _check_poses(profile: RobotProfile) -> list[str]:
    """Named poses may only name known joints and stay inside their limits."""
    out: list[str] = []
    known = {spec.name: spec for spec in profile.joints}
    for pose_name, pose in profile.poses.items():
        for joint_name, value in pose.items():
            spec = known.get(joint_name)
            if spec is None:
                out.append(f"pose {pose_name}: unknown joint {joint_name}")
            elif _is_number(value) and all(_is_number(v) for v in (spec.lower.value, spec.upper.value)):
                if not spec.lower.value <= value <= spec.upper.value:
                    out.append(f"pose {pose_name}: {joint_name} {value} outside limits")
            elif not _is_number(value):
                out.append(f"pose {pose_name}: {joint_name} must be a finite number")
    return out
