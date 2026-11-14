# 快速上手：比较两条响应曲线

你将用 Python 写一个一阶模型，运行 5 秒，再改变增益，观察输出如何变化。首课只用 NumPy 后端；懂 Python 函数和一阶微分方程即可开始。

## 1. 安装

使用 Python 3.12 或更新版本，在你的 Python 环境执行：

```bash
python -m pip install "fly-ruler>=0.3.0"
```

安装已有 wheel 即可运行这节课，无需克隆仓库、安装 Rust、just 或 JAX。虚拟环境、uv 和平台选择见[安装](installation.md)。想在本机阅读整套文档，执行 `fr-docs`。

## 2. 复制并运行

把下面完整代码保存为 `first_order.py`：

<<< @/../packages/fly_ruler/examples/mainline/first_order.py#lesson

在同一目录运行：

```bash
python first_order.py
```

预期输出：

```text
gain=1, t=5.0, x=0.994846
gain=2, t=5.0, x=1.989692
```

脚本已在同一个模型上做了两次独立实验：每次都从 `x=0` 开始，输入恒为 1，只有 `gain` 不同。它没有在两次实验之间重新编译。

## 3. 看曲线，再改一个参数

```bash
python first_order.py --show
```

浏览器中会出现两条从零上升的曲线：`gain=1` 趋近 1，`gain=2` 趋近 2。横轴是秒，纵轴是无量纲状态；这两条曲线的响应速度相同，第二条的幅度是第一条的两倍。在终端按 Ctrl+C 关闭绘图服务。

把第二个增益从 2 改成 3：

```bash
python first_order.py --gain 1 3 --show
```

第二条曲线现在趋近 3，5 秒时输出 `x=2.984539`。改变的是参数向量 `p`，方程和积分步长没有改变。无图形桌面的环境可以省略 `--show`，用下面的命令保存所有样本：

```bash
python first_order.py --gain 1 3 --output results
```

`results/first_order.csv` 有 51 行、3 列：时间、`gain=1` 的状态、`gain=3` 的状态；第一行是初态，最后一行是 5 秒时的结果。CSV 不带表头，列顺序与 `--gain` 一致。

## 为什么得到这些结果

块声明的方程是

$$
\dot{x}=-x+g u,\qquad x(0)=0,\qquad u=1.
$$

脚本选择步长 $\Delta t=0.1$ 秒的 Euler 积分，因此每步执行

$$
\begin{aligned}
x_{k+1}&=x_k+0.1(-x_k+g)\\
       &=0.9x_k+0.1g,\\
x_k&=g(1-0.9^k).
\end{aligned}
$$

50 步后 $t=5$ 秒，$x_{50}=g(1-0.9^{50})$，正好得到上面的数值。连续方程的解析解是 $x(t)=g(1-e^{-t})$；它与 Euler 离散轨迹略有差异，减小步长可降低这项积分误差。增益控制幅度，方程中 `-x` 的系数决定这里的时间尺度。

## 代码里的四个阶段

1. **声明**：`Plant` 声明状态 `x`、输入 `u`、参数 `gain` 和导数；`System` 连接输入并导出 `response`。这里处理的是符号信号。
2. **准备与生成**：`compiler.prepare` 固定步长和积分器；`compiler.compile(..., target=targets.numpy)` 生成 NumPy 目标；`runtime.bind` 创建可调用的实例。
3. **运行**：变量视图用完整路径构造 `x/xd/u/p`。`discrete_fn` 返回新状态；循环必须把它们传入下一步，模型不会替你保存当前仿真状态。
4. **观察**：`model.y.read(..., by="path")` 取出根输出，Plot 显示曲线，`--output` 保存 CSV。

`Root.plant::x` 是 `Root` 系统下 `plant` 块的状态；`Root::u` 和 `Root::response` 是根系统端口。即使没有离散状态，也要把 `model.xd.build()` 得到的空向量传给执行函数。

## 下一步

- [声明式建模](concepts/modeling.md)：理解状态、参数、方程和组合连线。
- [混合系统：运行、记录与回读](tutorials/hybrid-system.md)：加入离散状态，保存 Parquet 并按路径读回。
- [深度指南](index.md#按顺序理解一条仿真流水线)：从声明到多目标交付逐步深入。
- [示例](../examples/index.md)：按任务和难度选择可运行脚本。
