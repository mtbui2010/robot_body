"""Count the sourced and assumed facts of a profile file and list the assumed ones.

Run from the repo root:  python3 website/tools/profile_facts.py tests/fixtures/profiles/kcare.yaml
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root, so robot_body imports

from robot_body.profile import load_profile  # noqa: E402
from robot_body.profile.schema import Fact  # noqa: E402


def joint_facts(profile):
    """Yield (joint, key, Fact) for every fact on every joint."""
    for joint in profile.joints:
        for key, value in vars(joint).items():
            if isinstance(value, Fact):
                yield joint.name, key, value


def main(path):
    profile = load_profile(path)
    facts = list(joint_facts(profile))
    assumed = [f for f in facts if f[2].assumed]
    print(f"{profile.name}: {len(profile.joints)} joints, {len(facts)} joint facts, "
          f"{len(facts) - len(assumed)} sourced, {len(assumed)} assumed")
    for joint, key, fact in assumed:  # the guesses are always listed, with their note
        print(f"  assumed {joint}.{key} = {fact.value}  ({fact.ref[:70]})")


if __name__ == "__main__":
    main(sys.argv[1])
