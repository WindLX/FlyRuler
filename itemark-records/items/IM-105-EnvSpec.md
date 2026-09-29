---
id: IM-105
kind: term
group: rl
title: EnvSpec
aliases: 环境规格
source: packages/fly_ruler_rl/src/fly_ruler_rl/types.py:16-20
---

## 定义

描述环境的静态维度与取值边界的只读契约（`obs_dim`、`action_dim`、`action_low`/`action_high` 等），由用户提供、被算法层消费；算法据此决定网络输入输出与动作裁剪，因此算法不依赖任何具体飞行器或模型路径。
