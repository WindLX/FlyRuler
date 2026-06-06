"""Integrator factory and type aliases."""

from __future__ import annotations

from typing import Any, Literal

from .methods import (
    BogackiShampineIntegrator,
    DormandPrince5Integrator,
    DormandPrince8Integrator,
    EulerIntegrator,
    HeunIntegrator,
    MidpointIntegrator,
    RK4Integrator,
    StdIntegrator,
)
from .tableau import ALIASES, get_tableau

IntegratorType = Literal[
    "euler",
    "ode1",
    "midpoint",
    "rk4",
    "ode4",
    "heun",
    "ode2",
    "bogacki_shampine",
    "ode3",
    "dormand_prince5",
    "dopri5",
    "ode5",
    "dormand_prince8",
    "dop853",
    "ode8",
]

_INTEGRATOR_MAP: dict[str, type[StdIntegrator]] = {
    "euler": EulerIntegrator,
    "midpoint": MidpointIntegrator,
    "heun": HeunIntegrator,
    "bogacki-shampine": BogackiShampineIntegrator,
    "rk4": RK4Integrator,
    "dormand-prince_5": DormandPrince5Integrator,
    "dormand-prince_8": DormandPrince8Integrator,
}


def create_integrator(
    method: IntegratorType,
    backend: type[Any],
    dt: float,
    manifold_indices_plan: dict[str, list[tuple[int, int, int, int]]],
) -> StdIntegrator | None:
    """Create a standard fixed-step integrator from a string name.

    The factory is a convenience for configuration-driven workflows.
    """
    tableau = get_tableau(method)
    if tableau is None:
        raise ValueError(f"Unknown integrator: {method}")

    key = tableau.name.lower().replace(" ", "_")
    # Map tableau name back to canonical ALIASES key
    _aliases: dict[str, str] = dict(ALIASES)
    alias_key = next((k for k, v in _aliases.items() if v == key), key)
    _cls: type[StdIntegrator] | None = _INTEGRATOR_MAP.get(alias_key)
    if _cls is None:
        _cls = _INTEGRATOR_MAP.get(key)
    if _cls is None:
        raise ValueError(f"No integrator class for tableau '{tableau.name}'")

    return _cls(backend, dt, manifold_indices_plan)  # type: ignore[call-arg]
