---
id: IM-65
kind: fact
group: rl
title: 算法层与飞行器解耦：只依赖 Protocol、EnvSpec 与用户 hook
source: packages/fly_ruler_rl/src/fly_ruler_rl/types.py:17,33,52,64-95; packages/fly_ruler_rl/AGENTS.md:1-17
source_kind: 源码
verification: verified
---

## 事实陈述

`fly_ruler_rl` 的算法层与具体飞行器解耦靠的是 `types.py` 的 Protocol 与记录类型：算法只依赖 `EnvSpec`（观测/动作维度与边界）、`DoneInfo` / `StepInfo` / `Transition` 这些 NamedTuple，以及 `ObsFn`、`RewardFn`、`DoneFn`、`ResetSampler`、`PolicyFn` 五个用户 hook。observation、reward、done、reset 全部来自 hook，包内只给 `y_observation`、`x_observation`、`zero_reward`、`never_done` 这几个默认实现，因此算法代码里不出现任何具体模型路径或变量名，换飞行器不需要改算法。
