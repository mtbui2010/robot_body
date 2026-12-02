"""`python -m robot_body.ports show|check`: print ports of a slot, check the registry."""
import argparse
import json
import sys

from robot_body.ports.slots import DEFAULT_MODE, check_clash, ports_for, registry_problems


def _slot_from_file(path):
    """(name, slot) from a profile yaml with `name:` and `ports: {slot: n}` (pyyaml, lazy)."""
    import yaml  # lazy: only this option needs it
    # the slot is the fact value in the profile's ports section
    with open(path, encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    slot = data["ports"]["slot"]
    if isinstance(slot, dict):  # a profile fact {value, source, ref}: the slot is its value
        slot = slot.get("value")
    return data["name"], slot


def cmd_show(args):
    """Print the ports of one (slot, distro)."""
    if args.profile:  # the slot is the robot profile's own fact
        try:
            slot = _slot_from_file(args.profile)[1]
        except (KeyError, TypeError):  # no ports.slot in the file
            raise ValueError("%s has no ports.slot" % args.profile)
    elif args.slot is not None:
        slot = args.slot
    else:
        raise ValueError("give --slot or --profile")
    ports = ports_for(slot, args.distro, args.mode)  # ValueError for a bad slot, distro or sim mode
    if args.field:  # a single value, for make
        print(getattr(ports, args.field))
    elif args.json:  # sorted keys: the same input gives the same bytes
        print(json.dumps(ports._asdict(), sort_keys=True))
    else:  # one line of key=value pairs
        print(" ".join("%s=%s" % item for item in ports._asdict().items()))
    return 0


def cmd_check(args):
    """Check the formula and the given robot -> slot assignments; non-zero on any problem."""
    assignments = {}
    for item in args.assign:  # NAME=SLOT
        name, _, slot = item.partition("=")
        assignments[name] = int(slot)
    for path in args.robot_file:  # a robot's profile file
        name, slot = _slot_from_file(path)
        assignments[name] = slot
    # the formula itself and the given assignments are checked together
    problems = registry_problems() + check_clash(assignments)
    for line in problems:
        print("CLASH", line)
    return 1 if problems else 0  # a clash is a non-zero exit for make


def build_parser():
    """The argument parser."""
    parser = argparse.ArgumentParser(prog="python -m robot_body.ports")
    sub = parser.add_subparsers(dest="command", required=True)
    # show: print the ports of one (slot, distro), or a single field for make
    show = sub.add_parser("show")
    show.add_argument("--slot", type=int)
    show.add_argument("--profile", help="robot profile yaml: its ports.slot replaces --slot")
    show.add_argument("--distro", required=True)
    show.add_argument("--mode", default=DEFAULT_MODE,
                      help="sim mode: the sim API port is 8201+10s+(offset of the mode)")
    show.add_argument("--field", choices=["real", "api", "proof", "scene", "ros_domain",
                                          "proof_domain"])
    show.add_argument("--json", action="store_true")
    show.set_defaults(func=cmd_show)
    # check: the formula has no clash and the given robots use distinct slots
    check = sub.add_parser("check")
    check.add_argument("--assign", action="append", default=[], metavar="NAME=SLOT")
    check.add_argument("--robot-file", action="append", default=[])
    check.set_defaults(func=cmd_check)
    return parser


def main(argv=None):
    """Run the command; a ValueError (bad slot or distro) is a clean exit 2."""
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ValueError as err:
        print("error:", err, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
