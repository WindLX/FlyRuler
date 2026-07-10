# RL 环境与算法组件

`fly_ruler_rl` 包含两层能力：把 `CompiledModel` 包装成无状态单步环境，以及用于 JAX 训练的 rollout、网络、算法原语、日志与 checkpoint。它不是 Gymnasium 环境实现，也不提供一个替用户决定 observation、reward、终止条件、动作缩放或训练循环的黑盒 trainer。

## 安装与最小环境

```bash
cd packages/fly_ruler_rl
just setup
just check
just test
```

环境使用模型的固定单步 `discrete_fn`；`reset()` 只构造一个不可变 `State`，`step(state, action)` 返回新 State 与 `{"effects": effects}`。默认 x、xd、u 全为零，p 使用 `model.p.default()`；模型初始条件和 action mapping 应由调用方显式提供。

<<< @/snippets/rl_env_minimal.py

## 后端与批量执行

| 环境 | 编译模型 | 数组类型 | 批量策略 |
| --- | --- | --- | --- |
| `NumpyEnv` | `fr.backends.numpy` | `np.ndarray` | 单环境 |
| `JaxEnv` | `fr.backends.jax` | `jax.Array` | 单环境、可被外部 `jax.jit` 包裹 |
| `JaxVectorizedEnv` | `fr.backends.jax` | `jax.Array` | 内部 `jax.vmap` |
| `CasADiEnv` | `fr.backends.casadi` | `np.ndarray` | `fly_ruler_std.codegen.codegen()` 生成 native Python module |
| `CasADiVectorizedEnv` | `fr.backends.casadi` | `np.ndarray` | codegen 的 vectorized/native batch 路径 |

`CasADiEnv` 是执行加速路径，不是符号 RL state；它接收 CasADi 编译模型，内部得到 NumPy native 执行器。向量化环境的 x、xd、p、u、y、effects shape 都是 `(num_envs, dim)`，而 `t` 与 `step_count` 当前是共享标量。JAX 模型的 `JaxEnv` / `JaxVectorizedEnv` 才适合端到端可微 rollout。

## Observation、reward、done 与 rollout

训练语义由显式 hook 组成：

```python
from fly_ruler_rl import never_done, x_observation, y_observation, zero_reward
from fly_ruler_rl.rollout import create_rollout_fn, make_fixed_reset_sampler

rollout_fn = create_rollout_fn(
    jax_env,
    obs_fn=y_observation,
    reward_fn=zero_reward,
    done_fn=never_done,
    reset_sampler=make_fixed_reset_sampler(initial_state),
    horizon=128,
)
```

- `y_observation(state)` 和 `x_observation(state)` 是默认 observation hook。
- `zero_reward()` 与 `never_done()` 是可运行的占位 hook，不是飞行任务奖励或安全逻辑。
- `done_fn` 返回 `DoneInfo(done, success, failure, timeout)`；rollout 在 done 后调用 `reset_sampler`，使 carry 继续推进。
- `batch_rollout()` 用 `jax.vmap` 在一批初始 State 与 PRNG key 上执行同一 rollout。

hook、policy 和 reset sampler 必须保持 JAX 可追踪：显式传递 PRNG key，不做数据相关 Python 分支、动态 shape 或 host NumPy 转换。

## 算法原语

算法不从根包 re-export；使用 `from fly_ruler_rl.algorithms import ppo, sac, dpc, pidm`。

| 模块 | 当前提供的核心原语 | 适用方向 |
| --- | --- | --- |
| `ppo` | `PPOConfig`、train state、GAE、minibatch update | on-policy stochastic actor-critic |
| `sac` | replay buffer、twin Q、temperature 与 update | off-policy continuous control |
| `dpc` | differentiable rollout train step、trajectory loss | 可微模型预测控制 / 直接策略优化 |
| `pidm` | differentiable rollout train step、dynamics-matching loss | physics-informed dynamics matching |

这些模块提供可组合的网络和 update 函数，不隐藏数据收集、归一化、课程学习、评估或分布式执行。动作网络输出通常在 `[-1, 1]`；把它映射到模型 `u` 的物理单位应由用户的 policy / environment adapter 明确完成。`EnvSpec.clip_action()` 只执行给定 bounds 的裁剪。

## 训练辅助设施

- `fly_ruler_rl.nn`：`MLP`、`ResidualMLP`、`DeterministicController`、`TanhGaussianActor`、`ValueNetwork`、`QNetwork`。
- `ExperimentLogger`：写 metrics JSONL、CSV、run manifest、可选 TensorBoard event，并记录配置与 git 元信息。
- `CheckpointManager`：Orbax PyTree checkpoint 与 Flax safetensors model weights；`latest()` 查询记录，调用方负责自己的 retention / resume 策略。

完整类型与函数见 [RL Python API](/api/env-api)。
