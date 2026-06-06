"""FlyRuler fixed-step integrator package.

Provides explicit Runge-Kutta integrators with optional Lie-group
(RKMK) support for SO(3) quaternion states.

Usage::

    from fly_ruler_core.integrator import RK4Integrator

    integrator = RK4Integrator(backend, dt=0.01, manifold_indices_plan=plan)
    x_next = integrator.step(t, x, ode_fn)

    # Or via factory:
    from fly_ruler_core.integrator import create_integrator
    integrator = create_integrator("rk4", backend, dt, plan)
"""

from .backend import IntegratorBackend
from .base import ContinuousODE, Integrator
from .factory import IntegratorType, create_integrator
from .methods import (
    BogackiShampineIntegrator,
    DormandPrince5Integrator,
    DormandPrince8Integrator,
    EulerIntegrator,
    HeunIntegrator,
    MidpointIntegrator,
    ODE1Integrator,
    ODE2Integrator,
    ODE3Integrator,
    ODE4Integrator,
    ODE5Integrator,
    ODE8Integrator,
    RK4Integrator,
)
from .passthrough import PassthroughIntegrator

__all__ = [
    # Base
    "ContinuousODE",
    "Integrator",
    "IntegratorBackend",
    "IntegratorType",
    # Factory
    "create_integrator",
    # Concrete integrators
    "EulerIntegrator",
    "MidpointIntegrator",
    "HeunIntegrator",
    "BogackiShampineIntegrator",
    "RK4Integrator",
    "DormandPrince5Integrator",
    "DormandPrince8Integrator",
    # ODE-order aliases
    "ODE1Integrator",
    "ODE2Integrator",
    "ODE3Integrator",
    "ODE4Integrator",
    "ODE5Integrator",
    "ODE8Integrator",
    # Test utility
    "PassthroughIntegrator",
]
