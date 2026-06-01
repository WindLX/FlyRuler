from abc import ABC, abstractmethod
from typing import Generic, Protocol, Type

from .basic import ManifoldIndicesPlan
from .core import MathBackend, Symbol


class ContinuousODE(Protocol, Generic[Symbol]):
    """Continuous-time vector field used by integrators.

    The compiler adapts ``CompiledModel.continuous_fn`` to this compact
    signature. The returned vector is laid out by the model's tangent plan:
    Euclidean states return ordinary derivatives, while SO3 states return
    body/right-trivialized angular velocity.
    """

    def __call__(self, t: Symbol, x: Symbol, /) -> Symbol: ...


class Integrator(ABC, Generic[Symbol]):
    """Base class for fixed-step continuous-state integrators.

    Integrators convert the tangent-space velocity returned by ``ode_fn`` into
    the next storage-space state ``x[k+1]``. For Euclidean states this is the
    familiar ODE update. For SO3 states the implementation is expected to move
    on the group and write the result back to the flat storage vector.
    """

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        dt: float,
        manifold_indices_plan: ManifoldIndicesPlan,
    ):
        """
        Args:
            backend: 数学后端
            dt: 固定时间步长
            manifold_indices_plan: 需要进行流形积分的状态索引列表。
                              Dict[ManifoldType, List[(x0, x1, dx0, dx1)]],
                              例如 {"SO3": [(0, 4, 0, 3)]}
                              表示 unit-quaternion 存储位于 x[0:4]，
                              对应角速度位于 xdot[0:3]。
        """
        self.backend = backend
        self.dt = dt
        self.manifold_indices_plan = manifold_indices_plan

    @abstractmethod
    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        """Advance one fixed-size step from ``x[k]`` to ``x[k+1]``."""
        raise NotImplementedError
