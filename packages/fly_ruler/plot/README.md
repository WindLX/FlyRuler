# FlyRuler Plot

Python 定义数组曲线与面板，浏览器比较、组织和编辑呈现；通过 `fly_ruler_std.runtime.plot` 使用，网页随 Python wheel/sdist 分发。

```python
from fly_ruler_std.runtime import plot

view = plot.View(columns=1)
panel = view.panel("comparison", title="Comparison")
panel.line("baseline", x=[0, 1, 2], y=[0, 1, 0], label="Baseline")
plot.serve(view)
```

没有独立 CLI、Deno 或 Matplotlib 代码导出。数据选择和计算在 Python 中完成，浏览器可以调整曲线样式、面板布局和坐标轴，再导出可复用的 Python Presentation 配置。

前端开发入口：`just setup`、`just check`、`just test`、`just build`、`just test-browser`；`just build` 同时准备 Python 包内网页。Python 后端属于 std，Vite HMR 通过 `just dev-web` 启动。

[用户手册](../../../docs/guide/components/plot.md) · [实现与协议](../../../docs/dev/components/plot.md)
