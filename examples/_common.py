"""Shared utilities for fr_quad examples."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import VariableInfo

from fr_quad.blocks import QuadRotorConfig
from fr_quad.config import load_config
from fr_quad.system import QuadSystem, build_initial_state

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DT = 0.01
INTEGRATOR = "rk4"


def load_example_config() -> QuadRotorConfig:
    """Load the example quadrotor configuration."""
    return load_config(PROJECT_ROOT / "config.toml")


def build_system(cfg: QuadRotorConfig) -> fr.PyIrBuilder:
    """Build the quad system with the conventional root name."""
    builder = QuadSystem(cfg, name="Root")
    if not isinstance(builder, fr.PyIrBuilder):
        raise TypeError("QuadSystem must be instantiated as a top-level system")
    return builder


def compile_model(
    cfg: QuadRotorConfig,
    backend: fr.Backend[Any],
    *,
    output_dir: str | None = None,
) -> fr.CompiledModel[Any]:
    """Compile the quad model for an example backend."""
    return fr.Compiler(
        fr.CompilerSpec(
            backend=backend,
            integrator=INTEGRATOR,
            dt=DT,
            output_dir=output_dir,
        )
    ).compile(build_system(cfg))


def nominal_state(
    model: fr.CompiledModel[Any],
    cfg: QuadRotorConfig,
    *,
    altitude_m: float = 0.0,
) -> np.ndarray:
    """Build a nominal state vector with optional NED altitude."""
    x = np.asarray(build_initial_state(model, cfg), dtype=float)
    by_path = model.x.read(x, by="path")
    by_path["Root.rb::pos_ned"] = np.array([0.0, 0.0, -altitude_m])
    values = cast(Mapping[str | VariableInfo, Any], by_path)
    return cast(np.ndarray, model.x.build(values))


def to_numpy(value: Any) -> np.ndarray:
    """Convert NumPy/CasADi/JAX values to a flat NumPy array."""
    if hasattr(value, "full"):
        return np.asarray(value.full(), dtype=float).reshape(-1)
    return np.asarray(value, dtype=float).reshape(-1)
