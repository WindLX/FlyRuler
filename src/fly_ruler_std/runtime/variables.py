"""Helpers for resolving CompiledModel variable spaces in runtime tools."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np


def expand_mapping(space: Any, data: Mapping[str, Any]) -> dict[str, Any]:
    """Expand top-level variable names or aliases to concrete layout paths."""
    paths = _space_paths(space)
    expanded: dict[str, Any] = {}
    for key, value in data.items():
        if key in paths:
            expanded[key] = value
            continue
        if key in space.names():
            for ref in space.refs(key):
                expanded[ref.path] = value
            continue
        expanded[key] = value
    return expanded


def expand_key_list(space: Any, keys: Sequence[str] | None) -> list[str] | None:
    """Expand an optional list of top-level names to layout paths."""
    if keys is None:
        return None

    paths = _space_paths(space)
    expanded: list[str] = []
    for key in keys:
        if key in paths:
            expanded.append(key)
        elif key in space.names():
            expanded.extend(ref.path for ref in space.refs(key))
        else:
            expanded.append(key)
    return expanded


def expand_pair_mapping(from_space: Any, to_space: Any, data: Mapping[str, str]):
    """Expand mappings such as state->output replacements."""
    expanded: dict[str, str] = {}
    for from_key, to_key in data.items():
        from_refs = _resolve_refs(from_space, from_key)
        to_refs = _resolve_refs(to_space, to_key)

        pairs: list[tuple[Any, Any]]
        if len(from_refs) == len(to_refs):
            pairs = list(zip(from_refs, to_refs, strict=True))
        elif len(from_refs) == 1:
            pairs = [(from_refs[0], to_ref) for to_ref in to_refs]
        elif len(to_refs) == 1:
            pairs = [(from_ref, to_refs[0]) for from_ref in from_refs]
        else:
            raise ValueError(
                f"Cannot expand mapping {from_key!r} -> {to_key!r}: "
                "both sides resolve to multiple variables with different lengths."
            )

        for from_ref, to_ref in pairs:
            expanded[from_ref.path] = to_ref.path

    return expanded


def semantic_names_by_path(space: Any) -> dict[str, str]:
    """Return unique user-facing names keyed by concrete path."""
    names: dict[str, str] = {}
    for row in space.table():
        paths = row["paths"]
        if len(paths) == 1:
            names[paths[0]] = row["name"]
        else:
            for path in paths:
                names[path] = f"{row['name']}:{_qualified_name(path)}"
    return names


def build_flat_from_mapping(
    space: Any,
    plan: Any,
    values: Mapping[str, Any],
) -> np.ndarray:
    """Build a flat vector from a mapping for spaces without build(), e.g. y."""
    path_values = expand_mapping(space, values)
    total = int(getattr(plan, "total_size", 0))
    if total == 0:
        total = sum(int(size) for _start, size, _shape, _key in plan)

    flat = np.zeros(total)
    for start, size, _shape, key in plan:
        if key not in path_values:
            continue
        value = np.asarray(path_values[key], dtype=float)
        values_flat = value.ravel(order="F") if value.ndim == 2 else value.ravel()
        flat[int(start) : int(start) + int(size)] = values_flat[: int(size)]
    return flat


def _space_paths(space: Any) -> set[str]:
    paths: set[str] = set()
    for row in space.table():
        paths.update(row["paths"])
    return paths


def _resolve_refs(space: Any, key: str) -> list[Any]:
    paths = _space_paths(space)
    if key in paths:
        return [_ref_for_path(space, key)]
    if key in space.names():
        return space.refs(key)
    return [space[key]]


def _ref_for_path(space: Any, path: str) -> Any:
    for name in space.names():
        for ref in space.refs(name):
            if ref.path == path:
                return ref
    raise KeyError(path)


def _qualified_name(path: str) -> str:
    owner, name = path.rsplit("::", 1)
    parts = owner.split(".")
    if parts and parts[0] == "Root":
        parts = parts[1:]
    return f"{'.'.join(parts)}.{name}" if parts else name
