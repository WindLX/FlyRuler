# FlyRuler Std

`fly_ruler_std` 是 FlyRuler 的 Python 标准库。它建立在 `fly_ruler_core` 之上，负责提供建模、仿真与结果记录所需的标准组件与运行时工具。

## 功能概览

- 多后端数学抽象
- 标准 Block 库
- 积分器与运行时工具
- Parquet 结果记录
- 面向示例和测试的参考实现

## 模块结构

| 模块            | 职责                          |
| --------------- | ----------------------------- |
| `backends`      | NumPy、CasADi、JAX 等后端抽象 |
| `blocks`        | 标准 Block 定义               |
| `libs`          | 数学与工程工具函数            |
| `runtime`       | Recorder、调试与运行时支持    |
| `integrator.py` | 积分器封装                    |
| `example`       | 示例程序                      |

## 安装

### 工作区开发

```bash
cd packages/fly_ruler_std
just setup
```

### Python 包使用

```bash
uv add fly-ruler-std
```

## 使用

### 1. 创建系统

```python
from fly_ruler_core.core import System
from fly_ruler_std.backends import NumpyBackend

system = System(backend=NumpyBackend, name="Demo")
```

### 2. 添加标准 Block

```python
from fly_ruler_std.blocks.continous import StateSpace

plant = system.add_block(
    StateSpace,
    name="plant",
    config=StateSpace.Config(xdim=2, udim=1, ydim=1),
)
```

### 3. 编译并运行

```python
from fly_ruler_core import Compiler
from fly_ruler_std.integrator import EulerIntegrator

model = Compiler(system).compile(EulerIntegrator, dt=0.01)
```

### 4. 记录仿真结果

```python
from fly_ruler_std.runtime import Recorder

recorder = Recorder(model, output_dir="./results")
recorder.record(step=0, time=0.0, x=x, y=y, u=u)
recorder.save()
```

## 主要能力

### Backends

| 后端            | 用途                             |
| --------------- | -------------------------------- |
| `NumpyBackend`  | 调试、单元测试、快速原型         |
| `CasadiBackend` | 符号推导、优化、代码生成相关工作 |
| `JaxBackend`    | 高性能数值计算与自动微分         |

约束原则：

- Block 实现必须面向 backend 抽象编程
- 不要在 Block 逻辑中直接绑定 `numpy`、`casadi` 或 `jax`

### Blocks

当前主库覆盖的类别包括：

- `physics`
- `continous`
- `discrete`
- `connection`
- `actuator`
- `wind`

### Runtime

运行时工具当前重点是：

- `Recorder`
- 积分器支持
- 与编译结果协同的运行时调用

## 输出数据与 Plot 工具

`Recorder` 会把仿真结果保存为 Parquet 数据目录，供 `toolkit/fly_ruler_plot` 直接读取。

标准约定列包括：

- `batch`
- `step`
- `time`
- 形如 `x:...`、`y:...`、`u:...` 的变量列

## 开发

### 常用命令

```bash
cd packages/fly_ruler_std
just setup
just test
just check
just fmt
```

### 示例命令

```bash
just example-recorder
just example-ss
just example-plot
```

### 添加新 Block

建议流程：

1. 在合适的 `blocks/` 子模块中新增文件
2. 定义配置对象与结构
3. 保持 backend 无关实现
4. 补充测试
5. 在注册表中登记

## API 关注点

从使用者视角，最常接触的接口通常是：

- `fly_ruler_std.backends.*`
- `fly_ruler_std.blocks.*`
- `fly_ruler_std.integrator.*`
- `fly_ruler_std.runtime.Recorder`

如果要理解这些 API 如何建立在核心拓扑和编译结果之上，请结合：

- `packages/fly_ruler_core/README.md`
- `packages/fly_ruler_core/docs/ARCHITECTURE.md`

## 相关项目

- `fly_ruler_core`：内核
- `fly_ruler_plot`：结果检查工具
- `fly_ruler_docs`：正式文档站


## TODO

- [ ] trim
- [ ] linearize
- [ ] debugger