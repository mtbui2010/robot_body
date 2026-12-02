"""load_profile: yaml or dict in, RobotProfile out. Resolves `extends:` (child overrides per key)."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

import yaml

from .check import check_profile
from .schema import CameraSpec, Fact, JointSpec, ProfileError, RobotProfile

MERGE_BY_NAME = ("joints", "cameras")  # lists of dicts merged by their `name`, not replaced


def load_profile(source, base_dir=None, check: bool = True) -> RobotProfile:
    """Load a profile from a yaml path or a dict; `check=True` raises ProfileError with all reasons."""
    if isinstance(source, Mapping):
        folder = Path(base_dir) if base_dir is not None else Path.cwd()  # extends resolves from here
        raw = _resolve(dict(source), folder, [])
    else:
        raw = _resolve_file(Path(source), [])
    profile = _build(raw)
    if check:
        reasons = check_profile(profile)
        if reasons:
            raise ProfileError("; ".join(reasons))
    return profile


def _read_yaml(path: Path) -> dict:
    """Read one yaml file; the root must be a mapping."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as err:
        raise ProfileError(f"cannot read {path}: {err}") from err
    if not isinstance(data, dict):
        raise ProfileError(f"{path}: the root must be a mapping")
    return data


def _resolve_file(path: Path, chain: list[Path]) -> dict:
    """Read a file and resolve its parents; a path seen twice in the chain is a cycle."""
    path = path.resolve()
    if path in chain:
        names = " -> ".join(p.name for p in chain + [path])
        raise ProfileError(f"extends cycle: {names}")
    return _resolve(_read_yaml(path), path.parent, chain + [path])


def _resolve(raw: dict, folder: Path, chain: list[Path]) -> dict:
    """Merge the parent named by `extends` under this dict (the child wins per key)."""
    parent_ref = raw.get("extends")
    if not parent_ref:
        return raw
    parent = _resolve_file(folder / str(parent_ref), chain)
    return _merge(parent, raw)


def _is_fact(node: Any) -> bool:
    """A fact dict ({value, ...}) is replaced as a whole, never merged key by key."""
    return isinstance(node, dict) and "value" in node


def _merge(parent: dict, child: dict) -> dict:
    """Child overrides parent per key; dicts merge, facts and plain lists are replaced."""
    out = dict(parent)
    for key, value in child.items():
        if key in MERGE_BY_NAME and isinstance(value, list) and isinstance(parent.get(key), list):
            out[key] = _merge_named(parent[key], value)
        elif isinstance(value, dict) and isinstance(parent.get(key), dict) and not _is_fact(value):
            out[key] = _merge(parent[key], value)
        else:
            out[key] = value
    return out


def _merge_named(parent_list: list, child_list: list) -> list:
    """Merge two lists of dicts by `name`: parent order first, new names appended."""
    _reject_duplicate_names(parent_list)  # a duplicate inside one list must not vanish in the merge
    _reject_duplicate_names(child_list)
    merged = {item["name"]: item for item in parent_list if isinstance(item, dict) and "name" in item}
    for item in child_list:
        name = item.get("name") if isinstance(item, dict) else None
        merged[name] = _merge(merged[name], item) if name in merged else item
    return list(merged.values())


def _reject_duplicate_names(items: list) -> None:
    """Raise ProfileError when two entries of one list share a `name`."""
    seen: set = set()
    for item in items:
        name = item.get("name") if isinstance(item, dict) else None
        if name in seen:  # the dict merge would keep only one of them
            raise ProfileError(f"duplicate name {name!r} inside one list")
        seen.add(name)


def _strict_bool(raw: dict, key: str) -> bool:
    """A flag that loosens safety must be a real bool: the string 'false' is not False."""
    value = raw.get(key, False)
    if not isinstance(value, bool):
        raise ProfileError(f"{key} must be true or false (a yaml bool), got {value!r}")
    return value


def _fact(node: Any) -> Fact:
    """A Fact from {value, source, ref}; a bare value gets an empty source (the checker rejects it)."""
    if isinstance(node, dict) and "value" in node:
        return Fact(node["value"], str(node.get("source") or ""), str(node.get("ref") or ""))
    return Fact(node if not isinstance(node, dict) else None, "", "")


def _optional_fact(node: Any) -> Fact | None:
    """None when the key is absent, else the Fact."""
    return None if node is None else _fact(node)


def _joint(node: Any) -> JointSpec:
    """One JointSpec from its dict."""
    if not isinstance(node, dict) or "name" not in node:
        raise ProfileError(f"a joint needs a name: {node!r}")
    return JointSpec(
        name=str(node["name"]), kind=str(node.get("kind", "")), unit=str(node.get("unit", "")),
        lower=_fact(node.get("lower")), upper=_fact(node.get("upper")), home=_fact(node.get("home")),
        max_velocity=_optional_fact(node.get("max_velocity")),
        max_step=_optional_fact(node.get("max_step")), gain=_optional_fact(node.get("gain")))


def _camera(node: Any) -> CameraSpec:
    """One CameraSpec from its dict."""
    if not isinstance(node, dict) or "name" not in node:
        raise ProfileError(f"a camera needs a name: {node!r}")
    return CameraSpec(str(node["name"]), _fact(node.get("topic")), _fact(node.get("size_wh")))


def _fact_map(node: Any, label: str) -> dict[str, Fact]:
    """A {key: Fact} section (contract, ports)."""
    if node is None:
        return {}
    if not isinstance(node, dict):
        raise ProfileError(f"{label} must be a mapping")
    return {str(key): _fact(value) for key, value in node.items()}


def _capabilities(node: Any) -> frozenset[str]:
    """Capabilities as a frozenset of names; a bare string is a mistake."""
    if node is None:
        return frozenset()
    if not isinstance(node, (list, tuple, set, frozenset)):
        raise ProfileError("capabilities must be a list of names")
    return frozenset(str(item) for item in node)


def _build(raw: dict) -> RobotProfile:
    """Turn the merged dict into a RobotProfile (structure errors raise ProfileError)."""
    if not raw.get("name"):
        raise ProfileError("the profile needs a name")
    poses = raw.get("poses") or {}
    if not isinstance(poses, dict):
        raise ProfileError("poses must be a mapping")
    return RobotProfile(
        name=str(raw["name"]), extends=raw.get("extends"),
        joints=tuple(_joint(item) for item in raw.get("joints") or []),
        poses={str(key): {str(j): v for j, v in (pose or {}).items()} for key, pose in poses.items()},
        cameras=tuple(_camera(item) for item in raw.get("cameras") or []),
        contract=_fact_map(raw.get("contract"), "contract"), ports=_fact_map(raw.get("ports"), "ports"),
        capabilities=_capabilities(raw.get("capabilities")),
        allow_assumed_limits=_strict_bool(raw, "allow_assumed_limits"))
