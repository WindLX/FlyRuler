"""Fixed-step integrators for FlyRuler continuous states.

The compiler gives each integrator a flat storage vector ``x`` and a compact
vector field ``ode_fn(t, x)``. The vector field returns values in the model's
tangent layout: Euclidean states use ordinary derivatives, while SO3 states
return 3D body/right-trivialized angular velocity even though the state is
stored as a 4D unit quaternion.

For pure Euclidean models these classes are standard explicit Runge-Kutta
methods. If an SO3 state is present, the same Butcher tableau is lifted with a
Runge-Kutta-Munthe-Kaas style update so attitude stays on the Lie group by
construction.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Protocol, Type, TypeVar, runtime_checkable

Symbol = TypeVar("Symbol")


@runtime_checkable
class ContinuousODE(Protocol[Symbol]):
    """Continuous vector field consumed by the integrator.

    ``x`` is the full flat storage vector. The return value is the full flat
    tangent vector. For ``manifold="SO3"``, the tangent slice is angular
    velocity, not a quaternion derivative.
    """

    def __call__(self, t: Symbol, x: Symbol, /) -> Symbol: ...


class Integrator(ABC):
    """Base class for fixed-step continuous-state integrators.

    Integrators convert the tangent-space velocity returned by ``ode_fn`` into
    the next storage-space state ``x[k+1]``. For Euclidean states this is the
    familiar ODE update. For SO3 states the implementation is expected to move
    on the group and write the result back to the flat storage vector.
    """

    def __init__(
        self,
        backend: Type[Any],
        dt: float,
        manifold_indices_plan: dict[str, list[tuple[int, int, int, int]]],
    ):
        """Initialise the integrator.

        Parameters
        ----------
        backend:
            Backend class (NumPy/CasADi/JAX) providing ``IntegratorBackend``
            methods (vector, norm, sin, cos, cross, if_else, get_at, update_at).
        dt:
            Fixed step size.
        manifold_indices_plan:
            Manifold index plan from the Rust compiler:
            ``{"Euclidean": [(x0, x1, dx0, dx1), …], "SO3": […]}``.
        """
        from .config import make_config

        self.backend = backend
        self.dt = dt
        self.manifold_indices_plan = manifold_indices_plan
        self._config = make_config(dt, manifold_indices_plan)
        self._so3: Any = None

    @abstractmethod
    def step(self, t: Any, x: Any, ode_fn: ContinuousODE[Any]) -> Any:
        """Advance one fixed-size step from ``x[k]`` to ``x[k+1]``."""
        raise NotImplementedError
