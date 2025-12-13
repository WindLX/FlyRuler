from __future__ import annotations

from typing import Type, Generic, Sequence, Protocol, Literal
from abc import abstractmethod, ABC

from ..core import Mou, MathBackend
from ..core.exceptions import DefinitionError
from ..libs.rotation import Quaternion

IntegratorType = Literal["rk4", "midpoint", "euler"]


# 定义连续 ODE 函数签名: f(t, x) -> x_dot
class ContinuousODE(Protocol[Mou]):
    def __call__(self, t: Mou, x: Mou, /) -> Mou: ...


class Integrator(ABC, Generic[Mou]):
    """
    积分器构建工厂。
    将连续时间 ODE 转换为离散时间状态更新映射。
    """

    def __init__(
        self,
        backend: Type[MathBackend[Mou]],
        dt: float,
        manifold_indices: Sequence[Mou] | None = None,
    ):
        """
        Args:
            backend: 数学后端
            dt: 固定时间步长
            manifold_indices: 需要进行流形投影(归一化)的状态索引列表。
                              List[List[int]], 例如 [[0,1,2,3], [7,8,9,10]]
                              表示有两个四元数分别位于这些索引上。
        """
        self.backend = backend
        self.dt = dt
        self.manifold_indices = manifold_indices or []

    def _apply_manifold_projection(self, x_next: Mou) -> Mou:
        """应用流形约束（如四元数归一化）。"""
        # 如果没有流形状态，直接返回
        if not self.manifold_indices:
            return x_next

        # 为了避免多次修改同一对象导致的问题，最好视为 immutable 流程
        # 但在 CasADi/JAX 中，update_at 会返回新对象
        curr_x = x_next

        for indices in self.manifold_indices:
            # 1. 提取
            # 注意: backend 需要支持 list indexing 或 slice
            # 为了通用性，我们在 Layout 阶段保证 indices 是 list[int]
            q = self.backend.get_at(curr_x, indices)

            # 2. 归一化 (q / ||q||)
            q_new = Quaternion.normalize(self.backend, q)

            # 3. 写回
            curr_x = self.backend.update_at(curr_x, indices, q_new)

        return curr_x

    @abstractmethod
    def step(self, t: Mou, x: Mou, ode_fn: ContinuousODE[Mou]) -> Mou:
        """计算一步积分: x[k] -> x[k+1]"""
        raise NotImplementedError


class EulerIntegrator(Integrator[Mou]):
    def step(self, t: Mou, x: Mou, ode_fn: ContinuousODE[Mou]) -> Mou:
        k1 = ode_fn(t, x)
        x_next = x + k1 * self.dt
        return self._apply_manifold_projection(x_next)


class MidpointIntegrator(Integrator[Mou]):
    def step(self, t: Mou, x: Mou, ode_fn: ContinuousODE[Mou]) -> Mou:
        dt = self.dt
        half_dt = dt * 0.5

        # K1
        k1 = ode_fn(t, x)

        # Midpoint
        x_mid = x + k1 * half_dt
        k2 = ode_fn(t + half_dt, x_mid)

        # Combine
        x_next = x + k2 * dt

        return self._apply_manifold_projection(x_next)


class RK4Integrator(Integrator[Mou]):
    def step(self, t: Mou, x: Mou, ode_fn: ContinuousODE[Mou]) -> Mou:
        dt = self.dt
        half_dt = dt * 0.5

        # K1
        k1 = ode_fn(t, x)

        # K2
        x_k1 = x + k1 * half_dt
        # 注意：中间步是否需要归一化？
        # 在严格的李群积分中，通常在切空间累加。
        # 这里的简单做法是：中间步不强制归一化，或者归一化。
        # 对于标准 RK4 应用于四元数，通常只在最后一步归一化即可，
        # 或者每一步都归一化以保持在流形附近。
        # 为了精度，我们在最后一步统一归一化是标准做法 (Projection Method)。
        k2 = ode_fn(t + half_dt, x_k1)

        # K3
        x_k2 = x + k2 * half_dt
        k3 = ode_fn(t + half_dt, x_k2)

        # K4
        x_k3 = x + k3 * dt
        k4 = ode_fn(t + dt, x_k3)

        # Combine
        dx = (k1 + k2 * 2.0 + k3 * 2.0 + k4) * (dt / 6.0)
        x_next = x + dx

        return self._apply_manifold_projection(x_next)


def create_integrator(
    method: IntegratorType,
    backend: Type[MathBackend[Mou]],
    dt: float,
    manifold_indices: list[Mou],
) -> Integrator:
    match method:
        case "rk4":
            return RK4Integrator(backend, dt, manifold_indices)
        case "euler":
            return EulerIntegrator(backend, dt, manifold_indices)
        case "midpoint":
            return MidpointIntegrator(backend, dt, manifold_indices)
        case _:
            raise DefinitionError(f"Unknown integrator: {method}")
