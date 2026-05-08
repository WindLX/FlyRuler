# Libraries Overview

## Description

`fly_ruler_std.libs` 提供与 Block 配套使用的工程函数库。它们主要承担坐标变换、姿态表示、标准大气和单位换算等职责，适合作为模型定义、派生量计算和后处理逻辑的基础工具。

## Available Libraries

| Library | 用途 |
| --- | --- |
| [atmosphere](/std/libs/atmosphere) | 标准大气性质计算 |
| [coordinates](/std/libs/coordinates) | 坐标变换、航迹角与导航位置换算 |
| [linear](/std/libs/linear) | 线性系统辅助库预留位置 |
| [rotation](/std/libs/rotation) | 四元数与姿态变换原语 |
| [units](/std/libs/units) | 单位换算 |

## Typical Use

- `RigidBody6DOF` 输出派生量
- 风场和气动角度转换
- 标准大气、大地坐标和工程量单位统一

## See Also

- [Modeling Conventions](/std/conventions)
- [Physics](/std/blocks/physics)
- [Wind](/std/blocks/wind)
