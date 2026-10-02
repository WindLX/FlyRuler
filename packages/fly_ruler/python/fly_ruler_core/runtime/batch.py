from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from tempfile import TemporaryDirectory

import numpy as np
from numpy.typing import ArrayLike

from ..artifacts import Artifact
from ..backend_spec import Backend
from ..progress import CompilationReport
from .backend import NumpyArray, RuntimeInput
from .functions import (
    ConstrainFn,
    ContinuousResult,
    DiscreteFn,
    DiscreteResult,
    RuntimeFunctions,
    StepFn,
)
from .model import (
    ModelDescription,
    ModelInspection,
    NumericalSettings,
    StatePairInfo,
    TargetKind,
    TargetProvenance,
)
from .variable import VariableInfo

type BatchValue = ArrayLike
type BatchKey = str | VariableInfo


@dataclass(frozen=True)
class BatchVariableView:
    infos: tuple[VariableInfo, ...]
    total_size: int
    batch_size: int
    kind: str
    _defaults: NumpyArray | None = None
    _by_path: dict[str, VariableInfo] = field(init=False)
    _by_name: dict[str, VariableInfo] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_by_path", {info.path: info for info in self.infos})
        object.__setattr__(self, "_by_name", {info.name: info for info in self.infos})

    @property
    def keys(self) -> tuple[str, ...]:
        return tuple(info.path for info in self.infos)

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(info.name for info in self.infos)

    def info(self, key_or_name: str) -> VariableInfo:
        info = self._by_path.get(key_or_name)
        if info is None:
            info = self._by_name.get(key_or_name)
        if info is None:
            raise KeyError(f"unknown {self.kind} variable {key_or_name!r}")
        return info

    def __getitem__(self, key_or_name: str) -> VariableInfo:
        return self.info(key_or_name)

    def slice_for(self, key_or_name: str) -> slice:
        return self.info(key_or_name).slice

    def build(self, values: Mapping[BatchKey, BatchValue] | None = None) -> NumpyArray:
        path_values: dict[str, BatchValue] = {}
        for key, input_value in (values or {}).items():
            if isinstance(key, VariableInfo):
                info = self._by_path.get(key.path)
                if info is None:
                    raise KeyError(f"unknown {self.kind} variable path {key.path!r}")
            elif key in self._by_path:
                info = self._by_path[key]
            else:
                info = self._by_name.get(key)
                if info is None:
                    raise KeyError(f"unknown {self.kind} variable {key!r}")
            path_values[info.path] = input_value

        if not self.infos:
            return np.empty((self.batch_size, 0), dtype=np.float64)
        columns: list[NumpyArray] = []
        for info in self.infos:
            batch_value = path_values.get(info.path)
            if batch_value is None:
                if self._defaults is None:
                    array = np.zeros((self.batch_size, *info.dim), dtype=np.float64)
                else:
                    default = self._defaults[info.start : info.stop]
                    array = np.asarray(
                        np.broadcast_to(
                            default.reshape((1, *info.dim)),
                            (self.batch_size, *info.dim),
                        ),
                        dtype=np.float64,
                    )
            else:
                array = np.asarray(batch_value, dtype=np.float64)
                expected = (self.batch_size, *info.dim)
                if array.shape != expected:
                    raise ValueError(
                        f"expected {self.kind} variable {info.path!r} with shape "
                        f"{expected}, got {array.shape}"
                    )
            columns.append(array.reshape((self.batch_size, info.size)))
        return np.concatenate(columns, axis=1)

    def read(self, flat: BatchValue, *, by: str = "name") -> dict[str, NumpyArray]:
        if by not in ("name", "path"):
            raise ValueError("BatchVariableView.read(by=...) must be 'name' or 'path'.")
        array = np.asarray(flat)
        expected = (self.batch_size, self.total_size)
        if array.shape != expected:
            raise ValueError(
                f"expected flat {self.kind} batch with shape {expected}, "
                f"got {array.shape}"
            )
        result: dict[str, NumpyArray] = {}
        for info in self.infos:
            key = info.name if by == "name" else info.path
            result[key] = np.asarray(
                array[:, info.start : info.stop], dtype=np.float64
            ).reshape((self.batch_size, *info.dim))
        return result

    def default(self) -> NumpyArray:
        if self.kind != "p":
            raise TypeError("Only parameter variables provide default().")
        values = (
            np.zeros((self.total_size,), dtype=np.float64)
            if self._defaults is None
            else np.array(self._defaults, dtype=np.float64, copy=True)
        )
        return np.repeat(values.reshape((1, self.total_size)), self.batch_size, axis=0)


@dataclass(frozen=True)
class _BatchStep:
    function: StepFn[NumpyArray]
    batch_size: int
    dimensions: tuple[int, int, int, int, int, int, int]

    def __call__(
        self,
        t0: float | RuntimeInput[NumpyArray],
        x0: RuntimeInput[NumpyArray],
        xd0: RuntimeInput[NumpyArray],
        u: RuntimeInput[NumpyArray],
        p: RuntimeInput[NumpyArray],
    ) -> ContinuousResult[NumpyArray]:
        nx, nxd, nu, np_, nx_dot, ny, ne = self.dimensions
        _require_shape(t0, (), "t0")
        _require_shape(x0, (self.batch_size, nx), "x0")
        _require_shape(xd0, (self.batch_size, nxd), "xd0")
        _require_shape(u, (self.batch_size, nu), "u")
        _require_shape(p, (self.batch_size, np_), "p")
        result = self.function(t0, x0, xd0, u, p)
        _require_shape(result.xdot, (self.batch_size, nx_dot), "xdot")
        _require_shape(result.xd_next, (self.batch_size, nxd), "xd_next")
        _require_shape(result.y, (self.batch_size, ny), "y")
        _require_shape(result.effects, (self.batch_size, ne), "effects")
        return result


@dataclass(frozen=True)
class _BatchDiscrete:
    function: DiscreteFn[NumpyArray]
    batch_size: int
    dimensions: tuple[int, int, int, int, int, int, int]

    def __call__(
        self,
        t0: float | RuntimeInput[NumpyArray],
        x0: RuntimeInput[NumpyArray],
        xd0: RuntimeInput[NumpyArray],
        u: RuntimeInput[NumpyArray],
        p: RuntimeInput[NumpyArray],
    ) -> DiscreteResult[NumpyArray]:
        nx, nxd, nu, np_, _nx_dot, ny, ne = self.dimensions
        _require_shape(t0, (), "t0")
        _require_shape(x0, (self.batch_size, nx), "x0")
        _require_shape(xd0, (self.batch_size, nxd), "xd0")
        _require_shape(u, (self.batch_size, nu), "u")
        _require_shape(p, (self.batch_size, np_), "p")
        result = self.function(t0, x0, xd0, u, p)
        _require_shape(result.x_next, (self.batch_size, nx), "x_next")
        _require_shape(result.xd_next, (self.batch_size, nxd), "xd_next")
        _require_shape(result.y, (self.batch_size, ny), "y")
        _require_shape(result.effects, (self.batch_size, ne), "effects")
        return result


@dataclass(frozen=True)
class _BatchConstrain:
    function: ConstrainFn[NumpyArray]
    batch_size: int
    dimensions: tuple[int, int, int, int, int, int, int]

    def __call__(
        self,
        t0: float | RuntimeInput[NumpyArray],
        x0: RuntimeInput[NumpyArray],
        xd0: RuntimeInput[NumpyArray],
        u: RuntimeInput[NumpyArray],
        p: RuntimeInput[NumpyArray],
    ) -> NumpyArray:
        nx, nxd, nu, np_, _nx_dot, _ny, _ne = self.dimensions
        _require_shape(t0, (), "t0")
        _require_shape(x0, (self.batch_size, nx), "x0")
        _require_shape(xd0, (self.batch_size, nxd), "xd0")
        _require_shape(u, (self.batch_size, nu), "u")
        _require_shape(p, (self.batch_size, np_), "p")
        result = self.function(t0, x0, xd0, u, p)
        _require_shape(result, (self.batch_size, nx), "constrain result")
        return result


def _require_shape(value: object, expected: tuple[int, ...], label: str) -> None:
    if label == "t0":
        shared_time_scalar(value)
        return
    array = np.asarray(value)
    if array.shape != expected:
        raise ValueError(f"expected {label} with shape {expected}, got {array.shape}")


def shared_time_scalar(value: object) -> None:
    if np.asarray(value).ndim != 0:
        raise ValueError("batch runtime time t0 must be a shared scalar")


@dataclass(frozen=True)
class BatchModel:
    functions: RuntimeFunctions[NumpyArray]
    description: ModelDescription
    inspect: ModelInspection
    provenance: TargetProvenance
    settings: NumericalSettings
    backend: Backend[NumpyArray]
    batch_size: int
    artifact: Artifact | None = None
    compilation_report: CompilationReport | None = None
    _runtime_owner: TemporaryDirectory[str] | None = None
    x: BatchVariableView = field(init=False)
    xdot: BatchVariableView = field(init=False)
    xd: BatchVariableView = field(init=False)
    u: BatchVariableView = field(init=False)
    p: BatchVariableView = field(init=False)
    y: BatchVariableView = field(init=False)
    effects: BatchVariableView = field(init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.backend, Backend) or self.backend.name != "numpy":
            raise TypeError("BatchModel requires the NumPy runtime backend")
        if self.batch_size < 1:
            raise ValueError("BatchModel.batch_size must be at least 1")
        if (
            self.provenance.kind is not TargetKind.NATIVE_BATCH
            or self.provenance.batch_size != self.batch_size
        ):
            raise ValueError(
                "BatchModel requires native batch provenance with matching batch_size"
            )
        default_p = (
            np.asarray(self.functions.default_p_fn(), dtype=np.float64).reshape(-1)
            if self.functions.default_p_fn is not None
            else None
        )
        for name in ("x", "xdot", "xd", "u", "p", "y", "effects"):
            space = self.description.spaces.get(name)
            if space is None:
                raise RuntimeError(f"compiled batch model missing {name!r} space")
            view_defaults = default_p if name == "p" else None
            view = BatchVariableView(
                infos=space.infos,
                total_size=space.total_size,
                batch_size=self.batch_size,
                kind=space.kind,
                _defaults=view_defaults,
            )
            object.__setattr__(self, name, view)

    @property
    def dt(self) -> float:
        return self.settings.dt

    @property
    def state_pairs(self) -> tuple[StatePairInfo, ...]:
        return self.description.state_pairs

    @property
    def n_x(self) -> int:
        return self.x.total_size

    @property
    def n_xdot(self) -> int:
        return self.xdot.total_size

    @property
    def n_xd(self) -> int:
        return self.xd.total_size

    @property
    def n_u(self) -> int:
        return self.u.total_size

    @property
    def n_p(self) -> int:
        return self.p.total_size

    @property
    def n_y(self) -> int:
        return self.y.total_size

    @property
    def n_e(self) -> int:
        return self.effects.total_size

    @property
    def continuous_fn(self) -> StepFn[NumpyArray]:
        return _BatchStep(
            self.functions.continuous_fn,
            self.batch_size,
            (self.n_x, self.n_xd, self.n_u, self.n_p, self.n_xdot, self.n_y, self.n_e),
        )

    @property
    def discrete_fn(self) -> DiscreteFn[NumpyArray]:
        function = self.functions.discrete_fn
        if function is None:
            raise RuntimeError("Batch program has no discrete_fn")
        return _BatchDiscrete(
            function,
            self.batch_size,
            (self.n_x, self.n_xd, self.n_u, self.n_p, self.n_xdot, self.n_y, self.n_e),
        )

    @property
    def constrain_fn(self) -> ConstrainFn[NumpyArray]:
        function = self.functions.constrain_fn
        if function is None:
            raise RuntimeError("Batch program has no constrain_fn")
        return _BatchConstrain(
            function,
            self.batch_size,
            (self.n_x, self.n_xd, self.n_u, self.n_p, self.n_xdot, self.n_y, self.n_e),
        )
