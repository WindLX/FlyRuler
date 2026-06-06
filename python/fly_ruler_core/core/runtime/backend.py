"""Minimal backend protocol for CompiledModel flat-vector operations.

This replaces the old ~60-method ``MathBackend`` ABC.  With the CodeGen
architecture, all expression evaluation is inlined as ``np.*`` / ``ca.*`` /
``jnp.*`` calls in generated source code.  The backend class is only used
by ``ModelMixin`` for 6 shape/conversion operations when packing/unpacking
flat vectors.
"""

from __future__ import annotations

from typing import Any, Protocol, TypeVar

Symbol_co = TypeVar("Symbol_co", covariant=True)


class Backend(Protocol[Symbol_co]):
    """Minimal protocol for backend classes used by ``CompiledModel``.

    Only 6 methods are required — just the ones called by ``ModelMixin``
    when building/getting flat vectors.  All expression evaluation is
    handled by CodeGen-inlined ``np.*`` / ``ca.*`` / ``jnp.*`` calls.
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
