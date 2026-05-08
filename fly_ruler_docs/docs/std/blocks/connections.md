# Connections

## Description

Connection 类 Block 负责信号路由，不引入额外物理状态。它们适用于将标量/向量信号重新组织成更适合下游 Block 消费的结构。

## Available Blocks

| Block | 用途 |
| --- | --- |
| [Mux](/std/blocks/mux) | 将多个输入拼接成单一向量 |
| [Demux](/std/blocks/demux) | 将单一向量拆分为多个输出 |
| [Selector](/std/blocks/selector) | 从输入向量中抽取指定元素 |

## Typical Use

- 控制面命令组装
- 状态向量拆分给多个子模型
- 传感器或监视信号选通

## Related Categories

- [Actuators](/std/blocks/actuators)
- [Continuous Systems](/std/blocks/continuous-systems)
