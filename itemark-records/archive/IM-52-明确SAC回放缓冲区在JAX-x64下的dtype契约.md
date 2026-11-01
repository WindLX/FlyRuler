---
id: IM-52
kind: work
group: workspace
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

RL算法包已从本工作区移除；此项作为历史未完成问题归档，不再列入当前实现计划。若后续在独立算法项目继续SAC工作，应重新确认其dtype合同与实际代码。

## 进展

2026-10-02：根test-packages中RL36项通过，但SAC测试产生JAX scatter float64→float32 FutureWarning。源码定位为packages/fly_ruler_rl/src/fly_ruler_rl/algorithms/sac.py中create_replay_buffer与add_to_replay_buffer；默认buffer dtype为jnp.float32。
2026-11-01：移除工作区RL算法包时，将本项归入workspace历史记录并归档；保留原todo状态及警告证据，不将未实施的dtype修正标记为完成。
