# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目定位

`fly_ruler_std` 是 FlyRuler 的 **Python 标准库**，建立在 `fly_ruler_core`（Rust 内核 + PyO3 绑定）之上，提供建模、仿真与结果记录所需的标准组件与运行时工具。

## 开发命令

所有命令通过 `just` 执行，项目使用 `uv` 管理依赖：

```bash
cd packages/fly_ruler_std

just setup              # uv sync --all-extras，安装含可选依赖
just test               # 运行全部测试
just test-libs          # libs 测试
just test-blocks        # blocks 测试
just test-runtime       # runtime 测试
just test-codegen       # codegen 测试
just test-single <path> # 运行单个测试文件
just check              # ruff lint + format check + mypy
just fmt                # ruff format
just fix                # ruff check --fix + format
just examples-recorder  # 运行 recorder 示例
just examples-codegen   # 运行 codegen 示例
```

运行单个测试的方法：
```bash
uv run pytest tests/blocks/test_signal_blocks.py -v
uv run pytest tests/libs/test_rotation.py::TestQuaternionMultiply -v
```

## 核心架构

### Block 体系（`blocks/`）

Block 通过 `fly_ruler_core` 的 `@fr.block` 装饰器定义，使用 Signal-first API：

```python
@fr.block
def MyBlock(cfg: Config = ...):
    x = fr.state("x", (n,))
    u = fr.input("u", (m,))
    ...
    fr.output("y", y, dim=(k,))
    fr.dynamics({x: dx})          # 连续动力学
    fr.next_step({d: next_d})     # 离散动力学
    fr.constrain({x: clip(x)})    # 约束
```

**关键变化（与旧 API 对比）**：
- `fr.output(name, expr)` 直接写入 builder，无需 `return fr.io()`
- `fr.dynamics({})`、`fr.constrain({})`、`fr.next_step({})` 直接声明
- 函数体不需要 `return`

当前类别：

- `physics/` — `ConstantGravity`, `WGS84Gravity`, `RigidBody6DOF`
- `continous/` — `StateSpace`, `TransferFunction`, `BoundedIntegrator`, `Derivative`, `ZeroPole`
- `discrete/` — `Delay`, `Memory`
- `actuator/` — `SimpleActuator`
- `wind/` —  `DrydenTurbulence`, `WindShear`, `SteadyWind`

### libs（`libs/`）

纯函数工具库，使用 `fr.math.*` 符号运算构建 Signal 表达式，仅在 `@fr.block` 内使用：

- `rotation.py` — 四元数工具（`Quaternion` 类）
- `coordinates.py` — 坐标变换（body/aero/NED/geodetic）
- `atmosphere.py` — US Standard Atmosphere 1976
- `units.py` — 单位转换
- `linear_system/` — 线性系统分析（纯 NumPy/scipy，无 core 依赖）

### 配平与线性化（`runtime/trim/`、`runtime/linearize/`）

两者均**要求 CasADi backend**（`CompilerSpec(backend=fr.backends.casadi)`）：

- **TrimSolver**：构建 NLP 问题（IPOPT），目标最小化 `u² + 未约束导数²`
- **LinearizationSolver**：在操作点计算 Jacobian 得 `(A, B, C, D)`

规格中的状态、输入、输出和参数均使用 `model.x.keys`、`model.u.keys`
等暴露的完整路径；短名称不再自动展开。

### Codegen（`codegen/`）

将 CasADi 编译的 `CompiledModel` 转换为 C++ 原生模块（`NativeCompiledModel`）：

```python
from fly_ruler_std.codegen import codegen, CodegenConfig
native = codegen(model, CodegenConfig(batch_size=1))
```

流程：CasADi → `ca.CodeGenerator` 生成 C → pybind11 wrapper + CMake → 编译 `.so` → 动态加载。

`NativeCompiledModel` 通过 `__getattr__` 转发到内部 `CompiledModel`，保持接口兼容。

### Recorder（`runtime/record/recorder.py`）

将仿真结果保存为 Parquet，列名格式 `category:name`（如 `x:plant.x[0]`），系统列 `batch`/`step`/`time`。

## 测试结构

- `tests/blocks/` — Block 编译与数值验证
- `tests/libs/` — libs 纯函数测试（纯 NumPy 数值实现，不依赖 core 编译）
- `tests/runtime/` — Recorder/Loader 测试
- `tests/codegen/` — CMake builder 测试
- `tests/integration/` — 集成测试

`conftest.py` 提供 `_NumpyMiniBackend` 和 `numpy_mini_backend` fixture。

## 与 fly_ruler_core 的交互

`fly_ruler_std` 是 `fly_ruler_core` 的消费者：

- 使用 `@fr.block`/`@fr.system` 定义拓扑
- 使用 `Compiler(CompilerSpec(...))` 编译模型，`compile()` 无需传 backend（从 spec 自动派发）
- `CompilerSpec.backend` 同时决定 codegen 后端和运行时 flat-vector 后端
- 编译产物 `CompiledModel` 提供 `continuous_fn`/`discrete_fn`/`constrain_fn`、`x`/`u`/`y`/`p` 变量空间
- `continuous_fn(t, x, xd, u, p) -> (xdot, xd_next, y, effects)`
- `discrete_fn(t0, x0, xd0, u, p, n_steps) -> (xs, ys, effects_list)`
- 通过 `model.p.build({...})` / `model.u.build({...})` / `model.y.read(y)` 构造和读取数据

## 代码规范

- Ruff: line-length 88, target py312, select `E,F,I,B,SIM`
- MyPy: python 3.12, pydantic plugin, `casadi`/`jax`/`scipy` 忽略 missing stubs
- pytest: testpaths `tests/`, addopts `-ra -q`
