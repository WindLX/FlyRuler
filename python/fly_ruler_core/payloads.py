"""Process-local ownership of large numeric declaration payloads.

Rust owns FlyRuler's structural IR, but large parameter defaults and lookup
tables are deliberately not copied into that IR.  The declaration boundary
replaces arrays larger than :data:`DEFAULT_EXTERNALIZE_THRESHOLD` with a
compact :class:`PayloadRef`; this module retains the contiguous ndarray until
the system artifact writes it once to ``assets.npz``.

The lifecycle is intentionally centralized in :class:`PayloadRegistry`::

    declaration -> externalize -> compact SystemIR
                              -> collect -> assets.npz
    artifact restore -> load -> resolve -> runtime/codegen

``PAYLOADS`` is internal process state, not a user cache.  Durable ownership
belongs to the system artifact, and a fresh process reconstructs this registry
only after the artifact store has validated the NPZ checksum.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal, TypeAlias, TypedDict, cast

import numpy as np

PayloadMode: TypeAlias = Literal["inline", "external", "metadata"]
DEFAULT_EXTERNALIZE_THRESHOLD = 1024


class PayloadRef(TypedDict):
    """JSON-safe identity and shape metadata for one external ndarray."""

    __flyruler_payload__: Literal["external_array"]
    kind: str
    path: str
    role: str
    asset_key: str
    shape: list[int]
    dtype: str
    size: int
    checksum: str


class PayloadRegistry:
    """Own ndarray payloads between declaration, codegen, and artifact restore.

    Container recursion lives here because every consumer must agree on what
    constitutes a payload reference.  The rest of core sees either ordinary
    Python values or typed refs and never reaches into the backing dictionary.
    """

    def __init__(self) -> None:
        self._arrays: dict[str, np.ndarray] = {}

    def is_ref(self, value: object) -> bool:
        return (
            isinstance(value, Mapping)
            and value.get("__flyruler_payload__") == "external_array"
        )

    def externalize(
        self,
        value: object,
        *,
        kind: str,
        path: str,
        role: str,
        threshold: int = DEFAULT_EXTERNALIZE_THRESHOLD,
    ) -> object:
        """Return an inline list or register a large contiguous numeric array."""
        if isinstance(value, str | bytes | bytearray):
            return value
        try:
            candidate = np.asarray(value)
        except (TypeError, ValueError):
            return value
        if candidate.ndim == 0 or candidate.dtype.kind not in {"b", "i", "u", "f", "c"}:
            return value
        if candidate.size <= threshold:
            return candidate.tolist()

        array = np.ascontiguousarray(candidate)
        digest = hashlib.sha256()
        digest.update(str(array.dtype).encode())
        digest.update(repr(tuple(array.shape)).encode())
        digest.update(array.tobytes())
        checksum = digest.hexdigest()
        safe_path = re.sub(r"[^a-zA-Z0-9_]+", "_", path).strip("_") or "payload"
        safe_role = re.sub(r"[^a-zA-Z0-9_]+", "_", role).strip("_") or "payload"
        asset_key = f"{safe_path}__{safe_role}__{checksum[:12]}"
        self._arrays[asset_key] = array
        return PayloadRef(
            __flyruler_payload__="external_array",
            kind=kind,
            path=path,
            role=role,
            asset_key=asset_key,
            shape=[int(item) for item in array.shape],
            dtype=str(array.dtype),
            size=int(array.size),
            checksum=checksum,
        )

    def resolve(self, value: object) -> object:
        """Replace every nested ref with its process-owned ndarray."""
        if self.is_ref(value):
            ref = cast(PayloadRef, value)
            key = ref["asset_key"]
            if key not in self._arrays:
                raise KeyError(f"Payload asset {key!r} is not registered")
            return self._arrays[key]
        if isinstance(value, Mapping):
            return {key: self.resolve(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self.resolve(item) for item in value]
        if isinstance(value, tuple):
            return tuple(self.resolve(item) for item in value)
        return value

    def collect(self, value: object) -> dict[str, np.ndarray]:
        """Collect the unique arrays referenced by an arbitrary nested value."""
        arrays: dict[str, np.ndarray] = {}
        pending = [value]
        while pending:
            item = pending.pop()
            if self.is_ref(item):
                ref = cast(PayloadRef, item)
                key = ref["asset_key"]
                if key not in self._arrays:
                    raise KeyError(f"Payload asset {key!r} is not registered")
                arrays[key] = self._arrays[key]
            elif isinstance(item, Mapping):
                pending.extend(item.values())
            elif isinstance(item, list | tuple):
                pending.extend(item)
        return arrays

    def save(self, path: str | Path, arrays: Mapping[str, np.ndarray]) -> None:
        """Write the sole durable NPZ representation of collected payloads."""
        if not arrays:
            return
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        save = cast(Callable[..., None], np.savez_compressed)
        save(target, **dict(arrays))

    def load(self, path: str | Path) -> None:
        """Register arrays from a checksum-validated system artifact."""
        with np.load(Path(path), allow_pickle=False) as archive:
            for key in archive.files:
                self._arrays[key] = np.ascontiguousarray(archive[key])

    def for_json(self, value: object, *, mode: PayloadMode = "external") -> object:
        """Convert nested refs to inline values or lightweight JSON summaries."""
        if self.is_ref(value):
            ref = cast(PayloadRef, value)
            if mode == "inline":
                return cast(np.ndarray, self.resolve(ref)).tolist()
            summary: dict[str, object] = {
                **ref,
                "summary": (
                    f"external array {ref['dtype']}{ref['shape']} "
                    f"-> assets:{ref['asset_key']}"
                ),
            }
            if mode == "metadata":
                summary.pop("asset_key")
            return summary
        if isinstance(value, Mapping):
            return {key: self.for_json(item, mode=mode) for key, item in value.items()}
        if isinstance(value, list | tuple):
            return [self.for_json(item, mode=mode) for item in value]
        return value


PAYLOADS = PayloadRegistry()
