"""Backend implementations for flat-vector pack/unpack operations.

With the CodeGen architecture, all expression evaluation is inlined as
``np.*`` / ``ca.*`` / ``jnp.*`` calls in generated source code.  The
backend classes here are ONLY used by ``VariableView`` for 6 shape/conversion
operations when building/getting flat vectors via ``model.x.build()``,
``model.x.read()``, etc.

Each backend provides the same 6 static methods required by ``VariableView``:
  - ``vector(data)`` → 1-D flat array
  - ``matrix(data)`` → 2-D array
  - ``zeros(shape)`` → zero-filled array
  - ``flatten(x)`` → 1-D array
  - ``reshape(x, shape)`` → reshaped array
  - ``concatenate(arrays, axis=0)`` → concatenated array
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, TypeAlias, cast

import numpy as np
from numpy.typing import NDArray

NumpyArray: TypeAlias = NDArray[np.float64]

if TYPE_CHECKING:
    import casadi as ca
    import jax

    JaxArray: TypeAlias = jax.Array
    CasadiArray: TypeAlias = ca.SX | ca.DM | ca.MX
else:
    JaxArray: TypeAlias = Any
    CasadiArray: TypeAlias = Any


def _require_casadi() -> Any:
    try:
        import casadi as ca
    except ImportError as exc:
        raise ImportError(
            "Backend 'casadi' is not available. "
            "Install it with 'pip install fly-ruler-core[casadi]'."
        ) from exc
    return ca


def _require_jax() -> Any:
    try:
        import jax.numpy as jnp
    except ImportError as exc:
        raise ImportError(
            "Backend 'jax' is not available. "
            "Install it with 'pip install fly-ruler-core[jax]'."
        ) from exc
    return jnp


class NumPyRuntime:
    """NumPy implementation for flat-vector ops."""

    @staticmethod
    def vector(data: Any) -> NumpyArray:
        return np.asarray(data, dtype=float).flatten()

    @staticmethod
    def matrix(data: Any) -> NumpyArray:
        return np.asarray(data, dtype=float)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> NumpyArray:
        return np.zeros(shape)

    @staticmethod
    def flatten(x: NumpyArray) -> NumpyArray:
        return np.asarray(x).flatten()

    @staticmethod
    def reshape(x: NumpyArray, shape: tuple[int, ...]) -> NumpyArray:
        return np.reshape(x, shape)

    @staticmethod
    def concatenate(arrays: list[NumpyArray], axis: int = 0) -> NumpyArray:
        return np.concatenate(arrays, axis=axis)


class CasADiRuntime:
    """CasADi implementation for flat-vector ops."""

    @staticmethod
    def vector(data: Any) -> CasadiArray:
        ca = _require_casadi()

        return ca.vec(ca.vertcat(data))

    @staticmethod
    def matrix(data: Any) -> CasadiArray:
        ca = _require_casadi()

        return ca.DM(data)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> CasadiArray:
        ca = _require_casadi()

        # CasADi DM.zeros takes positional int args, not a tuple
        if len(shape) == 1:
            return ca.DM.zeros(shape[0])
        return ca.DM.zeros(shape[0], shape[1])

    @staticmethod
    def flatten(x: CasadiArray) -> CasadiArray:
        ca = _require_casadi()

        return ca.vec(x)

    @staticmethod
    def reshape(x: CasadiArray, shape: tuple[int, ...]) -> CasadiArray:
        ca = _require_casadi()

        # ca.reshape takes unpacked positional args
        if len(shape) == 1:
            return ca.reshape(x, shape[0], 1)
        return ca.reshape(x, shape[0], shape[1])

    @staticmethod
    def concatenate(arrays: list[CasadiArray], axis: int = 0) -> CasadiArray:
        ca = _require_casadi()

        if axis == 0:
            return ca.vertcat(*arrays)
        return ca.horzcat(*arrays)


class JAXRuntime:
    """JAX implementation for flat-vector ops."""

    @staticmethod
    def vector(data: Any) -> JaxArray:
        jnp = _require_jax()

        return cast(JaxArray, jnp.asarray(data, dtype=float).flatten())

    @staticmethod
    def matrix(data: Any) -> JaxArray:
        jnp = _require_jax()

        return cast(JaxArray, jnp.asarray(data, dtype=float))

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> JaxArray:
        jnp = _require_jax()

        return cast(JaxArray, jnp.zeros(shape))

    @staticmethod
    def flatten(x: JaxArray) -> JaxArray:
        jnp = _require_jax()

        return cast(JaxArray, jnp.asarray(x).flatten())

    @staticmethod
    def reshape(x: JaxArray, shape: tuple[int, ...]) -> JaxArray:
        jnp = _require_jax()

        return cast(JaxArray, jnp.reshape(x, shape))

    @staticmethod
    def concatenate(arrays: list[JaxArray], axis: int = 0) -> JaxArray:
        jnp = _require_jax()

        return cast(JaxArray, jnp.concatenate(arrays, axis=axis))
