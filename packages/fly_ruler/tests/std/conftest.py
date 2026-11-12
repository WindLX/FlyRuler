"""
Pytest configuration and fixtures for fly_ruler_std tests.
"""

from __future__ import annotations

import pytest
from fly_ruler_core import ModelSettings, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.api.types import ModelDeclaration
from fly_ruler_core.runtime.backend import JaxArray, NumpyArray
from fly_ruler_core.runtime.instance import CasadiModel, RuntimeInstance
from fly_ruler_std.blocks.continous import StateSpace


def _make_env_ir() -> ModelDeclaration:
    @fr.system
    def EnvironmentSystem() -> None:
        u = fr.input("control_input", (1,))
        plant = StateSpace(
            "plant",
            StateSpace.Config(xdim=2, udim=1, ydim=1),
        )
        u >> plant.u
        fr.export(position=plant.y)

    return EnvironmentSystem.build("EnvironmentSystem")


@pytest.fixture
def env_numpy_model() -> RuntimeInstance[NumpyArray]:
    model_program = compilation.prepare(
        _make_env_ir(),
        settings=ModelSettings(integrator="rk4", dt=0.01),
    )
    model_target = compilation.compile(model_program, target=targets.numpy)
    return runtime.bind(model_target)


@pytest.fixture
def env_jax_model() -> RuntimeInstance[JaxArray]:
    model_program = compilation.prepare(
        _make_env_ir(),
        settings=ModelSettings(integrator="rk4", dt=0.01),
    )
    model_target = compilation.compile(model_program, target=targets.jax)
    return runtime.bind(model_target)


@pytest.fixture
def env_casadi_model() -> CasadiModel:
    model_program = compilation.prepare(
        _make_env_ir(),
        settings=ModelSettings(integrator="rk4", dt=0.01),
    )
    model_target = compilation.compile(model_program, target=targets.casadi)
    return runtime.bind(model_target)
