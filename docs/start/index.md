# 快速上手：跑出第一条响应曲线

在接下来的几分钟里，你将安装 FlyRuler，运行一个一阶线性系统，通过修改增益直观比较两条响应曲线，并动手把它改造成一个比例反馈闭环。首课仅使用内置的 NumPy 后端，只需了解基础 Python 函数与一阶微分方程即可开始。

## 1. 环境准备与安装

确认本机已安装 **Python 3.12 或更高版本**，然后在你的环境中安装统一发行包：

::: code-group

```bash [pip]
python -m pip install "fly-ruler>=0.3.5"
```

```bash [uv（推荐）]
uv init --python 3.12 flyruler-start
cd flyruler-start
uv add "fly-ruler>=0.3.5"
```

:::

安装预编译 wheel 即可运行以下全部步骤，无需克隆源码仓库或安装 Rust。更多虚拟环境、JAX 后端与源码开发安装见[安装指南](/start/installation)。

::: tip 本地离线阅读

安装完成后，在终端执行 `fr-docs` 即可在浏览器中打开与当前包版本一致的离线文档。

:::

## 2. 运行首课脚本

将下面的完整代码保存为 `first_order.py`：

<<< @/../packages/fly_ruler/examples/mainline/first_order.py#lesson

在终端中运行（若使用 `uv` 项目，在命令前加 `uv run`）：

```bash
python first_order.py
```

你将看到终端输出两组实验的末态结果：

```text
gain=1, t=5.0, x=0.994846
gain=2, t=5.0, x=1.989692
```

这段脚本复用同一个编译后的模型完成了两次独立仿真：每次都从 `x=0`、输入 `u=1` 出发，仅通过参数向量切换 `gain`，两次之间无需重新编译。

## 3. 查看曲线并调整参数

加上 `--show` 参数启动交互式绘图服务：

```bash
python first_order.py --show
```

浏览器会自动打开并显示两条从零上升的响应曲线：`gain=1` 趋近于 1，`gain=2` 趋近于 2。两条曲线响应快慢一致，稳态幅度相差一倍。在终端按 `Ctrl+C` 即可关闭服务。

![first_order.py 的 Plot 曲线结果：gain=1 与 gain=2](/images/start/first-order-plot.png)

尝试将第二个增益改为 3，并把采样结果导出为 CSV 文件：

```bash
python first_order.py --gain 1 3 --show
python first_order.py --gain 1 3 --output results
```

此时 `gain=3` 在 5 秒末的输出为 `x=2.984539`。`results/first_order.csv` 包含 51 行、3 列（依次为时间、`gain=1` 状态、`gain=3` 状态），第一行为初态，最后一行为 5 秒末态。无图形桌面的远程环境可以省略 `--show`，直接用 `--output` 导出数据。

::: details 为什么会得到这些数值？

脚本声明的连续微分方程为：

$$
\dot{x}=-x+g u,\qquad x(0)=0,\qquad u=1.
$$

代码选择了步长 $\Delta t=0.1\text{ s}$ 的 Euler 积分器，每步递推公式为：

$$
\begin{aligned}
x_{k+1}&=x_k+0.1(-x_k+g)=0.9x_k+0.1g,\\
x_k&=g(1-0.9^k).
\end{aligned}
$$

经过 50 步（$t=5\text{ s}$），解析递推值 $x_{50}=g(1-0.9^{50})$ 与程序输出完全一致。与连续解析解 $x(t)=g(1-e^{-t})$ 之间的微小差异来自 Euler 离散步长，减小 `dt` 或改用高阶积分器（如 `"rk4"`）即可提高精度。

:::

## 4. 理解代码中的四个阶段

回看 `first_order.py`，FlyRuler 的工作流由四个清晰的阶段构成：

1. **声明模型**：`Plant` 用 `fr.state`、`fr.input`、`fr.param` 和 `fr.dynamics` 描述方程；`System` 实例化块、用 `>>` 连接端口，并用 `fr.export` 导出顶层输出 `response`。
2. **准备与编译**：`compiler.prepare` 固定积分器与步长 `dt`，`compiler.compile` 生成 NumPy 目标，`runtime.bind` 返回可执行模型实例 `model`。
3. **逐步推进**：通过变量视图按完整路径构造向量（`Root.plant::x` 表示 `Root` 下 `plant` 实例的状态 `x`，`Root::u` 表示根输入）。`model.discrete_fn` 是无状态的纯推进函数，每次返回新状态 `x_next` 与 `xd_next`，由你的循环传给下一步。
4. **观测与输出**：`model.y.read(result.y, by="path")` 按路径读出根输出，`plot.serve` 绘制交互曲线，`--output` 写出 CSV。

::: tip 关于 `xd` 空向量

即使模型没有声明离散状态，`model.discrete_fn` 仍接收 `xd` 参数；传入 `model.xd.build()` 即可获得匹配的空向量。

:::

## 5. 动手练习：改成比例反馈闭环

在上面的开环模型基础上，只需要加一个比例控制器块，就能把系统变成反馈闭环，让输出自动跟踪参考值 `ref`。新建 `closed_loop.py` 并运行：

```python
import fly_ruler_core as fr
from fly_ruler_std.runtime import graph


@fr.block
def Plant() -> None:
    x = fr.state("x", (1,))
    u = fr.input("u", (1,))
    fr.dynamics({x: -x + u})
    fr.output("y", x)


@fr.block
def PController() -> None:
    err = fr.input("err", (1,))
    kp = fr.param("kp", default=[4.0])
    fr.output("u", kp * err)


@fr.system
def ClosedLoop() -> None:
    ref = fr.input("ref", (1,))
    plant = Plant("plant")
    ctrl = PController("ctrl")
    (ref - plant.y) >> ctrl.err
    ctrl.u >> plant.u
    fr.export(y=plant.y, control=ctrl.u)


program = fr.compiler.prepare(ClosedLoop.build("Root"), settings=fr.ModelSettings(dt=0.1))
model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy))

x, xd = model.x.build(), model.xd.build()
u = model.u.build({"Root::ref": [1.0]})
p = model.p.default()

for step in range(30):
    res = model.discrete_fn(step * 0.1, x, xd, u, p)
    x, xd = res.x_next, res.xd_next

print("3 秒末态:", model.y.read(res.y, by="path"))
# 取消下一行注释，即可在浏览器中查看这个闭环系统的信号连线拓扑：
# graph.serve(model)
```

在这个小练习里，`(ref - plant.y) >> ctrl.err` 直接把符号减法连到控制器输入，`model.p.default()` 自动填充了 `kp=4.0` 的默认值。取消最后一行注释，还能直接用内置的 `fr-graph` 交互查看每个块和端口的连线关系（下图为 `fr-graph` 工作台效果）：

![ClosedLoop 闭环系统的 fr-graph 拓扑视图](/images/start/closed-loop-graph.png)

## 下一步

- **建立完整心智模型**：进入[深度指南](/guide/)，从[声明式建模](/guide/concepts/modeling)与[组装和连接模型](/guide/modeling/compose)开始。
- **体验飞行器模型**：运行[四旋翼自由落体](/examples/aircraft/quad)、[GTM 配平与线性化](/examples/aircraft/gtm)或[F-16 轨迹回读](/examples/aircraft/f16)。
- **记录与对比曲线**：学习用[参数扫描案例](/examples/gain-sweep)与[混合系统实作](/examples/hybrid-system)保存 Parquet 轨迹并多曲线对比。
- **扩展其他后端**：前往[安装指南](/start/installation#可选后端)了解如何启用 JAX 与 GPU 加速。
