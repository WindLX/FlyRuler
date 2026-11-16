"""从统一用户入口构建、运行并恢复混合状态模型。"""

from pathlib import Path

import fly_ruler_core as fr
import numpy as np


def test_root_entry_runs_and_restores_model_with_api_defined_block(
    tmp_path: Path,
) -> None:
    """所属声明入口构造的块可由顶层入口连接，状态与诊断量跨产物恢复不变。"""

    @fr.api.block
    def Plant() -> None:
        """连续状态积分，离散状态保留步初输入，诊断量观察步末状态。"""
        u = fr.input("u", 1)
        x = fr.state("x", 1, default=[1.0])
        previous = fr.dstate("previous", 1, default=[0.0])
        gain = fr.param("gain", default=[2.0])
        fr.dynamics({x: gain * u})
        fr.next_step({previous: u}, sample_at="start")
        fr.effect("energy", x * x, description="状态平方", unit="1")
        fr.output("response", fr.math.sin(x) + previous)

    @fr.system
    def System() -> None:
        """根输入连接到块，导出可观测响应。"""
        u = fr.input("u", 1)
        plant = Plant("plant")
        fr.connect(u, plant.u)
        fr.export(response=plant.response)

    with fr.build_options(fr.BuildOptions()):
        declaration = System.build("Root")
    context = fr.OperationContext(store=tmp_path / "cache")
    program = fr.compiler.prepare(
        declaration,
        settings=fr.ModelSettings(dt=0.1, integrator="euler"),
        context=context,
    )
    target = fr.compiler.compile(
        program,
        target=fr.targets.numpy,
        options=fr.CompileOptions(),
        context=context,
    )
    saved = fr.artifacts.save(target, output_dir=tmp_path / "saved")
    restored = fr.artifacts.read_target(saved)
    for candidate in (target, restored):
        model = fr.runtime.bind(candidate)
        result = model.discrete_fn(
            0.0,
            model.x.build(),
            model.xd.build(),
            model.u.build({"Root::u": [3.0]}),
            model.p.default(),
        )
        np.testing.assert_allclose(result.x_next, [1.6])
        np.testing.assert_allclose(result.xd_next, [3.0])
        np.testing.assert_allclose(result.y, [np.sin(1.6)])
        np.testing.assert_allclose(result.effects, [2.56])
