"""Pass-through integrator for testing.

Returns *x* unchanged — no integration step is performed.
Useful when tests only need to inspect ``continuous_fn`` outputs
without running an actual integrator.
"""

from __future__ import annotations

from typing import Any

from .base import ContinuousODE, Integrator


class PassthroughIntegrator(Integrator):
    """Pass-through integrator — returns *x* unchanged.

    Usage in tests::

        model = Compiler(CompilerSpec(
            integrator_cls=PassthroughIntegrator, dt=0.01
        )).compile(builder, backend=backend)
    """

    def step(self, t: Any, x: Any, ode_fn: ContinuousODE[Any]) -> Any:
        """Return *x* without modification."""
        return x
