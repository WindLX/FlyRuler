"""用共享的 std 地面接触仿真 F-16 起飞滑跑或接地。

在 models/fr_f16 下运行：

    just example-ground --scenario takeoff
    just example-ground --scenario touchdown --backend numpy

入口打开 enable_ground 的默认 F-16 配置，再按场景铺一条跑道相对初值：
takeoff 从 20 m/s 地面速度、最大推力起滑，速度到 70 m/s 后给 -0.12 rad
升降舵抬前轮；touchdown 从 70 m/s、离地 1 m、下沉 1.5 m/s 开始接地，
保持最小推力与中立舵面，用轮载观察触地过程。结果写进
results/f16_ground/<scenario>.parquet。

坐标系与单位：pos_ned 为世界系 NED，向下为正，高度取 -pos_ned[2]；
ground_normal_forces 是各轮法向力，单位为 N。--backend 可选 numpy、
casadi、jax、native。预期结果：起飞场景末态离地且轮载回落，接地场景在
触地瞬间出现明显非零的轮载。
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import fly_ruler_core as fr
import numpy as np
import typer
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime
from fly_ruler_std.runtime.record import Recorder

from fr_f16 import F16Config, F16System, build_ground_initial_state, build_input


def _run[ArrayT](
    model: RuntimeInstance[ArrayT],
    cfg: F16Config,
    scenario: str,
    duration: float,
    dt: float,
    output_dir: Path,
) -> None:
    # 两个场景共用同一条跑道，只有初速、离地高度与下沉率不同。
    if scenario == "takeoff":
        # 起飞从 20 m/s 地面速度起滑，机体贴地且垂速为零。
        x_native = build_ground_initial_state(model, cfg, forward_speed_mps=20.0)
    else:
        # 接地从 70 m/s、离地 1 m、下沉 1.5 m/s 开始，用于激发轮载。
        x_native = build_ground_initial_state(
            model,
            cfg,
            forward_speed_mps=70.0,
            altitude_agl_m=1.0,
            sink_rate_mps=1.5,
        )
    # 在状态、输入与记录之间使用 NumPy host 数组，明确标出后端转换边界。
    x = model.to_numpy(x_native)
    xd = model.to_numpy(model.xd.build())
    p = model.to_numpy(model.p.default())
    # 记录目录由入口传入，默认落在 results/f16_ground。
    recorder = Recorder(model, output_dir)
    # y 在循环里赋值，先声明为可选以便循环结束后检查。
    y: np.ndarray | None = None
    steps = max(1, round(duration / dt))
    # 逐步推进；每步先读机体系速度，再按场景给出控制向量。
    for step in range(steps):
        # 机体系速度长度就是真空速，用于判断抬前轮时机。
        velocity = model.x.read(x, by="path")["Root.eom::vel_body"]
        speed = float(np.linalg.norm(model.to_numpy(velocity)))
        # 控制向量顺序是 [推力, 升降舵, 副翼, 方向舵]。
        # takeoff 保持最大推力，速度到 70 m/s 后给 -0.12 rad 升降舵抬前轮。
        command = (
            np.array(
                [
                    cfg.actuator.thrust_cmd_limit_top,
                    -0.12 if speed >= 70.0 else 0.0,
                    0.0,
                    0.0,
                ]
            )
            if scenario == "takeoff"
            else np.array([cfg.actuator.thrust_cmd_limit_bottom, 0.0, 0.0, 0.0])
        )
        u = model.to_numpy(build_input(model, command))
        # 离散函数把状态推进一个积分步，效果量里含地面接触冲量。
        discrete = model.discrete_fn
        if discrete is None:
            raise RuntimeError("model has no discrete function")
        x_next, xd_next, y_next, effects_next = discrete(step * dt, x, xd, u, p)
        x = model.to_numpy(x_next).reshape(-1)
        xd = model.to_numpy(xd_next).reshape(-1)
        y = model.to_numpy(y_next).reshape(-1)
        effects = model.to_numpy(effects_next).reshape(-1)
        # 记录步号与步末时间，效果量随其他向量一起写出。
        recorder.record(
            step, (step + 1) * dt, x=x, xd=xd, y=y, u=u, p=p, effect=effects
        )
    # 按场景名落盘，两个场景互不覆盖。
    recorder.save(scenario)
    if y is None:
        raise RuntimeError("simulation produced no output")
    # 输出按完整路径读取，地面接触法向力在 Root::ground_normal_forces。
    outputs = {**model.x.read(x, by="path"), **model.effects.read(effects, by="path")}
    # NED 下高度向下为正，取负号得到离地高度。
    altitude = -float(model.to_numpy(outputs["Root.eom::pos_ned"]).reshape(-1)[2])
    wheel_loads = model.to_numpy(outputs["Root::ground_normal_forces"]).reshape(-1)
    # 轮载数组按机轮顺序给出，零表示该轮离地。
    print(f"saved: {output_dir / f'{scenario}.parquet'}")
    print(f"final altitude: {altitude:.3f} m")
    print("wheel loads:", wheel_loads)


def main(
    scenario: Annotated[str, typer.Option(help="takeoff or touchdown")] = "takeoff",
    backend: Annotated[
        str, typer.Option(help="numpy, casadi, jax, or native")
    ] = "casadi",
    duration: Annotated[float, typer.Option(min=0.001)] = 8.0,
    dt: Annotated[float, typer.Option(min=0.0001)] = 0.01,
    output_dir: Annotated[Path, typer.Option()] = Path("results/f16_ground"),
) -> None:
    """运行一个确定性的跑道相对 F-16 场景。"""

    # 场景名与后端名都在入口校验，避免运行中途才报错。
    if scenario not in {"takeoff", "touchdown"}:
        raise typer.BadParameter("scenario must be takeoff or touchdown")
    # 只有打开 enable_ground 才会装配地面接触组件。
    cfg = F16Config.default(enable_ground=True)
    builder = F16System.build("Root", cfg)
    # 四个后端共享同一个 _run，区别只在编译目标。
    if backend == "numpy":
        _run(
            fr.runtime.bind(
                fr.compiler.compile(
                    fr.compiler.prepare(
                        builder, settings=fr.ModelSettings(integrator="rk4", dt=dt)
                    ),
                    target=fr.targets.numpy,
                )
            ),
            cfg,
            scenario,
            duration,
            dt,
            output_dir,
        )
    # CasADi 目标直接交给 _run 使用。
    elif backend == "casadi":
        _run(
            fr.runtime.bind(
                fr.compiler.compile(
                    fr.compiler.prepare(
                        builder, settings=fr.ModelSettings(integrator="rk4", dt=dt)
                    ),
                    target=fr.targets.casadi,
                )
            ),
            cfg,
            scenario,
            duration,
            dt,
            output_dir,
        )
    # JAX 需要先配置运行时并打开 x64。
    elif backend == "jax":
        configure_jax_runtime(
            JaxRuntimePolicy(
                platforms=("cpu",),
                preallocate=False,
                enable_x64=True,
            )
        )
        _run(
            fr.runtime.bind(
                fr.compiler.compile(
                    fr.compiler.prepare(
                        builder, settings=fr.ModelSettings(integrator="rk4", dt=dt)
                    ),
                    target=fr.targets.jax,
                )
            ),
            cfg,
            scenario,
            duration,
            dt,
            output_dir,
        )
    # native 从同一份模型程序生成 C++ 扩展，不加载中间运行时。
    elif backend == "native":
        compiler_settings = fr.ModelSettings(integrator="rk4", dt=dt)
        program = fr.compiler.prepare(builder, settings=compiler_settings)
        _run(
            fr.runtime.bind(
                fr.compiler.compile(program, target=fr.targets.NativeTarget())
            ),
            cfg,
            scenario,
            duration,
            dt,
            output_dir,
        )
    else:
        raise typer.BadParameter("backend must be numpy, casadi, jax, or native")


if __name__ == "__main__":
    typer.run(main)
