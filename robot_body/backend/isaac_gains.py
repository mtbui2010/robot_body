"""PD gains for the Isaac Lab actuators, read from the profile joints only. Pure python: no engine.

The URDF converter writes no gains, so the arm would sag. The gain table is built from the profile
facts (`gain` = stiffness; `damping` and `effort_limit` when the joint has them). A joint without a
gain gets none and a note; nothing is guessed.
"""

FIELDS = ("stiffness", "damping", "effort_limit")  # what an implicit PD actuator can take
# field -> joint fact
SOURCE_FACT = {"stiffness": "gain", "damping": "damping", "effort_limit": "effort_limit"}


def _fact_value(spec, field):
    """(value, 'source: ref') of the joint fact behind `field`, or (None, None) when the joint
    lacks it."""
    fact = getattr(spec, SOURCE_FACT[field], None)  # damping and effort_limit are optional facts
    if fact is None or fact.value is None:  # unknown stays unknown
        return None, None
    return float(fact.value), f"{fact.source}: {fact.ref}"


def gains_from_profile(profile):
    """(table, notes): {joint: {stiffness, damping, effort_limit, source}} for joints with a gain,
    plus notes."""
    table, notes = {}, []
    for spec in profile.joints:
        row = {field: _fact_value(spec, field)[0] for field in FIELDS}
        # the origin of each value that exists
        row["source"] = {f: _fact_value(spec, f)[1] for f in FIELDS if row[f] is not None}
        if row["stiffness"] is None:  # no gain: the actuator keeps the USD values
            notes.append(f"{spec.name}: no gain in the profile; left without gains (not guessed)")
            continue
        table[spec.name] = row
        missing = [f for f in ("damping", "effort_limit") if row[f] is None]
        if missing:  # a partial row is allowed, but said
            what = " and ".join(missing)
            notes.append(f"{spec.name}: no profile value for {what}; left unset (not guessed)")
    return table, notes


def actuator_groups(table, joint_names):
    """Keyword arguments of the ImplicitActuatorCfg groups: 'gains' (joints with a stiffness) and
    'no_gains' (the rest)."""
    gained = [name for name in joint_names if table.get(name, {}).get("stiffness") is not None]
    rest = [name for name in joint_names if name not in gained]
    groups = {}
    if gained:
        groups["gains"] = {"joint_names_expr": gained}
        fields = (("stiffness", "stiffness"), ("damping", "damping"),
                  ("effort_limit", "joint_effort_limit"))  # table key -> actuator keyword
        for key, field in fields:
            groups["gains"][field] = {n: table[n][key] for n in gained if table[n][key] is not None}
        # an empty dict means no source for the whole group
        for field in ("damping", "joint_effort_limit"):
            groups["gains"][field] = groups["gains"][field] or None
    if rest:
        # None = the USD value
        groups["no_gains"] = {"joint_names_expr": rest, "stiffness": None, "damping": None}
    return groups
