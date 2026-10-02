"""Pytest configuration and fixtures for fly_ruler_rl tests."""

from __future__ import annotations

import os

import fly_ruler_core as fr
import pytest
from fly_ruler_core import CasadiModel, CompiledModel, JaxArray, NumpyArray
from fly_ruler_std.blocks.continous import StateSpace

# Configure JAX before pytest imports algorithm and environment test modules.
# Imports above do not initialize JAX; core exposes its backend through a lazy
# proxy. Unit tests therefore select deterministic CPU float64 here.
os.environ.setdefault("JAX_PLATFORMS", "cpu")
os.environ.setdefault("XLA_PYTHON_CLIENT_PREALLOCATE", "false")
os.environ.setdefault("JAX_ENABLE_X64", "true")


def _make_test_ir() -> fr.PyIrBuilder:
    @fr.system
    def Sys() -> None:
        u = fr.input("control_input", (1,))
        plant = StateSpace(
            "plant",
            StateSpace.Config(xdim=2, udim=1, ydim=1),
        )
        u >> plant.u
        fr.export(position=plant.y)

    return Sys.build("Sys")


@pytest.fixture
def numpy_model() -> CompiledModel[NumpyArray]:
    return fr.Compiler(fr.CompilerSpec(integrator="rk4", dt=0.01)).compile(
        _make_test_ir(), target=fr.targets.numpy
    )


@pytest.fixture
def jax_model() -> CompiledModel[JaxArray]:
    return fr.Compiler(fr.CompilerSpec(integrator="rk4", dt=0.01)).compile(
        _make_test_ir(), target=fr.targets.jax
    )


@pytest.fixture
def casadi_model() -> CasadiModel:
    return fr.Compiler(fr.CompilerSpec(integrator="rk4", dt=0.01)).compile(
        _make_test_ir(), target=fr.targets.casadi
    )
