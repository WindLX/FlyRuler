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

from abc import ABC
from typing import Generic, Literal, Protocol, Type

from fly_ruler_core import Integrator, ManifoldIndicesPlan, MathBackend, Symbol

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


class ContinuousODE(Protocol, Generic[Symbol]):
    """Continuous vector field consumed by the integrator.

    ``x`` is the full flat storage vector. The return value is the full flat
    tangent vector. For ``manifold="SO3"``, the tangent slice is angular
    velocity, not a quaternion derivative.
    """

    def __call__(self, t: Symbol, x: Symbol, /) -> Symbol: ...


class StdIntegrator(Integrator[Symbol], ABC, Generic[Symbol]):
    """Shared implementation for Euclidean RK and SO3 RKMK methods.

    ``manifold_indices_plan`` contains tuples
    ``(state_start, state_end, tangent_start, tangent_end)``. The state slice
    points into the flat storage vector; the tangent slice points into
    ``ode_fn`` output. Euclidean slices have equal storage and tangent sizes.
    SO3 slices are 4 storage values and 3 tangent values.
    """


    def _quat_normalize(self, q: Symbol) -> Symbol:
        return q / (self.backend.norm(q) + 1e-9)

    def _quat_multiply(self, q1: Symbol, q2: Symbol) -> Symbol:
        w1, x1, y1, z1 = q1[0], q1[1], q1[2], q1[3]
        w2, x2, y2, z2 = q2[0], q2[1], q2[2], q2[3]
        return self.backend.vector([
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        ])

    def _normalize_so3_states(self, x_next: Symbol) -> Symbol:
        """Normalize SO3 quaternion storage as numerical hygiene.

        This is not the integration method. SO3 is advanced by composing with
        ``Exp(phi)`` in ``_apply_tangent_increment``. Normalization only removes
        tiny drift from floating-point or symbolic simplification so downstream
        quaternion utilities keep seeing unit quaternions.
        """
        if not self.manifold_indices_plan:
            return x_next

        curr_x = x_next
        for (
            state_start,
            state_end,
            _tan_start,
            _tan_end,
        ) in self.manifold_indices_plan.get("SO3", []):
            slc = slice(state_start, state_end)
            q = self.backend.get_at(curr_x, slc)
            curr_x = self.backend.update_at(
                curr_x, slc, self._quat_normalize(q)
            )
        return curr_x

    def _validate_manifolds(self) -> None:
        """Reject manifolds this standard integrator does not implement."""
        for manifold in self.manifold_indices_plan:
            if manifold not in ("Euclidean", "SO3"):
                raise NotImplementedError(f"Unsupported manifold: {manifold}")

    def _finish_state(self, x_next: Symbol) -> Symbol:
        """Finish a step after the numerical update has been computed."""
        self._validate_manifolds()
        return self._normalize_so3_states(x_next)

    def _has_so3(self) -> bool:
        """Return true when at least one continuous state lives on SO3."""
        return bool(self.manifold_indices_plan.get("SO3"))

    def _so3_exp(self, phi: Symbol) -> Symbol:
        """Map a rotation vector in so(3) to a unit quaternion in SO(3).

        ``phi`` is an integrated angular increment in radians. The exponential
        map is ``[cos(theta/2), sin(theta/2) * phi / theta]``. The epsilon in
        the denominator avoids a hard division by zero for symbolic and numeric
        backends; the expression approaches the correct small-angle limit.
        """
        theta = self.backend.norm(phi)
        half_theta = theta * 0.5
        scale = self.backend.sin(half_theta) / (theta + 1e-12)
        return self.backend.vector(
            [
                self.backend.cos(half_theta),
                phi[0] * scale,
                phi[1] * scale,
                phi[2] * scale,
            ]
        )

    def _so3_dexp_inv(self, phi: Symbol, omega: Symbol) -> Symbol:
        """Pull a stage angular velocity back through ``dexp^{-1}``.

        RKMK integrates an algebra coordinate ``eta`` and evaluates stages at
        ``x_stage = x * Exp(eta)``. A vector field evaluated at that stage is a
        velocity on the group. To combine stages with a classical RK tableau,
        SO3 velocities must be expressed in the common algebra coordinate at
        the beginning of the step. This is exactly the inverse differential of
        the exponential map.

        For SO3 the closed form is
        ``omega - 1/2 phi×omega + c phi×(phi×omega)``. The coefficient uses
        the stable series limit ``1/12`` near zero.
        """
        theta = self.backend.norm(phi)
        theta2 = theta * theta
        theta_safe = theta + 1e-12
        theta2_safe = theta2 + 1e-12
        half_theta = theta_safe * 0.5
        cot_half = self.backend.cos(half_theta) / (self.backend.sin(half_theta) + 1e-12)
        coeff = self.backend.if_else(
            theta < 1e-6,
            1.0 / 12.0,
            (1.0 / theta2_safe) - (0.5 * cot_half / theta_safe),
        )
        phi_cross_omega = self.backend.cross(phi, omega)
        return (
            omega
            - phi_cross_omega * 0.5
            + self.backend.cross(phi, phi_cross_omega) * coeff
        )

    def _apply_tangent_increment(self, x: Symbol, eta: Symbol) -> Symbol:
        """Apply a flat tangent increment to the flat storage vector.

        Euclidean state slices use ordinary addition. SO3 slices interpret the
        tangent increment as a rotation vector and update by right composition:
        ``q_next = q * Exp(phi)``. Right composition matches the chosen
        body/right-trivialized angular velocity convention.
        """
        x_stage = x
        for manifold, slices in self.manifold_indices_plan.items():
            match manifold:
                case "Euclidean":
                    for state_start, state_end, tan_start, tan_end in slices:
                        state_slc = slice(state_start, state_end)
                        tan_slc = slice(tan_start, tan_end)
                        state = self.backend.get_at(x_stage, state_slc)
                        delta = self.backend.get_at(eta, tan_slc)
                        x_stage = self.backend.update_at(
                            x_stage, state_slc, state + delta
                        )
                case "SO3":
                    for state_start, state_end, tan_start, tan_end in slices:
                        state_slc = slice(state_start, state_end)
                        tan_slc = slice(tan_start, tan_end)
                        q = self.backend.get_at(x_stage, state_slc)
                        phi = self.backend.get_at(eta, tan_slc)
                        q_delta = self._so3_exp(phi)
                        q_next = self._quat_multiply(q, q_delta)
                        x_stage = self.backend.update_at(
                            x_stage,
                            state_slc,
                            self._quat_normalize(q_next),
                        )
                case _:
                    raise NotImplementedError(f"Unsupported manifold: {manifold}")
        return x_stage

    def _transform_stage_tangent(self, eta: Symbol, raw_k: Symbol) -> Symbol:
        """Transform raw stage velocities into algebra-stage derivatives.

        Euclidean slices are already in a vector space. SO3 slices are corrected
        by ``dexp^{-1}``, because the RK tableau combines algebra derivatives,
        not group velocities measured at displaced stage poses.
        """
        k = raw_k
        for (
            state_start,
            state_end,
            tan_start,
            tan_end,
        ) in self.manifold_indices_plan.get("SO3", []):
            del state_start, state_end
            tan_slc = slice(tan_start, tan_end)
            phi = self.backend.get_at(eta, tan_slc)
            omega = self.backend.get_at(raw_k, tan_slc)
            corrected = self._so3_dexp_inv(phi, omega)
            k = self.backend.update_at(k, tan_slc, corrected)
        return k

    def _rkmk_step(
        self,
        t: Symbol,
        x: Symbol,
        ode_fn: ContinuousODE[Symbol],
        c: tuple[float, ...],
        a: tuple[tuple[float, ...], ...],
        b: tuple[float, ...],
    ) -> Symbol:
        """Run one Runge-Kutta-Munthe-Kaas step.

        The input ``c/a/b`` values are a standard explicit RK Butcher tableau.
        For each stage we first build the algebra increment ``eta_i`` from
        previous corrected stages, then evaluate the vector field at
        ``x * Exp(eta_i)`` for SO3 states. The final algebra increment is
        applied once to the original state. This is the key distinction from
        "Euclidean RK + normalize": the trajectory is advanced on the group
        rather than projected back after leaving it.
        """
        dt = self.dt
        stages: list[Symbol] = []

        for i, c_i in enumerate(c):
            eta = None
            for j, a_ij in enumerate(a[i]):
                if a_ij != 0.0:
                    term = stages[j] * (dt * a_ij)
                    eta = term if eta is None else eta + term
            if eta is None:
                raw_k = ode_fn(t + dt * c_i, x)
                stages.append(raw_k)
                continue

            x_stage = self._apply_tangent_increment(x, eta)
            raw_k = ode_fn(t + dt * c_i, x_stage)
            stages.append(self._transform_stage_tangent(eta, raw_k))

        eta_next = None
        for b_i, k_i in zip(b, stages, strict=False):
            if b_i != 0.0:
                term = k_i * (dt * b_i)
                eta_next = term if eta_next is None else eta_next + term

        if eta_next is None:
            return self._finish_state(x)
        return self._finish_state(self._apply_tangent_increment(x, eta_next))

    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        """Advance one fixed-size step from ``x[k]`` to ``x[k+1]``."""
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
        """Apply a classical explicit Runge-Kutta tableau.

        If all states are Euclidean, this is exactly the standard RK formula.
        If an SO3 state is present, the same tableau is delegated to
        ``_rkmk_step`` so the group state is advanced geometrically.
        """
        if self._has_so3():
            return self._rkmk_step(t, x, ode_fn, c=c, a=a, b=b)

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

        return self._finish_state(x_next)


class EulerIntegrator(StdIntegrator[Symbol], Generic[Symbol]):
    """First-order fixed-step Euler / Lie-Euler integrator.

    For Euclidean systems this computes ``x_next = x + dt * f(t, x)``.
    With SO3 states it becomes Lie Euler: the angular velocity is multiplied by
    ``dt`` and applied through ``q_next = q * Exp(dt * omega)``.
    """

    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        """Advance one Euler step."""
        if self._has_so3():
            return self._rkmk_step(t, x, ode_fn, c=(0.0,), a=((),), b=(1.0,))
        k1 = ode_fn(t, x)
        x_next = x + k1 * self.dt
        return self._finish_state(x_next)


class ODE1Integrator(EulerIntegrator[Symbol], Generic[Symbol]):
    """ODE1 alias for :class:`EulerIntegrator`.

    The alias exists for users who prefer naming integrators by order. It has
    exactly the same Euclidean and SO3 behavior as ``EulerIntegrator``.
    """


class MidpointIntegrator(StdIntegrator[Symbol], Generic[Symbol]):
    """Second-order explicit midpoint integrator.

    The Euclidean method evaluates the vector field at a half-step predictor
    and uses that slope for the full update. For SO3 systems the same tableau
    is interpreted through RKMK, so the half-step predictor is constructed on
    the group with ``Exp`` rather than by adding to quaternion coordinates.
    """

    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        """Advance one midpoint/RKMK-midpoint step."""
        if self._has_so3():
            return self._rkmk_step(
                t,
                x,
                ode_fn,
                c=(0.0, 0.5),
                a=((), (0.5,)),
                b=(0.0, 1.0),
            )
        dt = self.dt
        half_dt = dt * 0.5

        # K1: slope at the beginning of the interval.
        k1 = ode_fn(t, x)

        # Midpoint predictor in Euclidean coordinates.
        x_mid = x + k1 * half_dt
        k2 = ode_fn(t + half_dt, x_mid)

        # Use the midpoint slope for the full step.
        x_next = x + k2 * dt

        return self._finish_state(x_next)


class HeunIntegrator(StdIntegrator[Symbol], Generic[Symbol]):
    """Second-order Heun explicit trapezoid method.

    Heun averages the initial slope and an endpoint predictor slope. The class
    delegates to the shared tableau helper so SO3 systems automatically use the
    corresponding RKMK interpretation.
    """

    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        """Advance one Heun step."""
        return self._explicit_rk_step(
            t,
            x,
            ode_fn,
            c=(0.0, 1.0),
            a=((), (1.0,)),
            b=(0.5, 0.5),
        )


class ODE2Integrator(HeunIntegrator[Symbol], Generic[Symbol]):
    """ODE2 alias for :class:`HeunIntegrator`."""


class BogackiShampineIntegrator(StdIntegrator[Symbol], Generic[Symbol]):
    """Third-order Bogacki-Shampine fixed-step method.

    This uses the third-order weights from the Bogacki-Shampine pair. The
    embedded lower-order estimator is intentionally not exposed here; FlyRuler
    currently treats it as a fixed-step integrator.
    """

    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        """Advance one Bogacki-Shampine step."""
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
    """ODE3 alias for :class:`BogackiShampineIntegrator`."""


class RK4Integrator(StdIntegrator[Symbol], Generic[Symbol]):
    """Classical fourth-order Runge-Kutta integrator.

    For Euclidean systems this is the familiar ``k1/k2/k3/k4`` RK4 formula.
    For SO3 systems it uses the same tableau in ``_rkmk_step``. The stage
    quaternions are produced by Lie-group increments, and stage velocities are
    pulled back with ``dexp^{-1}`` before being combined.
    """

    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        """Advance one RK4/RKMK4 step."""
        return self._explicit_rk_step(
            t,
            x,
            ode_fn,
            c=(0.0, 0.5, 0.5, 1.0),
            a=((), (0.5,), (0.0, 0.5), (0.0, 0.0, 1.0)),
            b=(1.0 / 6.0, 1.0 / 3.0, 1.0 / 3.0, 1.0 / 6.0),
        )


class ODE4Integrator(RK4Integrator[Symbol], Generic[Symbol]):
    """ODE4 alias for :class:`RK4Integrator`."""


class DormandPrince5Integrator(StdIntegrator[Symbol], Generic[Symbol]):
    """Fixed-step fifth-order Dormand-Prince method.

    The Dormand-Prince tableau is commonly used for adaptive ODE solvers. This
    implementation uses only the fifth-order solution weights and keeps the
    step size fixed, matching FlyRuler's compiled fixed-step simulation model.
    """

    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        """Advance one fixed-size Dormand-Prince 5 step."""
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
    """ODE5 alias for :class:`DormandPrince5Integrator`."""


class DormandPrince8Integrator(StdIntegrator[Symbol], Generic[Symbol]):
    """Fixed-step eighth-order DOP853-style Dormand-Prince method.

    This high-order tableau is useful for smooth dynamics when a fixed, small
    simulation step is desired. Like the other tableau-based classes, it uses
    standard RK accumulation for Euclidean-only systems and RKMK accumulation
    when SO3 slices are present.
    """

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
        """Advance one fixed-size eighth-order step."""
        return self._explicit_rk_step(t, x, ode_fn, c=self._C, a=self._A, b=self._B)


class ODE8Integrator(DormandPrince8Integrator[Symbol], Generic[Symbol]):
    """ODE8 alias for :class:`DormandPrince8Integrator`."""


def create_integrator(
    method: IntegratorType,
    backend: Type[MathBackend[Symbol]],
    dt: float,
    manifold_indices_plan: ManifoldIndicesPlan,
) -> StdIntegrator[Symbol]:
    """Create a standard fixed-step integrator from a string name.

    The factory is a convenience for configuration-driven workflows. It passes
    the compiler-generated manifold index plan through unchanged, so the
    resulting object automatically selects Euclidean RK or SO3 RKMK behavior at
    step time.
    """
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
