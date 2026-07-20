"""Large numeric payload externalization helpers.

FlyRuler keeps Rust-owned IR JSON friendly by replacing large numeric arrays
with compact references while the real arrays stay in a Python-side registry.
Generated modules can then receive those arrays in-memory or load them from a
sidecar ``.npz`` asset file.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, Literal, TypeAlias, TypedDict, cast

import numpy as np

PayloadMode: TypeAlias = Literal["inline", "external", "metadata"]

DEFAULT_EXTERNALIZE_THRESHOLD = 1024
_MARKER_KEY = "__flyruler_payload__"
_MARKER_VALUE = "external_array"
_REGISTRY: dict[str, np.ndarray] = {}


class PayloadRef(TypedDict):
    """Compact JSON representation of a large array payload."""

    __flyruler_payload__: Literal["external_array"]
    kind: str
    path: str
    role: str
    asset_key: str
    shape: list[int]
    dtype: str
    size: int
    checksum: str


def is_payload_ref(value: object) -> bool:
    return isinstance(value, Mapping) and value.get(_MARKER_KEY) == _MARKER_VALUE


def maybe_externalize_array(
    value: Any,
    *,
    kind: str,
    path: str,
    role: str,
    threshold: int = DEFAULT_EXTERNALIZE_THRESHOLD,
) -> Any:
    """Return *value* or a compact payload ref when it is a large ndarray-like."""
    array = _as_numeric_array(value)
    if array is None:
        return value
    if array.size <= threshold:
        return array.tolist()

    array = np.asarray(array)
    digest = _checksum(array)
    asset_key = f"{_sanitize(path)}__{_sanitize(role)}__{digest[:12]}"
    _REGISTRY[asset_key] = array
    return PayloadRef(
        __flyruler_payload__="external_array",
        kind=kind,
        path=path,
        role=role,
        asset_key=asset_key,
        shape=[int(v) for v in array.shape],
        dtype=str(array.dtype),
        size=int(array.size),
        checksum=digest,
    )


def resolve_payload_refs(value: Any) -> Any:
    """Recursively replace payload refs with their registered arrays."""
    if is_payload_ref(value):
        ref = cast(PayloadRef, value)
        key = ref["asset_key"]
        if key not in _REGISTRY:
            raise KeyError(f"Payload asset {key!r} is not registered in this process")
        return _REGISTRY[key]
    if isinstance(value, Mapping):
        return {k: resolve_payload_refs(v) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve_payload_refs(v) for v in value]
    if isinstance(value, tuple):
        return tuple(resolve_payload_refs(v) for v in value)
    return value


def collect_payload_arrays(value: Any) -> dict[str, np.ndarray]:
    """Collect all registered arrays referenced by *value*."""
    refs = _collect_refs(value)
    return {ref["asset_key"]: _REGISTRY[ref["asset_key"]] for ref in refs}


def write_payload_npz(path: str | Path, arrays: Mapping[str, np.ndarray]) -> None:
    """Write sidecar payload arrays if any references are present."""
    if not arrays:
        return
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    savez_compressed = cast(Callable[..., None], np.savez_compressed)
    savez_compressed(path, **dict(arrays))


def load_payload_npz(path: str | Path) -> None:
    """Register every payload stored in an artifact sidecar."""
    with np.load(Path(path), allow_pickle=False) as archive:
        for key in archive.files:
            _REGISTRY[key] = np.asarray(archive[key])


def payload_ref_to_summary(ref: Mapping[str, object]) -> dict[str, object]:
    """Return a UI/documentation friendly summary for a payload ref."""
    return {
        _MARKER_KEY: _MARKER_VALUE,
        "kind": ref.get("kind"),
        "path": ref.get("path"),
        "role": ref.get("role"),
        "asset_key": ref.get("asset_key"),
        "shape": ref.get("shape"),
        "dtype": ref.get("dtype"),
        "size": ref.get("size"),
        "checksum": ref.get("checksum"),
        "summary": (
            f"external array {ref.get('dtype')}{ref.get('shape')} "
            f"-> assets:{ref.get('asset_key')}"
        ),
    }


def transform_payloads_for_serialization(
    value: Any,
    *,
    mode: PayloadMode = "external",
) -> Any:
    """Transform refs for JSON serialization according to *mode*."""
    if is_payload_ref(value):
        ref = cast(PayloadRef, value)
        if mode == "inline":
            return resolve_payload_refs(ref).tolist()
        summary = payload_ref_to_summary(ref)
        if mode == "metadata":
            summary = dict(summary)
            summary.pop("asset_key", None)
        return summary
    if isinstance(value, Mapping):
        return {
            k: transform_payloads_for_serialization(v, mode=mode)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [transform_payloads_for_serialization(v, mode=mode) for v in value]
    if isinstance(value, tuple):
        return [transform_payloads_for_serialization(v, mode=mode) for v in value]
    return value


def payload_expr(value: Any, *, alias: str, literal_fn: Callable[[object], str]) -> str:
    """Return generated-source expression for an inline value or payload ref."""
    if is_payload_ref(value):
        ref = cast(PayloadRef, value)
        key = ref["asset_key"]
        if alias == "ca":
            return f"{alias}.DM(_load_payload_array({key!r}))"
        return f"{alias}.asarray(_load_payload_array({key!r}))"
    return literal_fn(value)


def json_dumps(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _collect_refs(value: Any) -> list[PayloadRef]:
    if is_payload_ref(value):
        ref = cast(PayloadRef, value)
        if ref["asset_key"] not in _REGISTRY:
            raise KeyError(f"Payload asset {ref['asset_key']!r} is not registered")
        return [ref]
    refs: list[PayloadRef] = []
    if isinstance(value, Mapping):
        for item in value.values():
            refs.extend(_collect_refs(item))
    elif isinstance(value, list | tuple):
        for item in value:
            refs.extend(_collect_refs(item))
    return refs


def _as_numeric_array(value: Any) -> np.ndarray | None:
    if isinstance(value, str | bytes | bytearray):
        return None
    try:
        array = np.asarray(value)
    except (TypeError, ValueError):
        return None
    if array.dtype.kind not in {"b", "i", "u", "f", "c"}:
        return None
    if array.ndim == 0:
        return None
    return array


def _checksum(array: np.ndarray) -> str:
    normalized = np.ascontiguousarray(array)
    digest = hashlib.sha256()
    digest.update(str(normalized.dtype).encode())
    digest.update(repr(tuple(normalized.shape)).encode())
    digest.update(normalized.tobytes())
    return digest.hexdigest()


def _sanitize(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]+", "_", value).strip("_") or "payload"
