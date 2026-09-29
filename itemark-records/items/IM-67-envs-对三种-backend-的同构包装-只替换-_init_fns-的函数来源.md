---
id: IM-67
kind: fact
group: rl
title: envs 对三种 backend 的同构包装：只替换 _init_fns 的函数来源
source: packages/fly_ruler_rl/src/fly_ruler_rl/envs/jax.py:13-25,41-50; packages/fly_ruler_rl/src/fly_ruler_rl/envs/numpy.py:13-30; packages/fly_ruler_rl/src/fly_ruler_rl/envs/casadi.py:15-45
source_kind: 源码
verification: verified
---

## 事实陈述

三个后端环境共享同一 `FlyRulerEnv` 抽象，子类唯一要做的是 `_init_fns` 返回 (continuous_fn, discrete_step, backend) 并在构造时校验 `model.backend` 身份：NumPyEnv 直接复用 model 的 numpy 函数，JaxEnv 用 jax.vmap(in_axes=(None,0,0,0,0)) 得到向量化环境，CasADiEnv 则先经 `codegen(model, NativeCodegenSpec)` 把符号模型降级为 native numpy 代码再包装。因此换后端不改变 env 的 reset/step 语义、只替换底层函数来源，而 AGENTS.md 进一步要求 NumPy/JAX/CasADi 三种环境遵守相同 discrete_fn 与状态更新语义并维护跨后端回归。
