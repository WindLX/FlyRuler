---
id: IM-66
kind: fact
group: rl
title: 环境状态是 PyTree 化的纯函数状态，随机性靠显式 PRNG key
source: packages/fly_ruler_rl/src/fly_ruler_rl/envs/base.py:18,101-102; packages/fly_ruler_rl/src/fly_ruler_rl/rollout.py:1-7
source_kind: 源码
verification: verified
---

## 事实陈述

设备侧环境是纯函数式抽象：`State` 是 frozen dataclass 且注册为 JAX PyTree（custom_data 作为可选子树），`FlyRulerEnv` 只持有 core `CompiledModel` 与从它取出的 continuous_fn / discrete_step / backend，不带任何可变运行状态，`reset` 与 `step` 都是 (state, ...) → 新 State 的纯函数。需要随机性的 reset sampler 与 policy 显式接收 PRNG key，而不是依赖隐式全局随机状态，因此同一 State 可以被 jit/vmap 安全地批量重放。这条设备侧边界与宿主侧的 run 生命周期、文件写入、调度完全分离。
