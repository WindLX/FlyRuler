# Actuators

## Description

Actuator 类 Block 用于把理想控制指令转换为带动态、幅值限制和速率限制的执行机构响应。当前库中提供 `SimpleActuator`，用于舵面、节流阀或任意低阶执行机构原型建模。

## Available Blocks

| Block | 用途 |
| --- | --- |
| [SimpleActuator](/std/blocks/simple-actuator) | 一阶执行器动态，支持位置限幅和速率限制 |

## Typical Use

- 舵机、作动筒、油门等命令跟踪模型
- 控制律闭环中的执行器带宽和饱和效应
- Trim 与非 Trim 两种仿真模式切换

## Related Categories

- [Continuous Systems](/std/blocks/continuous-systems)
- [Physics](/std/blocks/physics)
