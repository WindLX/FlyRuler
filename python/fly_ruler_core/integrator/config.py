"""Integrator configuration — frozen, pre-computed metadata for RK steps.

The config is built once at integrator construction time.  All runtime
checks (e.g. "do we have any SO3 states?") are pre-computed so that
the step functions contain zero Python control flow, making them safe
for JAX tracing / ``jax.lax.scan``.
"""

from __future__ import annotations

from dataclasses import dataclass

_SliceSpec = tuple[tuple[int, int, int, int], ...]


@dataclass(frozen=True)
class IntegratorConfig:
    """Pre-computed metadata consumed by the pure RK/RKMK step functions.

    Attributes
    ----------
    dt:
        Fixed step size (seconds).
    euclidean_slices:
        ``(state_start, state_end, tangent_start, tangent_end)`` tuples
        for states that live on ℝⁿ.
    so3_slices:
        Same layout as *euclidean_slices* but for SO(3) quaternion states
        (4 storage dims, 3 tangent dims).
    has_so3:
        True when at least one continuous state lives on SO(3).
    validate:
        Whether to call ``backend.validate_manifolds()`` before stepping.
        Default ``True``; set ``False`` to skip the check.
    """

    dt: float
    euclidean_slices: _SliceSpec = ()
    so3_slices: _SliceSpec = ()
    has_so3: bool = False
    validate: bool = True


def make_config(
    dt: float,
    manifold_indices_plan: dict[str, list[tuple[int, int, int, int]]],
) -> IntegratorConfig:
    """Build an ``IntegratorConfig`` from the Rust-compiled manifold plan.

    Parameters
    ----------
    dt:
        Fixed step size.
    manifold_indices_plan:
        The ``ManifoldIndicesPlan`` dict produced by the Rust compiler.
        Keys are manifold type strings (``"Euclidean"``, ``"SO3"``, …).
        Values are lists of ``(state_start, state_end, tangent_start, tangent_end)``.
    """
    euclidean = tuple(manifold_indices_plan.get("Euclidean", ()))
    so3 = tuple(manifold_indices_plan.get("SO3", ()))

    # Validate unsupported manifold types
    for mtype in manifold_indices_plan:
        if mtype not in ("Euclidean", "SO3"):
            raise NotImplementedError(f"Unsupported manifold: {mtype}")

    return IntegratorConfig(
        dt=dt,
        euclidean_slices=euclidean,
        so3_slices=so3,
        has_so3=bool(so3),
    )
