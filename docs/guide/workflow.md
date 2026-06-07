# 端到端工作流

本文演示一个完整的 FlyRuler 仿真工作流：从零搭建系统、编译模型、推进仿真、输出数据、可视化结果。

## 场景：二阶阻尼振荡器

以经典的质量-弹簧-阻尼系统为例：

$$
\ddot{x} + 2\zeta\omega_n \dot{x} + \omega_n^2 x = u
$$

其中 $\omega_n = 2.0$、$\zeta = 0.3$，控制输入 $u$ 为阶跃信号。

## 第一步：构建 System

```python
import fly_ruler_core as fr
from fly_ruler_core import NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace

@fr.system
def Demo():
    u = fr.input("control_input", (1,))
    ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), key="plant")
    u >> ss.u
    fr.export(position=ss.y)

builder = Demo(name="demo")
```

- `@fr.system` 创建系统声明函数
- `StateSpace(Config(...), key="plant")` 实例化一个二阶 StateSpace Block
- `fr.input(...)` 声明系统级输入，`fr.export(...)` 声明系统输出
- `>>` 操作符连接信号

> **查看拓扑**：可以用 Graph 工具可视化系统结构：
> ```python
> from fly_ruler_core import dump_system_to_file
> dump_system_to_file(builder, "demo_system.json")
> ```
> 然后 `fr-graph serve --file demo_system.json` 在浏览器中查看交互式节点图。详见 [Graph 工具](/guide/graph)。

## 第二步：编译模型

```python
from fly_ruler_core import Compiler, CompilerSpec, NumpyBackend

model = Compiler(
    CompilerSpec(integrator="rk4", dt=0.01, codegen_backend="numpy")
).compile(builder, NumpyBackend)
```

`CompilerSpec` 指定积分方法（`"rk4"`）、时间步长（`dt=0.01`）和代码生成后端（`"numpy"`）。编译输出 `CompiledModel`，它是后续所有仿真的入口。

## 第三步：设置参数和初值

```python
import numpy as np

omega = 2.0
zeta = 0.3

A = np.array([[0.0, 1.0], [-(omega**2), -2 * zeta * omega]])
B = np.array([[0.0], [1.0]])
C = np.array([[1.0, 0.0]])
D = np.array([[0.0]])

p = model.p.build({
    "A": A,
    "B": B,
    "C": C,
    "D": D,
})

x = model.x.build({"x": np.array([1.0, 0.0])})  # 初值
xd = model.xd.build()  # 离散状态初值（本例无离散状态）
```

- `model.p.build(...)` 按顶层参数名填充参数
- `model.x.build(...)` 按顶层状态名设置连续状态初值
- `model.u.names()`、`model.y.names()` 可以查看模型公开输入和输出

> **提示**：标准 Block 已声明安全默认值。快速原型时可以直接写 `p = model.p.build({})`，缺失的参数会自动填充。真实模型建议显式覆盖物理参数。

## 第四步：推进仿真

```python
discrete_fn = model.discrete_fn
T = 5.0
steps = int(T / 0.01)

# discrete_fn 返回多步轨迹
xs, ys, effects_list = discrete_fn(
    0.0, x, xd,
    model.u.build({"control_input": 1.0}),
    p,
    n_steps=steps,
)

# 读取最后一步的输出
outputs = model.y.read(ys[-1])
```

- `discrete_fn(t, x, xd, u, p, n_steps=...)` 执行多步仿真，返回状态轨迹 `xs`、输出轨迹 `ys` 和效果轨迹 `effects_list`
- `model.u.build(...)` 构造输入向量，`model.y.read(...)` 读取输出

## 第五步：用 Recorder 输出 Parquet

```python
from fly_ruler_std.runtime import Recorder

recorder = Recorder(model, output_dir="./results")

for i in range(steps):
    t = i * 0.01
    u_val = 1.0 if t > 1.0 else 0.0  # 1s 时阶跃
    u = model.u.build({"control_input": u_val})

    x, xd, y, effects = model.continuous_fn(t, x, xd, u, p)

    recorder.record(
        step=i, time=t,
        x=model.backend.asarray(x),
        y=model.backend.asarray(y),
        u=model.backend.asarray(u),
        batch_idx=0,
    )

recorder.save()
```

`Recorder.save()` 会在 `output_dir` 中生成 `simulation_data.parquet` 和 `simulation_data_metadata.json`。

批量仿真可以使用 `recorder.record_batch(times, x_batch, y_batch, u_batch)` 一次写入整个 batch。

## 第六步：可视化

```bash
cd toolkit/fly_ruler_plot
pnpm install
pnpm dev --data-dir ../../packages/fly_ruler_std/results
```

在浏览器中打开 `http://127.0.0.1:5173`，从变量树拖入信号到图表即可查看曲线。详细用法看 [Plot 工具](/guide/plot)。

## 完整可运行脚本

以上代码的合并版本（可直接 `python` 执行）参见仓库中的 `packages/fly_ruler_std/examples/plot_demo.py`。

## 下一步

- 想用更复杂的动力学模型：看 [RigidBody6DOF](/guide/blocks/physics/rigid-body-6dof)
- 需要配平工作点：看 [TrimSolver](/guide/runtime/trim-solver)
- 想了解编译器内部：看 [编译器](/dev/core/compiler)
