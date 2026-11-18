"""对比重构前冻结行为；参考不是独立物理真值，不随本次实现重新生成。"""

from pathlib import Path

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.runtime.instance import RuntimeInstance

from fr_quad import QuadPaths, QuadSystem


@pytest.fixture(scope="module")
def program() -> ModelProgram:
    return fr.compiler.prepare(
        QuadSystem.build("Root"), settings=fr.ModelSettings(integrator="rk4", dt=0.005)
    )


@pytest.mark.parametrize("backend", ["numpy", "casadi", "native", "jax"])
def test_frozen_trajectories(program: ModelProgram, backend: str) -> None:
    match backend:
        case "numpy":
            _compare(
                fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy)),
                backend,
            )
        case "casadi":
            _compare(
                fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.casadi)),
                backend,
            )
        case "native":
            _compare(
                fr.runtime.bind(
                    fr.compiler.compile(program, target=fr.targets.NativeTarget())
                ),
                backend,
            )
        case "jax":
            _compare(
                fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.jax)),
                backend,
            )
        case _:
            raise ValueError(backend)


def _compare[T](model: RuntimeInstance[T], backend: str) -> None:
    """用相同命令、参数和初态核对全部采样点。"""
    paths = QuadPaths()
    effects = paths.effects
    diagnostic_paths = (
        effects.mass,
        effects.inertia,
        effects.wind_body,
        effects.air_velocity_body,
        effects.ground_force_body,
        effects.ground_moment_body,
        effects.ground_penetrations,
        effects.ground_normal_forces,
        effects.ground_longitudinal_forces,
        effects.ground_lateral_forces,
        effects.ground_contact_count,
    )
    with np.load(Path(__file__).parent / "data/pre_refactor_trajectory.npz") as frozen:
        for case in ("airborne", "ground"):
            x = model.x.build(model.x.read(frozen[case + "_x0"], by="path"))
            u = model.u.build(model.u.read(frozen[case + "_u"], by="path"))
            p = model.p.build(model.p.read(frozen[case + "_p"], by="path"))
            xd = model.xd.build()
            for step in range(81):
                result = model.continuous_fn(step * 0.005, x, xd, u, p)
                y = model.y.read(result.y, by="path")
                e = model.effects.read(result.effects, by="path")
                diagnostics = np.concatenate(
                    [model.to_numpy(e[key]).reshape(-1) for key in diagnostic_paths]
                )
                for actual, name in (
                    (model.to_numpy(x), "states"),
                    (model.to_numpy(result.xdot), "xdot"),
                    (model.to_numpy(y[paths.y.clean]), "clean"),
                    (model.to_numpy(y[paths.y.measurement]), "measurement"),
                    (diagnostics, "diagnostics"),
                ):
                    np.testing.assert_allclose(
                        np.asarray(actual).reshape(-1),
                        frozen[case + "_" + name][step],
                        rtol=1e-9,
                        atol=1e-9,
                        err_msg=f"{backend}/{case}/{name}/{step}",
                    )
                x, xd, _, _ = model.discrete_fn(step * 0.005, x, xd, u, p)
