from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.libs.units import Force, Pressure

from fr_f16 import F16Config, F16System, build_initial_state, build_input


def _compile(cfg: F16Config | None = None) -> fr.CompiledModel:
    builder = F16System(cfg or F16Config.default(), name="Root")
    assert isinstance(builder, fr.PyIrBuilder)
    return fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="euler", dt=0.01)
    ).compile(builder)


def test_compiles_with_numpy() -> None:
    model = _compile()
    assert model.module.n_x == 19
    assert model.module.n_xdot == 18
    assert model.module.n_u == 4
    assert model.module.n_y == 62


def test_initial_state_layout() -> None:
    cfg = F16Config.default()
    model = _compile(cfg)
    x0 = build_initial_state(model, cfg)
    paths = model.x.read(x0, by="path")
    np.testing.assert_allclose(paths["Root.eom::pos_ned"], cfg.initial.pos_ned)
    np.testing.assert_allclose(paths["Root.eom::vel_body"], cfg.initial.vel_body)
    np.testing.assert_allclose(paths["Root.eom::quat"], cfg.initial.quat)
    np.testing.assert_allclose(paths["Root.eom::omega_body"], cfg.initial.omega_body)
    np.testing.assert_allclose(paths["Root.actuator::position"], cfg.initial.control)
    assert 0.0 <= paths["Root.lef::lef"][0] <= np.deg2rad(25.0)


def test_continuous_outputs_are_finite() -> None:
    cfg = F16Config.default()
    model = _compile(cfg)
    x0 = build_initial_state(model, cfg)
    u0 = build_input(model, cfg.initial.control)
    xdot, _, y, _ = model.continuous_fn(
        0.0, x0, model.xd.build(), u0, model.p.default()
    )
    outputs = model.y.read(y)
    assert np.all(np.isfinite(xdot))
    assert np.all(np.isfinite(outputs["force_aero"]))
    assert np.all(np.isfinite(outputs["moment_aero"]))
    assert np.all(np.isfinite(outputs["coefficients"]))
    assert outputs["qbar_pa"][0] > 0.0


def test_matches_pyf16_initial_airdata_and_coefficients() -> None:
    cfg = F16Config.default()
    model = _compile(cfg)
    x0 = build_initial_state(model, cfg)
    u0 = build_input(model, cfg.initial.control)
    _xdot, _, y, _ = model.continuous_fn(
        0.0, x0, model.xd.build(), u0, model.p.default()
    )
    outputs = model.y.read(y)

    np.testing.assert_allclose(
        outputs["coefficients"],
        np.array(
            [
                -2.02335609e-02,
                -9.99122974e-02,
                -1.27343210e-02,
                -3.04092790e-04,
                -9.34442247e-05,
                -1.99883063e-04,
            ]
        ),
        rtol=1e-7,
        atol=1e-9,
    )
    np.testing.assert_allclose(outputs["mach"], [0.47339470537382267], rtol=1e-8)
    np.testing.assert_allclose(
        outputs["qbar_pa"],
        [187.31921181853733 * Pressure.PSF_TO_PA],
        rtol=1e-8,
    )

    qbar_s = outputs["qbar_pa"][0] * cfg.constants.s
    expected_force = np.array(
        [
            outputs["coefficients"][0] * qbar_s,
            outputs["coefficients"][3] * qbar_s,
            outputs["coefficients"][1] * qbar_s,
        ]
    )
    expected_moment = np.array(
        [
            outputs["coefficients"][5] * qbar_s * cfg.constants.b,
            outputs["coefficients"][2] * qbar_s * cfg.constants.c_bar,
            outputs["coefficients"][4] * qbar_s * cfg.constants.b,
        ]
    )
    np.testing.assert_allclose(outputs["force_aero"], expected_force, rtol=1e-12)
    np.testing.assert_allclose(outputs["moment_aero"], expected_moment, rtol=1e-12)
    np.testing.assert_allclose(
        outputs["thrust_force"], [Force.lbf_to_n(1000.0), 0.0, 0.0]
    )


def test_atmos76_airdata_option() -> None:
    cfg = F16Config.default()
    cfg.atmosphere = "atmos76"
    model = _compile(cfg)
    x0 = build_initial_state(model, cfg)
    u0 = build_input(model, cfg.initial.control)
    _xdot, _, y, _ = model.continuous_fn(
        0.0, x0, model.xd.build(), u0, model.p.default()
    )
    outputs = model.y.read(y)

    np.testing.assert_allclose(outputs["mach"], [0.4728777851318155], rtol=1e-8)
    np.testing.assert_allclose(outputs["qbar_pa"], [8954.542618781103], rtol=1e-8)
    assert np.all(np.isfinite(outputs["force_aero"]))
    assert outputs["qbar_pa"][0] > 0.0


def test_nonzero_quaternion_euler_output() -> None:
    cfg = F16Config.default()
    cfg.initial.euler[:] = [0.1, -0.05, 0.2]
    model = _compile(cfg)
    x0 = build_initial_state(model, cfg)
    u0 = build_input(model, cfg.initial.control)
    _xdot, _, y, _ = model.continuous_fn(
        0.0, x0, model.xd.build(), u0, model.p.default()
    )
    outputs = model.y.read(y)
    np.testing.assert_allclose(outputs["euler"], cfg.initial.euler, atol=1e-12)


def test_discrete_step_smoke() -> None:
    cfg = F16Config.default()
    model = _compile(cfg)
    x0 = build_initial_state(model, cfg)
    u0 = build_input(model, cfg.initial.control)
    x, xd, y, effects = model.discrete_fn(
        0.0, x0, model.xd.build(), u0, model.p.default()
    )
    y = model.y.read(y)
    assert y["mach"][0] > 0.0
