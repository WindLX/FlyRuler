---
id: IM-71
kind: fact
group: rl
title: 通用 rollout 区分终止候选与 reset carry，用 select_state 替代 Python 分支
source: packages/fly_ruler_rl/src/fly_ruler_rl/rollout.py:1-7,48,71
source_kind: 源码
verification: verified
---

## 事实陈述

`rollout.py` 为所有算法提供同一个 model-agnostic 的 JAX rollout，并刻意区分两个状态：终止的候选 next state 存入 `Transition` 作为审计依据，而 `jax.lax.scan` 的 carry 切换到新采样的 reset state。因为 done 是 traced 的 JAX 值、不能走 Python 分支，reset 与 terminal 的取舍统一由 `select_state` 用 `jnp.where` 在两个同构 State PyTree 上逐叶完成，PPO 也复用同一函数。这条边界使定长向量化 rollout 能在 episode 边界继续推进而不丢失终止审计。
