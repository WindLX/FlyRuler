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
core without optional dependencies. JAX arrays returned here are immutable;
``np.asarray(jax_array)`` may be a read-only zero-copy view.
``CompiledModel.to_numpy`` is the explicit ownership boundary for callers that
need predictable writable host storage.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

import numpy as np
from numpy.typing import ArrayLike, NDArray

type NumpyArray = NDArray[np.float64]

# ``BuildValue`` is deliberately broader than a generated function input. It
# is accepted at VariableView.build() and the explicit host-transfer boundary,
# where scalar/list/tuple convenience values are converted once.
# Numerical execution stays backend-native, while ``RuntimeInput`` additionally
# acknowledges the common and well-defined case where a NumPy operating point
# is passed to a CasADi or JAX generated function.
type BuildValue[ArrayT] = ArrayT | ArrayLike
type RuntimeInput[ArrayT] = ArrayT | NumpyArray

if TYPE_CHECKING:
    import casadi as ca
    import jax

    type JaxArray = jax.Array
    type CasadiArray = ca.SX | ca.DM | ca.MX
else:
    type JaxArray = Any
    type CasadiArray = Any


class NumPyRuntime:
    """NumPy implementation for flat-vector ops."""

    @staticmethod
    def array(data: BuildValue[NumpyArray], shape: tuple[int, ...]) -> NumpyArray:
        value = np.asarray(data, dtype=np.float64)
        expected_size = int(np.prod(shape, dtype=np.int64))
        if value.size != expected_size:
            raise ValueError(
                f"expected {expected_size} values for shape {shape}, got {value.size}"
            )
        return value.reshape(shape)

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
    def slice(x: NumpyArray, start: int, stop: int) -> NumpyArray:
        return x[start:stop]

    @staticmethod
    def size(x: NumpyArray) -> int:
        return int(x.size)

    @staticmethod
    def concatenate(arrays: list[NumpyArray], axis: int = 0) -> NumpyArray:
        return np.concatenate(arrays, axis=axis)

    @staticmethod
    def to_numpy(data: BuildValue[NumpyArray], *, copy: bool = True) -> NumpyArray:
        if copy:
            return np.array(data, dtype=np.float64, order="C", copy=True)
        return np.asarray(data, dtype=np.float64, order="C")


class CasADiRuntime:
    """CasADi implementation for flat-vector ops."""

    @staticmethod
    def _require_casadi() -> Any:
        try:
            import casadi as ca
        except ImportError as exc:
            raise ImportError(
                "Backend 'casadi' is not available. "
                "Install it with 'pip install fly-ruler'."
            ) from exc
        return ca

    @staticmethod
    def array(data: BuildValue[CasadiArray], shape: tuple[int, ...]) -> CasadiArray:
        ca = CasADiRuntime._require_casadi()
        expected_size = int(np.prod(shape, dtype=np.int64))

        # CasADi symbolic matrices must not be passed through ``ca.DM``: doing
        # so either rejects SX/MX or destroys their symbolic identity.  This is
        # the one optional-library boundary where an explicit type check is
        # required.  Host values are converted to DM; native SX/DM/MX values
        # pass through unchanged.
        if isinstance(data, ca.SX | ca.DM | ca.MX):
            value = data
        else:
            value = ca.DM(np.asarray(data, dtype=np.float64))
        if int(value.numel()) != expected_size:
            raise ValueError(
                f"expected {expected_size} values for shape {shape}, "
                f"got {int(value.numel())}"
            )

        # FlyRuler's public flat ABI is row-major.  Flattening via vec(value.T)
        # and applying the inverse reshape canonicalizes row/column vectors,
        # host matrices, and symbolic matrices without changing their backend
        # type or transposing their physical layout.
        flat = ca.vec(value.T)
        return CasADiRuntime.reshape(flat, shape)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> CasadiArray:
        ca = CasADiRuntime._require_casadi()

        # CasADi DM.zeros takes positional int args, not a tuple
        if len(shape) == 1:
            return cast(CasadiArray, ca.DM.zeros(shape[0]))
        return cast(CasadiArray, ca.DM.zeros(shape[0], shape[1]))

    @staticmethod
    def flatten(x: CasadiArray) -> CasadiArray:
        ca = CasADiRuntime._require_casadi()

        # FlyRuler vectors use NumPy-compatible row-major external layout.
        # CasADi's vec is column-major, so transposing first is the exact
        # row-major flatten operation for both matrices and column vectors.
        return cast(CasadiArray, ca.vec(x.T))

    @staticmethod
    def reshape(x: CasadiArray, shape: tuple[int, ...]) -> CasadiArray:
        ca = CasADiRuntime._require_casadi()

        # ca.reshape takes unpacked positional args
        if len(shape) == 1:
            return cast(CasadiArray, ca.reshape(x, shape[0], 1))
        # Inverse of ``vec(matrix.T)``: fill a (cols, rows) CasADi matrix in
        # column-major order, then transpose into the declared FlyRuler shape.
        return cast(CasadiArray, ca.reshape(x, shape[1], shape[0]).T)

    @staticmethod
    def slice(x: CasadiArray, start: int, stop: int) -> CasadiArray:
        return x[start:stop]

    @staticmethod
    def size(x: CasadiArray) -> int:
        return int(x.numel())

    @staticmethod
    def concatenate(arrays: list[CasadiArray], axis: int = 0) -> CasadiArray:
        ca = CasADiRuntime._require_casadi()

        if axis == 0:
            return cast(CasadiArray, ca.vertcat(*arrays))
        return cast(CasadiArray, ca.horzcat(*arrays))

    @staticmethod
    def to_numpy(data: BuildValue[CasadiArray], *, copy: bool = True) -> NumpyArray:
        ca = CasADiRuntime._require_casadi()

        # SX/MX may describe a constant expression or a graph with free
        # symbols. NumPy cannot represent the latter without destroying its
        # meaning, so reject it explicitly at the host boundary.
        if isinstance(data, ca.SX | ca.MX) and not bool(data.is_constant()):
            raise TypeError(
                "cannot convert a symbolic CasADi value with free variables "
                "to a NumPy array; evaluate it first"
            )
        if isinstance(data, ca.SX | ca.MX):
            data = ca.evalf(data)
        if copy:
            return np.array(data, dtype=np.float64, order="C", copy=True)
        return np.asarray(data, dtype=np.float64, order="C")


class JAXRuntime:
    """JAX implementation for flat-vector ops."""

    @staticmethod
    def _require_jax() -> Any:
        try:
            import jax.numpy as jnp
        except ImportError as exc:
            raise ImportError(
                "Backend 'jax' is not available. "
                "Install it with 'pip install fly-ruler[jax]'."
            ) from exc
        return jnp

    @staticmethod
    def array(data: BuildValue[JaxArray], shape: tuple[int, ...]) -> JaxArray:
        jnp = JAXRuntime._require_jax()
        value = jnp.asarray(data, dtype=float)
        expected_size = int(np.prod(shape, dtype=np.int64))
        if int(value.size) != expected_size:
            raise ValueError(
                f"expected {expected_size} values for shape {shape}, "
                f"got {int(value.size)}"
            )
        return cast(JaxArray, jnp.reshape(value, shape))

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
    def slice(x: JaxArray, start: int, stop: int) -> JaxArray:
        return x[start:stop]

    @staticmethod
    def size(x: JaxArray) -> int:
        return int(x.size)

    @staticmethod
    def concatenate(arrays: list[JaxArray], axis: int = 0) -> JaxArray:
        jnp = JAXRuntime._require_jax()

        return cast(JaxArray, jnp.concatenate(arrays, axis=axis))

    @staticmethod
    def to_numpy(data: BuildValue[JaxArray], *, copy: bool = True) -> NumpyArray:
        JAXRuntime._require_jax()
        import jax

        # device_get synchronizes onto the host. Its NumPy view may still
        # alias immutable JAX storage, so copy=True performs the ownership
        # transfer promised by the public runtime API.
        host_value = jax.device_get(data)
        if copy:
            return np.array(host_value, dtype=np.float64, order="C", copy=True)
        return np.asarray(host_value, dtype=np.float64, order="C")
