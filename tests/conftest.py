"""Pytest configuration and fixtures for fly_ruler_rl tests."""

from __future__ import annotations

import os
from typing import Any, cast

import fly_ruler_core as fr
import pytest
from fly_ruler_core import CompiledModel
from fly_ruler_std.blocks.continous import StateSpace

# Configure JAX before pytest imports algorithm and environment test modules.
# Imports above do not initialize JAX; core exposes its backend through a lazy
# proxy. Unit tests therefore select deterministic CPU float64 here.
os.environ.setdefault("JAX_PLATFORMS", "cpu")
os.environ.setdefault("XLA_PYTHON_CLIENT_PREALLOCATE", "false")
os.environ.setdefault("JAX_ENABLE_X64", "true")


def _make_test_model(backend: fr.Backend[Any]) -> CompiledModel[Any]:
    """Create a simple StateSpace system compiled with the given backend."""

    @fr.system
    def Sys() -> None:
        u = fr.input("control_input", (1,))
        plant = StateSpace(
            StateSpace.Config(xdim=2, udim=1, ydim=1),
            name="plant",
        )
        u >> plant.u
        fr.export(position=plant.y)

    return fr.Compiler(
        fr.CompilerSpec(backend=backend, integrator="rk4", dt=0.01)
    ).compile(cast(fr.PyIrBuilder, Sys()))


@pytest.fixture
def numpy_model() -> CompiledModel[Any]:
    return _make_test_model(fr.backends.numpy)


@pytest.fixture
def jax_model() -> CompiledModel[Any]:
    return _make_test_model(fr.backends.jax)


@pytest.fixture
def casadi_model() -> CompiledModel[Any]:
    return _make_test_model(fr.backends.casadi)
