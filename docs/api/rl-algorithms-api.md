# RL 算法与网络 API

本页覆盖 `fly_ruler_rl.nn` 与 `fly_ruler_rl.algorithms`。环境 hook 见 [RL 环境、状态与 Rollout API](/api/env-api)，完整恢复见 [RL 训练基础设施 API](/api/rl-training-api)。

## 导入规则

算法不从根包 re-export：

```python
from fly_ruler_rl.algorithms import dpc, pidm, ppo, sac
from fly_ruler_rl.nn import (
    DeterministicController,
    MLP,
    QNetwork,
    RecurrentVisionStateActor,
    ResidualBlock,
    ResidualMLP,
    TanhGaussianActor,
    ValueNetwork,
    VisionStateActor,
    tanh_gaussian_log_prob,
)
```

所有网络基于 Flax NNX，构造时显式传入 `nnx.Rngs(params=key)`。训练 state 同时包含 module 与 `nnx.Optimizer`，可作为 JAX/NNX transform 和完整 snapshot 的 PyTree。

## 通用网络

### `ResidualBlock(hidden_dim, rngs=...)`

执行 LayerNorm → 4× expansion Linear → SiLU → Linear → residual add。输入和输出最后一维均为 `hidden_dim`。

### `MLP(in_dim, out_dim, hidden_dim=256, num_layers=2, output_scale=1.0, rngs=...)`

每个 hidden layer 使用 orthogonal initialization 与 SiLU；输出层 orthogonal scale 由 `output_scale` 控制。

### `ResidualMLP(in_dim, out_dim, hidden_dim=256, num_blocks=2, output_scale=1.0, rngs=...)`

先线性编码到 hidden size，再串联 residual blocks，最后输出。

### `DeterministicController(obs_dim, action_dim, network="mlp", hidden_dim=256, num_blocks=2, rngs=...)`

包装 MLP/ResidualMLP，输出 `tanh` action。用于 DPC/PIDM，不表示 stochastic policy。

## Actor 与 critic

### `TanhGaussianActor`

构造参数：`obs_dim/action_dim/network/hidden_dim/num_blocks/log_std_init/log_std_min/log_std_max/rngs`。

- `actor(obs) -> (raw_mean,std)`：mean 尚未 tanh，std 从全局可训练 `log_std` 得到。
- `sample_action(obs,key) -> (action,log_prob)`：reparameterized Gaussian + tanh，log probability 含 Jacobian 修正。
- `mean_action(obs) -> action`：确定性评估 action。
- `evaluate_actions(obs,actions) -> (log_prob,entropy)`：把已 squash action 逆变换后计算概率。entropy 是 unsquashed Gaussian 近似。

### `VisionStateActor`

构造参数：`depth_shape/state_dim/action_dim/encoder_channels/latent_dim/hidden_dim/log_std_*/rngs`。

输入最后一维必须为 `height*width + state_dim`，顺序固定为 row-major flatten depth 后接 compact state。depth 还原为 `(...,H,W,1)`，经过 5×5 stride-2 SAME convolutions 和 projection；state 经过 MLP；两个 latent 拼接后输出 Gaussian mean。

`sample_action/mean_action/evaluate_actions` 与 `TanhGaussianActor` 相同。

### `RecurrentVisionStateActor`

在 vision/state fusion 后加入 `nnx.GRUCell(hidden_dim,recurrent_dim)`。

- `initial_hidden(batch_shape=())`：返回 float32 zero carry，shape 为 `(*batch_shape,recurrent_dim)`。
- `actor(obs,hidden) -> (mean,std,next_hidden)`。
- `sample_action(obs,hidden,key) -> (action,log_prob,next_hidden)`。
- `mean_action(obs,hidden) -> (action,next_hidden)`。
- `evaluate_actions(obs,hidden,actions) -> (log_prob,entropy,next_hidden)`。

调用方必须在 episode done 后清零对应 hidden。package recurrent PPO rollout 已实现此语义。

### `ValueNetwork`

`ValueNetwork(obs_dim, network="mlp", hidden_dim=256, num_blocks=2, rngs=...)` 返回 shape `obs.shape[:-1]` 的标量 V。

### `QNetwork`

`QNetwork(obs_dim, action_dim, ...)` 在最后一维拼 observation/action，返回标量 Q。

### `tanh_gaussian_log_prob(raw_action, mean, std)`

对每个 action dimension 计算 Gaussian log probability，减去 tanh Jacobian log determinant，并在最后一维求和。

## PPO 类型

### `PPOConfig`

| 字段               | 默认值 | 说明                           |
| ------------------ | -----: | ------------------------------ |
| `update_epochs`    |      4 | 每个 rollout batch 的 epoch 数 |
| `mini_batch_size`  |    256 | minibatch 样本数               |
| `gamma`            |   0.99 | reward discount                |
| `gae_lambda`       |   0.95 | GAE lambda                     |
| `clip_range`       |    0.2 | policy ratio clip              |
| `entropy_coef`     |   0.01 | entropy bonus                  |
| `value_clip_range` |    0.2 | critic clip；`None` 关闭       |
| `target_kl`        |   0.03 | 保留配置，当前不 early-stop    |
| `actor_lr`         |   3e-4 | actor AdamW LR                 |
| `critic_lr`        |   3e-4 | critic AdamW LR                |
| `weight_decay`     |      0 | actor weight decay             |
| `max_grad_norm`    |    1.0 | actor/critic global norm clip  |

### Train state 与 batch

- `PPOTrainState(actor,critic,actor_optimizer,critic_optimizer)`。
- `RecurrentPPOTrainState(...)`：actor 类型固定为 recurrent vision actor。
- `PPOBatch(actor_obs,critic_obs,actions,old_log_probs,advantages,returns,old_values)`。
- `RecurrentPPOBatch(actor_obs,critic_obs,actions,old_log_probs,advantages,returns,old_values,dones,initial_actor_hidden)`：保持 `(batch,time,...)` sequence 维；`mini_batch_size` 表示 transition 数，因此必须能被 sequence length 整除。

### Rollout 类型

`PPOTransition(actor_obs,critic_obs,action,log_prob,reward,value,next_value,done,success,failure,timeout)` 保存 PPO bootstrap 和终止分类所需字段。

- `PPORolloutCarry(state,actor_obs,critic_obs,key)`：feed-forward scan carry。
- `PPORollout(transitions,final_state,final_actor_obs,final_critic_obs)`。
- `RecurrentPPORolloutCarry(state,actor_obs,critic_obs,actor_hidden,key)`。
- `RecurrentPPORollout(transitions,initial_actor_hidden,final_state,final_actor_obs,final_critic_obs,final_actor_hidden)`。

### Metrics 与 carry

- `PPOMetrics.as_dict()` 输出 `ppo/actor_loss`、`critic_loss`、`entropy`、`approx_kl`、`clip_fraction`、`explained_variance`。
- `PPORolloutMetrics.as_dict()` 输出 reward mean/std 和 done 分类 rate。
- `PPOUpdateOutput(optimization,rollout)` 汇总一次 update。
- `PPOTrainingCarry(train_state,environment_state,key)`。
- `RecurrentPPOTrainingCarry(train_state,environment_state,actor_hidden,key)`。

## PPO 构造与更新

### `create_train_state()`

参数：`key`，以及 keyword-only `actor_obs_dim/critic_obs_dim/action_dim/hidden_dim/num_blocks/log_std_init/vision_depth_shape/vision_state_dim/vision_encoder_channels/vision_latent_dim/network/config`。

支持的网络选择为 `"mlp"`、`"residual"` 和 `"vision"`；vision 要求 depth shape/state dim 且验证 observation 总维度。

### `create_recurrent_train_state()`

参数与 vision 版本相似，额外 `recurrent_dim`，返回 recurrent actor + feed-forward privileged critic。

### Optimizer reset

`reset_optimizer_state(train_state, config=...)` 和 `reset_recurrent_optimizer_state(...)` 保留网络参数，重建 AdamW moments。BC/DAgger → PPO 阶段切换必须使用。

### Behavior cloning

```python
train_state, loss = ppo.behavior_cloning_epochs(
    train_state,
    observations,
    actions,
    key,
    epochs=100,
    mini_batch_size=8192,
)
```

样本第 0 维必须可被 minibatch size 整除。recurrent 版本输入 `(num_sequences,sequence_steps,feature)` observations/actions 和同 shape 前两维的 dones，保留 truncated BPTT 顺序。

### `calculate_gae()`

输入 `rewards/values/next_values/masks` 与 `gamma/gae_lambda`，沿 time 维反向 scan，返回 `(advantages,returns)`。`masks` 通常是 `1-done`。

令 (m_t=1-d_t)，实现的递推为：

$$
\delta_t=r_t+\gamma m_tV(s_{t+1})-V(s_t),\qquad
A_t=\delta_t+\gamma\lambda m_tA_{t+1},\qquad
R_t=A_t+V(s_t).
$$

`next_value` 在 terminal candidate observation 上计算，但 (m_t=0) 会阻止 bootstrap 和 advantage 穿过 episode 边界。timeout 是否应 bootstrap 是任务定义的一部分；若要对 time-limit truncation bootstrap，调用方应在 done contract 中把 termination 与 truncation 分开，而不能事后猜测。

### Rollout 与 batch

- `create_ppo_rollout_fn()`：单环境 asymmetric actor/critic rollout。
- `batch_ppo_rollout()`：environment batch `vmap`。
- `rollout_to_batch()`：swap environment/time 后 flatten，计算 GAE 并标准化 advantage。
- recurrent 三个同名对应 API 保持 sequence，不 flatten time。

### Loss/update

- `actor_loss()`：clipped surrogate + entropy bonus。
- `critic_loss()`：Huber value loss，可选 value clip，返回 explained variance。
- `update_minibatch()` / `update_recurrent_minibatch()`：一次 minibatch optimizer update。
- `update_epochs()` / `update_recurrent_epochs()`：shuffle + scan 多 epoch/minibatch。

actor 对旧策略采样动作使用比例 (r_t(\theta)=\exp(\log\pi_\theta(a_t|s_t)-\log\pi_{old}(a_t|s_t)))，最小化：

$$
L_{actor}=-\mathbb{E}\left[\min\left(r_tA_t,\operatorname{clip}(r_t,1-\epsilon,1+\epsilon)A_t\right)\right]-c_H\mathbb{E}[H(\pi_\theta)].
$$

advantage 在完整 rollout batch 上标准化。critic 使用 Huber loss；启用 value clip 时取 unclipped 与 clipped loss 的逐样本最大值，保证 clip 不会虚假降低回归误差。recurrent update 只打乱完整 sequence，hidden 在 sequence 开头传入并在 episode done 后清零，不把 time 维展平。

### 一次完整 update

```python
update = jax.jit(
    ppo.create_ppo_update_fn(
        env,
        actor_obs_fn=actor_obs,
        critic_obs_fn=critic_obs,
        reward_fn=reward,
        done_fn=done,
        reset_sampler=reset,
        horizon=256,
        config=config,
    )
)
carry, output = update(carry)
```

recurrent 使用 `create_recurrent_ppo_update_fn()`。这两个 API 是训练脚本推荐入口，完整更新 environment state、hidden 和 PRNG；不会写日志或 checkpoint。

以下 toy example 由文档 CI 实际执行：

<<< ../snippets/rl_ppo_update.py

## SAC API

### `SACConfig`

字段：`gamma/tau/actor_lr/critic_lr/alpha_lr/target_entropy/max_grad_norm`。`target_entropy=None` 时使用 `-action_dim`。

### 数据与状态

- `SACBatch(obs,actions,rewards,next_obs,dones)`。
- `ReplayBuffer(obs,actions,rewards,next_obs,dones,write_index,length)`：固定容量 JAX arrays。
- `SACTrainState`：actor、Q1/Q2、target Q1/Q2、`log_alpha`、三个 NNX optimizer 和 alpha Optax state。
- `SACMetrics.as_dict()`：actor/Q/alpha loss、alpha、entropy。

### 函数

- `create_replay_buffer(capacity,obs_dim,action_dim,dtype=jnp.float32)`。
- `replay_add(buffer,batch)`：ring overwrite，batch size 可跨末尾。
- `replay_sample(buffer,key,batch_size)`：从 `[0,length)` 均匀采样；调用前必须保证 length > 0。
- `create_train_state(key,obs_dim,action_dim,hidden_dim,num_blocks,network,config)`。
- `critic_targets(train_state,batch,key,config)`：target Q - alpha log-prob Bellman target。
- `update_minibatch(train_state,batch,key,config)`：更新 Q、Polyak target、actor 和 alpha。

SAC 不提供 collection/update ratio、replay warmup、完整 trainer 或自动 snapshot。大图像 replay 应由任务工程选择压缩或 latent buffer，避免直接使用 dense float32 replay。

## DPC API

`DPCConfig(learning_rate=3e-4, weight_decay=1e-4, max_grad_norm=1.0, horizon=64)`。

- `DPCTrainState(controller,optimizer)`。
- `DPCTrainOutputs(loss,metrics,rollout)`。
- `TrajectoryLossFn(rollout) -> (loss,metrics)` protocol。
- `create_train_state(key,obs_dim,action_dim,hidden_dim,num_blocks,network,config)`。
- `create_train_step(env,obs_fn,reward_fn,done_fn,reset_sampler,loss_fn,config)`：返回 NNX-jitted callable `(state,initial_env_state,key) -> (state,final_env_state,outputs)`。
- `mse_observation_loss(target_obs)`：对 rollout `next_obs` 做 MSE。

DPC 通过 deterministic controller 和可微 environment rollout 直接优化轨迹目标。

## PIDM API

`PIDMConfig`、train state、outputs 和 `create_train_state/create_train_step` 与 DPC 对称。

`finite_difference_matching_loss(target_delta)` 比较每步 `next_obs-obs` 与目标 delta，并加入 `1e-3 * mean(action²)` regularization，metrics 为 `pidm/dynamics_mse` 与 `pidm/action_reg`。

## 算法选择与边界

| 算法 | 适用情况 | 包提供 | 调用方负责 |
| --- | --- | --- | --- |
| PPO | 大规模 on-policy 连续控制、asymmetric/recurrent vision | rollout、GAE、BC、update carry | 任务、阶段、评估、snapshot 调度 |
| SAC | off-policy continuous control | replay、网络、minibatch update | 数据采集、warmup、update ratio |
| DPC | 模型可微且轨迹目标明确 | differentiable rollout train step | 可微任务损失与稳定化 |
| PIDM | 匹配目标状态增量/动力学 | dynamics matching loss/train step | 目标 delta 与验证 |

所有 action 网络都输出归一化 `[-1,1]`。物理动作映射、saturation、actuator dynamics 和安全约束不在这些网络内部。
