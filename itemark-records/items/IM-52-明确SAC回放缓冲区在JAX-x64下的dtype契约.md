---
id: IM-52
kind: work
group: rl
title: 明确SAC回放缓冲区在JAX x64下的dtype契约
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-1
---

## 目标

明确SAC replay buffer与输入transition在JAX CPU x64下的dtype契约，消除float64写入float32 buffer的隐式scatter转换。

## 验收

先确认buffer保留float32或采用输入dtype的规则；增加真实SAC batch插入/采样回归，在CPU x64下将相关FutureWarning视为错误时通过，同时保持默认训练行为。

## 当前下一步

后续RL专项确认dtype取舍再实施；本轮仅记录真实警告，不修改训练数值。

## 进展

2026-10-02：根test-packages中RL36项通过，但SAC测试产生JAX scatter float64→float32 FutureWarning。源码定位为packages/fly_ruler_rl/src/fly_ruler_rl/algorithms/sac.py中create_replay_buffer与add_to_replay_buffer；默认buffer dtype为jnp.float32。
