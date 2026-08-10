# RL 环境、训练与恢复指南

`fly_ruler_rl` 把 FlyRuler compiled model 接入 JAX 强化学习，同时保留显式任务设计和训练循环。它适合需要以下能力的工程：

- NumPy/JAX/CasADi-native 的一致单步环境。
- 自定义 observation、reward、done、reset 和动作物理映射。
- feed-forward、视觉、asymmetric critic 或 recurrent PPO。
- 本地不可覆盖实验、标量日志、weights、完整 snapshot 和连续恢复。

它不是 Gymnasium wrapper、自动超参平台或 callback trainer。课程学习、domain randomization、teacher/DAgger、任务评估和视频仍由实验工程显式组合。

## 从 compiled model 到任务环境

先按目标执行方式选择 wrapper：

```python
from fly_ruler_rl import JaxEnv, JaxVectorizedEnv

single_env = JaxEnv(jax_model)
vector_env = JaxVectorizedEnv(jax_model, num_envs=1024)
```

wrapper 直接暴露 compiled flat vectors。实际任务通常需要薄的 typed adapter，在其中完成：

1. 从 `State.x/y/effects/custom_data` 构造 observation。
2. 将归一化 policy action 映射为实际 actuator input。
3. 调用 FlyRuler wrapper step。
4. 根据 candidate next state 计算 reward 和终止分类。
5. 在 reset 中采样初态、模型参数、传感器状态和 PRNG。

不要把 gate、camera、ESKF 或奖励逻辑放入通用环境类；它们是任务组件。

## 设计 JAX-compatible task

PPO 和通用 rollout 需要以下明确函数：

```python
def actor_observation(state): ...
def critic_observation(state): ...
def reward(state, action, next_state, info): ...
def done(state, action, next_state, info): ...
def reset(key): ...
```

建议约束：

- observation shape 固定，归一化规则写入任务文档和配置。
- reward 返回总 reward 与分量 metrics，二者使用同一数学定义。
- `DoneInfo` 明确区分 success、failure、timeout。
- 所有随机性由 key 驱动；动力学、传感器、课程和 reset 使用独立 split key。
- reset 和 step 保持相同 `State.custom_data` TreeDef。
- 不在 JIT 热路径转换成宿主 NumPy或执行数据相关 Python 分支。

## 选择 actor 与 critic observation

普通 state PPO 可以让 actor/critic 共享 observation。视觉训练推荐 asymmetric contract：

```text
actor:  flatten(depth image) + deployable estimator state
critic: privileged truth state + task progress
```

`VisionStateActor` 要求 depth pixels 位于前部，compact state 位于末尾。`RecurrentVisionStateActor` 额外携带 GRU hidden，适合视觉 latency、遮挡和部分可观测任务。

privileged critic 只在训练中存在，不得把 gate truth、未来信息或 simulator-only state泄漏进 actor observation。

## 构造一次完整 PPO update

```python
from fly_ruler_rl.algorithms import ppo

config = ppo.PPOConfig(
    update_epochs=4,
    mini_batch_size=8192,
    gamma=0.995,
    gae_lambda=0.95,
)
train_state = ppo.create_train_state(
    parameter_key,
    actor_obs_dim=actor_obs_dim,
    critic_obs_dim=critic_obs_dim,
    action_dim=4,
    network="vision",
    vision_depth_shape=(64, 96),
    vision_state_dim=30,
    config=config,
)
carry = ppo.PPOTrainingCarry(train_state, initial_states, loop_key)
update_fn = jax.jit(
    ppo.create_ppo_update_fn(
        task,
        actor_obs_fn=task.actor_observation,
        critic_obs_fn=task.critic_observation,
        reward_fn=task.reward,
        done_fn=task.done,
        reset_sampler=task.reset,
        horizon=256,
        config=config,
    )
)
carry, output = update_fn(carry)
```

该 update 已统一处理 rollout、terminal bootstrap、GAE、advantage normalization、shuffle/minibatch、multi-epoch optimizer、environment carry 和 PRNG。训练脚本无需重新手写这些步骤。

recurrent 训练把 carry 换成 `RecurrentPPOTrainingCarry`，构造函数换成 `create_recurrent_ppo_update_fn()`；hidden 的 done reset 已在 package 内完成。

## BC、DAgger 与 PPO 阶段

通用包只提供 BC 数值原语，不管理 teacher 或 replay：

```python
train_state, bc_loss = ppo.behavior_cloning_epochs(...)
train_state = ppo.reset_optimizer_state(train_state, config=config)
```

推荐阶段顺序：

1. 使用明确 teacher 采集监督数据。
2. 运行 BC，可选显式 DAgger iteration。
3. 保存 warm-start weights，便于单独评估。
4. 重建 optimizer state。
5. 进入 PPO update loop。

不要把 DAgger replay policy、teacher 选择或课程晋级抽象成通用 callback；这些策略必须留在任务工程中可审计。

## 创建不可覆盖 run

```python
from fly_ruler_rl import Experiment

experiment = Experiment(
    name="depth_gate_policy",
    config_path=Path("configs/b1.toml"),
    output_root=Path("experiments"),
    git_root=Path.cwd(),
)
run = experiment.create_run(seed=2, tag="vision_training")
```

每次调用创建独立 timestamp run，复制 config，并保存配置哈希、Git dirty、软件版本和状态。任务配置仍由 Pydantic/dataclass 等任务代码校验；`Experiment` 不解析 TOML。

所有评估、benchmark 和视频也应登记 artifact。对旧 checkpoint 做评估时，建议创建新的 evaluation run 并记录 source checkpoint，不回写历史训练 manifest。

## 显式训练循环

```python
from fly_ruler_rl import TrainingSchedule, TrainingSession

schedule = TrainingSchedule(
    total_updates=1000,
    log_every=1,
    checkpoint_every=10,
)

with run:
    with TrainingSession(
        run.paths.logs, schedule, progress=restored_progress
    ) as session:
        for update in range(
            session.progress.update + 1, schedule.total_updates + 1
        ):
            started = time.perf_counter()
            carry, output = update_fn(carry)
            output.optimization.actor_loss.block_until_ready()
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
                save_training_snapshot(carry, progress)

            if update % 50 == 0 or update == schedule.total_updates:
                evaluate(carry.train_state.actor)

    run.update_summary({"selected_step": selected_step})
```

session 只负责宿主侧计时、计数和日志；外层 run context 独立负责状态机。模型、任务 hook、checkpoint 与任务特定评估周期仍清晰地出现在脚本中。

如果 BC/DAgger 在 session 创建前执行，应测量其耗时并加入初始 `TrainingProgress.elapsed_seconds`，否则 manifest 总 wall time 会漏掉前置阶段。

## 保存 weights 和完整 snapshot

```python
manager = CheckpointManager(
    run.paths.checkpoints,
    config_sha256=run.config_sha256,
)

actor_path = manager.save_weights("actor", update, carry.train_state.actor)
snapshot_path = manager.save_snapshot(
    "training",
    update,
    carry.train_state,
    RuntimeState(
        environment_state=carry.environment_state,
        actor_hidden=carry.actor_hidden,
        key=carry.key,
        progress=progress,
    ),
)
```

weights 不含 optimizer、环境、PRNG 或 recurrent hidden，只用于部署/评估/warm start。正式续训必须使用 snapshot。

## 进程退出后恢复

恢复需要使用同一配置和同结构 template：

```python
source_manager = CheckpointManager(
    snapshot.parent,
    config_sha256=current_config_sha256,
)
restored = source_manager.restore_snapshot(
    snapshot,
    fresh_train_state_template,
    fresh_runtime_template,
)

carry = ppo.RecurrentPPOTrainingCarry(
    train_state=restored.train_state,
    environment_state=restored.runtime_state.environment_state,
    actor_hidden=restored.runtime_state.actor_hidden,
    key=restored.runtime_state.key,
)
restored_progress = restored.runtime_state.progress
```

然后创建新 run 和 `TrainingSession(progress=restored_progress)`，从下一 update 继续。配置哈希、NNX graph、optimizer state、runtime TreeDef、shape 或 dtype 不一致会明确失败。

## Metrics 与 artifact

scalar metric 进入 JSONL/TensorBoard：loss、KL、reward、success rate、environment steps、samples/s。大数组、trajectory、evaluation table、图片和视频写入 artifact 文件后调用 `run.register_artifact()`。

推荐 metric 命名：

```text
ppo/actor_loss
ppo/critic_loss
rollout/reward_mean
env/success_rate
reward/progress
estimator/position_rmse_m
training/samples_per_second
```

不要把深度图、轨迹数组或完整 covariance 塞入 JSONL。

## 可运行示例

- `docs/snippets/rl_env_minimal.py`：环境最小示例。
- `docs/snippets/rl_training_infrastructure.py`：训练基础设施示例。
- `docs/snippets/rl_ppo_update.py`：完整 PPO update 示例。

这三个文件由 `fly_ruler_docs just pre-commit` 在 CPU 上执行。

## API 参考

- [环境、状态、hook 与 rollout](/api/env-api)
- [算法与网络](/api/rl-algorithms-api)
- [实验、metrics、训练会话与 checkpoint](/api/rl-training-api)
