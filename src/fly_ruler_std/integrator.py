from abc import ABC, abstractmethod
from typing import Generic, Literal, Protocol, Type

from fly_ruler_core import Integrator, ManifoldIndicesPlan, MathBackend, Symbol

from fly_ruler_std.libs.rotation import Quaternion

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
                    for idx in indices:
                        slc = slice(idx[0], idx[1])

                        # 1. 提取四元数分量
                        q = self.backend.get_at(curr_x, slc)

                        # 2. 归一化
                        q_normalized = Quaternion.normalize(self.backend, q)

                        # 3. 写回
                        curr_x = self.backend.update_at(curr_x, slc, q_normalized)
                case _:
                    raise NotImplementedError(
                        f"Manifold projection not implemented for type: {manifold}"
                    )

        return curr_x

    @abstractmethod
    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        """计算一步积分: x[k] -> x[k+1]"""
        raise NotImplementedError

    def _explicit_rk_step(
        self,
        t: Symbol,
        x: Symbol,
        ode_fn: ContinuousODE[Symbol],
        c: tuple[float, ...],
        a: tuple[tuple[float, ...], ...],
        b: tuple[float, ...],
    ) -> Symbol:
        dt = self.dt
        stages: list[Symbol] = []

        for i, c_i in enumerate(c):
            x_stage = x
            for j, a_ij in enumerate(a[i]):
                if a_ij != 0.0:
                    x_stage = x_stage + stages[j] * (dt * a_ij)
            stages.append(ode_fn(t + dt * c_i, x_stage))

        x_next = x
        for b_i, k_i in zip(b, stages, strict=False):
            if b_i != 0.0:
                x_next = x_next + k_i * (dt * b_i)

        return self.apply_manifold_projection(x_next)


class EulerIntegrator(StdIntegrator[Symbol], Generic[Symbol]):
    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        k1 = ode_fn(t, x)
        x_next = x + k1 * self.dt
        return self.apply_manifold_projection(x_next)


class ODE1Integrator(EulerIntegrator[Symbol], Generic[Symbol]):
    """Alias for :class:`EulerIntegrator`."""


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


class HeunIntegrator(StdIntegrator[Symbol], Generic[Symbol]):
    """Fixed-step second-order Heun explicit trapezoid method."""

    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        return self._explicit_rk_step(
            t,
            x,
            ode_fn,
            c=(0.0, 1.0),
            a=((), (1.0,)),
            b=(0.5, 0.5),
        )


class ODE2Integrator(HeunIntegrator[Symbol], Generic[Symbol]):
    """Alias for :class:`HeunIntegrator`."""


class BogackiShampineIntegrator(StdIntegrator[Symbol], Generic[Symbol]):
    """Fixed-step third-order Bogacki-Shampine method."""

    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        return self._explicit_rk_step(
            t,
            x,
            ode_fn,
            c=(0.0, 0.5, 0.75, 1.0),
            a=(
                (),
                (0.5,),
                (0.0, 0.75),
                (2.0 / 9.0, 1.0 / 3.0, 4.0 / 9.0),
            ),
            b=(2.0 / 9.0, 1.0 / 3.0, 4.0 / 9.0, 0.0),
        )


class ODE3Integrator(BogackiShampineIntegrator[Symbol], Generic[Symbol]):
    """Alias for :class:`BogackiShampineIntegrator`."""


class RK4Integrator(StdIntegrator[Symbol], Generic[Symbol]):
    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        dt = self.dt
        half_dt = dt * 0.5

        # K1
        k1 = ode_fn(t, x)

        # K2
        x_k1 = x + k1 * half_dt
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


class ODE4Integrator(RK4Integrator[Symbol], Generic[Symbol]):
    """Alias for :class:`RK4Integrator`."""


class DormandPrince5Integrator(StdIntegrator[Symbol], Generic[Symbol]):
    """Fixed-step fifth-order Dormand-Prince method."""

    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        return self._explicit_rk_step(
            t,
            x,
            ode_fn,
            c=(0.0, 1.0 / 5.0, 3.0 / 10.0, 4.0 / 5.0, 8.0 / 9.0, 1.0, 1.0),
            a=(
                (),
                (1.0 / 5.0,),
                (3.0 / 40.0, 9.0 / 40.0),
                (44.0 / 45.0, -56.0 / 15.0, 32.0 / 9.0),
                (
                    19372.0 / 6561.0,
                    -25360.0 / 2187.0,
                    64448.0 / 6561.0,
                    -212.0 / 729.0,
                ),
                (
                    9017.0 / 3168.0,
                    -355.0 / 33.0,
                    46732.0 / 5247.0,
                    49.0 / 176.0,
                    -5103.0 / 18656.0,
                ),
                (
                    35.0 / 384.0,
                    0.0,
                    500.0 / 1113.0,
                    125.0 / 192.0,
                    -2187.0 / 6784.0,
                    11.0 / 84.0,
                ),
            ),
            b=(
                35.0 / 384.0,
                0.0,
                500.0 / 1113.0,
                125.0 / 192.0,
                -2187.0 / 6784.0,
                11.0 / 84.0,
                0.0,
            ),
        )


class ODE5Integrator(DormandPrince5Integrator[Symbol], Generic[Symbol]):
    """Alias for :class:`DormandPrince5Integrator`."""


class DormandPrince8Integrator(StdIntegrator[Symbol], Generic[Symbol]):
    """Fixed-step eighth-order DOP853 Dormand-Prince method."""

    _C = (
        0.0,
        0.05260015195876773,
        0.0789002279381516,
        0.1183503419072274,
        0.2816496580927726,
        1.0 / 3.0,
        0.25,
        0.3076923076923077,
        0.6512820512820513,
        0.6,
        0.8571428571428571,
        1.0,
    )
    _A = (
        (),
        (0.05260015195876773,),
        (0.0197250569845379, 0.0591751709536137),
        (0.02958758547680685, 0.0, 0.08876275643042054),
        (0.2413651341592667, 0.0, -0.8845494793282861, 0.924834003261792),
        (1.0 / 27.0, 0.0, 0.0, 0.17082860872947386, 0.12546768756682242),
        (0.037109375, 0.0, 0.0, 0.17025221101954405, 0.06021653898045596, -0.017578125),
        (
            0.03709200011850479,
            0.0,
            0.0,
            0.17038392571223998,
            0.10726203044637328,
            -0.015319437748624402,
            0.008273789163814023,
        ),
        (
            0.6241109587160757,
            0.0,
            0.0,
            -3.3608926294469414,
            -0.868219346841726,
            27.59209969944671,
            20.154067550477894,
            -43.48988418106996,
        ),
        (
            0.47766253643826434,
            0.0,
            0.0,
            -2.4881146199716677,
            -0.590290826836843,
            21.230051448181193,
            15.279233632882423,
            -33.28821096898486,
            -0.020331201708508627,
        ),
        (
            -0.9371424300859873,
            0.0,
            0.0,
            5.186372428844064,
            1.0914373489967295,
            -8.149787010746927,
            -18.52006565999696,
            22.739487099350505,
            2.4936055526796523,
            -3.0467644718982196,
        ),
        (
            2.273310147516538,
            0.0,
            0.0,
            -10.53449546673725,
            -2.0008720582248625,
            -17.9589318631188,
            27.94888452941996,
            -2.8589982771350235,
            -8.87285693353063,
            12.360567175794303,
            0.6433927460157636,
        ),
    )
    _B = (
        0.054293734116568765,
        0.0,
        0.0,
        0.0,
        0.0,
        4.450312892752409,
        1.8915178993145003,
        -5.801203960010585,
        0.3111643669578199,
        -0.1521609496625161,
        0.20136540080403034,
        0.04471061572777259,
    )

    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        return self._explicit_rk_step(t, x, ode_fn, c=self._C, a=self._A, b=self._B)


class ODE8Integrator(DormandPrince8Integrator[Symbol], Generic[Symbol]):
    """Alias for :class:`DormandPrince8Integrator`."""


def create_integrator(
    method: IntegratorType,
    backend: Type[MathBackend[Symbol]],
    dt: float,
    manifold_indices_plan: ManifoldIndicesPlan,
) -> StdIntegrator[Symbol]:
    if method in ("rk4", "ode4"):
        return ODE4Integrator(backend, dt, manifold_indices_plan)
    elif method in ("euler", "ode1"):
        return ODE1Integrator(backend, dt, manifold_indices_plan)
    elif method == "midpoint":
        return MidpointIntegrator(backend, dt, manifold_indices_plan)
    elif method in ("heun", "ode2"):
        return ODE2Integrator(backend, dt, manifold_indices_plan)
    elif method in ("bogacki_shampine", "ode3"):
        return ODE3Integrator(backend, dt, manifold_indices_plan)
    elif method in ("dormand_prince5", "dopri5", "ode5"):
        return ODE5Integrator(backend, dt, manifold_indices_plan)
    elif method in ("dormand_prince8", "dop853", "ode8"):
        return ODE8Integrator(backend, dt, manifold_indices_plan)
    else:
        raise ValueError(f"Unknown integrator: {method}")
