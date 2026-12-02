"""Command line: python -m robot_body.profile check FILE [--json]. Exit 0 = ok, 1 = broken."""
from __future__ import annotations

import argparse
import json
import sys

from .loader import load_profile
from .schema import ProfileError


def main(argv=None) -> int:
    """Run the command; returns the process exit code."""
    # one sub-command today: `check FILE [--json]`
    parser = argparse.ArgumentParser(prog="robot_body.profile")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="load a profile and report every broken rule")
    check.add_argument("file", help="profile yaml")
    check.add_argument("--json", action="store_true",
                       help="print the loaded profile as sorted json")
    args = parser.parse_args(argv)
    try:
        profile = load_profile(args.file)  # raises ProfileError listing all reasons
    except ProfileError as err:
        for reason in str(err).split("; "):  # one reason per line
            print(f"FAIL {args.file}: {reason}", file=sys.stderr)
        return 1  # a broken profile is a non-zero exit for make and scripts
    if args.json:  # sorted keys: the same input gives the same bytes
        print(json.dumps(profile.to_dict(), indent=2, sort_keys=True))
    else:
        print(f"ok {profile.name}: {len(profile.joints)} joints")
    return 0


if __name__ == "__main__":  # run as a module, not on import
    sys.exit(main())
