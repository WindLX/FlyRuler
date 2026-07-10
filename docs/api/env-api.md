# RL Python API

`fly_ruler_rl` 的根包公开环境、状态、hook、日志和 checkpoint；算法模块位于 `fly_ruler_rl.algorithms`。

## 根包导出

```python
from fly_ruler_rl import (
    CasADiEnv,
    CasADiVectorizedEnv,
    CheckpointManager,
    DoneInfo,
    EnvSpec,
    ExperimentLogger,
    FlyRulerEnv,
    FlyRulerVectorizedEnv,
    JaxEnv,
    JaxVectorizedEnv,
    NumpyEnv,
    State,
    Transition,
    never_done,
    x_observation,
    y_observation,
    zero_reward,
)
```

## `State` 与环境契约

`State` 是 frozen dataclass / JAX PyTree，字段为 `step_count`、`t`、`x`、`xd`、`p`、`u`、`y`、`effects` 与可选 `custom_data`。单环境 vector shape 为 `(dim,)`，向量化环境为 `(num_envs, dim)`。

```python
state = env.reset(x=x0, xd=xd0, p=p0, u=u0, custom_data={"episode": episode_id})
next_state, info = env.step(state, action)
```

`reset()` 在 `t=0` 调用 continuous function 以初始化 `y/effects`，但不会推进状态。`step()` 以 `state.t` 调用模型的 `discrete_fn`，然后将 `t` 增加 `model.dt`。`info` 当前只保证包含同一步 `effects`；reward、done 与 task metrics 属于 rollout hook 层。

| 类 | 要求 | 返回数组 | 说明 |
| --- | --- | --- | --- |
| `NumpyEnv` | NumPy backend | NumPy | 直接单样本执行 |
| `JaxEnv` | JAX backend | JAX | 单样本 JAX 执行 |
| `JaxVectorizedEnv` | JAX backend | JAX | 内部 `vmap` |
| `CasADiEnv` | CasADi backend | NumPy | 内部 native codegen，单样本 |
| `CasADiVectorizedEnv` | CasADi backend | NumPy | vectorized native codegen |

后端不匹配会抛 `TypeError`。`CasADiEnv` 与 `CasADiVectorizedEnv` 可接收可选 `CodegenConfig`，用于控制 native build / cache 行为。

## 任务 hook 与 rollout

```python
import jax

from fly_ruler_rl import DoneInfo, y_observation
from fly_ruler_rl.rollout import batch_rollout, create_rollout_fn, make_fixed_reset_sampler

def reward_fn(state, action, next_state, info):
    reward = -jax.numpy.sum(jax.numpy.square(next_state.y))
    return reward, {"task/reward": reward}

def done_fn(state, action, next_state, info):
    del state, action, info
    timeout = next_state.step_count >= 500
    false = jax.numpy.asarray(False)
    return DoneInfo(done=timeout, success=false, failure=false, timeout=timeout)
```

`create_rollout_fn()` 组合 `obs_fn`、`reward_fn`、`done_fn`、`reset_sampler` 与 horizon，返回可 `jax.jit` 的单环境 rollout。`batch_rollout()` 对该函数作 `vmap`。`Transition` 保存 observation、action、reward、candidate next observation、done 四分类与 metrics；rollout carry 在 done 后则保存 reset 后的 State。

`y_observation`、`x_observation`、`zero_reward`、`never_done` 是默认 helper。`EnvSpec` 保存 observation/action dimension 和可选 bounds，`clip_action()` 仅裁剪，不完成单位或归一化转换。

## 算法模块

```python
from fly_ruler_rl.algorithms import dpc, pidm, ppo, sac
```

| 模块 | 常用入口 |
| --- | --- |
| `ppo` | `PPOConfig`、`PPOBatch`、`create_train_state()`、`calculate_gae()`、`update_minibatch()` |
| `sac` | `SACConfig`、`SACBatch`、`ReplayBuffer`、`create_replay_buffer()`、`replay_add()`、`replay_sample()`、`update_minibatch()` |
| `dpc` | `DPCConfig`、`create_train_state()`、`create_train_step()`、`mse_observation_loss()` |
| `pidm` | `PIDMConfig`、`create_train_state()`、`create_train_step()`、`finite_difference_matching_loss()` |

网络在 `fly_ruler_rl.nn`：`MLP`、`ResidualMLP`、`DeterministicController`、`TanhGaussianActor`、`ValueNetwork`、`QNetwork`。它们基于 Flax NNX；算法 API 面向 JAX array 和显式 PRNG key。

## 实验状态

`ExperimentLogger(root_dir, run_name=..., config=..., seed=...)` 写 `metrics.jsonl`、`metrics.csv`、`run_manifest.json` 和可选 TensorBoard events。`CheckpointManager(root_dir)` 提供 `save_pytree()` / `restore_pytree()` 与 `save_model_safetensors()` / `load_model_safetensors()`；`latest(kind=...)` 返回已记录的 checkpoint。

相关页面：[RL 环境与算法组件](/guide/env)、[Core API](/api/core-api)。
