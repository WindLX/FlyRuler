from __future__ import annotations

import casadi as ca
import fly_ruler_core as core
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.artifacts import ArtifactFile


@fr.block
def _RuntimeCasadiBlock():
    state = fr.state("attitude", (4,), manifold="SO3")
    u = fr.input("omega", 3)
    fr.dynamics({state: u})
    fr.output("observed", state)


@fr.system
def _RuntimeCasadiSystem():
    u = fr.input("omega", 3)
    block = _RuntimeCasadiBlock("plant")
    fr.connect(u, block.omega)
    fr.export(observed=block.observed)


def test_casadi_model_provides_dm_sx_and_mx_typed_views() -> None:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(_RuntimeCasadiSystem.build("runtime_casadi")),
            target=targets.casadi,
        )
    )

    assert isinstance(model, runtime.CasadiModel)
    assert model.state_pairs[0].storage.dim == (4,)
    assert model.state_pairs[0].tangent.dim == (3,)
    assert model.program.plan is not None
    assert model.artifact.file(ArtifactFile.BACKEND_SOURCE).is_file()

    numeric = model.continuous_fn(
        0.0,
        model.x.build({"Root.plant::attitude": [1.0, 0.0, 0.0, 0.0]}),
        model.xd.build(),
        model.u.build({"Root::omega": [0.0, 0.0, 3.0]}),
        model.p.default(),
    )
    assert isinstance(numeric.xdot, ca.DM)
    assert tuple(numeric.xdot.shape) == (3, 1)

    sx_state = ca.SX.sym("test_state", 4)
    sx_result = model.sx.continuous_fn(
        0.0,
        sx_state,
        ca.SX.zeros(0, 1),
        ca.SX.sym("test_input", 3),
        model.sx.p.default(),
    )
    assert isinstance(sx_result.xdot, ca.SX)

    mx_state = ca.MX.sym("test_state_mx", 4)
    mx_result = model.mx.continuous_fn(
        0.0,
        mx_state,
        ca.MX.zeros(0, 1),
        ca.MX.sym("test_input_mx", 3),
        model.mx.p.default(),
    )
    assert isinstance(mx_result.xdot, ca.MX)
