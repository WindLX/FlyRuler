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
from fly_ruler_core import System
from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace

system = System(NumpyBackend, name="demo")

ss = system.add_block(
    StateSpace,
    name="plant",
    config=StateSpace.Config(xdim=2, udim=1, ydim=1),
)

system.add_input("control_input", dim=ss.u.dim)
system.connect(system.control_input, ss.u)
system.add_output("position", dim=ss.y.dim)
system.connect(ss.y, system.position)
```

- `System(NumpyBackend, name)` 创建系统，指定 NumPy 数值后端
- `add_block(...)` 实例化一个二阶 `StateSpace` Block
- `add_input / add_output` 创建系统级输入/输出端口，再用 `connect` 与内部 Block 端口关联

> **查看拓扑**：可以用 Graph 工具可视化系统结构：
> ```python
> from fly_ruler_core.serializers import dump_system_to_file
> dump_system_to_file(system, "demo_system.json")
> ```
> 然后 `fr-graph serve --file demo_system.json` 在浏览器中查看交互式节点图。详见 [Graph 工具](/guide/graph)。

## 第二步：编译模型

```python
from fly_ruler_core import Compiler, CompilerSpec
from fly_ruler_std.integrator import RK4Integrator

model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(system)
```

`CompilerSpec` 指定积分方法（`RK4Integrator`）和时间步长（`dt=0.01`）。编译输出 `CompiledModel`，它是后续所有仿真的入口。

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

for i in range(steps):
    t = model.backend.scalar(i * 0.01)
    u_val = 1.0 if t > 1.0 else 0.0  # 1s 时阶跃
    u = model.u.build({"control_input": u_val})

    x, xd, y, mon = discrete_fn(t, x, xd, u, p)
    outputs = model.y.read(y)
```

- `discrete_fn(t, x, xd, u, p)` 执行一个时间步，返回新的状态 `x`、离散状态 `xd`、输出 `y` 和监测值 `mon`
- `model.u.build(...)` 构造输入向量，`model.y.read(...)` 读取输出

## 第五步：用 Recorder 输出 Parquet

```python
from fly_ruler_std.runtime.record import Recorder

recorder = Recorder(model, output_dir="./results")

for i in range(steps):
    # ...仿真循环...
    recorder.record(
        step=i, time=i * 0.01,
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
