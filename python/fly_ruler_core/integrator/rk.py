"""Pure Runge-Kutta / Runge-Kutta-Munthe-Kaas step functions.

These functions contain **no** Python control flow that depends on runtime
values — all branches (Euclidean vs SO3, which stage weights to use) are
pre-computed in ``IntegratorConfig`` and ``ButcherTableau``.  This makes
them safe for JAX tracing and ``jax.lax.scan``.
"""

from __future__ import annotations

from typing import Any, Callable, Type, TypeVar

from .config import IntegratorConfig
from .so3 import SO3Math
from .tableau import ButcherTableau

Symbol = TypeVar("Symbol")

# ---------------------------------------------------------------------------
# State-slice helpers (pure functions, no method calls)
# ---------------------------------------------------------------------------

_EuclideanSlice = tuple[int, int, int, int]  # (x0, x1, dx0, dx1)
_SO3Slice = tuple[int, int, int, int]


def _apply_euclidean_increments(
    x: Any,
    eta: Any,
    slices: tuple[_EuclideanSlice, ...],
    backend: Type[Any],
) -> Any:
    """Add tangent increments to Euclidean state slices (``x + Δx``)."""
    result = x
    for x0, x1, dx0, dx1 in slices:
        state = backend.get_at(result, slice(x0, x1))
        delta = backend.get_at(eta, slice(dx0, dx1))
        result = backend.update_at(result, slice(x0, x1), state + delta)
    return result


def _apply_so3_increments(
    x: Any,
    eta: Any,
    slices: tuple[_SO3Slice, ...],
    so3: SO3Math,
    backend: Type[Any],
) -> Any:
    """Advance SO3 quaternion states via ``q_next = q * Exp(phi)``."""
    result = x
    for x0, x1, dx0, dx1 in slices:
        q = backend.get_at(result, slice(x0, x1))
        phi = backend.get_at(eta, slice(dx0, dx1))
        q_delta = so3.exp(phi)
        q_next = so3.quat_multiply(q, q_delta)
        result = backend.update_at(result, slice(x0, x1), so3.quat_normalize(q_next))
    return result


def _apply_tangent_increment(
    x: Any,
    eta: Any,
    config: IntegratorConfig,
    so3: SO3Math,
    backend: Type[Any],
) -> Any:
    """Apply a full flat-tangent increment across Euclidean + SO3 states."""
    x = _apply_euclidean_increments(x, eta, config.euclidean_slices, backend)
    if config.has_so3:
        x = _apply_so3_increments(x, eta, config.so3_slices, so3, backend)
    return x


def _normalize_so3_states(
    x: Any,
    so3: SO3Math,
    slices: tuple[_SO3Slice, ...],
    backend: Type[Any],
) -> Any:
    """Re-normalise SO3 quaternion slices for numerical hygiene."""
    result = x
    for x0, x1, _dx0, _dx1 in slices:
        q = backend.get_at(result, slice(x0, x1))
        result = backend.update_at(result, slice(x0, x1), so3.quat_normalize(q))
    return result


def _transform_stage_tangent(
    eta: Any,
    k: Any,
    so3: SO3Math,
    slices: tuple[_SO3Slice, ...],
    backend: Type[Any],
) -> Any:
    """Pull SO3 stage velocities back through ``dexp⁻¹``."""
    result = k
    for _x0, _x1, dx0, dx1 in slices:
        phi = backend.get_at(eta, slice(dx0, dx1))
        omega = backend.get_at(k, slice(dx0, dx1))
        corrected = so3.dexp_inv(phi, omega)
        result = backend.update_at(result, slice(dx0, dx1), corrected)
    return result


# ---------------------------------------------------------------------------
# Classical explicit Runge-Kutta (Euclidean)
# ---------------------------------------------------------------------------


def rk_euclidean_step(
    t: Any,
    x: Any,
    ode_fn: Callable[[Any, Any], Any],
    tableau: ButcherTableau,
    config: IntegratorConfig,
) -> Any:
    """One classical explicit RK step for purely Euclidean states.

    Branch-free — the sparse stage weights are pre-computed in *tableau*.
    """
    dt = config.dt
    stages: list[Any] = []

    for i, c_i in enumerate(tableau.c):
        x_stage = x
        for j, a_ij in tableau.active_weights[i]:
            x_stage = x_stage + stages[j] * (dt * a_ij)
        stages.append(ode_fn(t + dt * c_i, x_stage))

    x_next = x
    for j, b_j in tableau.active_b:
        x_next = x_next + stages[j] * (dt * b_j)
    return x_next


# ---------------------------------------------------------------------------
# RKMK (Runge-Kutta-Munthe-Kaas) — Lie-group integrator
# ---------------------------------------------------------------------------

_ContinuousODE = Callable[[Any, Any], Any]


def rkmk_step(
    t: Any,
    x: Any,
    ode_fn: _ContinuousODE,
    tableau: ButcherTableau,
    config: IntegratorConfig,
    so3: SO3Math,
    backend: Type[Any],
) -> Any:
    """One RKMK step — lift an explicit RK tableau to a Lie group.

    Algebra increments *η_i* are accumulated in the Lie algebra,
    stages are evaluated on the group via ``x * Exp(η_i)``, and the
    final algebra increment is applied once to the original state.
    """
    dt = config.dt
    stages: list[Any] = []

    for i, c_i in enumerate(tableau.c):
        # Build algebra increment η_i from previous corrected stages
        eta = None
        for j, a_ij in tableau.active_weights[i]:
            term = stages[j] * (dt * a_ij)
            eta = term if eta is None else eta + term

        if eta is None:
            # First stage — evaluate at original state
            raw_k = ode_fn(t + dt * c_i, x)
        else:
            x_stage = _apply_tangent_increment(x, eta, config, so3, backend)
            raw_k = ode_fn(t + dt * c_i, x_stage)
            raw_k = _transform_stage_tangent(
                eta, raw_k, so3, config.so3_slices, backend
            )
        stages.append(raw_k)

    # Combine corrected stages into final algebra increment
    eta_next = None
    for j, b_j in tableau.active_b:
        term = stages[j] * (dt * b_j)
        eta_next = term if eta_next is None else eta_next + term

    if eta_next is None:
        return _normalize_so3_states(x, so3, config.so3_slices, backend)
    x_next = _apply_tangent_increment(x, eta_next, config, so3, backend)
    return _normalize_so3_states(x_next, so3, config.so3_slices, backend)
