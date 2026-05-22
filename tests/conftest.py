"""Pytest configuration and fixtures for fly_ruler_env tests."""

from __future__ import annotations

from typing import Any

import pytest
from fly_ruler_core import CompiledModel, Compiler, CompilerSpec, System
from fly_ruler_std.backends import CasADiBackend, JAXBackend, NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import RK4Integrator


def _make_test_model(backend_cls: type[Any]) -> tuple[CompiledModel[Any], Any]:
    """Create a simple StateSpace system compiled with the given backend."""
    system = System(backend_cls, name="test")
    ss = system.add_block(
        StateSpace,
        name="plant",
        config=StateSpace.Config(xdim=2, udim=1, ydim=1),
    )
    system.expose_input("control_input", ss.inputs["u"])
    system.expose_output("position", ss.outputs["y"])
    model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
        system
    )
    return model, ss


@pytest.fixture
def numpy_model() -> tuple[CompiledModel[Any], Any]:
    return _make_test_model(NumpyBackend)


@pytest.fixture
def jax_model() -> tuple[CompiledModel[Any], Any]:
    return _make_test_model(JAXBackend)


@pytest.fixture
def casadi_model() -> tuple[CompiledModel[Any], Any]:
    return _make_test_model(CasADiBackend)
