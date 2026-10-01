"""Path resolution and flat-vector packing for compiled variable spaces.

Rust produces ``PyVariableSpacePlan.refs`` in canonical storage order.  This
module turns each ref into a public ``VariableInfo`` and preserves its exact
``start:size`` slice.  Build and read are therefore data movement operations,
not schema inference: paths, shapes, manifold representation, and defaults all
come from the compiled plan.

Full paths are the identity fact source.  Short names are conveniences and are
qualified with their owner when the plan contains duplicates.  Ambiguous or
unknown inputs fail before numerical execution rather than being silently
placed in the wrong slice.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, TypeVar, cast, overload

import numpy as np
from numpy.typing import NDArray

from .._core import PyVariableRefPlan, PyVariableSpacePlan
from ..backend_spec import Backend
from ..basic import ManifoldType, SO3Representation
from .backend import BuildValue

ArrayT = TypeVar("ArrayT")
NumpyDTypeT = TypeVar("NumpyDTypeT", bound=np.generic)


@dataclass(frozen=True)
class VariableInfo:
    """User-facing metadata for one compiled variable."""

    name: str
    path: str
    kind: str
    dim: tuple[int, ...]
    unit: str
    description: str
    default_value: Any | None = None
    manifold: ManifoldType | None = None
    representation: SO3Representation | None = None


@dataclass(frozen=True)
class _VariableItem:
    info: VariableInfo
    start: int
    size: int


class VariableView[ArrayT]:
    """Named, backend-aware view over one compiled flat vector space.

    ``build`` fills omitted slices from parameter defaults or zeros and packs
    in plan order.  ``read`` slices the flat result and restores declared
    matrix shapes through the backend's row-major ABI conversion.  It does not
    copy backend arrays unless the selected backend operation requires it.
    """

    def __init__(
        self,
        *,
        plan: PyVariableSpacePlan,
        backend: Backend[ArrayT],
        defaults: Mapping[str, BuildValue[ArrayT]] | None = None,
        buildable: bool = True,
        readable: bool = True,
    ):
        self.kind = plan.kind
        self.total_size = plan.total_size
        self._backend = backend
        self._defaults = defaults or {}
        self._buildable = buildable
        self._readable = readable

        self._items = self._build_items(plan.refs)
        self._by_path = {item.info.path: item for item in self._items}
        self._by_name = {item.info.name: item for item in self._items}

    @staticmethod
    def _build_items(refs: list[PyVariableRefPlan]) -> list[_VariableItem]:
        """
        Build a list of _VariableItem objects from a list of PyVariableRefPlan
        objects, ensuring that variable names are unique by qualifying duplicates
        with their owner paths.  The leading "Root." is removed from the qualified
        names if present.
        """
        raw_names = [ref.name for ref in refs]
        duplicate_names = {name for name in raw_names if raw_names.count(name) > 1}

        items: list[_VariableItem] = []
        for ref in refs:
            name = ref.name
            if name in duplicate_names:
                # qualified name is the path with the leading "Root." removed,
                # if present
                owner, name = (
                    ref.path.rsplit("::", 1) if "::" in ref.path else ("", ref.path)
                )
                parts = owner.split(".") if owner else []
                if parts and parts[0] == "Root":
                    parts = parts[1:]
                name = f"{'.'.join(parts)}.{name}" if parts else name
            info = VariableInfo(
                name=name,
                path=ref.path,
                kind=ref.kind,
                dim=tuple(ref.dim),
                unit=ref.unit,
                description=ref.description,
                default_value=ref.default_value,
                manifold=cast(ManifoldType | None, ref.manifold),
                representation=cast(SO3Representation | None, ref.representation),
            )
            items.append(_VariableItem(info=info, start=ref.start, size=ref.size))
        return items

    @property
    def keys(self) -> list[str]:
        return [item.info.path for item in self._items]

    @property
    def names(self) -> list[str]:
        return [item.info.name for item in self._items]

    @property
    def infos(self) -> list[VariableInfo]:
        return [item.info for item in self._items]

    def layout_rows(self) -> list[dict[str, Any]]:
        """Return rows with vector slice metadata for documentation."""
        return [
            {
                "name": item.info.name,
                "path": item.info.path,
                "kind": item.info.kind,
                "dim": item.info.dim,
                "unit": item.info.unit,
                "description": item.info.description,
                "default_value": item.info.default_value,
                "manifold": item.info.manifold,
                "representation": item.info.representation,
                "start": item.start,
                "stop": item.start + item.size,
                "size": item.size,
            }
            for item in self._items
        ]

    def info(self, key_or_name: str) -> VariableInfo:
        return self._resolve_one(key_or_name).info

    def resolve(self, key_or_name: str) -> list[str]:
        return [self._resolve_one(key_or_name).info.path]

    def __getitem__(self, key_or_name: str) -> VariableInfo:
        return self.info(key_or_name)

    def build(
        self,
        values: Mapping[str | VariableInfo, BuildValue[ArrayT]] | None = None,
    ) -> ArrayT:
        """
        Return a flat vector of values for all parameter variables, filling
        omitted slices from defaults or zeros.  The returned vector is in plan order.

        Args:
            values: Optional mapping of variable paths, names, or VariableInfo
                objects to values.  If a variable is not present in this mapping,
                its default value (if any) is used, or zeros if no default is defined.
        Returns:
            A flat vector of values for all parameter variables, in plan order.
        """
        if not self._buildable:
            raise TypeError(f"{self.kind} variables cannot be built into a vector.")

        values_by_path = self._normalize_values(values or {})
        if self.total_size == 0:
            return self._backend.zeros((0,))

        parts: list[ArrayT] = []
        for item in self._items:
            path = item.info.path
            if path in values_by_path:
                value = values_by_path[path]
            elif path in self._defaults:
                value = self._defaults[path]
            else:
                parts.append(self._backend.zeros((item.size,)))
                continue

            try:
                backend_value = self._backend.array(value, item.info.dim)
            except ValueError as error:
                raise ValueError(
                    f"invalid value for {self.kind} variable {path!r}: {error}"
                ) from error
            parts.append(self._backend.flatten(backend_value))

        if not parts:
            return self._backend.zeros((self.total_size,))
        return self._backend.concatenate(parts, axis=0)

    @overload
    def read(
        self,
        flat: NDArray[NumpyDTypeT],
        *,
        by: Literal["name", "path"] = "name",
    ) -> dict[str, NDArray[NumpyDTypeT]]: ...

    @overload
    def read(
        self,
        flat: ArrayT,
        *,
        by: Literal["name", "path"] = "name",
    ) -> dict[str, ArrayT]: ...

    def read(
        self,
        flat: ArrayT | NDArray[Any],
        *,
        by: Literal["name", "path"] = "name",
    ) -> dict[str, ArrayT] | dict[str, NDArray[Any]]:
        """
        Return a dict of variable slices from a flat vector,
        reshaped to their original dimensions.

        Args:
            flat: A flat vector containing variable values in plan order.
            by: Determines the keys of the returned dictionary.
                - "name": Use variable names as keys.
                - "path": Use variable paths as keys.
        Returns:
            A dictionary mapping variable names or paths to their corresponding
            reshaped values extracted from the flat vector.
        """
        if not self._readable:
            raise TypeError(f"{self.kind} variables cannot be read from a vector.")
        if by not in {"name", "path"}:
            raise ValueError("VariableView.read(by=...) must be 'name' or 'path'.")

        if isinstance(flat, np.ndarray):
            if flat.size != self.total_size:
                raise ValueError(
                    f"expected flat {self.kind} vector with {self.total_size} values, "
                    f"got {flat.size}"
                )
            host_result: dict[str, NDArray[Any]] = {}
            for item in self._items:
                host_sliced = flat[item.start : item.start + item.size]
                if len(item.info.dim) > 1:
                    host_sliced = host_sliced.reshape(item.info.dim)
                key = item.info.name if by == "name" else item.info.path
                host_result[key] = host_sliced
            return host_result

        if self._backend.size(flat) != self.total_size:
            raise ValueError(
                f"expected flat {self.kind} vector with {self.total_size} values, "
                f"got {self._backend.size(flat)}"
            )
        result: dict[str, ArrayT] = {}
        for item in self._items:
            backend_sliced = self._backend.slice(
                flat, item.start, item.start + item.size
            )

            if len(item.info.dim) > 1:
                backend_sliced = self._backend.reshape(backend_sliced, item.info.dim)

            key = item.info.name if by == "name" else item.info.path
            result[key] = backend_sliced
        return result

    def default(self) -> ArrayT:
        """Return a flat vector of default values for all parameter variables."""
        if self.kind != "p":
            raise TypeError("Only parameter variables provide default().")
        return self.build()

    def slice_for(self, key_or_name: str) -> slice:
        """
        Return the slice of the flat vector for a given variable path.

        Args:
            key_or_name: The path or name of the variable for which to return a slice.

        Returns:
            A slice object representing the start and stop indices of the variable
            in the flat vector.
        """
        item = self._resolve_one(key_or_name)
        return slice(item.start, item.start + item.size)

    def _normalize_values(
        self, values: Mapping[str | VariableInfo, BuildValue[ArrayT]]
    ) -> dict[str, BuildValue[ArrayT]]:
        """
        Normalize a mapping of variable paths, names, or VariableInfo objects to
        a mapping of variable paths to values.  Raises KeyError for unknown
        paths or names.

        Args:
            values: A mapping where keys can be variable paths, names, or VariableInfo
                objects, and values are the corresponding values to be used for building
                the flat vector.
        Returns:
            A dictionary mapping variable paths to their corresponding values.
        """
        path_values: dict[str, BuildValue[ArrayT]] = {}
        for key, value in values.items():
            if isinstance(key, VariableInfo):
                self._ensure_known_path(key.path)
                path_values[key.path] = value
                continue
            item = self._resolve_one(key)
            path_values[item.info.path] = value
        return path_values

    def _resolve_one(self, key_or_name: str) -> _VariableItem:
        """
        Resolve a variable by its path or name to its corresponding _VariableItem.

        Args:
            key_or_name: The path or name of the variable to resolve.
        Returns:
            The corresponding _VariableItem for the given path or name.
        Raises:
            KeyError: If the variable path or name is unknown.
        """
        if key_or_name in self._by_path:
            return self._by_path[key_or_name]
        if key_or_name in self._by_name:
            return self._by_name[key_or_name]
        raise KeyError(f"Unknown {self.kind} variable '{key_or_name}'.")

    def _ensure_known_path(self, path: str) -> None:
        if path not in self._by_path:
            raise KeyError(f"Unknown {self.kind} variable path '{path}'.")
