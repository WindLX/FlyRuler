"""Persistent standard CasADi functions for compiled FlyRuler models."""

from __future__ import annotations

import os
from pathlib import Path
from typing import cast

import casadi as ca

from ..artifacts import ArtifactFile
from ..runtime import CompiledModel


def create_casadi_functions(
    model: CompiledModel[ca.SX],
) -> tuple[ca.Function, ca.Function, ca.Function]:
    """Convert the compiled model callables into standard CasADi functions."""
    t = ca.SX.sym("t", 1)
    x = ca.SX.sym("x", model.n_x)
    xd = ca.SX.sym("xd", model.n_xd)
    u = ca.SX.sym("u", model.n_u)
    p = ca.SX.sym("p", model.n_p)

    xdot, xd_next, y, effects = model.continuous_fn(t, x, xd, u, p)
    continuous = ca.Function(
        "continuous_fn",
        [t, x, xd, u, p],
        [xdot, xd_next, y, effects],
        ["t", "x", "xd", "u", "p"],
        ["x_dot", "xd_next", "y", "effects"],
    )
    constrained = model.constrain_fn(t, x, xd, u, p)
    constrain = ca.Function(
        "constrain_fn",
        [t, x, xd, u, p],
        [constrained],
        ["t", "x", "xd", "u", "p"],
        ["x_constrained"],
    )
    x_next, xd_next_discrete, _, _ = model.discrete_fn(t, x, xd, u, p)
    _, _, y_next, effects_next = model.continuous_fn(t + model.dt, x_next, xd, u, p)
    discrete = ca.Function(
        "discrete_fn",
        [t, x, xd, u, p],
        [x_next, xd_next_discrete, y_next, effects_next],
        ["t", "x", "xd", "u", "p"],
        ["x_next", "xd_next", "y", "effects"],
    )
    return continuous, constrain, discrete


def load_or_create_casadi_functions(
    model: CompiledModel[ca.SX],
) -> tuple[ca.Function, ca.Function, ca.Function]:
    """Load standard functions from the backend artifact or create them in memory."""
    if model.artifact is None:
        return create_casadi_functions(model)
    paths = tuple(
        model.artifact.files[role]
        for role in (
            ArtifactFile.CONTINUOUS_FUNCTION,
            ArtifactFile.CONSTRAIN_FUNCTION,
            ArtifactFile.DISCRETE_FUNCTION,
        )
    )
    if not all(path.is_file() for path in paths):
        raise ValueError(
            "CasADi function files are missing from backend artifact "
            f"{model.artifact.path}."
        )
    return cast(
        tuple[ca.Function, ca.Function, ca.Function],
        tuple(ca.Function.load(str(path)) for path in paths),
    )


def persist_casadi_functions(
    model: CompiledModel[ca.SX], directory: Path
) -> tuple[ca.Function, ca.Function, ca.Function]:
    """Create and atomically publish the standard functions on a cold compile."""
    functions = create_casadi_functions(model)
    paths = tuple(
        directory / name
        for name in ("continuous.casadi", "constrain.casadi", "discrete.casadi")
    )
    directory.mkdir(parents=True, exist_ok=True)
    for function, path in zip(functions, paths, strict=True):
        staging = path.with_name(f".{path.stem}.{os.getpid()}.tmp.casadi")
        function.save(str(staging))
        staging.replace(path)
    return functions
