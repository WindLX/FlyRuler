# RL Python API

`fly_ruler_rl` 将 `fly_ruler_core.CompiledModel` 包装为无状态强化学习环境，
提供 `reset` / `step` 接口，并支持 NumPy、JAX 与 CasADi native codegen。

## 导入

```python
from fly_ruler_rl import (
    State,
    NumpyEnv,
    CasADiEnv,
    JaxEnv,
    CasADiVectorizedEnv,
    JaxVectorizedEnv,
)
```

## `State`

```python
State(
    step_count: ArrayT,
    t: ArrayT,
    x: ArrayT,
    xd: ArrayT,
    p: ArrayT,
    u: ArrayT,
    y: ArrayT,
    effects: ArrayT,
    custom_data: dict[str, ArrayT] | None = None,
)
```

`ArrayT` 为 `np.ndarray`（`NumpyEnv` / `CasADiEnv`）或 `jnp.ndarray`
（`JaxEnv`）。

## 单环境

```python
env = NumpyEnv(model)   # model.backend is fr.backends.numpy
env = JaxEnv(model)     # model.backend is fr.backends.jax
env = CasADiEnv(model)  # model.backend is fr.backends.casadi

state = env.reset(p=p)
next_state, info = env.step(state, u)
```

`info["effects"]` 与 `next_state.effects` 指向同一步的 effects 向量。

## 向量化环境

```python
env = JaxVectorizedEnv(model, num_envs=16)
env = CasADiVectorizedEnv(model, num_envs=16)

state = env.reset(p=p_batch)
next_state, info = env.step(state, u_batch)
```

批量输入输出 shape 为 `(num_envs, dim)`。

## 后端支持矩阵

| Backend | 单环境 | 向量化 | 加速方式 |
|---|---|---|---|
| `fr.backends.numpy` | `NumpyEnv` | — | Python NumPy |
| `fr.backends.jax` | `JaxEnv` | `JaxVectorizedEnv` | JAX / GPU |
| `fr.backends.casadi` | `CasADiEnv` | `CasADiVectorizedEnv` | C++ / OpenMP |

## 模型契约

`fly_ruler_rl` 依赖标准 `CompiledModel` 契约：

```python
x, xd, y, effects = model.discrete_fn(t, x, xd, u, p)
xdot, xd_next, y, effects = model.continuous_fn(t, x, xd, u, p)
```

`step()` 使用 `discrete_fn` 直接更新 `x`、`xd`、`y` 和 `effects`。
