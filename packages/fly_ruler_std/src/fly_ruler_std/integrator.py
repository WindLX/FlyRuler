from abc import ABC, abstractmethod
from typing import Generic, Literal, Protocol, Type

from fly_ruler_core import ManifoldIndicesPlan, Integrator
from fly_ruler_core.core import MathBackend, Symbol
from fly_ruler_std.libs.rotation import Quaternion

IntegratorType = Literal["rk4", "midpoint", "euler"]


# 定义连续 ODE 函数签名: f(t, x) -> x_dot
class ContinuousODE(Protocol, Generic[Symbol]):
    def __call__(self, t: Symbol, x: Symbol, /) -> Symbol: ...


class StdIntegrator(Integrator[Symbol], ABC, Generic[Symbol]):
    def apply_manifold_projection(self, x_next: Symbol) -> Symbol:
        """应用流形约束（如四元数归一化）。"""
        # 如果没有流形状态，直接返回
        if not self.manifold_indices_plan:
            return x_next

        # 为了避免多次修改同一对象导致的问题，最好视为 immutable 流程
        # 但在 CasADi/JAX 中，update_at 会返回新对象
        curr_x = x_next

        for manifold, indices in self.manifold_indices_plan.items():
            match manifold:
                case "Euclidean":
                    # 欧几里得空间不需要投影
                    continue
                case "Quaternion":
                    for i in indices:
                        i = slice(i[0], i[1])

                        # 1. 提取四元数分量
                        q = self.backend.get_at(curr_x, i)

                        # 2. 归一化
                        q_normalized = Quaternion.normalize(self.backend, q)

                        # 3. 写回
                        curr_x = self.backend.update_at(curr_x, i, q_normalized)
                case _:
                    raise NotImplementedError(
                        f"Manifold projection not implemented for type: {manifold}"
                    )

        return curr_x

    @abstractmethod
    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        """计算一步积分: x[k] -> x[k+1]"""
        raise NotImplementedError


class EulerIntegrator(StdIntegrator[Symbol], Generic[Symbol]):
    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        k1 = ode_fn(t, x)
        x_next = x + k1 * self.dt
        return self.apply_manifold_projection(x_next)


class MidpointIntegrator(StdIntegrator[Symbol], Generic[Symbol]):
    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        dt = self.dt
        half_dt = dt * 0.5

        # K1
        k1 = ode_fn(t, x)

        # Midpoint
        x_mid = x + k1 * half_dt
        k2 = ode_fn(t + half_dt, x_mid)

        # Combine
        x_next = x + k2 * dt

        return self.apply_manifold_projection(x_next)


class RK4Integrator(StdIntegrator[Symbol], Generic[Symbol]):
    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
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

        return self.apply_manifold_projection(x_next)


def create_integrator(
    method: IntegratorType,
    backend: Type[MathBackend[Symbol]],
    dt: float,
    manifold_indices_plan: ManifoldIndicesPlan,
) -> StdIntegrator[Symbol]:
    if method == "rk4":
        return RK4Integrator(backend, dt, manifold_indices_plan)
    elif method == "euler":
        return EulerIntegrator(backend, dt, manifold_indices_plan)
    elif method == "midpoint":
        return MidpointIntegrator(backend, dt, manifold_indices_plan)
    else:
        raise ValueError(f"Unknown integrator: {method}")
