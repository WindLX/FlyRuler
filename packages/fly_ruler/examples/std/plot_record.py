"""Record取数与Plot呈现配置的完整Python往返。

运行：uv run packages/fly_ruler/examples/std/plot_record.py [--output 目录] [--show]。
默认使用临时目录，记录两条爬升轨迹，保存并通过无模型Loader回读；导出appearance.py，
重新加载Presentation并应用到新View，再用真实HTTP验证曲线与样式。--output保留产物，
--show最后打开交互网页。预期：末行JSON显示2条曲线、51个采样点和呈现往返成功。
"""

from __future__ import annotations

import argparse
import json
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import numpy as np
from fly_ruler_core import ModelSettings, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_std.runtime import plot
from fly_ruler_std.runtime.record import Loader, Recorder
from numpy.typing import NDArray


@fr.block
def HeightIntegrator() -> None:
    """高度积分器：高度单位m，垂直速度单位m/s。"""
    velocity = fr.input("velocity", (1,), unit="m/s")
    height = fr.state("height", (1,), unit="m")
    fr.dynamics({height: velocity})
    fr.output("height_out", height, unit="m")


@fr.system
def Aircraft() -> None:
    """将速度输入与高度输出暴露在系统接口。"""
    velocity = fr.input("velocity", (1,), unit="m/s")
    plant = HeightIntegrator("plant")
    velocity >> plant.velocity
    fr.export(height=plant.height_out)


def record_trajectories(output: Path) -> Recorder[NDArray[np.float64]]:
    """用同一模型记录两个独立batch；每个batch从零高度开始。"""
    model_program = compilation.prepare(
        Aircraft.build("Root"),
        settings=ModelSettings(dt=0.1),
    )
    model_target = compilation.compile(model_program, target=targets.numpy)
    model = runtime.bind(model_target)
    recorder = Recorder(model, output_dir=output)
    for batch, velocity in enumerate((1.0, 1.2)):
        # 每个batch独立创建初态、输入和参数。
        # 连续状态输出取更新后的高度，记录使用对应的步末时间。
        x = model.x.build({"Root.plant::height": [0.0]})
        xd = model.xd.build()
        u = model.u.build({"Root::velocity": [velocity]})
        p = model.p.default()
        for step in range(51):
            time = step * model.dt
            result = model.discrete_fn(time, x, xd, u, p)
            recorder.record(
                step=step + 1,
                time=time + model.dt,
                y=model.to_numpy(result.y),
                batch_idx=batch,
            )
            x, xd = result.x_next, result.xd_next
    return recorder


# #region plot-record-view
def build_view(source: Loader | Recorder) -> plot.View:
    """对同一记录显式选择两个batch，使用稳定曲线标识构建视图。"""
    view = plot.View(columns=1)
    panel = view.panel(
        "height", title="爬升高度", x_label="时间 / s", y_label="高度 / m"
    )
    # 完整记录列头以source.get_dataframe().columns为准，不推测模型端口路径。
    panel.record_line(
        "baseline.height", source=source, y="y:height", batch=0, label="基准"
    )
    panel.record_line(
        "candidate.height", source=source, y="y:height", batch=1, label="候选"
    )
    return view


# #endregion plot-record-view


def run(output: Path, *, show: bool = False) -> None:
    """从内存记录到文件回读、呈现代码往返与实际HTTP查看。"""
    recorder = record_trajectories(output)
    memory_view = build_view(recorder)
    recorder.save("climb")
    # 无需将编译模型传给Loader：这里选择的是实际列头和batch，而不是模型别名。
    loader = Loader(output, filename="climb")
    restored_view = build_view(loader)

    # #region plot-presentation-roundtrip
    # 网页调整后导出的也是这种纯呈现配置；数据和数据选择不写入配置文件。
    appearance = plot.Presentation(
        columns=1,
        panels=[
            plot.PanelConfig(
                id="height",
                curves=["baseline.height", "candidate.height"],
                title="爬升比较 · 配置复用",
                x_label="时间 / s",
                y_label="高度 / m",
            )
        ],
        curves={
            "baseline.height": plot.CurveStyle(
                label="基准",
                color="#2563eb",
                line="dashed",
                marker=True,
                step="end",
            ),
            "candidate.height": plot.CurveStyle(label="候选", color="#e87924"),
        },
    )
    memory_view.apply(appearance)
    appearance_file = output / "appearance.py"
    appearance_file.write_text(memory_view.presentation.python(), encoding="utf-8")

    # 只加载本例刚生成的受信任Python文件；普通分析脚本也可直接import presentation。
    namespace = runpy.run_path(str(appearance_file))
    presentation = namespace["presentation"]
    if not isinstance(presentation, plot.Presentation):
        raise TypeError("appearance.py must define a Plot Presentation")
    restored_view.apply(presentation)
    # #endregion plot-presentation-roundtrip

    if restored_view.presentation != memory_view.presentation:
        raise AssertionError("Presentation changed during Python roundtrip")
    # 真实服务验证回读曲线，而不只检查配置对象或文件是否存在。
    with plot.start(restored_view, open_browser=False) as server:
        with urlopen(server.url + "/api/view", timeout=5) as response:
            description = json.load(response)
        with urlopen(
            server.url + "/api/series?id=baseline.height", timeout=5
        ) as response:
            xy = np.frombuffer(response.read(), dtype="<f8").reshape(-1, 2)
    if not np.allclose(xy[:, 1], xy[:, 0]):
        raise AssertionError("Baseline height must equal time for 1 m/s climb")
    print(
        json.dumps(
            {
                "curves": len(description["curves"]),
                "samples": len(xy),
                "presentation_roundtrip": True,
                "appearance": str(appearance_file),
                "baseline_final_height": float(xy[-1, 1]),
            },
            ensure_ascii=False,
        )
    )
    if show:
        plot.serve(restored_view)


def main() -> None:
    """解析示例自身参数；默认临时运行，显式output才保留结果。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--show", action="store_true")
    args = parser.parse_args()
    if args.output is None:
        with TemporaryDirectory(prefix="flyruler-plot-record-") as directory:
            run(Path(directory), show=args.show)
    else:
        run(args.output, show=args.show)


if __name__ == "__main__":
    main()
