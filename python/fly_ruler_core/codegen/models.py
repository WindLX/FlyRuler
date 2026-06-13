"""Compiled module and model containers for CodeGen output."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Generic

from fly_ruler_core._core import PyCompiledPlan, PyVariableSpacePlan
from fly_ruler_core.codegen.model_mixin import ModelMixin
from fly_ruler_core.core import Symbol
from fly_ruler_core.core.runtime.variable import VariableRef, VariableSpace

# Type alias for continuous_fn:
#   (t, x_flat, xd_flat, u_flat, p_flat, **kw) -> (xdot, xd_next, y, effects)
StepFnType = Callable[
    [Any, Any, Any, Any, Any],
    tuple[Any, Any, Any, Any],
]

# Type alias for discrete_fn:
#   (t0, x0_flat, xd0_flat, u_flat, p_flat, n_steps, **kw) -> (xs, ys, effects_list)
DiscreteFnType = Callable[..., tuple[list[Any], list[Any], list[Any]]]


@dataclass
class CompiledModule:
    """Container for code-generated functions and metadata.

    Attributes
    ----------
    source_code : str
        The complete generated Python source (for debugging / inspection).
    continuous_fn : callable
        ``(t, x_flat, xd_flat, u_flat, p_flat, **kw) -> (xdot, xd_next, y, effects)``
    discrete_fn : callable | None
        Multi-step integration function.
    constrain_fn : callable | None
        Post-integration constraint function.
    n_x : int
        Continuous state dimension.
    n_xdot : int
        Continuous tangent dimension.
    n_xd : int
        Discrete state dimension.
    n_p : int
        Parameter dimension.
    n_u : int
        Input dimension.
    n_y : int
        Output dimension.
    """

    source_code: str
    continuous_fn: StepFnType
    discrete_fn: Callable[..., object] | None = None
    constrain_fn: Callable[..., object] | None = None

    # Dimension info
    n_x: int = 0
    n_xdot: int = 0
    n_xd: int = 0
    n_p: int = 0
    n_u: int = 0
    n_y: int = 0


@dataclass
class CompiledModel(ModelMixin, Generic[Symbol]):
    """Compiled model produced by FlyRuler CodeGen.

    Generated callables (``continuous_fn``, ``discrete_fn``,
    ``constrain_fn``) use resources statically embedded by CodeGen.
    """

    module: CompiledModule
    plan: PyCompiledPlan
    backend: type

    # Extra metadata
    dt: float = 0.0
    source_path: str | None = None
    resource_data: dict[str, Any] | None = None

    # Variable spaces — built in __post_init__
    x: VariableSpace[Symbol] = field(init=False)
    xdot: VariableSpace[Symbol] = field(init=False)
    xd: VariableSpace[Symbol] = field(init=False)
    u: VariableSpace[Symbol] = field(init=False)
    p: VariableSpace[Symbol] = field(init=False)
    y: VariableSpace[Symbol] = field(init=False)

    def __post_init__(self) -> None:
        self.x = self._variable_space_from_plan("x", self.plan.x_plan)
        self.xdot = self._variable_space_from_plan("xdot", self.plan.xdot_plan)
        self.xd = self._variable_space_from_plan("xd", self.plan.xd_plan)
        self.u = self._variable_space_from_plan("u", self.plan.u_plan)
        self.p = self._variable_space_from_plan("p", self.plan.p_plan)
        self.y = self._variable_space_from_plan("y", self.plan.y_plan)

    # ------------------------------------------------------------------
    # Delegated callables (auto-inject resource_data when available)
    # ------------------------------------------------------------------

    @property
    def continuous_fn(self) -> StepFnType:
        fn = self.module.continuous_fn

        def _call(t, x_flat, xd_flat, u_flat, p_flat, **kwargs):
            kwargs.pop("resource_data", None)
            if kwargs:
                unexpected = ", ".join(sorted(kwargs))
                raise TypeError(f"Unexpected keyword argument(s): {unexpected}")
            return fn(t, x_flat, xd_flat, u_flat, p_flat)

        return _call

    @property
    def discrete_fn(self) -> DiscreteFnType:
        if self.module.discrete_fn is None:
            raise RuntimeError("Generated module has no discrete_fn")
        fn = self.module.discrete_fn

        def _call(t0, x0_flat, xd0_flat, u_flat, p_flat, n_steps, **kwargs):
            kwargs.pop("resource_data", None)
            if kwargs:
                unexpected = ", ".join(sorted(kwargs))
                raise TypeError(f"Unexpected keyword argument(s): {unexpected}")
            return fn(t0, x0_flat, xd0_flat, u_flat, p_flat, n_steps)

        return _call

    @property
    def constrain_fn(self) -> Callable[..., object]:
        if self.module.constrain_fn is None:
            raise RuntimeError("Generated module has no constrain_fn")
        fn = self.module.constrain_fn

        def _call(t, x_flat, xd_flat, u_flat, p_flat, **kwargs):
            kwargs.pop("resource_data", None)
            if kwargs:
                unexpected = ", ".join(sorted(kwargs))
                raise TypeError(f"Unexpected keyword argument(s): {unexpected}")
            return fn(t, x_flat, xd_flat, u_flat, p_flat)

        return _call

    # ------------------------------------------------------------------
    # Variable space helpers
    # ------------------------------------------------------------------

    def _variable_space_from_plan(
        self,
        kind: str,
        plan: PyVariableSpacePlan | None,
    ) -> VariableSpace[Symbol]:
        """Build a VariableSpace from a Rust-owned VariableSpacePlan."""
        if plan is None:
            raise RuntimeError(f"Compiled plan missing variable plan for '{kind}'")
        refs = [
            VariableRef(
                name=ref.name,
                path=ref.path,
                kind=ref.kind,
                dim=tuple(ref.dim),
                unit=ref.unit,
                description=ref.description,
                default_value=ref.default_value,
            )
            for ref in plan.refs
        ]

        build_fn = getattr(self, f"build_{kind}", None)
        read_fn = getattr(self, f"get_{kind}", None)

        return VariableSpace(
            kind=kind,
            refs=refs,
            build_fn=build_fn,
            read_fn=read_fn,
        )

    def dump(self) -> dict[str, object]:
        return {
            "backend": self.backend.__name__
            if hasattr(self.backend, "__name__")
            else str(self.backend),
            "dt": self.dt,
            "source_code_snippet": self.module.source_code[:500] + "..."
            if len(self.module.source_code) > 500
            else self.module.source_code,
            "n_x": self.module.n_x,
            "n_u": self.module.n_u,
            "n_y": self.module.n_y,
            "execution_order": list(self.plan.execution_order),
        }
