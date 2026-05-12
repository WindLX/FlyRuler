# FlyRuler Env

`fly_ruler_env` 是 FlyRuler 的强化学习环境接口包。它接受 `fly_ruler_std` 构建好的模型，
生成面向 RL 训练的无状态环境，提供 `reset` 和 `step` 接口，并对齐 JAX 函数式编程生态。

## 设计原则

- **无状态（Stateless）**：环境类本身不维护状态，所有状态通过 `State` 对象外部传递和回传。
- **JAX 为中心**：`State` 的所有数组字段均为 `jnp.ndarray`，非 JAX backend 的模型会自动转换。
- **函数式风格**：`step(state, u) -> (next_state, info)` 纯函数语义，天然兼容 `jax.vmap`、
  `jax.jit` 与 `jax.lax.scan`。
- **可选原生加速**：传入 CasADi 模型时可开启 `codegen`，自动编译为 C++ 原生模块执行。

## 功能概览

| 功能 | 说明 |
|------|------|
| `FlyRulerEnv` | 单环境接口，支持 NumPy / JAX / CasADi backend |
| `FlyRulerVectorizedEnv` | 向量化环境，JAX 用 `vmap`，CasADi 用 OpenMP batch codegen |
| `State` | 环境状态命名元组，含 `x, xd, p, u, y, monitor` 等 JAX 数组 |
| 自动类型转换 | NumPy / CasADi 数组在 reset / step 时自动转为 `jnp.ndarray` |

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

### 2. 创建环境

```python
from fly_ruler_env import FlyRulerEnv

env = FlyRulerEnv(model)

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

### 3. 向量化环境

```python
from fly_ruler_env import FlyRulerVectorizedEnv

# JAX backend 自动使用 jax.vmap
env = FlyRulerVectorizedEnv(model, num_envs=16)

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

# 单环境 —— 编译为 native C++
env = FlyRulerEnv(model, use_codegen=True)

# 向量化环境 —— 编译为 OpenMP batch native C++
venv = FlyRulerVectorizedEnv(model, num_envs=16, use_codegen=True)
```

## API 说明

### `State`

```python
from fly_ruler_env import State

State(
    step_count: jnp.ndarray,  # 步数计数器
    t: jnp.ndarray,           # 当前时间
    x: jnp.ndarray,           # 连续状态
    xd: jnp.ndarray,          # 离散状态
    p: jnp.ndarray,           # 参数
    u: jnp.ndarray,           # 当前控制输入
    y: jnp.ndarray,           # 观测输出
    monitor: jnp.ndarray,     # 监控信号
    custom_data: dict[str, jnp.ndarray] | None = None,
)
```

所有数组字段均为 `jnp.ndarray`，可直接参与 JAX 变换。

### `FlyRulerEnv`

```python
FlyRulerEnv(
    model: CompiledModel,
    *,
    use_codegen: bool = False,        # 仅对 CasADiBackend 生效
    codegen_config: CodegenConfig | None = None,
)
```

| 方法 | 签名 | 说明 |
|------|------|------|
| `reset` | `(*, x, xd, p, u, custom_data) -> State` | 初始化环境状态，缺失字段自动零初始化 |
| `step` | `(state, u) -> (State, dict)` | 执行一步仿真，返回新状态与 info |

### `FlyRulerVectorizedEnv`

```python
FlyRulerVectorizedEnv(
    model: CompiledModel,
    *,
    num_envs: int,
    use_codegen: bool = False,
    codegen_config: CodegenConfig | None = None,
)
```

向量化环境要求 backend 为 `JAXBackend` 或 `CasADiBackend`（后者需开启 `use_codegen`）。
`reset` 与 `step` 的数组字段 shape 为 `(num_envs, dim)`。

## 后端支持矩阵

| Backend | 单环境 | 向量化 | 加速方式 |
|---------|--------|--------|----------|
| `NumpyBackend` | ✅ | ❌ | — |
| `JAXBackend` | ✅ | ✅（`jax.vmap`） | JIT / GPU |
| `CasADiBackend` | ✅ | ✅（`use_codegen=True`） | C++ OpenMP |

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
├── fly_ruler_std  (模型构建、backend、codegen)
│   └── fly_ruler_core  (编译器、System、CompiledModel)
└── jax[cuda12]    (JAX 数组与变换)
```
