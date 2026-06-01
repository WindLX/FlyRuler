# Env Python API

`fly_ruler_env` 是 FlyRuler 的强化学习环境接口包。它接受 `fly_ruler_std` 编译好的模型，生成面向 RL 训练的无状态环境，提供 `reset` 和 `step` 接口，并同时支持 NumPy 与 JAX 函数式编程生态。

## 设计原则

- **无状态（Stateless）**：环境类本身不维护状态，所有状态通过 `State` 对象外部传递和回传。
- **按 backend 拆分**：`NumpyEnv`、`CasADiEnv`、`JaxEnv` 各自接受对应 backend 编译的模型，类型完全显式。
- **函数式风格**：`step(state, u) -> (next_state, info)` 纯函数语义，`JaxEnv` 天然兼容 `jax.vmap`、`jax.jit` 与 `jax.lax.scan`。
- **原生加速**：`CasADiEnv` / `CasADiVectorizedEnv` 自动通过 codegen 编译为 C++ 原生模块。

## 导入

```python
from fly_ruler_env import (
    State,
    NumpyEnv,
    CasADiEnv,
    JaxEnv,
    CasADiVectorizedEnv,
    JaxVectorizedEnv,
)
```

::: tip JAX 是可选依赖
`JaxEnv` / `JaxVectorizedEnv` 依赖 `fly_ruler_std` 的 `JAXBackend`。使用前请先安装：

```bash
uv add "fly-ruler-std[jax]"
```
:::

## `State`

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

`State` 是泛型容器，`ArrayT` 为 `np.ndarray`（`NumpyEnv` / `CasADiEnv`）或 `jnp.ndarray`（`JaxEnv`）。

## 单环境

### `NumpyEnv`

```python
from fly_ruler_env import NumpyEnv

env = NumpyEnv(model)  # model 需由 NumpyBackend 编译
state = env.reset(p=p)
new_state, info = env.step(state, np.array([0.5]))
```

### `JaxEnv`

```python
from fly_ruler_env import JaxEnv

env = JaxEnv(model)  # model 需由 JAXBackend 编译
state = env.reset(p=p)
new_state, info = env.step(state, jnp.array([0.5]))
```

### `CasADiEnv`

```python
from fly_ruler_env import CasADiEnv

env = CasADiEnv(model)  # model 需由 CasADiBackend 编译
# 自动通过 codegen 生成原生 C++ 模块（默认 batch_size=1）
state = env.reset(p=p)
new_state, info = env.step(state, np.array([0.5]))
```

可选传入 `CodegenConfig` 控制代码生成行为：

```python
from fly_ruler_std.codegen import CodegenConfig

env = CasADiEnv(model, codegen_config=CodegenConfig(build_type="Debug"))
```

## 向量化环境

### `JaxVectorizedEnv`

```python
from fly_ruler_env import JaxVectorizedEnv

env = JaxVectorizedEnv(model, num_envs=16)
p_batch = jnp.tile(p, (16, 1))
state = env.reset(p=p_batch)  # state.x.shape == (16, n_x)
new_state, info = env.step(state, jnp.ones((16, n_u)) * 0.5)
```

### `CasADiVectorizedEnv`

```python
from fly_ruler_env import CasADiVectorizedEnv

env = CasADiVectorizedEnv(model, num_envs=16)
# 自动编译为 OpenMP batch C++（默认 batch_size=num_envs）
state = env.reset(p=p_batch)
new_state, info = env.step(state, u_batch)
```

## 后端支持矩阵

| Backend         | 单环境      | 向量化                | 加速方式        |
| --------------- | ----------- | --------------------- | --------------- |
| `NumpyBackend`  | `NumpyEnv`  | —                     | 纯 Python NumPy |
| `JAXBackend`    | `JaxEnv`    | `JaxVectorizedEnv`    | JIT / GPU       |
| `CasADiBackend` | `CasADiEnv` | `CasADiVectorizedEnv` | C++ / OpenMP    |

## 相关页面

- [Std Python API](/api/std-api)
- [原生代码生成（Codegen）](/api/std-api#fly_ruler_std-codegen-原生代码生成)
