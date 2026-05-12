# FlyRuler Env

`fly_ruler_env` 是 FlyRuler 的强化学习环境接口包。它接受 `fly_ruler_std` 编译好的模型，
生成面向 RL 训练的无状态环境，提供 `reset` 和 `step` 接口，并同时支持 NumPy 与 JAX
函数式编程生态。

## 设计原则

- **无状态（Stateless）**：环境类本身不维护状态，所有状态通过 `State` 对象外部传递和回传。
- **按 backend 拆分**：`NumpyEnv`、`CasADiEnv`、`JaxEnv` 各自接受对应 backend 编译的模型，
  类型完全显式，无需运行时转换。
- **函数式风格**：`step(state, u) -> (next_state, info)` 纯函数语义，`JaxEnv` 天然兼容
  `jax.vmap`、`jax.jit` 与 `jax.lax.scan`。
- **原生加速**：`CasADiEnv` / `CasADiVectorizedEnv` 自动通过 codegen 编译为 C++ 原生模块。

## 功能概览

| 类 | 接受的 Backend | 返回数组类型 | 说明 |
|------|--------------|------------|------|
| `NumpyEnv` | `NumpyBackend` | `np.ndarray` | 单环境，直接使用 Python NumPy 执行 |
| `CasADiEnv` | `CasADiBackend` | `np.ndarray` | 单环境，自动 codegen 为 C++ |
| `JaxEnv` | `JAXBackend` | `jnp.ndarray` | 单环境，JAX 执行 |
| `CasADiVectorizedEnv` | `CasADiBackend` | `np.ndarray` | 向量化，codegen + OpenMP batch |
| `JaxVectorizedEnv` | `JAXBackend` | `jnp.ndarray` | 向量化，`jax.vmap` |

## 安装

### 工作区开发

```bash
cd packages/fly_ruler_env
just setup
```

### Python 包使用

```bash
uv add fly-ruler-env
```

## 快速开始

### 1. 构建模型

首先使用 `fly_ruler_core` + `fly_ruler_std` 创建并编译系统：

```python
import numpy as np
from fly_ruler_core import Compiler, CompilerSpec, System
from fly_ruler_std.backends import JAXBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import RK4Integrator

system = System(JAXBackend, name="plant")
ss = system.add_block(
    StateSpace,
    name="ss",
    config=StateSpace.Config(xdim=2, udim=1, ydim=1),
)
system.expose_input("control_input", ss.u)
system.expose_output("position", ss.y)

model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(system)
```

### 2. 创建单环境

```python
from fly_ruler_env import JaxEnv

env = JaxEnv(model)

# 设置参数
p = model.build_p({
    ss.A.path: np.array([[0.0, 1.0], [-4.0, -1.2]]),
    ss.B.path: np.array([[0.0], [1.0]]),
    ss.C.path: np.array([[1.0, 0.0]]),
    ss.D.path: np.array([[0.0]]),
})

state = env.reset(p=p)
print(state.x.shape)   # (2,)
print(state.y.shape)   # (1,)

new_state, info = env.step(state, jnp.array([0.5]))
print(new_state.step_count)  # Array(1, dtype=int32)
print(new_state.t)           # Array(0.01, dtype=float32)
```

### 3. 向量化环境（JAX）

```python
from fly_ruler_env import JaxVectorizedEnv

env = JaxVectorizedEnv(model, num_envs=16)

# 批量参数 —— shape: (16, n_parameters)
p_batch = jnp.tile(p, (16, 1))
state = env.reset(p=p_batch)
print(state.x.shape)  # (16, 2)

# 批量控制输入 —— shape: (16, n_inputs)
u_batch = jnp.ones((16, 1)) * 0.5
new_state, info = env.step(state, u_batch)
print(new_state.x.shape)  # (16, 2)
```

### 4. CasADi 模型 + 原生代码生成

```python
from fly_ruler_std.backends import CasADiBackend
from fly_ruler_std.codegen import CodegenConfig

system = System(CasADiBackend, name="plant")
# ... 同上构建 ...
model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(system)

# 单环境 —— 自动编译为 native C++
env = CasADiEnv(model)

# 向量化环境 —— 编译为 OpenMP batch native C++
venv = CasADiVectorizedEnv(model, num_envs=16)
```

### 5. NumPy 模型（纯 Python）

```python
from fly_ruler_std.backends import NumpyBackend
from fly_ruler_env import NumpyEnv

system = System(NumpyBackend, name="plant")
# ... 同上构建 ...
model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(system)

env = NumpyEnv(model)
state = env.reset(p=p)
new_state, info = env.step(state, np.array([0.5]))
```

## API 说明

### `State`

```python
from fly_ruler_env import State

State(
    step_count: ArrayT,  # 步数计数器
    t: ArrayT,           # 当前时间
    x: ArrayT,           # 连续状态
    xd: ArrayT,          # 离散状态
    p: ArrayT,           # 参数
    u: ArrayT,           # 当前控制输入
    y: ArrayT,           # 观测输出
    monitor: ArrayT,     # 监控信号
    custom_data: dict[str, ArrayT] | None = None,
)
```

`State` 是泛型容器，`ArrayT` 为 `np.ndarray`（`NumpyEnv` / `CasADiEnv`）或
`jnp.ndarray`（`JaxEnv`）。

### `NumpyEnv`

```python
NumpyEnv(model: CompiledModel[np.ndarray])
```

| 方法 | 签名 | 说明 |
|------|------|------|
| `reset` | `(*, x, xd, p, u, custom_data) -> State[np.ndarray]` | 初始化状态，缺失字段自动零初始化 |
| `step` | `(state, u) -> (State[np.ndarray], dict)` | 执行一步仿真 |

### `JaxEnv`

```python
JaxEnv(model: CompiledModel[jnp.ndarray])
```

签名与 `NumpyEnv` 相同，数组类型为 `jnp.ndarray`，兼容 JAX 变换。

### `CasADiEnv`

```python
CasADiEnv(
    model: CompiledModel[ca.SX],
    codegen_config: CodegenConfig | None = None,
)
```

`codegen_config` 用于控制 C++ 代码生成行为；默认 `batch_size=1`。

### `JaxVectorizedEnv`

```python
JaxVectorizedEnv(model: CompiledModel[jnp.ndarray], num_envs: int)
```

内部使用 `jax.vmap(model.discrete_fn, in_axes=(None, 0, 0, 0, 0))` 实现向量化。
`reset` / `step` 的数组 shape 为 `(num_envs, dim)`。

### `CasADiVectorizedEnv`

```python
CasADiVectorizedEnv(
    model: CompiledModel[ca.SX],
    num_envs: int,
    codegen_config: CodegenConfig | None = None,
)
```

默认 `CodegenConfig(vectorize=True, batch_size=num_envs)`，编译为 OpenMP 并行 C++。

## 后端支持矩阵

| Backend | 单环境 | 向量化 | 加速方式 |
|---------|--------|--------|----------|
| `NumpyBackend` | `NumpyEnv` | — | 纯 Python NumPy |
| `JAXBackend` | `JaxEnv` | `JaxVectorizedEnv` | JIT / GPU |
| `CasADiBackend` | `CasADiEnv` | `CasADiVectorizedEnv` | C++ / OpenMP |

## 开发

```bash
# 运行测试
just test

# 代码检查
just check

# 自动修复
just fix
```

## 依赖关系

```
fly_ruler_env
├── fly_ruler_core
└── fly_ruler_std
```
