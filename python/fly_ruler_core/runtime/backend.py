"""Backend-native packing operations used by :class:`VariableView`.

Expression evaluation does not happen here; generated modules contain their
own ``np``/``ca``/``jnp`` expressions.  Runtime backends only translate between
path-keyed values and FlyRuler's flat public ABI when users call ``build`` or
``read``::

    mapping -> backend arrays -> row-major flat vector -> generated function

NumPy and JAX already use row-major reshape semantics.  CasADi matrices are
column-major, so ``flatten`` applies ``vec(x.T)`` and ``reshape`` performs the
exact inverse.  Changing either side independently silently transposes matrix
parameters and outputs, which is why the conversion is documented at this
boundary rather than hidden in individual models.

CasADi and JAX imports remain lazy so the base NumPy installation can import
core without optional dependencies.  JAX arrays returned here are immutable;
``np.asarray(jax_array)`` may be a read-only zero-copy view.  Callers needing
writable host storage must explicitly copy it.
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
    def _require_casadi() -> Any:
        try:
            import casadi as ca
        except ImportError as exc:
            raise ImportError(
                "Backend 'casadi' is not available. "
                "Install it with 'pip install fly-ruler-core[casadi]'."
            ) from exc
        return ca

    @staticmethod
    def vector(data: Any) -> CasadiArray:
        ca = CasADiRuntime._require_casadi()

        return ca.vec(ca.vertcat(data))

    @staticmethod
    def matrix(data: Any) -> CasadiArray:
        ca = CasADiRuntime._require_casadi()

        return ca.DM(data)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> CasadiArray:
        ca = CasADiRuntime._require_casadi()

        # CasADi DM.zeros takes positional int args, not a tuple
        if len(shape) == 1:
            return ca.DM.zeros(shape[0])
        return ca.DM.zeros(shape[0], shape[1])

    @staticmethod
    def flatten(x: CasadiArray) -> CasadiArray:
        ca = CasADiRuntime._require_casadi()

        # FlyRuler vectors use NumPy-compatible row-major external layout.
        # CasADi's vec is column-major, so transposing first is the exact
        # row-major flatten operation for both matrices and column vectors.
        return ca.vec(x.T)

    @staticmethod
    def reshape(x: CasadiArray, shape: tuple[int, ...]) -> CasadiArray:
        ca = CasADiRuntime._require_casadi()

        # ca.reshape takes unpacked positional args
        if len(shape) == 1:
            return ca.reshape(x, shape[0], 1)
        # Inverse of ``vec(matrix.T)``: fill a (cols, rows) CasADi matrix in
        # column-major order, then transpose into the declared FlyRuler shape.
        return ca.reshape(x, shape[1], shape[0]).T

    @staticmethod
    def concatenate(arrays: list[CasadiArray], axis: int = 0) -> CasadiArray:
        ca = CasADiRuntime._require_casadi()

        if axis == 0:
            return ca.vertcat(*arrays)
        return ca.horzcat(*arrays)


class JAXRuntime:
    """JAX implementation for flat-vector ops."""

    @staticmethod
    def _require_jax() -> Any:
        try:
            import jax.numpy as jnp
        except ImportError as exc:
            raise ImportError(
                "Backend 'jax' is not available. "
                "Install it with 'pip install fly-ruler-core[jax]'."
            ) from exc
        return jnp

    @staticmethod
    def vector(data: Any) -> JaxArray:
        jnp = JAXRuntime._require_jax()

        return cast(JaxArray, jnp.asarray(data, dtype=float).flatten())

    @staticmethod
    def matrix(data: Any) -> JaxArray:
        jnp = JAXRuntime._require_jax()

        return cast(JaxArray, jnp.asarray(data, dtype=float))

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> JaxArray:
        jnp = JAXRuntime._require_jax()

        return cast(JaxArray, jnp.zeros(shape))

    @staticmethod
    def flatten(x: JaxArray) -> JaxArray:
        jnp = JAXRuntime._require_jax()

        return cast(JaxArray, jnp.asarray(x).flatten())

    @staticmethod
    def reshape(x: JaxArray, shape: tuple[int, ...]) -> JaxArray:
        jnp = JAXRuntime._require_jax()

        return cast(JaxArray, jnp.reshape(x, shape))

    @staticmethod
    def concatenate(arrays: list[JaxArray], axis: int = 0) -> JaxArray:
        jnp = JAXRuntime._require_jax()

        return cast(JaxArray, jnp.concatenate(arrays, axis=axis))
