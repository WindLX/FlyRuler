"""Shared model mixin for CompiledModel.

Provides all build_x / get_x / build_u / get_u / ... methods and helpers
that are identical between the two model types.

Requires the class to provide:
  - ``self.plan``: PyCompiledPlan
  - ``self.backend``: type  (backend with vector/matrix/zeros/flatten/
    reshape/concatenate)
  - ``_variable_space_from_plan(kind, plan) -> VariableSpace``
"""

from __future__ import annotations

from collections.abc import Mapping

from fly_ruler_core._core import PyCompiledPlan, PySlicePlan
from fly_ruler_core.core import Symbol, SymbolGroup


class ModelMixin:
    """Shared build/get/flatten/unflatten logic for compiled models.

    This is a plain mixin class (NOT a dataclass).  It relies on the
    concrete class providing ``self.plan`` and ``self.backend``.
    """

    # Concrete class must provide these:
    plan: PyCompiledPlan
    backend: type

    # _variable_space_from_plan is provided by the subclass (CompiledModel).

    # ------------------------------------------------------------------
    # Static helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _reshape(
        backend: type,
        flat: object,
        shape: list[int],
    ) -> object:
        """Reshape flat vector back to the specified shape."""
        if len(shape) > 1 or (len(shape) == 1 and shape[0] > 1):
            return backend.reshape(flat, tuple(shape))
        return flat

    @staticmethod
    def _to_backend_value(
        backend: type,
        value: object,
    ) -> object:
        """Convert a Python value into a backend value (vector or matrix)."""
        shape = getattr(value, "shape", None)
        if shape is not None and len(shape) > 1:
            return backend.matrix(value)
        if (
            isinstance(value, list | tuple)
            and len(value) > 0
            and isinstance(value[0], list | tuple)
        ):
            return backend.matrix(value)
        return backend.vector(value)

    @staticmethod
    def _flatten_plan(
        backend: type,
        plan: PySlicePlan,
        data: object,
        defaults: Mapping[str, object] | None = None,
    ) -> object:
        """Pack a SymbolGroup into a flat vector using a SlicePlan."""
        total_size = plan.total_size
        if total_size == 0:
            return backend.zeros((0,))
        parts = []
        for _, size, _, key in plan:
            if key in data:
                parts.append(backend.flatten(data[key]))
            elif defaults is not None and key in defaults:
                parts.append(
                    backend.flatten(
                        ModelMixin._to_backend_value(backend, defaults[key])
                    )
                )
            else:
                parts.append(backend.zeros((size,)))
        if not parts:
            return backend.zeros((total_size,))
        return backend.concatenate(parts, axis=0)

    # ------------------------------------------------------------------
    # Flatten / unflatten (instance methods — use self.backend)
    # ------------------------------------------------------------------

    def _unflatten_with_plan(
        self,
        plan: PySlicePlan,
        flat: Symbol,
    ) -> SymbolGroup[Symbol]:
        """Use a slice plan to unpack flat vector, restoring original shapes."""
        result: SymbolGroup[Symbol] = SymbolGroup()
        for start, size, shape, key in plan:
            sliced = flat[start : start + size]
            result[key] = self._reshape(self.backend, sliced, shape)
        return result

    def _flatten_with_plan(
        self,
        plan: PySlicePlan,
        data: SymbolGroup[Symbol],
        defaults: Mapping[str, object] | None = None,
    ) -> object:
        """Use a slice plan to pack into flat vector."""
        return self._flatten_plan(self.backend, plan, data, defaults)

    # ------------------------------------------------------------------
    # x — continuous states
    # ------------------------------------------------------------------

    @property
    def x_keys(self) -> list[str]:
        plan = self.plan.continuous_states_plan
        return [] if plan is None else plan.keys

    def build_x(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> object:
        plan = self.plan.continuous_states_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing continuous_states_plan")
        return self._flatten_with_plan(plan, SymbolGroup(symbols, **kwargs))

    def get_x(self, x_flat: Symbol) -> SymbolGroup[Symbol]:
        plan = self.plan.continuous_states_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing continuous_states_plan")
        return self._unflatten_with_plan(plan, x_flat)

    # ------------------------------------------------------------------
    # xdot — continuous tangents
    # ------------------------------------------------------------------

    @property
    def xdot_keys(self) -> list[str]:
        plan = self.plan.continuous_tangents_plan
        return [] if plan is None else plan.keys

    def build_xdot(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> object:
        plan = self.plan.continuous_tangents_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing continuous_tangents_plan")
        return self._flatten_with_plan(plan, SymbolGroup(symbols, **kwargs))

    def get_xdot(self, xdot_flat: Symbol) -> SymbolGroup[Symbol]:
        plan = self.plan.continuous_tangents_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing continuous_tangents_plan")
        return self._unflatten_with_plan(plan, xdot_flat)

    # ------------------------------------------------------------------
    # xd — discrete states
    # ------------------------------------------------------------------

    @property
    def xd_keys(self) -> list[str]:
        plan = self.plan.discrete_states_plan
        return [] if plan is None else plan.keys

    def build_xd(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> object:
        plan = self.plan.discrete_states_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing discrete_states_plan")
        return self._flatten_with_plan(plan, SymbolGroup(symbols, **kwargs))

    def get_xd(self, xd_flat: Symbol) -> SymbolGroup[Symbol]:
        plan = self.plan.discrete_states_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing discrete_states_plan")
        return self._unflatten_with_plan(plan, xd_flat)

    # ------------------------------------------------------------------
    # u — inputs
    # ------------------------------------------------------------------

    @property
    def u_keys(self) -> list[str]:
        plan = self.plan.inputs_plan
        return [] if plan is None else plan.keys

    def build_u(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> object:
        plan = self.plan.inputs_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing inputs_plan")
        return self._flatten_with_plan(plan, SymbolGroup(symbols, **kwargs))

    def get_u(self, u_flat: Symbol) -> SymbolGroup[Symbol]:
        plan = self.plan.inputs_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing inputs_plan")
        return self._unflatten_with_plan(plan, u_flat)

    # ------------------------------------------------------------------
    # p — parameters
    # ------------------------------------------------------------------

    @property
    def p_keys(self) -> list[str]:
        plan = self.plan.parameters_plan
        return [] if plan is None else plan.keys

    def build_p(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> object:
        plan = self.plan.parameters_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing parameters_plan")
        return self._flatten_with_plan(
            plan,
            SymbolGroup(symbols, **kwargs),
            self.plan.param_defaults,
        )

    def get_p(self, p_flat: Symbol) -> SymbolGroup[Symbol]:
        plan = self.plan.parameters_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing parameters_plan")
        return self._unflatten_with_plan(plan, p_flat)

    # ------------------------------------------------------------------
    # y — outputs
    # ------------------------------------------------------------------

    @property
    def y_keys(self) -> list[str]:
        plan = self.plan.outputs_plan
        return [] if plan is None else plan.keys

    def get_y(self, y_flat: Symbol) -> SymbolGroup[Symbol]:
        plan = self.plan.outputs_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing outputs_plan")
        return self._unflatten_with_plan(plan, y_flat)

    # ------------------------------------------------------------------
    # effects
    # ------------------------------------------------------------------

    @property
    def effect_keys(self) -> list[str]:
        return list(self.plan.effect_layout.paths)

    def get_effects(self, effects_flat: Symbol) -> SymbolGroup[Symbol]:
        result: SymbolGroup[Symbol] = SymbolGroup()
        for path, start, size, shape in self.plan.effect_layout:
            sliced = effects_flat[start : start + size]
            result[path] = self._reshape(self.backend, sliced, shape)
        return result

    # ------------------------------------------------------------------
    # param defaults
    # ------------------------------------------------------------------

    @property
    def param_defaults(self) -> dict[str, object]:
        return self.plan.param_defaults
