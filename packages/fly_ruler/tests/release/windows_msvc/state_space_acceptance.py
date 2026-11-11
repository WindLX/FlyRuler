"""Windows native 的四种 SS/LPV、状态输出与外部状态反馈验收。"""

import argparse
import json
from pathlib import Path

import fly_ruler_core as core
import numpy as np
from acceptance import assert_msvc
from fly_ruler_core import api as fr
from fly_ruler_core import artifacts, runtime, targets
from fly_ruler_std.blocks import continous as ct
from fly_ruler_std.blocks import discrete as dt


def system():
    fixed = ct.StateSpaceConfig(A=[[0.5]], B=[[1.0]], C=[[1.0]], D=[[0.0]], sparse=True)
    varying = ct.LPVStateSpaceConfig(
        grids=(np.array([0.0, 2.0]),),
        A=np.array([[[0.0]], [[1.0]]]),
        B=np.ones((2, 1, 1)),
        C=np.ones((2, 1, 1)),
        D=np.zeros((2, 1, 1)),
        sparse=True,
    )

    @fr.block
    def Schedule():
        x = fr.input("x", 1)
        fr.output("rho", x * x)

    @fr.system
    def System():
        u = fr.input("u", 1)
        for name, namespace in (("ct", ct), ("dt", dt)):
            ss = namespace.StateSpace(f"{name}_ss", fixed)
            lpv = namespace.LPVStateSpace(f"{name}_lpv", varying)
            schedule = Schedule(f"{name}_schedule")
            u >> ss.u
            u >> lpv.u
            lpv.x_out >> schedule.x
            schedule.rho >> lpv.rho
            fr.export(
                **{
                    f"{name}_ss_y": ss.y,
                    f"{name}_ss_x": ss.x_out,
                    f"{name}_lpv_y": lpv.y,
                    f"{name}_lpv_x": lpv.x_out,
                }
            )

    return System.build("StateSpaces")


def verify(model):
    x = model.x.build({f"Root.ct_{kind}::x": [0.3] for kind in ("ss", "lpv")})
    xd = model.xd.build({f"Root.dt_{kind}::x": [0.3] for kind in ("ss", "lpv")})
    result = model.discrete_fn(
        0.0, x, xd, model.u.build({"Root::u": [0.7]}), model.p.build()
    )
    for view, vector, prefix, expected_next in (
        (model.x, result.x_next, "ct", {"ss": 0.385, "lpv": 0.37135}),
        (model.xd, result.xd_next, "dt", {"ss": 0.85, "lpv": 0.7135}),
    ):
        states = view.read(vector, by="path")
        for kind, value in expected_next.items():
            np.testing.assert_allclose(
                model.to_numpy(states[f"Root.{prefix}_{kind}::x"]).ravel(), [value]
            )
    expected = {"ct_ss": 0.385, "ct_lpv": 0.37135, "dt_ss": 0.3, "dt_lpv": 0.3}
    outputs = model.y.read(result.y, by="path")
    for block, value in expected.items():
        for port in ("x", "y"):
            np.testing.assert_allclose(
                model.to_numpy(outputs[f"Root::{block}_{port}"]).ravel(), [value]
            )
    return expected


def run(output: Path, build: targets.NativeBuildOptions):
    output.mkdir(parents=True, exist_ok=False)
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=0.1, integrator="euler"),
        core.CompileOptions(),
        core.OperationContext(
            store=output / "cache", cache="reuse", parallel_jobs=2, build_verbose=True
        ),
    )
    reference = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                system(), settings=compiler_settings, context=compiler_context
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    verify(reference)
    reports = []
    for mode in ("external_npz", "embedded"):
        target = targets.NativeTarget(resource_mode=mode, build=build)
        model = runtime.bind(
            core.compiler.compile(
                reference.program,
                target=target,
                context=compiler_context,
                options=reference.target_program.options,
            )
        )
        assert model.artifact is not None
        assert_msvc(
            model.artifact.file(artifacts.ArtifactFile.CONFIGURE_LOG).read_text()
        )
        values = verify(model)
        warm = runtime.bind(
            core.compiler.compile(
                reference.program,
                target=target,
                context=compiler_context,
                options=reference.target_program.options,
            )
        )
        assert warm.artifact is not None and warm.artifact.cache_hit
        verify(warm)
        reports.append({"mode": mode, "status": "passed", "outputs": values})
    (output / "report.json").write_text(json.dumps(reports, indent=2))


def main():
    import os

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run(
        args.output,
        targets.NativeBuildOptions(
            generator="Ninja",
            cmake_defines={
                "CMAKE_C_COMPILER": "cl",
                "CMAKE_CXX_COMPILER": "cl",
                "CMAKE_OBJCOPY": Path(os.environ["FLYRULER_COFF_OBJCOPY"]).as_posix(),
            },
        ),
    )


if __name__ == "__main__":
    main()
