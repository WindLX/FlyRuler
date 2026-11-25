# Plot：用 Python 定义曲线，在浏览器中比较

Plot 是 `fly_ruler_std.runtime.plot` 提供的交互式绘图工具：Python 负责准备或读取数据，浏览器负责多面板对比、缩放排查与样式微调。前端资源随 `fly-ruler` 一并安装，无需 Node 或 Matplotlib。

![FlyRuler Plot 多面板交互工作台：支持联动缩放、精确读数与导出 Python 样式](/images/plot/plot-overview.png)

## 从两条数组曲线开始

```python
import numpy as np
from fly_ruler_std.runtime import plot

view = plot.View(columns=1)
panel = view.panel("response", title="响应比较", x_label="时间 / s", y_label="输出")
t = np.linspace(0, 10, 1000)
panel.line("baseline", x=t, y=1 - np.exp(-t), label="基准")
panel.line("candidate", x=t, y=1 - np.exp(-2 * t), label="候选", line="dashed")
plot.serve(view)
```

Plot 默认显示启动提示，并在就绪后打印实际访问地址。不自动打开浏览器时用 `plot.serve(view, open_browser=False)`；调用 `plot.serve` 或 `plot.start` 时传入 `print_url=False` 可关闭提示。

运行 `python compare.py` 后会自动在浏览器中打开交互界面，按 `Ctrl+C` 关闭服务。

- 每条曲线拥有整个 `View` 内唯一的标识，`marker=True` 可开启数据点标记，`step="end"` 可绘制阶梯线（适合离散信号）。
- 非有限值（`NaN`/`Inf`）会自动产生断点，保持原始采样顺序。

## 多面板、颜色与横轴联动

通过 `view.panel(...)` 创建多个面板，并在浏览器中自由调整布局与样式：

- **跨面板同色**：同一组运行在不同面板上设置相同的 `color_group` 即可自动保持同色；单条曲线也可用 `color=` 显式覆盖。
- **横轴联动（`x_link`）**：为共享时间轴的面板设置 `x_link="time"`，缩放或平移任一面板时同组面板会同步更新范围。
- **对数横轴与精确读数**：支持切换对数横轴（自动过滤非正区间）；选中曲线后点击图内任意位置，即可查看该坐标附近原始样本的精确读数。

## 从 Record 或 Loader 直接画线

无需重新加载或编译模型，直接将 `Loader` 或内存中的 `Recorder` 传给 `panel.record_line(...)`：

```python
from fly_ruler_std.runtime import plot
from fly_ruler_std.runtime.record import Loader

loader = Loader("./results", filename="simulation_data")
view = plot.View(columns=1)
panel = view.panel("height", x_label="时间 / s", y_label="高度 / m")
panel.record_line("run.height", source=loader, y="y:height", batch=0)
plot.serve(view)
```

- 完整列名以 `loader.get_dataframe().columns` 为准（例如 `x:position[2]`），默认以 `time` 列为横轴；多批次记录需显式传入 `batch=`。
- 完整端到端案例见[从记录画两条曲线](/examples/plot-record)。

## 把网页调整的样式带回 Python

在浏览器右侧面板调好颜色、线型、标题与图例后，点击右上角 **“导出 Python”** 即可下载 `appearance.py`（仅包含 `Presentation` 样式配置，可选勾选“包含当前缩放”）。下次重跑仿真后直接应用：

```python
from appearance import presentation

view.apply(presentation)
plot.serve(view)
```

`view.apply(presentation)` 通过稳定曲线标识匹配新数据，因此即使重新跑出新数组也能一键复现同一套出版级排版。

## 后台启动与 Notebook 集成

在脚本或 Notebook 中不希望阻塞当前进程时，使用 `plot.start`：

```python
with plot.start(view, open_browser=False) as server:
    print(server.url)
    # 继续执行其他 Python 代码
```

::: tip 端口与数据快照说明

`plot.serve` 默认端口为 `18000`（`fr-graph` 默认 `18001`，两者可同时运行）；`plot.start` 默认由系统分配空闲端口。浏览器启动时读取当前数据快照，完整数组仍保留在 Python 内存中按需传输。

:::

## 下一步

- [Plot Python API](/api/std/runtime/plot/)：`View`、`Panel`、`Presentation` 完整签名
- [从记录画两条曲线](/examples/plot-record)：完整演示 `Recorder` → `Loader` → `Presentation` 样式往返
- [开发者说明：Plot 实现](/dev/components/plot)
