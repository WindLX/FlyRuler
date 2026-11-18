"""独立于外部 pyf16 的结构重构前行为对照。"""

from pathlib import Path

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.runtime.instance import RuntimeInstance

from fr_f16 import F16Config, F16System


@pytest.fixture(scope="module", params=["pyf16", "atmos76", "ground"])
def program(request: pytest.FixtureRequest) -> tuple[str, ModelProgram]:
    case = str(request.param)
    cfg = F16Config.default(
        atmosphere="atmos76" if case == "atmos76" else "pyf16",
        enable_ground=case == "ground",
    )
    return case, fr.compiler.prepare(
        F16System.build("Reference", cfg),
        settings=fr.ModelSettings(integrator="rk4", dt=0.005),
    )


@pytest.mark.parametrize("backend", ["numpy", "casadi", "native", "jax"])
def test_frozen_behavior(program: tuple[str, ModelProgram], backend: str) -> None:
    case, prepared = program
    match backend:
        case "numpy":
            _compare(
                fr.runtime.bind(fr.compiler.compile(prepared, target=fr.targets.numpy)),
                case,
            )
        case "casadi":
            _compare(
                fr.runtime.bind(
                    fr.compiler.compile(prepared, target=fr.targets.casadi)
                ),
                case,
            )
        case "native":
            _compare(
                fr.runtime.bind(
                    fr.compiler.compile(prepared, target=fr.targets.NativeTarget())
                ),
                case,
            )
        case "jax":
            _compare(
                fr.runtime.bind(fr.compiler.compile(prepared, target=fr.targets.jax)),
                case,
            )
        case _:
            raise ValueError(backend)


def _compare[T](model: RuntimeInstance[T], case: str) -> None:
    paths = {
        "Root.aero::" + k: "Root::" + v
        for k, v in [
            ("force_body", "force_aero"),
            ("moment_body", "moment_aero"),
            ("coefficients", "coefficients"),
            ("mach", "mach"),
            ("qbar_pa", "qbar_pa"),
            ("ps_pa", "ps_pa"),
            ("tas", "tas"),
            ("alpha", "alpha"),
            ("beta", "beta"),
        ]
    }
    paths.update({"Root.mass::" + k: "Root::" + k for k in ["mass", "inertia"]})
    paths.update(
        {
            "Root.wind::" + k: "Root::wind_" + k
            for k in ["uvw", "omega", "steady", "gust"]
        }
    )
    paths["Root.propulsion::force_body"] = "Root::thrust_force"
    for k in [
        "force_gravity",
        "force_total",
        "moment_total",
        "ground_force_body",
        "ground_moment_body",
        "ground_penetrations",
        "ground_normal_forces",
        "ground_longitudinal_forces",
        "ground_lateral_forces",
        "ground_contact_count",
    ]:
        paths["Root::" + k] = "Root::" + k
    with np.load(Path(__file__).parent / "data/pre_refactor_trajectory.npz") as frozen:
        x = model.x.build(model.x.read(frozen[case + "_x0"], by="path"))
        u = model.u.build(model.u.read(frozen[case + "_u"], by="path"))
        p = model.p.build(model.p.read(frozen[case + "_p"], by="path"))
        xd = model.xd.build()
        for step in range(11):
            result = model.continuous_fn(step * 0.005, x, xd, u, p)
            for actual, name in [(x, "states"), (result.xdot, "xdot")]:
                np.testing.assert_allclose(
                    model.to_numpy(actual).reshape(-1),
                    frozen[case + "_" + name][step],
                    rtol=1e-9,
                    atol=1e-9,
                )
            for path, value in model.y.read(result.y, by="path").items():
                np.testing.assert_allclose(
                    model.to_numpy(value).reshape(-1),
                    frozen[case + "_" + path][step],
                    rtol=1e-9,
                    atol=1e-9,
                )
            for path, value in model.effects.read(result.effects, by="path").items():
                np.testing.assert_allclose(
                    model.to_numpy(value).reshape(-1),
                    frozen[case + "_" + paths[path]][step],
                    rtol=1e-9,
                    atol=1e-9,
                )
            x, xd, _, _ = model.discrete_fn(step * 0.005, x, xd, u, p)
