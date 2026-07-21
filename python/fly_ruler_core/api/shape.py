"""Shape and dtype helpers for the public declaration/math API."""

from __future__ import annotations

from typing import Any, TypeAlias

from .._core import PySignal, expr
from ..basic import Dimension, DType

ScalarLike = int | float | bool
ArrayLike = list[object] | tuple[object, ...]
# Public declaration values deliberately accept NumPy/JAX/CasADi arrays and
# other backend-native containers.  Those libraries do not share a useful
# static protocol beyond runtime ``shape``/``dtype`` introspection.
DeclValue: TypeAlias = Any


def normalize_dim(dim: Dimension) -> tuple[int, ...]:
    """Normalize a public FlyRuler dimension into an FFI-safe tuple."""
    if isinstance(dim, int):
        dims: tuple[int, ...] = (dim,)
    elif isinstance(dim, list | tuple):
        dims = tuple(int(item) for item in dim)
    else:
        msg = f"dimension must be an int or tuple/list of ints, got {type(dim)!r}"
        raise TypeError(msg)

    if len(dims) > 2:
        msg = "FlyRuler dimensions currently support only scalar/vector/matrix values"
        raise TypeError(msg)
    if any(item < 0 for item in dims):
        raise TypeError("dimension entries must be non-negative")
    return dims


def _infer_sequence_dim(value: list[object] | tuple[object, ...]) -> tuple[int, ...]:
    if not value:
        return (0,)

    child_dims = [infer_dim(item) for item in value]
    first = child_dims[0]
    if any(dim != first for dim in child_dims[1:]):
        raise TypeError("cannot infer dimension from ragged nested sequence")

    if first == (1,):
        return (len(value),)
    return normalize_dim((len(value), *first))


def infer_dim(value: object) -> tuple[int, ...]:
    """Infer a FlyRuler dimension from a declaration value or default."""
    if isinstance(value, PySignal):
        return normalize_dim(value.dim)

    shape = getattr(value, "shape", None)
    if shape is not None:
        dims = tuple(int(item) for item in shape)
        return normalize_dim(dims or (1,))

    if isinstance(value, list | tuple):
        return _infer_sequence_dim(value)

    return (1,)


def infer_dtype(value: object) -> DType:
    """Infer the public DType used for output declarations and constants."""
    if isinstance(value, PySignal):
        return value.dtype  # type: ignore[return-value]

    dtype = getattr(value, "dtype", None)
    dtype_kind = getattr(dtype, "kind", "")
    if dtype_kind == "b":
        return "Bool"

    if isinstance(value, bool):
        return "Bool"

    if isinstance(value, list | tuple):
        child_dtypes = [infer_dtype(item) for item in value]
        if child_dtypes and all(child_dtype == "Bool" for child_dtype in child_dtypes):
            return "Bool"

    return "Float"


def as_signal(value: DeclValue) -> PySignal:
    """Wrap Python literal values as constant PySignal expressions."""
    if isinstance(value, PySignal):
        return value
    return expr("const", value, shape=infer_dim(value), dtype=infer_dtype(value))
