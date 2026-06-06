"""Concrete fixed-step integrator classes.

Each integrator is a thin wrapper around a :class:`ButcherTableau`.
The step logic is delegated to pure functions in :mod:`_rk` so the
integrator classes themselves are trivial.
"""

from __future__ import annotations

from abc import ABC
from typing import Any, TypeVar

from .base import ContinuousODE, Integrator
from .rk import rk_euclidean_step, rkmk_step
from .so3 import SO3Math
from .tableau import ButcherTableau

Symbol = TypeVar("Symbol")


class StdIntegrator(Integrator, ABC):
    """Integrator backed by a Butcher tableau.

    At construction time the step function is bound to either the
    Euclidean RK path or the RKMK path, depending on whether any
    SO3 states are present.  No runtime branching occurs inside
    ``step()``.
    """

    _tableau: ButcherTableau
    _so3: SO3Math | None = None

    def __init__(
        self,
        backend: type[Any],
        dt: float,
        manifold_indices_plan: dict[str, list[tuple[int, int, int, int]]],
        tableau: ButcherTableau,
    ):
        super().__init__(backend, dt, manifold_indices_plan)
        self._tableau = tableau
        if self._config.has_so3:
            self._so3 = SO3Math(backend)
            self._step_fn = self._rkmk_step
        else:
            self._step_fn = self._euclidean_step

    # ------------------------------------------------------------------
    # Bound step methods (dispatched at __init__ time)
    # ------------------------------------------------------------------

    def _euclidean_step(self, t: Any, x: Any, ode_fn: ContinuousODE[Any]) -> Any:
        return rk_euclidean_step(t, x, ode_fn, self._tableau, self._config)

    def _rkmk_step(self, t: Any, x: Any, ode_fn: ContinuousODE[Any]) -> Any:
        assert self._so3 is not None, "RKMK step requires SO3Math"
        return rkmk_step(
            t,
            x,
            ode_fn,
            self._tableau,
            self._config,
            self._so3,
            self.backend,
        )

    def step(self, t: Any, x: Any, ode_fn: ContinuousODE[Any]) -> Any:
        """Advance one fixed-size step."""
        return self._step_fn(t, x, ode_fn)


# =========================================================================
# Concrete integrators (thin tableau wrappers)
# =========================================================================


class EulerIntegrator(StdIntegrator):
    """First-order Euler / Lie-Euler integrator."""

    def __init__(
        self,
        backend: type[Any],
        dt: float,
        manifold_indices_plan: dict[str, list[tuple[int, int, int, int]]],
    ):
        from .tableau import EULER as _t

        super().__init__(backend, dt, manifold_indices_plan, _t)


class MidpointIntegrator(StdIntegrator):
    """Second-order explicit midpoint integrator."""

    def __init__(
        self,
        backend: type[Any],
        dt: float,
        manifold_indices_plan: dict[str, list[tuple[int, int, int, int]]],
    ):
        from .tableau import MIDPOINT as _t

        super().__init__(backend, dt, manifold_indices_plan, _t)


class HeunIntegrator(StdIntegrator):
    """Second-order Heun explicit trapezoid method."""

    def __init__(
        self,
        backend: type[Any],
        dt: float,
        manifold_indices_plan: dict[str, list[tuple[int, int, int, int]]],
    ):
        from .tableau import HEUN as _t

        super().__init__(backend, dt, manifold_indices_plan, _t)


class BogackiShampineIntegrator(StdIntegrator):
    """Third-order Bogacki-Shampine fixed-step method."""

    def __init__(
        self,
        backend: type[Any],
        dt: float,
        manifold_indices_plan: dict[str, list[tuple[int, int, int, int]]],
    ):
        from .tableau import BOGACKI_SHAMPINE as _t

        super().__init__(backend, dt, manifold_indices_plan, _t)


class RK4Integrator(StdIntegrator):
    """Classical fourth-order Runge-Kutta integrator."""

    def __init__(
        self,
        backend: type[Any],
        dt: float,
        manifold_indices_plan: dict[str, list[tuple[int, int, int, int]]],
    ):
        from .tableau import RK4 as _t

        super().__init__(backend, dt, manifold_indices_plan, _t)


class DormandPrince5Integrator(StdIntegrator):
    """Fixed-step fifth-order Dormand-Prince method."""

    def __init__(
        self,
        backend: type[Any],
        dt: float,
        manifold_indices_plan: dict[str, list[tuple[int, int, int, int]]],
    ):
        from .tableau import DORMAND_PRINCE_5 as _t

        super().__init__(backend, dt, manifold_indices_plan, _t)


class DormandPrince8Integrator(StdIntegrator):
    """Fixed-step eighth-order DOP853-style Dormand-Prince method."""

    def __init__(
        self,
        backend: type[Any],
        dt: float,
        manifold_indices_plan: dict[str, list[tuple[int, int, int, int]]],
    ):
        from .tableau import DORMAND_PRINCE_8 as _t

        super().__init__(backend, dt, manifold_indices_plan, _t)


# =========================================================================
# ODE-order aliases
# =========================================================================


class ODE1Integrator(EulerIntegrator):
    """ODE1 alias for :class:`EulerIntegrator`."""


class ODE2Integrator(HeunIntegrator):
    """ODE2 alias for :class:`HeunIntegrator`."""


class ODE3Integrator(BogackiShampineIntegrator):
    """ODE3 alias for :class:`BogackiShampineIntegrator`."""


class ODE4Integrator(RK4Integrator):
    """ODE4 alias for :class:`RK4Integrator`."""


class ODE5Integrator(DormandPrince5Integrator):
    """ODE5 alias for :class:`DormandPrince5Integrator`."""


class ODE8Integrator(DormandPrince8Integrator):
    """ODE8 alias for :class:`DormandPrince8Integrator`."""
