"""Tests for fixed-step explicit ODE integrators."""

from __future__ import annotations

import math

import numpy as np

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.integrator import (
    BogackiShampineIntegrator,
    DormandPrince5Integrator,
    DormandPrince8Integrator,
    EulerIntegrator,
    HeunIntegrator,
    ODE2Integrator,
    ODE3Integrator,
    ODE5Integrator,
    ODE8Integrator,
    RK4Integrator,
    create_integrator,
)
from fly_ruler_std.libs.rotation import Quaternion


def _exp_rhs(_t: np.ndarray, x: np.ndarray) -> np.ndarray:
    return x


def _step_error(integrator_cls: type, dt: float = 0.25) -> float:
    integrator = integrator_cls(NumpyBackend, dt, {})
    x_next = integrator.step(NumpyBackend.vector([0.0]), np.array([1.0]), _exp_rhs)
    return abs(float(x_next[0]) - math.exp(dt))


def test_ode2_heun_integrator_accuracy() -> None:
    assert _step_error(HeunIntegrator) < 3.0e-3
    assert _step_error(ODE2Integrator) < 3.0e-3


def test_ode3_bogacki_shampine_integrator_accuracy() -> None:
    assert _step_error(BogackiShampineIntegrator) < 3.0e-4
    assert _step_error(ODE3Integrator) < 3.0e-4


def test_ode5_dormand_prince_integrator_accuracy() -> None:
    assert _step_error(DormandPrince5Integrator) < 1.0e-6
    assert _step_error(ODE5Integrator) < 1.0e-6


def test_ode8_dormand_prince_integrator_accuracy() -> None:
    assert _step_error(DormandPrince8Integrator) < 1.0e-10
    assert _step_error(ODE8Integrator) < 1.0e-10


def test_create_integrator_supports_ode_aliases() -> None:
    expected = {
        "heun": ODE2Integrator,
        "ode2": ODE2Integrator,
        "bogacki_shampine": ODE3Integrator,
        "ode3": ODE3Integrator,
        "dormand_prince5": ODE5Integrator,
        "dopri5": ODE5Integrator,
        "ode5": ODE5Integrator,
        "dormand_prince8": ODE8Integrator,
        "dop853": ODE8Integrator,
        "ode8": ODE8Integrator,
    }

    for method, integrator_cls in expected.items():
        integrator = create_integrator(method, NumpyBackend, 0.1, {})  # type: ignore[arg-type]
        assert isinstance(integrator, integrator_cls)


def _quat_exp(phi: np.ndarray) -> np.ndarray:
    theta = np.linalg.norm(phi)
    if theta < 1e-12:
        return np.array([1.0, 0.0, 0.0, 0.0])
    return np.concatenate([[np.cos(theta * 0.5)], np.sin(theta * 0.5) * phi / theta])


def test_so3_euler_integrates_constant_body_rate() -> None:
    omega = np.array([0.1, -0.2, 0.3])
    dt = 0.25
    integrator = EulerIntegrator(NumpyBackend, dt, {"SO3": [(0, 4, 0, 3)]})

    def rhs(_t: np.ndarray, _x: np.ndarray) -> np.ndarray:
        return omega

    q_next = integrator.step(
        NumpyBackend.vector([0.0]), Quaternion.identity(NumpyBackend), rhs
    )
    np.testing.assert_allclose(q_next, _quat_exp(dt * omega), atol=1e-10)
    np.testing.assert_allclose(np.linalg.norm(q_next), 1.0, atol=1e-12)


def test_so3_mixed_with_euclidean_state() -> None:
    omega = np.array([0.0, 0.0, 0.4])
    dt = 0.1
    integrator = RK4Integrator(
        NumpyBackend,
        dt,
        {
            "Euclidean": [(0, 1, 0, 1)],
            "SO3": [(1, 5, 1, 4)],
        },
    )

    def rhs(_t: np.ndarray, _x: np.ndarray) -> np.ndarray:
        return np.concatenate([[2.0], omega])

    x0 = np.concatenate([[3.0], Quaternion.identity(NumpyBackend)])
    x_next = integrator.step(NumpyBackend.vector([0.0]), x0, rhs)
    np.testing.assert_allclose(x_next[0], 3.0 + 2.0 * dt, atol=1e-12)
    np.testing.assert_allclose(x_next[1:5], _quat_exp(dt * omega), atol=1e-10)
