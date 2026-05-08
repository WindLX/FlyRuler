# Discrete Systems

## Description

Discrete Systems 类 Block 提供以步为单位更新的离散信号存储和延迟能力。它们不依赖连续积分器，但依赖执行模型的离散步推进。

## Available Blocks

| Block | 用途 |
| --- | --- |
| [Delay](/std/blocks/delay) | `z^-N` 多步延迟 |
| [Memory](/std/blocks/memory) | 单步记忆 |

## Typical Use

- 采样保持与一拍延迟
- 离散控制算法的历史值缓存
- 信号链上的传播延迟建模

## Related Categories

- [Connections](/std/blocks/connections)
- [Continuous Systems](/std/blocks/continuous-systems)
