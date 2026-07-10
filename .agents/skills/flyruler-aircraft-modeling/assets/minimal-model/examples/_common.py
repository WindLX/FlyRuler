"""Shared example helpers."""

from __future__ import annotations

import fly_ruler_core as fr

from __MODEL_PACKAGE__.config import AircraftConfig
from __MODEL_PACKAGE__.system import AircraftSystem


def compile_model() -> fr.CompiledModel:
    builder = AircraftSystem(AircraftConfig(), name="Root")
    if not isinstance(builder, fr.PyIrBuilder):
        raise TypeError("AircraftSystem must build a top-level system")
    return fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
    ).compile(builder)
