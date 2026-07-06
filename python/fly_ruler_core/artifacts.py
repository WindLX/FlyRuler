"""Shared generated-model artifacts.

This module sits between ``codegen`` and ``runtime`` so neither layer needs to
import the other for function signatures or generated module containers.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Generic, TypeAlias, TypedDict, TypeVar

ArrayT = TypeVar("ArrayT")

StepFn: TypeAlias = Callable[
    [Any, ArrayT, ArrayT, ArrayT, ArrayT],
    tuple[ArrayT, ArrayT, ArrayT, ArrayT],
]

DiscreteFn: TypeAlias = Callable[
    [Any, ArrayT, ArrayT, ArrayT, ArrayT, int],
    tuple[list[ArrayT], list[ArrayT], list[ArrayT]],
]

ConstrainFn: TypeAlias = Callable[
    [Any, ArrayT, ArrayT, ArrayT, ArrayT],
    ArrayT,
]

DefaultPFn: TypeAlias = Callable[[], ArrayT]


class ResourceSpec(TypedDict, total=False):
    """Python-side resource data carried alongside the Rust IR.

    Rust stores only ``path``, ``name`` and ``kind`` metadata.  The full
    lookup data lives here and is baked into generated code by codegen.
    """

    kind: str
    path: str
    name: str
    grid_points: list[Any]
    values: Any
    method: str
    n_out: int
    output_shape: tuple[int, ...]


ResourceMap: TypeAlias = dict[str, ResourceSpec]


@dataclass
class GeneratedModule(Generic[ArrayT]):
    """Container for code-generated functions and metadata."""

    source_code: str
    continuous_fn: StepFn[ArrayT]
    discrete_fn: DiscreteFn[ArrayT] | None = None
    constrain_fn: ConstrainFn[ArrayT] | None = None
    default_p_fn: DefaultPFn[ArrayT] | None = None

    n_x: int = 0
    n_xdot: int = 0
    n_xd: int = 0
    n_p: int = 0
    n_u: int = 0
    n_y: int = 0
