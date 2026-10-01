"""Construct and persist the symbolic functions used by second-stage codegen.

This is the seam between backend compilation and C/C++ generation. Backend
compilation has already fixed vector layouts and integration semantics; this
module only gives those callables stable CasADi names and serialization so a
native rebuild never needs to reconstruct the large symbolic graph.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import cast

import casadi as ca

from ...artifacts import ArtifactFile
from ...runtime import CompiledModel
from ...runtime.backend import CasadiArray


def create_casadi_functions(
    model: CompiledModel[CasadiArray],
) -> tuple[ca.Function, ca.Function, ca.Function]:
    """Convert the compiled model callables into standard CasADi functions."""
    t = ca.SX.sym("t", 1)
    x = ca.SX.sym("x", model.n_x)
    xd = ca.SX.sym("xd", model.n_xd)
    u = ca.SX.sym("u", model.n_u)
    p = ca.SX.sym("p", model.n_p)

    xdot, xd_next, y, effects = model.continuous_fn(t, x, xd, u, p)
    # FlyRuler's public ABI is a dense flat vector even when CasADi can prove
    # that some entries are structural zeros. Generated C writes only ``nnz``
    # values for a sparse SX output; passing that function a dense N_Y buffer
    # would shift every slice after the first sparse result. Densifying once at
    # this shared Function boundary gives native Python, C++ and PX4 identical
    # storage without teaching each wrapper about CasADi sparsity patterns.
    continuous = ca.Function(
        "continuous_fn",
        [t, x, xd, u, p],
        [
            cast(ca.SX, ca.densify(xdot)),
            cast(ca.SX, ca.densify(xd_next)),
            cast(ca.SX, ca.densify(y)),
            cast(ca.SX, ca.densify(effects)),
        ],
        ["t", "x", "xd", "u", "p"],
        ["x_dot", "xd_next", "y", "effects"],
    )
    constrained = model.constrain_fn(t, x, xd, u, p)
    constrain = ca.Function(
        "constrain_fn",
        [t, x, xd, u, p],
        [cast(ca.SX, ca.densify(constrained))],
        ["t", "x", "xd", "u", "p"],
        ["x_constrained"],
    )
    x_next, xd_next_discrete, _, _ = model.discrete_fn(t, x, xd, u, p)
    _, _, y_next, effects_next = model.continuous_fn(t + model.dt, x_next, xd, u, p)
    discrete = ca.Function(
        "discrete_fn",
        [t, x, xd, u, p],
        [
            cast(ca.SX, ca.densify(x_next)),
            cast(ca.SX, ca.densify(xd_next_discrete)),
            cast(ca.SX, ca.densify(y_next)),
            cast(ca.SX, ca.densify(effects_next)),
        ],
        ["t", "x", "xd", "u", "p"],
        ["x_next", "xd_next", "y", "effects"],
    )
    return continuous, constrain, discrete


def load_or_create_casadi_functions(
    model: CompiledModel[CasadiArray],
) -> tuple[ca.Function, ca.Function, ca.Function]:
    """Load standard functions from the backend artifact or create them in memory."""
    if model.artifact is None:
        return create_casadi_functions(model)
    paths = tuple(
        model.artifact.file(role)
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
    model: CompiledModel[CasadiArray], directory: Path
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
