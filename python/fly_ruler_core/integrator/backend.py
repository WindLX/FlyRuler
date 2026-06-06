"""Integrator backend protocol.

This is separate from the ``Backend`` protocol used by ``ModelMixin``
because integrators need mathematical operations (norm, sin, cos, cross, …)
that are not part of the flat-vector pack/unpack interface.
"""

from __future__ import annotations

from typing import Any, Protocol, TypeVar

Symbol_co = TypeVar("Symbol_co", covariant=True)


class IntegratorBackend(Protocol[Symbol_co]):
    """Methods required by integrators for SO3 RKMK operations.

    Only 8 methods — exactly the set used by :class:`StdIntegrator`
    and the pure RK/RKMK step functions in :mod:`_rk`.
    """

    @staticmethod
    def vector(data: Any) -> Any: ...

    @staticmethod
    def norm(x: Any) -> Any: ...

    @staticmethod
    def sin(x: Any) -> Any: ...

    @staticmethod
    def cos(x: Any) -> Any: ...

    @staticmethod
    def cross(a: Any, b: Any) -> Any: ...

    @staticmethod
    def if_else(condition: Any, if_true: Any, if_false: Any) -> Any: ...

    @staticmethod
    def get_at(x: Any, indices: Any) -> Any: ...

    @staticmethod
    def update_at(x: Any, indices: Any, values: Any) -> Any: ...
