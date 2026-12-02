"""Home pose and limit checks for Isaac Lab, from the profile and the URDF. Pure python: no engine.

Isaac Lab refuses an articulation whose default joint position is outside a joint limit, so the
profile home is clamped into the URDF limits (and the change is reported, never silent).
"""
import xml.etree.ElementTree as ET

TOLERANCE = 1e-6  # profile and URDF limits closer than this count as equal


def urdf_limits(urdf_path):
    """{joint: (lower, upper)} of every URDF joint with both bounds (fixed joints have none)."""
    limits = {}
    for joint in ET.parse(urdf_path).getroot().iter("joint"):
        limit = joint.find("limit")  # the <limit> child holds the bounds
        # a joint with only one bound is not usable as a pair
        if limit is not None and limit.get("lower") is not None and limit.get("upper") is not None:
            limits[joint.get("name")] = (float(limit.get("lower")), float(limit.get("upper")))
    return limits


def home_pose(profile, limits):
    """(pose, notes): the profile home of each joint, clamped into `limits` where the URDF has
    them."""
    pose, notes = {}, []
    for spec in profile.joints:
        home = float(spec.home.value)  # the profile is the source of the pose
        if spec.name in limits:  # a joint the URDF does not limit keeps its home
            low, high = limits[spec.name]
            clamped = min(max(home, low), high)
            if clamped != home:  # say it: the engine starts somewhere else than the profile home
                notes.append(f"{spec.name}: home {home} is outside the URDF limits "
                             f"[{low}, {high}], started at {clamped}")
            home = clamped
        pose[spec.name] = home
    return pose, notes


def limit_mismatches(profile, limits):
    """Lines 'joint: reason' for each profile joint whose URDF limits differ or are missing.

    Only a check: the profile limits are the ones that clip, the URDF ones never do."""
    lines = []
    for spec in profile.joints:
        if spec.name not in limits:  # the URDF has no bounds for a joint the profile limits
            lines.append(f"{spec.name}: no URDF limits to compare with")
            continue
        low, high = limits[spec.name]
        same = (abs(low - spec.lower.value) <= TOLERANCE
                and abs(high - spec.upper.value) <= TOLERANCE)
        if not same:  # both bounds must agree
            lines.append(f"{spec.name}: URDF [{low}, {high}] differs from profile "
                         f"[{spec.lower.value}, {spec.upper.value}]")
    return lines


def joint_drift(names, final_pos, home):
    """Rows {joint, home, final, abs_diff} of where each joint ended against the home pose (missing
    home = 0)."""
    rows = []
    for name, final in zip(names, final_pos):
        start = home.get(name, 0.0)  # the pose the articulation started from
        rows.append({"joint": name, "home": start, "final": final, "abs_diff": abs(final - start)})
    return rows
