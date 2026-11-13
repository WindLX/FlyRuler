"""用可变时长物理流合成两段推进，并保持离散状态只在端点提交一次。

运行：``python flow.py [--output 目录]``。
预期：打印零流恒等、单段流与两段流的结果；两段流共享同一个旧离散状态，
端点只更新一次计数器，并与显式 Euler 一步加段末限幅的参考解逐点一致。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr

_LOWER = -1.0
_UPPER = 1.5
_DT = 0.1


# #region 04-run-flow-1
@fr.block
def DelayPlant() -> None:
    """非自治连续状态、离散计数器与段末限幅。"""
    u = fr.input("u", 1)
    position = fr.state("position", 1, default=[0.0])
    ticks = fr.dstate("ticks", 1, default=[0.0])
    # fr.time() 是当前积分阶段的绝对时间；Euler 阶段取 t0，RK 阶段取 t0 + c*h。
    fr.dynamics({position: u + fr.time()})
    # 离散状态只在端点提交一次；两段流本身不推进它。
    fr.next_step({ticks: ticks + 1.0})
    fr.constrain({position: fr.math.clip(position, _LOWER, _UPPER)})
    fr.output("observed", position)


@fr.system
def DelaySystem() -> None:
    """连接根输入并导出连续状态。"""
    u = fr.input("u", 1)
    plant = DelayPlant("plant")
    u >> plant.u
    fr.export(observed=plant.observed)


# #endregion 04-run-flow-1


def _euler_segment(
    position: float, control: float, stage_time: float, duration: float
) -> float:
    """一段 Euler 推进加段末限幅的独立参考解。"""
    return float(np.clip(position + duration * (control + stage_time), _LOWER, _UPPER))


def run(output: Path) -> None:
    """编译 CasADi 模型并展示 flow_fn 的三种用法。"""
    program = compiler.prepare(
        DelaySystem.build("Root"),
        settings=ModelSettings(integrator="euler", dt=_DT),
        context=OperationContext(store=output / "cache"),
    )
    target_program = compiler.compile(
        program,
        target=targets.casadi,
        options=CompileOptions(),
        context=OperationContext(store=output / "cache"),
    )
    model = runtime.bind(target_program)
    flow_fn = model.flow_fn
    p = model.p.default()
    u_prev = model.u.build({"Root::u": [1.0]})
    u_new = model.u.build({"Root::u": [2.0]})
    xd = model.xd.build({"Root.plant::ticks": [3.0]})

    # #region 04-run-flow-2
    # 零流严格恒等：即使状态越界也不求动力学、不做段末投影。
    out_of_range = model.x.build({"Root.plant::position": [7.5]})
    zero = flow_fn(0.0, out_of_range, xd, u_prev, p, 0.0)
    assert np.array_equal(model.to_numpy(zero), model.to_numpy(out_of_range))

    # 单段流：一次推进整个 Δ，离散状态保持传入值不变。
    x0 = model.x.build({"Root.plant::position": [0.2]})
    single = flow_fn(0.0, x0, xd, u_new, p, _DT)

    # 两段物理流：τ 与 Δ-τ 读取同一个旧离散状态；第二段从 t0+τ 开始。
    tau = 0.037
    first = flow_fn(0.0, x0, xd, u_prev, p, tau)
    second = flow_fn(tau, first, xd, u_new, p, _DT - tau)

    # 端点测量与唯一一次离散更新：continuous_fn 只求值，不推进连续状态。
    endpoint = model.continuous_fn(_DT, second, xd, u_new, p)
    # #endregion 04-run-flow-2

    single_reference = _euler_segment(0.2, 2.0, 0.0, _DT)
    reference = _euler_segment(_euler_segment(0.2, 1.0, 0.0, tau), 2.0, tau, _DT - tau)
    np.testing.assert_allclose(
        model.to_numpy(single).reshape(-1), [single_reference], rtol=0.0, atol=1e-12
    )
    np.testing.assert_allclose(
        model.to_numpy(second).reshape(-1), [reference], rtol=0.0, atol=1e-12
    )
    ticks_next = model.xd.read(endpoint.xd_next)["ticks"]
    np.testing.assert_allclose(
        model.to_numpy(ticks_next).reshape(-1), [4.0], rtol=0.0, atol=0.0
    )

    print(f"zero flow identity={model.to_numpy(zero).reshape(-1)}")
    print(
        f"single segment={model.to_numpy(single).reshape(-1)} "
        f"independent reference={single_reference}"
    )
    print(
        f"two segments={model.to_numpy(second).reshape(-1)} "
        f"independent reference={reference}"
    )
    print(f"endpoint ticks={model.to_numpy(ticks_next).reshape(-1)}")
    endpoint_outputs = model.y.read(endpoint.y, by="path")
    host_outputs = {
        name: model.to_numpy(value) for name, value in endpoint_outputs.items()
    }
    print(f"endpoint outputs={host_outputs}")
    print(
        "flow_fn 只推进连续状态；两段推进是运行期组合，不构成编译采样图，"
        "也不替你调度命令或提交数字状态。"
    )


def main() -> None:
    """解析参数，准备产物目录后运行示例。"""
    parser = argparse.ArgumentParser(
        description="展示可变时长物理流、零流恒等与两段推进的离散状态保持。"
    )
    parser.add_argument(
        "--output", type=Path, help="编译缓存目录；省略时自动清理临时目录。"
    )
    args = parser.parse_args()
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.output)
        return
    with TemporaryDirectory(prefix="flyruler-flow-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
