# FlyRuler Std

`fly_ruler_std` 是 FlyRuler 的 Python 标准库。它建立在 `fly_ruler_core` 之上，负责提供建模、仿真与结果记录所需的标准组件与运行时工具。

## 功能概览

- 多后端数学抽象
- 标准 Block 库
- 固定步长显式 ODE 积分器与运行时工具
- Parquet 结果记录
- 标准 Block 参数默认值，缺省运行时避免常见除零/非法限幅
- 面向示例和测试的参考实现

## 模块结构

| 模块            | 职责                                   |
| --------------- | -------------------------------------- |
| `backends`      | NumPy、CasADi、JAX 等后端抽象          |
| `blocks`        | 标准 Block 定义                        |
| `codegen`       | CasADi 模型 → 原生 C++ 代码生成        |
| `libs`          | 数学与工程工具函数                     |
| `runtime`       | Recorder、调试与运行时支持             |
| `integrator.py` | 积分器封装                             |
| `examples`      | 示例程序                               |

## 安装

### 工作区开发

```bash
cd packages/fly_ruler_std
just setup
```

### Python 包使用

```bash
# 基础安装（不含 JAX）
uv add fly-ruler-std

# 若需 JAX 后端（GPU 加速 / 自动微分 / vmap）
uv add "fly-ruler-std[jax]"
```

> **注意**：JAX 是可选依赖。未安装 `jax` 时，`JAXBackend` 不可用，但 `NumpyBackend` 与 `CasADiBackend` 不受影响。

## 使用

### 1. 创建系统

```python
from fly_ruler_core import System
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
from fly_ruler_core import Compiler, CompilerSpec
from fly_ruler_std.integrator import EulerIntegrator

model = Compiler(CompilerSpec(integrator_cls=EulerIntegrator, dt=0.01)).compile(system)
```

编译后的模型推荐通过顶层变量空间构造和读取数据：

```python
p = model.p.build({"A": A, "B": B, "C": C, "D": D})
u = model.u.build({"control_input": 0.5})
outputs = model.y.read(y)
```

### 4. 原生代码生成（可选）

若模型使用 `CasADiBackend` 编译，可进一步生成 C++ 原生实现，
获得更高执行效率并支持 OpenMP 批量化：

```python
from fly_ruler_std.codegen import codegen, CodegenConfig

# 单例 native 模型
native = codegen(model, CodegenConfig(batch_size=1))
x_next, xd_next, y, mon = native.discrete_fn(t, x, xd, u, p)

# OpenMP 批量 native 模型（batch_size 编译时固定）
native_batch = codegen(
    model,
    CodegenConfig(vectorize=True, batch_size=16, num_threads=4),
)
# 输入增加 batch 维度：x.shape == (16, n_x)
x_next_b, xd_next_b, y_b, mon_b = native_batch.discrete_fn(t, x_b, xd_b, u_b, p_b)
```

关键特性：
- `codegen()` 将 `continuous_fn`、`discrete_fn`、`constrain_fn` 全部下沉到 C++
- 基于内容哈希的缓存机制，相同模型重复调用直接加载缓存
- 构建时显式绑定当前运行 `codegen()` 的 Python 解释器，避免 CMake 误选系统 Python
- 自动检测 OpenMP 依赖，无 OpenMP 时回退到串行执行

### 5. 记录仿真结果

```python
from fly_ruler_std.runtime import Recorder

recorder = Recorder(model, output_dir="./results")
recorder.record(step=0, time=0.0, x=x, y=y, u=u)
recorder.save()
```

## 主要能力

### Codegen

`fly_ruler_std.codegen` 提供将 `CasADiBackend` 编译产物转换为原生 C++
实现的能力：

| 功能              | 说明                                    |
| ----------------- | --------------------------------------- |
| `codegen()`       | 顶层 API：CompiledModel → NativeCompiledModel |
| `CodegenConfig`   | 配置：vectorize、batch_size、num_threads、build_type、cache_dir |
| `NativeCompiledModel` | 子类，字段与原 CompiledModel 完全一致，backend 替换为 NumpyBackend |

生成流程：
1. 用 `CasADiBackend.to_function()` 将 Python 闭包追踪为 `ca.Function`
2. `ca.CodeGenerator` 生成 `combined.c` + `combined.h`
3. 渲染 `wrapper.cpp`（pybind11 numpy binding）和 `CMakeLists.txt`
4. CMake 使用 `sys.executable` 对应的 Python 编译 `.so`
5. 动态加载并构造 `NativeCompiledModel`

缓存 key 由 CasADi 生成的 C 源码和 codegen 配置共同决定。core 会稳定系统级
输入/输出布局，因此同一模型跨进程重复 codegen 时应命中缓存。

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

标准 Block 的参数都声明了默认值。默认策略尽量保持中性且数值安全：

- 物理常量使用常见工程默认值，例如 `g0=9.80665`
- 矩阵模型默认静止系统，`A/B/D=0`，`C` 为可用的矩形单位阵
- 限幅类参数使用较大的有限边界，避免默认把信号夹到 0
- 会参与除法的参数使用非零默认值，例如质量、惯量、时间常数、翼展

用户仍应在真实模型中用 `model.p.build({...})` 覆盖物理参数；默认值主要用于
快速原型、测试和避免缺省参数造成的无意义 warning。

### Runtime

运行时工具当前重点是：

- `Recorder`
- 积分器支持
- 与编译结果协同的运行时调用

### Integrators

`fly_ruler_std.integrator` 提供固定步长显式 ODE 方法。普通状态按欧氏空间积分；`SO3` 状态以 unit quaternion 存储，并自动使用 Lie group / RKMK 形式推进：

| 类 / 方法名 | 阶数 | 说明 |
| ----------- | ---- | ---- |
| `EulerIntegrator` / `euler` | 1 | 显式 Euler |
| `MidpointIntegrator` / `midpoint` | 2 | 显式 midpoint |
| `HeunIntegrator`, `ODE2Integrator` / `heun`, `ode2` | 2 | Heun 显式梯形法 |
| `BogackiShampineIntegrator`, `ODE3Integrator` / `bogacki_shampine`, `ode3` | 3 | Bogacki-Shampine |
| `RK4Integrator` / `rk4` | 4 | 经典四阶 Runge-Kutta |
| `DormandPrince5Integrator`, `ODE5Integrator` / `dormand_prince5`, `dopri5`, `ode5` | 5 | Dormand-Prince 5 |
| `DormandPrince8Integrator`, `ODE8Integrator` / `dormand_prince8`, `dop853`, `ode8` | 8 | DOP853 / Dormand-Prince 8 |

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
just example-codegen
```

### 添加新 Block

建议流程：

1. 在合适的 `blocks/` 子模块中新增文件
2. 定义配置对象与结构
3. 为每个 `declare_param()` 提供合理 `default`
4. 保持 backend 无关实现
5. 补充测试
6. 在注册表中登记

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

- [x] trim
- [x] linearize
- [x] codegen (CasADi → native C++ with OpenMP batch)
- [ ] debugger
- [x] jax 为可选依赖