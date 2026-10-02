# RL 环境、状态与 Rollout API

本页覆盖 `fly_ruler_rl.envs`、`fly_ruler_rl.types` 和 `fly_ruler_rl.rollout`。算法网络见 [RL 算法与网络 API](/api/rl-algorithms-api)，实验与恢复见 [RL 训练基础设施 API](/api/rl-training-api)。

## 根包导出

```python
from fly_ruler_rl import (
    CasADiEnv,
    CasADiVectorizedEnv,
    DoneInfo,
    EnvSpec,
    FlyRulerEnv,
    FlyRulerVectorizedEnv,
    JaxEnv,
    JaxVectorizedEnv,
    NumpyEnv,
    State,
    StepInfo,
    Transition,
    never_done,
    x_observation,
    y_observation,
    zero_reward,
)
```

`ObsFn`、`RewardFn`、`DoneFn`、`ResetSampler`、`PolicyFn`、`Rollout` 与 rollout 函数从子模块导入：

```python
from fly_ruler_rl.rollout import Rollout, create_rollout_fn
from fly_ruler_rl.types import DoneFn, ObsFn, PolicyFn, ResetSampler, RewardFn
```

## `State[ArrayT]`

```python
State(
    step_count,
    t,
    x,
    xd,
    p,
    u,
    y,
    effects,
    custom_data=None,
)
```

`State` 是 frozen dataclass 和已注册的 JAX PyTree。所有标准字段共享同一 concrete array type：NumPy/CasADi-native 使用 `np.ndarray`，JAX 使用 JAX array。

| 字段 | 单环境典型 shape | 向量环境典型 shape | 说明 |
| --- | --- | --- | --- |
| `step_count` | `()` | `()` | wrapper 的全局单步计数；任务级异步 episode 计数应放入 `custom_data` |
| `t` | `()` | `()` | wrapper 的全局仿真时间 |
| `x` | `(n_x,)` | `(N,n_x)` | compiled continuous state |
| `xd` | `(n_xd,)` | `(N,n_xd)` | compiled discrete state |
| `p` | `(n_p,)` | `(N,n_p)` | compiled parameter vector |
| `u` | `(n_u,)` | `(N,n_u)` | 本状态对应的实际输入 |
| `y` | `(n_y,)` | `(N,n_y)` | exported output vector |
| `effects` | `(n_e,)` | `(N,n_e)` | compiled effect vector；`n_e == model.effects.total_size` |
| `custom_data` | 任务定义 | 每个 leaf 通常以 `N` 开头 | 动态任务 PyTree |

`custom_data=None` 与字典是不同的静态 TreeDef。JIT 中所有分支必须保持一致；不要在 rollout 中动态增删键。

## `FlyRulerEnv` 与 `FlyRulerVectorizedEnv`

这两个是泛型抽象基类。通常直接使用具体 backend 类，不自行继承。

### `reset()`

```python
state = env.reset(x=x0, xd=xd0, p=parameters, u=u0, custom_data=task_state)
```

所有参数可选：`x/xd/u` 缺省为后端零向量，`p` 缺省为 `model.p.default()`。vectorized 环境会把默认 parameter vector 复制到 batch。`reset()` 在 `t=0` 调用 continuous function 得到一致的初始 `y/effects`，但不执行积分，也不会增加 `step_count`。

### `step()`

```python
next_state, info = env.step(state, action)
```

`step()` 以 `state.t` 调用 discrete function，返回新的 `x/xd/y/effects`，保留 `p/custom_data`，写入 action 到 `u`，增加 `step_count` 和 `t`。标准 `info` 当前只保证 `{"effects": effects}`。

环境是无状态 wrapper：Python 对象内部不保存 episode state，所有动态数据都必须在 `State` 或调用方 carry 中。

## Backend 类

### `NumpyEnv(model)`

要求 `model.backend is fly_ruler_core.backends.numpy`。适合 reference、调试和小规模非 JIT 仿真。

### `JaxEnv(model)`

要求 JAX compiled model。`step()` 保持 JAX traceable，可由调用方组合进 `jit/scan/grad`。

### `JaxVectorizedEnv(model, num_envs)`

内部对 continuous/discrete function 使用 `jax.vmap`，输入状态与 action 的第 0 维必须为固定 `num_envs`。

### `CasADiEnv(model, codegen_config=None)`

要求 CasADi compiled model。构造时通过 `fly_ruler_core.codegen.codegen` 生成 native NumPy callable；默认 `NativeCodegenSpec(batch_size=1)`。

### `CasADiVectorizedEnv(model, num_envs, codegen_config=None)`

默认生成 `NativeCodegenSpec(batch_size=num_envs)`；`batch_size > 1` 自动启用批量 wrapper。batch size 是 native artifact 的固定属性，不能在运行时改变。

backend 不匹配时所有具体类立即抛 `TypeError`，不做隐式 recompilation。

## `EnvSpec`

```python
spec = EnvSpec(
    obs_dim=17,
    action_dim=4,
    action_low=jnp.full((4,), -1.0),
    action_high=jnp.full((4,), 1.0),
)
bounded = spec.clip_action(action)
```

字段 `action_low/action_high/obs_low/obs_high` 可为 `None`。`clip_action()` 只有在两个 action bound 都存在时才执行 `jnp.clip`；它不完成单位或物理 actuator 映射。

## Hook Protocol

### `ObsFn`

签名为 `(State[jax.Array]) -> jax.Array`。`y_observation` 返回 `state.y`，`x_observation` 返回 `state.x`。

### `RewardFn[EnvInfoT]`

签名为 `(state, action, candidate_next_state, env_info) -> (reward, metrics)`。reward 必须是 scalar JAX array；metrics 是静态键的 `dict[str,jax.Array]`。

### `DoneFn[EnvInfoT]`

签名与 reward 相同输入，返回 `DoneInfo`。`never_done` 是全 false 实现。

### `ResetSampler`

签名为 `(key) -> State[jax.Array]`。必须显式消费或忽略 PRNG key，输出结构和 shape 固定。

### `PolicyFn`

签名为 `(obs, key) -> (action, metrics)`。通用 rollout 不要求特定网络类。

## `DoneInfo`

```python
DoneInfo(done, success, failure, timeout)
```

四个字段均为 boolean JAX array。`done` 控制 auto-reset；`success/failure/timeout` 用于解释终止原因并写入 transition。`DoneInfo.false()` 适合持续任务。

推荐保证：

```python
done == (success | failure | timeout)
```

若任务允许其它终止类型，可以放宽，但应在 metrics 中解释。

## `Transition`

`Transition(obs, action, reward, next_obs, done, success, failure, timeout, metrics)` 是 `NamedTuple` PyTree。固定 horizon rollout 后，每个 leaf 前面增加 time 维；batch rollout 再在最前面增加 environment 维。

重要语义：`next_obs` 是 candidate terminal state 的 observation，即使该步触发了 auto-reset；rollout carry 的下一 observation 才是 reset observation。因此可正确计算 terminal bootstrap，同时继续固定长度 scan。

`StepInfo` 是组合 reward、`DoneInfo`、metrics 与 env_info 的通用容器，目前通用 rollout 直接保存拆分后的 `Transition`，不返回 `StepInfo`。

## `create_rollout_fn()`

```python
rollout_fn = create_rollout_fn(
    env,
    obs_fn=observation,
    reward_fn=reward,
    done_fn=done,
    reset_sampler=reset,
    horizon=128,
)
rollout = rollout_fn(initial_state, key, policy)
```

返回 callable 签名为 `(initial_state, key, policy_fn) -> Rollout`。horizon 固定在 closure 中。内部每一步拆分 action/reset/next key，调用 policy 和 environment，合并 policy/reward metrics，并用 `jax.lax.scan` 收集 transition。

`Rollout` 字段：

- `transitions`：stack 后的 `Transition`。
- `final_state`：最后一步 done/reset 选择后的 carry state。
- `final_obs`：与 `final_state` 一致的 observation。

内部 `RolloutCarry(state,obs,key)` 是 `jax.lax.scan` carry；任务代码通常不需要直接构造。`RolloutEnv[EnvInfoT]` Protocol 只要求 `step(state,action) -> (state,env_info)`，因此 rollout 也能接收任务自定义 wrapper，不要求一定继承 `FlyRulerEnv`。

## 批量 rollout

```python
batched = jax.vmap(lambda state, key: rollout_fn(state, key, policy))(
    initial_states, keys
)
```

通用模块不再提供只转发一次 `jax.vmap` 的 wrapper。任务应在调用点显式写出 batch 轴；policy 通过 closure 对所有环境共享，模型参数不会复制。PPO 模块另有记录 log-prob/value 的算法专用 batch rollout。

## `make_fixed_reset_sampler()`

```python
reset_sampler = make_fixed_reset_sampler(initial_state)
```

返回忽略 key、始终返回同一 state 的 sampler。主要用于 deterministic toy tests；随机训练应提供显式采样器。

## 完整环境示例

`docs/snippets/rl_env_minimal.py` 由文档 CI 实际执行：

<<< ../snippets/rl_env_minimal.py

## JAX 热路径要求

- 不在 hook 内把 JAX array 转为 NumPy/Python scalar。
- 不基于 array value 执行 Python `if`；使用 `jax.lax.cond` 或 array selection。
- PRNG key 必须显式传递和 split。
- `State.custom_data`、env info 和 metrics 的键与 shape 必须静态。
- action 的归一化到物理单位映射应是明确、可 JIT 的 task adapter。
