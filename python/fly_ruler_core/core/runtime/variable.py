from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Generic, Iterable, Mapping

from fly_ruler_core.core.runtime.types import Symbol


@dataclass(frozen=True)
class VariableRef:
    """User-facing reference to a compiled model variable."""

    name: str
    path: str
    kind: str
    dim: tuple[int, ...]
    unit: str
    description: str
    default_value: Any | None = None
    port: Any | None = None  # port objects are no longer carried by core


class VariableSpace(Generic[Symbol]):
    """Top-level namespace for compiled variables such as model.u or model.y."""

    def __init__(
        self,
        *,
        kind: str,
        refs: Iterable[VariableRef],
        build_fn: Callable[[dict[str, Symbol]], Symbol] | None = None,
        read_fn: Callable[[Symbol], Mapping[str, Symbol]] | None = None,
    ):
        self._kind = kind
        self._refs_by_name: dict[str, list[VariableRef]] = {}
        self._refs_by_path: dict[str, VariableRef] = {}
        self._build_fn = build_fn
        self._read_fn = read_fn

        for ref in refs:
            self._refs_by_name.setdefault(ref.name, []).append(ref)
            self._refs_by_path[ref.path] = ref

    @property
    def kind(self) -> str:
        return self._kind

    def names(self) -> list[str]:
        return list(self._refs_by_name.keys())

    def refs(self, name: str) -> list[VariableRef]:
        try:
            return list(self._refs_by_name[name])
        except KeyError as exc:
            raise KeyError(f"Unknown {self._kind} variable '{name}'.") from exc

    def table(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for name, refs in self._refs_by_name.items():
            first = refs[0]
            rows.append(
                {
                    "name": name,
                    "kind": self._kind,
                    "dim": first.dim,
                    "unit": first.unit,
                    "description": first.description,
                    "default_value": first.default_value,
                    "paths": [ref.path for ref in refs],
                }
            )
        return rows

    def __getitem__(self, name: str) -> VariableRef:
        refs = self.refs(name)
        if len(refs) != 1:
            raise KeyError(
                f"{self._kind} variable '{name}' maps to multiple paths; "
                "use refs(name) to inspect the grouped variables."
            )
        return refs[0]

    def build(self, values: Mapping[str | VariableRef, Symbol] | None = None) -> Symbol:
        if self._build_fn is None:
            raise TypeError(f"{self._kind} variables cannot be built into a vector.")

        values = values or {}
        path_values: dict[str, Symbol] = {}
        for key, value in values.items():
            if isinstance(key, VariableRef):
                path_values[key.path] = value
                continue

            if key in self._refs_by_path:
                path_values[key] = value
                continue

            for ref in self.refs(key):
                path_values[ref.path] = value

        return self._build_fn(path_values)

    def read(self, flat: Symbol) -> dict[str, Symbol]:
        if self._read_fn is None:
            raise TypeError(f"{self._kind} variables cannot be read from a vector.")

        path_values = self._read_fn(flat)
        result: dict[str, Symbol] = {}
        for name, refs in self._refs_by_name.items():
            if len(refs) == 1:
                result[name] = path_values[refs[0].path]
            else:
                result[name] = {ref.path: path_values[ref.path] for ref in refs}  # type: ignore[assignment]
        return result
