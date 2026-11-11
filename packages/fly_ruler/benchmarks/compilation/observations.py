"""680 维离散候选与 96 维观测，比较完整入口和纯观测。

从工作区根运行 .venv/bin/python 本文件 --output 新目录。
公开种子 221 的两张固定矩阵表；不读取飞机资产，不代表完整飞机推进。
"""

import argparse
import json
import zipfile
from pathlib import Path
from time import perf_counter

import numpy as np
from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    compiler,
    targets,
)
from fly_ruler_core import api as fr
from fly_ruler_core import runtime as execution
from fly_ruler_core.artifacts import ArtifactFile


def main():
    """验证全部返回值，并记录相同输入下三入口的真实 native 热执行。"""
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(221)
    grid = np.linspace(-1, 2, 26)
    state_table = rng.normal(size=(26, 680, 699)) / 699
    observation_table = rng.normal(size=(26, 96, 699))

    @fr.block
    def B():
        state = fr.dstate("state", 680)
        u = fr.input("control", 19)
        p = fr.param("gain", default=1.0)
        z = fr.math.concatenate([state, u])
        q = state[0] ** 2 + 0.05 * u[0]
        state_matrix = fr.resource.matrix_table("M", [grid], state_table)
        observation_matrix = fr.resource.matrix_table("C", [grid], observation_table)
        fr.next_step({state: state_matrix(q) @ z})
        fr.output("y", p * (observation_matrix(q) @ z))

    @fr.system
    def S():
        u = fr.input("control", 19)
        b = B("b")
        u >> b.control
        fr.export(y=b.y)

    started = perf_counter()
    compiler_settings = ModelSettings(dt=0.001)
    compiler_options = CompileOptions()
    compiler_context = OperationContext(store=args.output / "cache")
    program = compiler.prepare(
        S.build("Root"), settings=compiler_settings, context=compiler_context
    )
    native_program = compiler.compile(
        program,
        target=targets.NativeTarget(build=targets.NativeBuildOptions(parallel_jobs=2)),
        options=compiler_options,
        context=compiler_context,
    )
    native = execution.bind(native_program)
    cold = perf_counter() - started
    x = np.empty(0)
    xd = 0.4 * np.cos(np.arange(680) * 0.1)
    u = np.sin(np.arange(19) * 0.1)
    p = np.array([1.7])
    point = np.r_[xd, u]
    q = xd[0] ** 2 + 0.05 * u[0]
    cell = np.searchsorted(grid, q, side="right") - 1
    w = (q - grid[cell]) / (grid[cell + 1] - grid[cell])
    expected = p[0] * (
        ((1 - w) * observation_table[cell] + w * observation_table[cell + 1]) @ point
    )
    expected_next = ((1 - w) * state_table[cell] + w * state_table[cell + 1]) @ point

    def continuous():
        return native.continuous_fn(0.0, x, xd, u, p)

    def discrete():
        return native.discrete_fn(0.0, x, xd, u, p)

    def observe():
        return native.observe_fn(0.0, x, xd, u, p)

    np.testing.assert_allclose(continuous().y, expected, rtol=2e-11, atol=2e-11)
    np.testing.assert_allclose(
        continuous().xd_next, expected_next, rtol=2e-11, atol=2e-11
    )
    np.testing.assert_allclose(discrete().y, expected, rtol=2e-11, atol=2e-11)
    np.testing.assert_allclose(
        discrete().xd_next, expected_next, rtol=2e-11, atol=2e-11
    )
    np.testing.assert_allclose(observe(), expected, rtol=2e-11, atol=2e-11)
    # Same current state/query, not an invalid reuse of the old endpoint output.
    series = {}
    for name, function in [
        ("continuous", continuous),
        ("discrete", discrete),
        ("observe", observe),
    ]:
        for _ in range(50):
            function()
        samples = []
        for _ in range(30):
            started = perf_counter()
            for _ in range(100):
                function()
            samples.append((perf_counter() - started) / 100)
        series[name] = samples
    assert native.artifact is not None
    with zipfile.ZipFile(
        native.artifact.file(ArtifactFile.GENERATED_C_UNITS)
    ) as archive:
        plan = json.loads(archive.read("units/plan.json"))
        workspaces = plan["public_functions"]
    report = {
        "seed": 221,
        "state_size": 680,
        "control_size": 19,
        "output_size": 96,
        "nodes": 26,
        "dtype": "float64",
        "resource_mode": "external_npz",
        "build_type": "Release",
        "cold_seconds": cold,
        "value_seconds": series,
        "workspaces": workspaces,
        "max_observe_error": float(np.max(np.abs(observe() - expected))),
    }
    (args.output / "measurement.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
