# Physics

物理类 Block 提供飞行器动力学的基础对象：六自由度刚体方程和重力模型。

## Block 列表

| $\mathrm{Block}$ | 核心功能 |
| --- | --- |
| [RigidBody6DOFQuaternion](/guide/blocks/physics/rigid-body-6dof) | 完整的六自由度运动/动力学方程：位置、速度、姿态四元数、角速度，提供 12 种派生输出 |
| [RigidBody6DOFMatrix](/guide/blocks/physics/rigid-body-6dof) | 与 quaternion 版本相同的六自由度方程，使用 3×3 rotation matrix 存储姿态 |
| [ConstantGravity](/guide/blocks/physics/constant-gravity) | 常值重力 `[0, 0, m·g0]`，支持外部/参数两种质量传入方式 |
| [WGS84Gravity](/guide/blocks/physics/wgs84-gravity) | 基于 WGS84 椭球的纬度/高度修正重力，使用 Somigliana 公式 + 高度平方反比修正 |
| [GroundContact](/guide/blocks/physics/ground-contact) | 可配置轮胎、滑橇或机脚的多点平地弹簧-阻尼与摩擦接触 subsystem |

## 典型组合

```text
气动模型 ──→ force_body, moment_body ──→ RigidBody6DOFQuaternion ──→ pos/vel/quat/LLA
                                                  ↑
重力模型 ──→ g_ned ────────────────────────────────┘（需在外部合并到合力中）
```

`RigidBody6DOFQuaternion` 本身不包含重力项。重力由外部 Block 输出后，与气动力/推力在外部合并为 `force_body` 再输入。

## 相关页面

- [Wind](/guide/blocks/wind/)
- [Modeling Conventions](/guide/conventions)
