"""Pure SO(3) / quaternion math functions.

These are backend-parameterised pure functions — no state-slice mechanics,
no ``manifold_indices_plan``, no RK logic.  They operate on individual
quaternions and rotation vectors and are independently testable.
"""

from __future__ import annotations

from typing import Any, Type


class SO3Math:
    """Pure SO(3) mathematical operations parameterised by a backend.

    Each method takes/returns backend-native arrays.  No internal state,
    no side-effects — safe for JAX tracing.
    """

    __slots__ = ("_b",)

    def __init__(self, backend: Type[Any]):
        self._b = backend

    # ------------------------------------------------------------------
    # Quaternion utilities
    # ------------------------------------------------------------------

    def quat_normalize(self, q: Any) -> Any:
        """Return a copy of *q* with unit norm."""
        return q / (self._b.norm(q) + 1e-9)

    def quat_multiply(self, q1: Any, q2: Any) -> Any:
        """Hamilton product ``q1 * q2`` (right-composition convention)."""
        w1, x1, y1, z1 = q1[0], q1[1], q1[2], q1[3]
        w2, x2, y2, z2 = q2[0], q2[1], q2[2], q2[3]
        return self._b.vector(
            [
                w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
                w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
                w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
            ]
        )

    # ------------------------------------------------------------------
    # Exponential map  𝔰𝔬(3) → SO(3)
    # ------------------------------------------------------------------

    def exp(self, phi: Any) -> Any:
        """Map rotation vector *phi* ∈ 𝔰𝔬(3) → unit quaternion ∈ SO(3).

        Uses ``cos(θ/2) + sin(θ/2)·(phi / θ)`` with a small-angle guard.
        """
        theta = self._b.norm(phi)
        half_theta = theta * 0.5
        scale = self._b.sin(half_theta) / (theta + 1e-12)
        return self._b.vector(
            [
                self._b.cos(half_theta),
                phi[0] * scale,
                phi[1] * scale,
                phi[2] * scale,
            ]
        )

    # ------------------------------------------------------------------
    # Right-trivialised tangent inverse  dexp⁻¹
    # ------------------------------------------------------------------

    def dexp_inv(self, phi: Any, omega: Any) -> Any:
        """Pull a stage angular velocity back through ``dexp⁻¹``.

        For SO(3), the closed form is::

            ω - ½ φ×ω + c · φ×(φ×ω)

        where *c* uses the stable series limit 1/12 near zero.
        """
        b = self._b
        theta = b.norm(phi)
        theta2 = theta * theta
        theta_safe = theta + 1e-12
        half_theta = theta_safe * 0.5
        cot_half = b.cos(half_theta) / (b.sin(half_theta) + 1e-12)
        coeff = b.if_else(
            theta < 1e-6,
            1.0 / 12.0,
            (1.0 / (theta2 + 1e-12)) - (0.5 * cot_half / theta_safe),
        )
        phi_cross_omega = b.cross(phi, omega)
        return omega - phi_cross_omega * 0.5 + b.cross(phi, phi_cross_omega) * coeff
