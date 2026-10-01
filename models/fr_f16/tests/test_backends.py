from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, cast

import casadi as ca
import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_std.libs.units import Force, Length, Speed

from fr_f16 import (
    F16Config,
    F16System,
    build_ground_initial_state,
    build_initial_state,
    build_input,
)

BACKEND_REFERENCE = np.load(
    Path(__file__).parent / "data" / "pyf16_backend_trajectory.npz",
    allow_pickle=True,
)
TRAJECTORY_BACKENDS = ("numpy", "casadi", "native", "jax")


def _builder(*, enable_ground: bool = False) -> fr.PyIrBuilder:
    builder = F16System(F16Config.default(enable_ground=enable_ground), name="Root")
    if not isinstance(builder, fr.PyIrBuilder):
        raise TypeError("expected top-level F-16 builder")
    return builder


def _as_numpy(value: Any) -> np.ndarray:
    if isinstance(value, ca.DM):
        return np.asarray(value.full(), dtype=float).reshape(-1)
    return np.asarray(value, dtype=float).reshape(-1)


def _quat_to_euler(quat: np.ndarray) -> np.ndarray:
    w, x, y, z = quat
    roll = np.arctan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
    sin_pitch = 2.0 * (w * y - z * x)
    pitch = np.arcsin(np.clip(sin_pitch, -1.0, 1.0))
    yaw = np.arctan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
    return np.array([roll, pitch, yaw], dtype=float)


@lru_cache(maxsize=None)
def _compiled_backend(name: str, *, enable_ground: bool = False) -> Any:
    dt = float(BACKEND_REFERENCE["dt"])
    if name == "jax":
        pytest.importorskip("jax")
        return fr.Compiler(
            fr.CompilerSpec(backend=fr.backends.jax, integrator="rk4", dt=dt)
        ).compile(_builder(enable_ground=enable_ground))

    if name == "native":
        try:
            from fly_ruler_core.codegen import NativeCodegenSpec, codegen
        except ImportError as exc:
            pytest.skip(f"native codegen dependencies are not available: {exc}")
        casadi_model = fr.Compiler(
            fr.CompilerSpec(backend=fr.backends.casadi, integrator="rk4", dt=dt)
        ).compile(_builder(enable_ground=enable_ground))
        return codegen(casadi_model, NativeCodegenSpec(batch_size=1))

    if name == "numpy":
        backend = cast(fr.Backend[object], fr.backends.numpy)
    elif name == "casadi":
        backend = cast(fr.Backend[object], fr.backends.casadi)
    else:
        raise ValueError(f"unsupported backend: {name}")
    assert isinstance(backend, fr.Backend)
    return fr.Compiler(
        fr.CompilerSpec(backend=backend, integrator="rk4", dt=dt)
    ).compile(_builder(enable_ground=enable_ground))


@lru_cache(maxsize=None)
def _casadi_step_function(n_x: int, n_xd: int, n_u: int, n_p: int) -> Any:
    model = _compiled_backend("casadi")
    t_sym = ca.SX.sym("t")
    x_sym = ca.SX.sym("x", n_x)
    xd_sym = ca.SX.sym("xd", n_xd)
    u_sym = ca.SX.sym("u", n_u)
    p_sym = ca.SX.sym("p", n_p)
    x_next, xd_next, y, effects = model.discrete_fn(t_sym, x_sym, xd_sym, u_sym, p_sym)
    return ca.Function(
        "fr_f16_casadi_discrete_reference_test",
        [t_sym, x_sym, xd_sym, u_sym, p_sym],
        [x_next, xd_next, y, effects],
    )


def _sample_pyf16_like(
    model: Any,
    x: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    x_items = model.x.read(_as_numpy(x), by="path")

    pos_ned = np.asarray(x_items["Root.eom::pos_ned"], dtype=float).reshape(-1)
    vel_body = np.asarray(x_items["Root.eom::vel_body"], dtype=float).reshape(-1)
    omega_body = np.asarray(x_items["Root.eom::omega_body"], dtype=float).reshape(-1)
    quat = np.asarray(x_items["Root.eom::quat"], dtype=float).reshape(-1)
    euler = _quat_to_euler(quat)
    control = np.asarray(x_items["Root.actuator::position"], dtype=float).reshape(-1)

    velocity_mps = float(np.linalg.norm(vel_body))
    alpha = float(np.arctan2(vel_body[2], vel_body[0]))
    beta = float(np.arcsin(vel_body[1] / velocity_mps))

    state = np.concatenate(
        [
            np.array(
                [
                    pos_ned[0] / Length.FT_TO_M,
                    pos_ned[1] / Length.FT_TO_M,
                    -pos_ned[2] / Length.FT_TO_M,
                ]
            ),
            euler,
            np.array([velocity_mps / Speed.FPS_TO_MPS, alpha, beta]),
            omega_body,
        ]
    )
    control_pyf16 = np.concatenate(
        [
            np.array([control[0] / Force.LBF_TO_N]),
            np.rad2deg(control[1:4]),
        ]
    )
    return state, control_pyf16


@lru_cache(maxsize=None)
def _rollout_backend(name: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    cfg = F16Config.default()
    model = _compiled_backend(name)
    dt = float(BACKEND_REFERENCE["dt"])
    sample_steps = set(int(step) for step in BACKEND_REFERENCE["sample_steps"])
    final_step = max(sample_steps)

    x = _as_numpy(build_initial_state(model, cfg))
    xd = _as_numpy(model.xd.build())
    u = _as_numpy(build_input(model, cfg.initial.control))
    p = _as_numpy(model.p.default())

    states = []
    controls = []
    flat_x = []
    state, control = _sample_pyf16_like(model, x)
    states.append(state)
    controls.append(control)
    flat_x.append(x.copy())

    casadi_step = None
    if name == "casadi":
        casadi_step = _casadi_step_function(
            model.module.n_x,
            model.module.n_xd,
            model.module.n_u,
            model.module.n_p,
        )

    for step in range(1, final_step + 1):
        t = (step - 1) * dt
        if casadi_step is not None:
            x, xd, y, _ = casadi_step(t, x, xd, u, p)
        else:
            x, xd, y, _ = model.discrete_fn(t, x, xd, u, p)
        x = _as_numpy(x)
        xd = _as_numpy(xd)
        y = _as_numpy(y)

        if step in sample_steps:
            state, control = _sample_pyf16_like(model, x)
            states.append(state)
            controls.append(control)
            flat_x.append(x.copy())

    return np.vstack(states), np.vstack(controls), np.vstack(flat_x)


@pytest.mark.parametrize("backend", TRAJECTORY_BACKENDS)
def test_ground_contact_one_step_matches_numpy(backend: str) -> None:
    cfg = F16Config.default(enable_ground=True)
    reference = _compiled_backend("numpy", enable_ground=True)
    candidate = _compiled_backend(backend, enable_ground=True)
    reference_x = build_ground_initial_state(
        reference,
        cfg,
        forward_speed_mps=20.0,
    )
    candidate_x = build_ground_initial_state(
        candidate,
        cfg,
        forward_speed_mps=20.0,
    )
    reference_u = build_input(reference, [0.0, 0.0, 0.0, 0.0])
    candidate_u = build_input(candidate, [0.0, 0.0, 0.0, 0.0])
    reference_result = reference.discrete_fn(
        0.0,
        reference_x,
        reference.xd.build(),
        reference_u,
        reference.p.default(),
    )
    if backend == "casadi":
        t_sym = ca.SX.sym("ground_t")
        x_sym = ca.SX.sym("ground_x", candidate.module.n_x)
        xd_sym = ca.SX.sym("ground_xd", candidate.module.n_xd)
        u_sym = ca.SX.sym("ground_u", candidate.module.n_u)
        p_sym = ca.SX.sym("ground_p", candidate.module.n_p)
        step_fn = ca.Function(
            "fr_f16_ground_backend_test",
            [t_sym, x_sym, xd_sym, u_sym, p_sym],
            list(candidate.discrete_fn(t_sym, x_sym, xd_sym, u_sym, p_sym)),
        )
        candidate_result = step_fn(
            0.0,
            candidate_x,
            candidate.xd.build(),
            candidate_u,
            candidate.p.default(),
        )
    else:
        candidate_result = candidate.discrete_fn(
            0.0,
            candidate_x,
            candidate.xd.build(),
            candidate_u,
            candidate.p.default(),
        )
    rtol = 1.0e-7 if backend == "jax" else 1.0e-10
    atol = 1.0e-8 if backend == "jax" else 1.0e-10
    np.testing.assert_allclose(
        _as_numpy(candidate_result[0]),
        _as_numpy(reference_result[0]),
        rtol=rtol,
        atol=atol,
    )
    reference_outputs = reference.y.read(_as_numpy(reference_result[2]), by="path")
    candidate_outputs = candidate.y.read(_as_numpy(candidate_result[2]), by="path")
    for path in (
        "Root::ground_force_body",
        "Root::ground_moment_body",
        "Root::ground_normal_forces",
        "Root::ground_longitudinal_forces",
        "Root::ground_lateral_forces",
    ):
        np.testing.assert_allclose(
            _as_numpy(candidate_outputs[path]),
            _as_numpy(reference_outputs[path]),
            rtol=rtol,
            atol=atol,
        )


@pytest.mark.parametrize("backend", TRAJECTORY_BACKENDS)
def test_backend_rollout_matches_pyf16_reference(backend: str) -> None:
    states, controls, flat_x = _rollout_backend(backend)

    backend_rtol = 1e-9
    backend_atol = 1e-9
    if backend == "jax":
        backend_rtol = 1e-7
        backend_atol = 1e-8

    if backend != "numpy":
        numpy_states, numpy_controls, numpy_flat_x = _rollout_backend("numpy")
        np.testing.assert_allclose(
            flat_x,
            numpy_flat_x,
            rtol=backend_rtol,
            atol=backend_atol,
        )
        np.testing.assert_allclose(
            states,
            numpy_states,
            rtol=backend_rtol,
            atol=backend_atol,
        )
        np.testing.assert_allclose(
            controls,
            numpy_controls,
            rtol=backend_rtol,
            atol=backend_atol,
        )

    state_atol = np.array(
        [
            0.6,  # npos ft
            0.1,  # epos ft
            0.6,  # altitude ft
            0.01,  # phi rad
            0.01,  # theta rad
            0.002,  # psi rad
            0.6,  # velocity ft/s
            0.01,  # alpha rad
            1.0e-4,  # beta rad
            0.01,  # p rad/s
            0.01,  # q rad/s
            2.0e-4,  # r rad/s
        ]
    )
    state_limit = state_atol + 1e-5 * np.abs(BACKEND_REFERENCE["states"])
    state_diff = np.abs(states - BACKEND_REFERENCE["states"])
    assert np.all(state_diff <= state_limit), (
        "fr_f16 trajectory differs from frozen pyf16 reference; "
        f"max normalized error={np.max(state_diff / state_limit):.3g}, "
        f"max abs diff by column={np.max(state_diff, axis=0)}"
    )
    np.testing.assert_allclose(
        controls,
        BACKEND_REFERENCE["controls"],
        rtol=1e-10,
        atol=1e-10,
    )


def test_zero_speed_airdata_jacobian_is_finite() -> None:
    """Regularized fixed-wing air data must remain differentiable at rest."""

    model = _compiled_backend("casadi")
    x_sym = ca.SX.sym("zero_speed_x", model.n_x)
    u_sym = ca.SX.sym("zero_speed_u", model.n_u)
    xdot, _, y_sym, _ = model.continuous_fn(
        ca.SX(0.0), x_sym, ca.SX.zeros(model.n_xd), u_sym, model.p.default()
    )
    selected_outputs = []
    for path in ("Root::tas", "Root::alpha", "Root::beta"):
        row = next(item for item in model.y.layout_rows() if item["path"] == path)
        selected_outputs.append(y_sym[int(row["start"]) : int(row["stop"])])
    derivative = ca.Function(
        "f16_zero_speed_derivative",
        [x_sym, u_sym],
        [ca.jacobian(ca.vertcat(xdot, *selected_outputs), x_sym), y_sym],
    )
    x = build_initial_state(model, F16Config.default())
    velocity = next(
        row for row in model.x.layout_rows() if row["path"] == "Root.eom::vel_body"
    )
    x[int(velocity["start"]) : int(velocity["stop"])] = 0.0
    u = build_input(model, F16Config.default().initial.control)
    jacobian, outputs = derivative(x, u)
    assert np.isfinite(np.asarray(jacobian)).all()
    assert np.isfinite(np.asarray(outputs)).all()
