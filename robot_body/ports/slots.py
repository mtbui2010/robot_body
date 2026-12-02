"""Ports slot formula: one slot per robot, one offset per ROS distro. Pure functions."""
from collections import namedtuple

# all the values of one (slot, distro) pair
Ports = namedtuple("Ports", "api proof scene ros_domain proof_domain")
DISTRO_OFFSET = {"humble": 0, "jazzy": 1}  # distro -> offset d in the formula
MAX_SLOT = 9  # slot 10 would push the API port onto the proof range (8101)


def valid_slot(slot):
    """True for an int slot in 0..MAX_SLOT (bool is not accepted)."""
    return isinstance(slot, int) and not isinstance(slot, bool) and 0 <= slot <= MAX_SLOT


def ports_for(slot, distro):
    """Ports of robot `slot` on `distro`: API 8001+10s+d, proof 8101+10s+d, scene 9001+10s+d,
    ROS domain 31+20s+d, proof domain 41+20s+d."""
    if distro not in DISTRO_OFFSET:  # unknown distro: refuse, never guess
        raise ValueError("unknown distro %r (known: %s)" % (distro, sorted(DISTRO_OFFSET)))
    if not valid_slot(slot):  # keeps every range apart
        raise ValueError("slot must be an int in 0..%d, got %r" % (MAX_SLOT, slot))
    step, d = 10 * slot, DISTRO_OFFSET[distro]  # port step per slot, distro offset
    return Ports(8001 + step + d, 8101 + step + d, 9001 + step + d,
                 31 + 2 * step + d, 41 + 2 * step + d)


def check_clash(assignments):
    """Problems in {robot: slot}: a bad slot, or one slot used by two robots ([] = ok)."""
    problems = []
    owners = {}  # slot -> robots that claim it
    for robot in sorted(assignments):  # sorted: same input, same output
        slot = assignments[robot]
        if not valid_slot(slot):
            problems.append("%s: slot %r is not an int in 0..%d" % (robot, slot, MAX_SLOT))
            continue
        owners.setdefault(slot, []).append(robot)
    for slot in sorted(owners):
        if len(owners[slot]) > 1:  # two robots on one slot share every port
            problems.append("slot %d is used by %s" % (slot, ", ".join(owners[slot])))
    return problems


def registry_problems():
    """Checks the formula itself over all slots and distros: every value must be unique."""
    seen = {}  # (field, value) -> (slot, distro)
    problems = []
    for slot in range(MAX_SLOT + 1):
        for distro in sorted(DISTRO_OFFSET):
            ports = ports_for(slot, distro)
            for field in ("api", "proof", "scene"):  # TCP ports share one space
                key = ("tcp", getattr(ports, field))
                if key in seen:
                    problems.append("port %d used by %s and (%d, %s)"
                                    % (key[1], seen[key], slot, distro))
                seen[key] = (slot, distro)
            for field in ("ros_domain", "proof_domain"):  # ROS domains share one space (<= 232)
                key = ("dom", getattr(ports, field))
                if key in seen or key[1] > 232:
                    problems.append("ROS domain %d clashes or is above 232" % key[1])
                seen[key] = (slot, distro)
    return problems
