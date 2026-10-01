# FlyRuler RL

`fly_ruler_rl` 是 FlyRuler 工作区的强类型强化学习基础包。它把 `fly_ruler_core.CompiledModel` 包装为 NumPy、JAX 或 CasADi-native 单步环境，提供可组合的 JAX rollout、Flax NNX 网络、PPO/SAC/DPC/PIDM 算法原语，以及可移动、不可覆盖、可精确恢复的本地训练基础设施。

包刻意不提供黑盒 Trainer。任务工程仍显式定义 observation、reward、done、reset、动作物理量映射、课程学习、domain randomization、teacher/DAgger、评估和视频；`fly_ruler_rl` 只沉淀第二个任务也能直接复用的机制。

## 安装与验证

```bash
cd packages/fly_ruler_rl
just setup
just pre-commit
```

作为工作区依赖：

```bash
uv add fly-ruler-rl
```

Python 要求为 3.12+。JAX GPU/CUDA 的安装方式由工作区或部署环境决定，包本身不替用户选择设备。

## 模块地图

| 模块 | 主要职责 |
| --- | --- |
| `fly_ruler_rl.envs` | `State`、NumPy/JAX/CasADi 单环境和向量环境 |
| `fly_ruler_rl.types` | observation/reward/done/reset/policy hook 协议、`Transition`、`EnvSpec` |
| `fly_ruler_rl.rollout` | 通用单环境 rollout、done 后自动 reset；批量化由算法或任务显式 `vmap` |
| `fly_ruler_rl.nn` | MLP、residual、连续动作 actor/critic、视觉与 recurrent actor |
| `fly_ruler_rl.algorithms.ppo` | feed-forward/recurrent PPO、BC、GAE、单次完整 update carry |
| `fly_ruler_rl.algorithms.sac` | SAC 网络、replay buffer、minibatch update |
| `fly_ruler_rl.algorithms.dpc` | 可微 rollout controller 与轨迹损失训练 |
| `fly_ruler_rl.algorithms.pidm` | physics-informed dynamics matching controller |
| `fly_ruler_rl.experiment` | 不可覆盖 run、manifest、状态机和 artifact 登记 |
| `fly_ruler_rl.logging` | append-only JSONL 标量日志、TensorBoard、CSV 导出 |
| `fly_ruler_rl.checkpoint` | safetensors weights 与 Orbax 完整训练 snapshot |
| `fly_ruler_rl.training` | update/environment-step/wall-time 进度和周期调度 |

更细的逐 API 参考位于 FlyRuler Docs：[环境与 Rollout](../../fly_ruler_docs/docs/api/env-api.md)、[算法与网络](../../fly_ruler_docs/docs/api/rl-algorithms-api.md)、[训练基础设施](../../fly_ruler_docs/docs/api/rl-training-api.md)。

根包 re-export 环境、状态、hook 常用类型与全部训练基础设施；算法和网络使用各自模块导入：

```python
from fly_ruler_rl import Experiment, JaxEnv, State, TrainingSession
from fly_ruler_rl.algorithms import ppo, sac, dpc, pidm
from fly_ruler_rl.nn import TanhGaussianActor, VisionStateActor
```

## 环境 API

### `State`

`State[ArrayT]` 是 frozen dataclass，同时是 JAX PyTree。字段与 FlyRuler compiled model 的扁平布局直接对应：

| 字段 | 含义 |
| --- | --- |
| `step_count` | 环境累计单步次数 |
| `t` | 当前仿真时间 |
| `x` | 连续状态向量 |
| `xd` | 离散状态向量 |
| `p` | 参数向量 |
| `u` | 上一步实际输入向量 |
| `y` | exported output 向量 |
| `effects` | compiled model effects 向量 |
| `custom_data` | 可选动态任务 PyTree 数据，如随机 key、课程状态、传感器 ring buffer |

单环境字段 shape 通常为 `(dim,)`；向量环境为 `(num_envs, dim)`。`custom_data` 是动态 PyTree child，因此可以安全地通过 `jit`、`vmap` 和 `scan`，但所有分支必须保持相同结构和静态 shape。

### 环境实现

| 类 | compiled backend | 返回数组 | 批量策略 |
| --- | --- | --- | --- |
| `NumpyEnv(model)` | NumPy | `np.ndarray` | 单环境 |
| `JaxEnv(model)` | JAX | JAX array | 单环境，可由调用方 `jit` |
| `JaxVectorizedEnv(model, num_envs)` | JAX | JAX array | 内部 `jax.vmap` |
| `CasADiEnv(model, codegen_config=None)` | CasADi | `np.ndarray` | native codegen，单环境 |
| `CasADiVectorizedEnv(model, num_envs, codegen_config=None)` | CasADi | `np.ndarray` | 固定 batch native codegen |

构造器会校验 backend，不做静默转换。`reset()` 可显式传入 `x/xd/p/u/custom_data`；缺省值来自零向量和 `model.p.default()`。`reset()` 在 `t=0` 调用 continuous function 初始化 `y/effects`，但不推进状态。`step(state, u)` 调用 `model.discrete_fn(state.t, ...)`，随后把时间增加 `model.dt`。

```python
env = JaxEnv(compiled_model)
state = env.reset(p=parameters)
next_state, info = env.step(state, action)
effects = info["effects"]
```

环境只负责动力学单步，不自动计算 reward、done、动作缩放或随机 reset。

## Hook 与通用 rollout

任务通过五个明确 hook 接入算法：

```python
def observation(state: State[jax.Array]) -> jax.Array: ...

def reward(state, action, next_state, env_info):
    return reward_scalar, {"reward/progress": progress}

def done(state, action, next_state, env_info) -> DoneInfo: ...

def reset_sampler(key: jax.Array) -> State[jax.Array]: ...

def policy(obs, key):
    return action, {"policy/action_norm": jnp.linalg.norm(action)}
```

`DoneInfo(done, success, failure, timeout)` 将 episode 结束与终止原因分开。`done` 应等于本步是否结束；其余三个字段是互斥或可解释的分类指标。`DoneInfo.false()` 返回全 false scalar。

`create_rollout_fn()` 返回单环境、固定 horizon、可 `jax.jit` 的函数。每一步依次执行 policy、environment step、reward、done；若 done 为真，carry 切换到 `reset_sampler(reset_key)`，但 `Transition.next_obs` 仍保存 terminal candidate observation，便于 bootstrap 与审计。

```python
rollout_fn = create_rollout_fn(
    env,
    obs_fn=observation,
    reward_fn=reward,
    done_fn=done,
    reset_sampler=reset_sampler,
    horizon=128,
)
rollout = jax.jit(rollout_fn)(initial_state, key, policy)
batched = jax.vmap(
    lambda state, key: rollout_fn(state, key, policy)
)(initial_states, keys)
```

`Transition` 包含 `obs/action/reward/next_obs/done/success/failure/timeout/metrics`；`Rollout` 额外返回 `final_state` 与 auto-reset 后的 `final_obs`。`make_fixed_reset_sampler(state)` 适用于确定性测试。

## PPO

PPO 同时支持普通 actor、depth+state actor、privileged critic 和 recurrent depth actor。

### 配置

`PPOConfig` 的字段为：

- `update_epochs`：每个 rollout batch 重复优化次数。
- `mini_batch_size`：flatten 后 minibatch 大小；必须整除 batch。
- `gamma` / `gae_lambda`：折扣与 GAE 参数。
- `clip_range`：policy ratio clip。
- `entropy_coef`：actor entropy 奖励系数。
- `value_clip_range`：critic value clip；设为 `None` 关闭。
- `target_kl`：当前作为配置记录，尚未实现 early stop。
- `actor_lr` / `critic_lr` / `weight_decay` / `max_grad_norm`：优化器参数。

### 创建 train state

```python
config = ppo.PPOConfig(update_epochs=4, mini_batch_size=8192)
train_state = ppo.create_train_state(
    key,
    actor_obs_dim=actor_dim,
    critic_obs_dim=privileged_dim,
    action_dim=4,
    network="residual",
    hidden_dim=256,
    config=config,
)
```

当 `network="vision"` 时必须同时提供 `vision_depth_shape`、`vision_state_dim`，actor observation 必须严格拼接为 `flatten(depth)` 后接 state。critic observation 可使用不同的 privileged state。

`create_recurrent_train_state()` 创建 `RecurrentVisionStateActor` 与 feed-forward critic，额外要求 `recurrent_dim`。actor hidden 由 `train_state.actor.initial_hidden((num_envs,))` 创建。

### 推荐的单次 update API

`create_ppo_update_fn()` 和 `create_recurrent_ppo_update_fn()` 是训练脚本首选入口。返回函数每次调用统一完成 PRNG split、batched rollout、GAE/batch、multi-epoch update，并返回新的环境状态、key 和 recurrent hidden。

```python
carry = ppo.PPOTrainingCarry(train_state, initial_states, key)
update_fn = jax.jit(
    ppo.create_ppo_update_fn(
        task,
        actor_obs_fn=actor_observation,
        critic_obs_fn=critic_observation,
        reward_fn=reward,
        done_fn=done,
        reset_sampler=reset,
        horizon=256,
        config=config,
    )
)
carry, output = update_fn(carry)
metrics = {**output.optimization.as_dict(), **output.rollout.as_dict()}
```

`PPOUpdateOutput.optimization` 包含 actor/critic loss、entropy、approximate KL、clip fraction、explained variance；`rollout` 包含 reward mean/std、done/success/failure/timeout rate。

底层 API `calculate_gae()`、`create_ppo_rollout_fn()`、`rollout_to_batch()`、`update_minibatch()` 和 `update_epochs()` 适用于算法研究。recurrent 对应函数保持 `(environment, time, feature)` 序列，不允许把时间维打散；hidden 在 done 后清零。

### Behavior cloning

`behavior_cloning_epochs()` 接收扁平 observation/action 数据；`recurrent_behavior_cloning_epochs()` 接收 sequence-major 数据与每步 done mask。BC/DAgger 切换到 PPO 前应调用 `reset_optimizer_state()` 或 `reset_recurrent_optimizer_state()`，避免监督学习 Adam moments 污染 PPO 的第一次 update。

## 网络

- `MLP`：SiLU 多层网络，输出层支持 `output_scale`。
- `ResidualBlock` / `ResidualMLP`：LayerNorm + expansion MLP residual block。
- `DeterministicController`：用于 DPC/PIDM，输出 `tanh` action。
- `TanhGaussianActor`：连续动作 actor，提供 `sample_action()`、`mean_action()`、`evaluate_actions()`。
- `VisionStateActor`：stride-2 depth CNN + state MLP + fusion actor。
- `RecurrentVisionStateActor`：视觉/状态融合后接显式 GRU carry。
- `ValueNetwork`：标量 V critic。
- `QNetwork`：拼接 observation/action 的标量 Q 网络。
- `tanh_gaussian_log_prob()`：包含 tanh Jacobian 修正的 log probability。

actor 输出均位于 `[-1, 1]`。把归一化 action 映射为舵面、推力、body rates 或电机 RPM 是任务 adapter 的职责。

## SAC、DPC 与 PIDM

SAC 提供固定容量 device replay buffer、twin Q、target Q Polyak update、可学习 entropy temperature 和单 minibatch update。调用方负责 environment collection、replay warmup、update-to-data ratio、评估与 snapshot runtime。

```python
buffer = sac.create_replay_buffer(100_000, obs_dim, action_dim)
buffer = sac.replay_add(buffer, transition_batch)
batch = sac.replay_sample(buffer, sample_key, 256)
train_state, metrics = sac.update_minibatch(
    train_state, batch, update_key, config=sac_config
)
```

DPC 与 PIDM 都使用 `create_train_step()` 构造可微 rollout update。DPC 的 loss 接收完整 `Rollout`，内置 `mse_observation_loss(target_obs)`；PIDM 内置 `finite_difference_matching_loss(target_delta)`，同时加入 action regularization。它们要求环境动力学和任务 hook 对 controller 参数保持可微。

## 实验与 run

```python
experiment = Experiment(
    name="quad_hover",
    config_path=Path("configs/a0.toml"),
    output_root=Path("experiments"),
    git_root=Path.cwd(),
)
run = experiment.create_run(seed=0, tag="ppo")
```

目录结构固定为：

```text
experiments/<name>/runs/<UTC timestamp>_<tag>_seed<seed>/
├── config.toml
├── manifest.json
├── logs/
│   ├── metrics.jsonl
│   ├── metrics.csv
│   └── tensorboard/
├── checkpoints/
│   └── checkpoint_index.json
├── artifacts/
└── videos/
```

`Experiment` 只识别实验身份、源配置和输出根，不解析任务 TOML。`ExperimentRun` 状态机为 `created → running → completed | failed | aborted`。context manager 正常退出写 completed，普通异常写 failed，`KeyboardInterrupt` 写 aborted，并重新抛出异常。

```python
with run:
    artifact = run.paths.artifacts / "evaluation.json"
    artifact.write_text("{}", encoding="utf-8")
    run.register_artifact("evaluation", artifact, metadata={"episodes": 256})
    run.update_summary({"success_rate": 0.92})
```

manifest 保存配置 SHA-256、Git commit/branch/dirty、Python/platform、JAX/Flax/FlyRuler 版本、时间、summary 和 artifact。manifest 内文件路径相对 run root，因此 run 可整体移动。`Experiment.open_run()` 只允许打开本实验 `runs/` 下的目录。

## Metrics 与训练会话

`MetricsLogger` 只接受 `int | float | bool | scalar jax.Array | scalar np.ndarray`。非标量数组必须另存 artifact；logger 不会静默生成巨型 JSON。

```python
logger.log(
    step=10,
    metrics={"ppo/actor_loss": actor_loss, "env/success_rate": 0.8},
    environment_steps=2_621_440,
    stage="ppo",
    update_seconds=1.2,
    elapsed_seconds=300.0,
)
```

step 必须严格递增。重新打开同一 logs 目录时从 JSONL 最后一行继续。JSONL 是事实源；TensorBoard 可关闭；`export_csv()` 每次重新读取 JSONL，不在内存长期保存全历史。

`TrainingSchedule` 的 log/checkpoint 判断在 interval 边界和最终 update 返回 true。评估属于任务语义，仍由训练脚本显式调度。`TrainingSession` 只持有 metrics writer 与 `TrainingProgress(update, environment_steps, elapsed_seconds)`；run 生命周期由外层 `ExperimentRun` 管理，它不持有模型、不调用 callback，也不隐藏训练循环。

```python
schedule = TrainingSchedule(1000, log_every=10, checkpoint_every=50)
with run:
    with TrainingSession(
        run.paths.logs, schedule, progress=restored_progress
    ) as session:
        for update in range(
            session.progress.update + 1, schedule.total_updates + 1
        ):
            started = time.perf_counter()
            carry, output = update_fn(carry)
            progress = session.record_update(
                update,
                environment_steps=num_envs * horizon,
                stage="ppo",
                update_seconds=time.perf_counter() - started,
                metrics={
                    **output.optimization.as_dict(),
                    **output.rollout.as_dict(),
                },
            )
            if schedule.should_checkpoint(update):
                save_snapshot(carry, progress)
    run.update_summary({"selected_checkpoint": "actor_00001000.safetensors"})
```

计时从 `TrainingSession` 创建时开始。若训练脚本在 BC/DAgger 后才创建 session，应把前置耗时加入传入的 `TrainingProgress.elapsed_seconds`，从而让累计 wall time 覆盖完整 run。

## Checkpoint 与精确恢复

`CheckpointManager(root_dir, config_sha256=...)` 同时管理两种明确不同的格式：

| API | 格式 | 内容 | 用途 |
| --- | --- | --- | --- |
| `save_weights()` / `load_weights()` | safetensors | 单个 NNX module 参数/batch state | 部署、评估、迁移学习、载入旧 weights |
| `save_snapshot()` / `restore_snapshot()` | Orbax | 纯 NNX state + runtime PyTree；GraphDef 来自 restore template | 中断后连续训练 |

同名、同 step、同 kind 已存在时直接抛 `FileExistsError`。`latest(name=..., kind=...)` 必须同时指定模型名与 kind，避免 actor/critic 同 step 歧义。

snapshot 调用方 runtime 通常包含 environment state、recurrent actor hidden、PRNG key 和 `TrainingProgress`：

```python
class RuntimeState(NamedTuple):
    environment_state: State[jax.Array]
    actor_hidden: jax.Array
    key: jax.Array
    progress: TrainingProgress

snapshot = manager.save_snapshot("training", update, carry.train_state, runtime)
restored = manager.restore_snapshot(
    snapshot,
    train_state_template,
    runtime_template,
)
```

restore template 决定 Python/PyTree 类型和 NNX `GraphDef`。恢复会校验 index schema、配置 SHA-256、TreeDef、每个数组 shape/dtype；结构不匹配明确失败。零长度 array 由验证后的 template 重建，因为 Orbax 不保存零元素 leaf。

旧 safetensors 目录可以直接通过 `load_weights()` 加载，即使其中存在历史 `checkpoints.json`；新 manager 使用 `checkpoint_index.json`，但不解析或承诺恢复旧完整训练状态。

## 完整可运行示例

FlyRuler Docs 中的两个 snippet 会在文档 pre-commit 中实际执行：

- `fly_ruler_docs/docs/snippets/rl_training_infrastructure.py`：run、metrics、weights、snapshot、restore、artifact。
- `fly_ruler_docs/docs/snippets/rl_ppo_update.py`：toy environment 上一次完整 JIT PPO update。

`experiments/quad_gate_rl` 是真实项目示例，展示了 fr_quad、depth camera、ESKF、feed-forward/recurrent vision PPO、独立 evaluation artifact 与 milestone video 的组合方式。

## 设计边界与已知限制

- 不实现 Gymnasium compatibility layer、callback/plugin registry、DAG pipeline、W&B/MLflow 或云存储。
- 不自动 retention、覆盖 checkpoint、上传 artifact 或选择“最佳”模型。
- `target_kl` 尚未驱动 PPO early stop；actor entropy 是 unsquashed Gaussian entropy 近似。
- SAC 只提供算法原语，不包含完整 environment/replay trainer。
- JAX 随机性必须由任务和 carry 显式传递；不要在 JIT 热路径使用宿主 NumPy或数据相关 Python 分支。
- CPU 与 GPU 的 bitwise reproducibility 取决于 XLA kernel；需要 GPU 确定性时显式配置 `XLA_FLAGS=--xla_gpu_exclude_nondeterministic_ops`。
