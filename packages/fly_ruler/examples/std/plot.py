"""Python定义曲线，浏览器比较与调样式。

运行 uv run packages/fly_ruler/examples/std/plot.py；默认只启动服务并检查快照后退出。
加 --show 阻塞打开网页；--port 可指定服务端口。图形包含跨面板同色、XY回环、
阶梯线和百万点尖峰，数据选择与计算均在Python完成。
"""

import argparse
import json
from urllib.request import urlopen

import numpy as np
from fly_ruler_std.runtime import plot


def build_view() -> plot.View:
    """构建已计算数据的比较视图，不依赖记录目录。"""
    # 同一运行的颜色跨面板一致，联动只显式用于相同时间单位的面板。
    view = plot.View(columns=2)
    t = np.linspace(0, 20, 10_000)
    panel = view.panel(
        "response",
        title="响应比较 · Response",
        x_label="时间 / s",
        y_label="高度 / m",
        x_link="time",
    )
    panel.line(
        "baseline.h",
        x=t,
        y=1 - np.exp(-t / 3),
        label="基准 · Baseline",
        color_group="baseline",
    )
    panel.line(
        "candidate.h",
        x=t,
        y=1 - np.exp(-t / 2) * (1 + 0.15 * np.sin(t * 2)),
        label="候选 · Candidate",
        color_group="candidate",
    )
    speed = view.panel(
        "speed",
        title="速度 · Velocity",
        x_label="时间 / s",
        y_label="速度 / m/s",
        x_link="time",
    )
    speed.line(
        "baseline.v",
        x=t,
        y=np.exp(-t / 3) / 3,
        label="基准 · Baseline",
        color_group="baseline",
    )
    # Python显式取稀疏采样点，展示标记与右连续阶梯；不由网页隐式重采样。
    speed.line(
        "candidate.v",
        x=t[::500],
        y=np.exp(-t[::500] / 2) / 2,
        label="候选 · Candidate",
        color_group="candidate",
        line="dashed",
        marker=True,
        step="end",
    )
    # 一般XY不按横轴排序；回环必须保持原采样顺序。
    phase = view.panel(
        "phase", title="相图 · Phase portrait", x_label="位置", y_label="速度"
    )
    phase.line("orbit", x=np.cos(t), y=np.sin(t), label="轨迹", color="#059669")
    large = view.panel(
        "diagnostics", title="百万点诊断 · Diagnostics", x_label="样本", y_label="幅值"
    )
    x = np.arange(1_000_000)
    y = np.sin(x / 5000)
    y[234567] = 4
    y[600000:605000] = np.nan
    large.line("diagnostics", x=x, y=y, label="尖峰与断点", color="#a855f7")
    return view


def main() -> None:
    """运行可自动验收示例；显式--show时才阻塞查看。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-open-browser", action="store_true")
    args = parser.parse_args()
    view = build_view()
    if args.show:
        plot.serve(view, port=args.port, open_browser=not args.no_open_browser)
    else:
        with plot.start(view, port=args.port, open_browser=False) as server:
            with urlopen(server.url + "/api/view", timeout=5) as response:
                snapshot = json.load(response)
            print(f"Plot {server.url} {len(snapshot['curves'])} curves")


if __name__ == "__main__":
    main()
