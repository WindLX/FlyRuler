"""Backend implementations for flat-vector pack/unpack operations.

With the CodeGen architecture, all expression evaluation is inlined as
``np.*`` / ``ca.*`` / ``jnp.*`` calls in generated source code.  The
backend classes here are ONLY used by ``ModelMixin`` for 6 shape/conversion
operations when building/getting flat vectors via ``model.build_x()``,
``model.get_x()``, etc.

Each backend provides the same 6 static methods required by ``ModelMixin``:
  - ``vector(data)`` → 1-D flat array
  - ``matrix(data)`` → 2-D array
  - ``zeros(shape)`` → zero-filled array
  - ``flatten(x)`` → 1-D array
  - ``reshape(x, shape)`` → reshaped array
  - ``concatenate(arrays, axis=0)`` → concatenated array

See Also
--------
- ``Backend`` Protocol: type-checking interface for these methods.
- ``fly_ruler_core.codegen.model_mixin.ModelMixin``: consumer of this protocol.
"""

from __future__ import annotations

from typing import Any, Protocol, TypeVar

# ---------------------------------------------------------------------------
# Protocol — for type-checking only
# ---------------------------------------------------------------------------

Symbol_co = TypeVar("Symbol_co", covariant=True)


class Backend(Protocol[Symbol_co]):
    """Minimal protocol for backend classes used by ``CompiledModel``.

    Only 6 static methods are required — just the ones called by
    ``ModelMixin`` when building/getting flat vectors.  All expression
    evaluation is handled by CodeGen-inlined ``np.*`` / ``ca.*`` /
    ``jnp.*`` calls.
    """

    @staticmethod
    def vector(data: Any) -> Any: ...

    @staticmethod
    def matrix(data: Any) -> Any: ...

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> Any: ...

    @staticmethod
    def flatten(x: Any) -> Any: ...

    @staticmethod
    def reshape(x: Any, shape: tuple[int, ...]) -> Any: ...

    @staticmethod
    def concatenate(arrays: list[Any], axis: int = 0) -> Any: ...


# ---------------------------------------------------------------------------
# NumPy Backend
# ---------------------------------------------------------------------------


class NumPyBackend:
    """NumPy implementation of the Backend protocol for flat-vector ops.

    Use this when your generated ``continuous_fn`` / ``discrete_fn``
    operates on numpy arrays.

    Usage::

        from fly_ruler_core.core.runtime import NumPyBackend
        model = CompiledModel(module, plan, backend=NumPyBackend)
        x0 = model.build_x(plant__x=[0.0, 1.0])
    """

    @staticmethod
    def vector(data: Any) -> Any:
        import numpy as np

        return np.asarray(data, dtype=float).flatten()

    @staticmethod
    def matrix(data: Any) -> Any:
        import numpy as np

        return np.asarray(data, dtype=float)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> Any:
        import numpy as np

        return np.zeros(shape)

    @staticmethod
    def flatten(x: Any) -> Any:
        import numpy as np

        return np.asarray(x).flatten()

    @staticmethod
    def reshape(x: Any, shape: tuple[int, ...]) -> Any:
        import numpy as np

        return np.reshape(x, shape)

    @staticmethod
    def concatenate(arrays: list[Any], axis: int = 0) -> Any:
        import numpy as np

        return np.concatenate(arrays, axis=axis)


# ---------------------------------------------------------------------------
# CasADi Backend
# ---------------------------------------------------------------------------


class CasADiBackend:
    """CasADi implementation of the Backend protocol for flat-vector ops.

    Use this when your generated ``continuous_fn`` / ``discrete_fn``
    operates on CasADi symbolic expressions (``ca.SX`` / ``ca.DM``).

    Usage::

        from fly_ruler_core.core.runtime import CasADiBackend
        model = CompiledModel(module, plan, backend=CasADiBackend)
        x0 = model.build_x(plant__x=[0.0, 1.0])
    """

    @staticmethod
    def vector(data: Any) -> Any:
        import casadi as ca

        return ca.vec(ca.vertcat(data))

    @staticmethod
    def matrix(data: Any) -> Any:
        import casadi as ca

        return ca.DM(data)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> Any:
        import casadi as ca

        # CasADi DM.zeros takes positional int args, not a tuple
        if len(shape) == 1:
            return ca.DM.zeros(shape[0])
        return ca.DM.zeros(shape[0], shape[1])

    @staticmethod
    def flatten(x: Any) -> Any:
        import casadi as ca

        return ca.vec(x)

    @staticmethod
    def reshape(x: Any, shape: tuple[int, ...]) -> Any:
        import casadi as ca

        # ca.reshape takes unpacked positional args
        if len(shape) == 1:
            return ca.reshape(x, shape[0], 1)
        return ca.reshape(x, shape[0], shape[1])

    @staticmethod
    def concatenate(arrays: list[Any], axis: int = 0) -> Any:
        import casadi as ca

        if axis == 0:
            return ca.vertcat(*arrays)
        return ca.horzcat(*arrays)


# ---------------------------------------------------------------------------
# JAX Backend
# ---------------------------------------------------------------------------


class JAXBackend:
    """JAX implementation of the Backend protocol for flat-vector ops.

    Use this when your generated ``continuous_fn`` / ``discrete_fn``
    operates on JAX arrays.

    Usage::

        from fly_ruler_core.core.runtime import JAXBackend
        model = CompiledModel(module, plan, backend=JAXBackend)
        x0 = model.build_x(plant__x=[0.0, 1.0])
    """

    @staticmethod
    def vector(data: Any) -> Any:
        import jax.numpy as jnp

        return jnp.asarray(data, dtype=float).flatten()

    @staticmethod
    def matrix(data: Any) -> Any:
        import jax.numpy as jnp

        return jnp.asarray(data, dtype=float)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> Any:
        import jax.numpy as jnp

        return jnp.zeros(shape)

    @staticmethod
    def flatten(x: Any) -> Any:
        import jax.numpy as jnp

        return jnp.asarray(x).flatten()

    @staticmethod
    def reshape(x: Any, shape: tuple[int, ...]) -> Any:
        import jax.numpy as jnp

        return jnp.reshape(x, shape)

    @staticmethod
    def concatenate(arrays: list[Any], axis: int = 0) -> Any:
        import jax.numpy as jnp

        return jnp.concatenate(arrays, axis=axis)
