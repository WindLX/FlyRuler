"""Compiled model runtime wrapper."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Generic, TypeVar

from .._core import PyCompiledPlan, PyVariableSpacePlan
from ..artifacts import ConstrainFn, DiscreteFn, GeneratedModule, StepFn
from ..backend_spec import Backend
from .variable import VariableView

ArrayT = TypeVar("ArrayT")


@dataclass
class CompiledModel(Generic[ArrayT]):
    """User-facing wrapper around a code-generated module."""

    module: GeneratedModule[ArrayT]
    plan: PyCompiledPlan
    backend: Backend[ArrayT]

    dt: float = 0.0
    source_path: str | None = None

    x: VariableView[ArrayT] = field(init=False)
    xdot: VariableView[ArrayT] = field(init=False)
    xd: VariableView[ArrayT] = field(init=False)
    u: VariableView[ArrayT] = field(init=False)
    p: VariableView[ArrayT] = field(init=False)
    y: VariableView[ArrayT] = field(init=False)
    effects: VariableView[ArrayT] = field(init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.backend, Backend):
            raise TypeError(
                "CompiledModel.backend must be a Backend instance "
                "such as fr.backends.numpy, fr.backends.casadi, or fr.backends.jax."
            )
        self.x = self._view(self.plan.x_plan)
        self.xdot = self._view(self.plan.xdot_plan)
        self.xd = self._view(self.plan.xd_plan)
        self.u = self._view(self.plan.u_plan)
        self.p = self._view(self.plan.p_plan, defaults=self.plan.param_defaults)
        self.y = self._view(self.plan.y_plan, buildable=False)
        self.effects = self._view(self.plan.effect_plan, buildable=False)

    @property
    def continuous_fn(self) -> StepFn[ArrayT]:
        return self.module.continuous_fn

    @property
    def discrete_fn(self) -> DiscreteFn[ArrayT]:
        if self.module.discrete_fn is None:
            raise RuntimeError("Generated module has no discrete_fn")
        return self.module.discrete_fn

    @property
    def constrain_fn(self) -> ConstrainFn[ArrayT]:
        if self.module.constrain_fn is None:
            raise RuntimeError("Generated module has no constrain_fn")
        return self.module.constrain_fn

    @property
    def source_code(self) -> str:
        return self.module.source_code

    @property
    def n_x(self) -> int:
        return self.module.n_x

    @property
    def n_xdot(self) -> int:
        return self.module.n_xdot

    @property
    def n_xd(self) -> int:
        return self.module.n_xd

    @property
    def n_p(self) -> int:
        return self.module.n_p

    @property
    def n_u(self) -> int:
        return self.module.n_u

    @property
    def n_y(self) -> int:
        return self.module.n_y

    @property
    def source_path_str(self) -> str | None:
        return self.source_path

    @property
    def param_defaults(self) -> dict[str, object]:
        return self.plan.param_defaults

    def _view(
        self,
        plan: PyVariableSpacePlan | None,
        *,
        defaults: dict[str, object] | None = None,
        buildable: bool = True,
    ) -> VariableView[ArrayT]:
        if plan is None:
            raise RuntimeError("Compiled plan missing variable-space plan")
        return VariableView(
            plan=plan,
            backend=self.backend,
            defaults=defaults,
            buildable=buildable,
            readable=True,
        )

    def dump(self) -> dict[str, object]:
        snippet = (
            self.source_code[:500] + "..."
            if len(self.source_code) > 500
            else self.source_code
        )
        return {
            "backend": self.backend.name,
            "dt": self.dt,
            "source_code_snippet": snippet,
            "n_x": self.n_x,
            "n_u": self.n_u,
            "n_y": self.n_y,
            "execution_order": list(self.plan.execution_order),
        }
