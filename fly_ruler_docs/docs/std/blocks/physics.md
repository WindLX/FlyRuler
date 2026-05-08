# Physics

## Description

Physics 类 Block 为飞行动力学建模提供基础物理对象。当前包括重力模型和六自由度刚体方程，是构建飞行器主运动学/动力学模型的核心。

## Available Blocks

| Block | 用途 |
| --- | --- |
| [ConstantGravity](/std/blocks/constant-gravity) | 常值重力模型 |
| [WGS84Gravity](/std/blocks/wgs84-gravity) | 考虑纬度与高度修正的重力模型 |
| [RigidBody6DOF](/std/blocks/rigid-body-6dof) | 刚体六自由度动力学 |

## Typical Use

- 6-DOF 飞行动力学主模型
- 全局飞行与局部战术飞行两类重力精度需求切换
- 与风场、气动、推进及控制律模型耦合

## Related Categories

- [Wind](/std/blocks/wind)
- [Modeling Conventions](/std/conventions)
