from __future__ import annotations

from typing import cast

import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core import runtime, targets
from fly_ruler_core.api.types import ModelDeclaration
from fly_ruler_std.libs.atmosphere import atmos76
from fly_ruler_std.libs.coordinates import (
    body_vel_to_aero_regularized,
    horizontal_velocity_direction,
)


@fr.block
def RegularizedKinematics() -> None:
    velocity = fr.input("velocity", (3,))
    tas, alpha, beta = body_vel_to_aero_regularized(velocity, speed_epsilon=1.0e-3)
    direction = horizontal_velocity_direction(velocity, speed_epsilon=1.0e-3)
    fr.output(
        "air_data",
        fr.math.vector([tas, alpha, beta, direction[0], direction[1]]),
    )


@fr.system
def KinematicsSystem() -> None:
    velocity = fr.input("velocity", (3,))
    kinematics = RegularizedKinematics("kinematics")
    velocity >> kinematics.velocity
    fr.export(air_data=kinematics.air_data)


@fr.block
def Atmosphere() -> None:
    altitude = fr.input("altitude", (1,))
    result = atmos76(altitude[0])
    fr.output(
        "properties",
        fr.math.vector(
            [result.temperature, result.pressure, result.density, result.speed_of_sound]
        ),
    )


@fr.system
def AtmosphereSystem() -> None:
    altitude = fr.input("altitude", (1,))
    atmosphere = Atmosphere("atmosphere")
    altitude >> atmosphere.altitude
    fr.export(properties=atmosphere.properties)


def test_regularized_kinematics_are_finite_at_zero_speed() -> None:
    model_program = compilation.prepare(
        cast(ModelDeclaration, KinematicsSystem.build("Root")),
    )
    model_target = compilation.compile(model_program, target=targets.numpy)
    model = runtime.bind(model_target)
    _, _, y, _ = model.continuous_fn(
        0.0,
        model.x.build({}),
        model.xd.build({}),
        model.u.build({"Root::velocity": np.zeros(3)}),
        model.p.build({}),
    )
    np.testing.assert_allclose(y, np.array([1.0e-3, 0.0, 0.0, 0.0, 0.0]))


def test_regularized_kinematics_casadi_jacobian_is_finite() -> None:
    ca = pytest.importorskip("casadi")
    model_program = compilation.prepare(
        cast(ModelDeclaration, KinematicsSystem.build("Root")),
    )
    model_target = compilation.compile(model_program, target=targets.casadi)
    model = runtime.bind(model_target)
    velocity = ca.SX.sym("velocity", 3)
    _, _, y, _ = model.continuous_fn(
        0.0, ca.SX.zeros(0), ca.SX.zeros(0), velocity, ca.SX.zeros(0)
    )
    derivatives = ca.Function(
        "regularized_kinematics_derivatives",
        [velocity],
        [ca.jacobian(y, velocity), ca.hessian(ca.sum1(y), velocity)[0]],
    )
    jacobian, hessian = derivatives(np.zeros(3))
    assert np.isfinite(np.asarray(jacobian)).all()
    assert np.isfinite(np.asarray(hessian)).all()


def test_regularized_kinematics_jax_jacobian_is_finite() -> None:
    jax = pytest.importorskip("jax")
    jnp = pytest.importorskip("jax.numpy")
    model_program = compilation.prepare(
        cast(ModelDeclaration, KinematicsSystem.build("Root")),
    )
    model_target = compilation.compile(model_program, target=targets.jax)
    model = runtime.bind(model_target)

    def output(velocity):
        return model.continuous_fn(
            0.0, jnp.zeros(0), jnp.zeros(0), velocity, jnp.zeros(0)
        )[2]

    assert np.isfinite(np.asarray(jax.jacfwd(output)(jnp.zeros(3)))).all()


def test_atmosphere_values_and_one_sided_boundary_derivatives_are_finite() -> None:
    ca = pytest.importorskip("casadi")
    model_program = compilation.prepare(
        cast(ModelDeclaration, AtmosphereSystem.build("Root")),
    )
    model_target = compilation.compile(model_program, target=targets.casadi)
    model = runtime.bind(model_target)
    altitude = ca.SX.sym("altitude", 1)
    output = model.continuous_fn(
        0.0, ca.SX.zeros(0), ca.SX.zeros(0), altitude, ca.SX.zeros(0)
    )[2]
    evaluate = ca.Function(
        "atmosphere_boundary_derivative",
        [altitude],
        [output, ca.jacobian(output, altitude)],
    )
    for value in (0.0, 10_999.999, 11_000.0, 11_000.001):
        properties, derivative = evaluate(value)
        assert np.isfinite(np.asarray(properties)).all()
        assert np.isfinite(np.asarray(derivative)).all()
        assert np.all(np.asarray(properties) > 0.0)
