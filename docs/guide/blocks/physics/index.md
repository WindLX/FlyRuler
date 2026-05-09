# Physics

物理类 Block 提供飞行器动力学的基础对象：六自由度刚体方程和重力模型。

## Block 列表

| $\mathrm{Block}$                                             | 核心功能                                                                          |
| ------------------------------------------------- | --------------------------------------------------------------------------------- |
| [RigidBody6DOF](/guide/blocks/physics/rigid-body-6dof)    | 完整的六自由度运动/动力学方程：位置、速度、姿态四元数、角速度，提供 12 种派生输出 |
| [ConstantGravity](/guide/blocks/physics/constant-gravity) | 常值重力加速度 `[0, 0, g0]`，不随位置/高度变化                                    |
| [WGS84Gravity](/guide/blocks/physics/wgs84-gravity)       | 基于 WGS84 椭球的纬度/高度修正重力，使用 Somigliana 公式 + 高度平方反比修正       |

## 典型组合

```text
气动模型 ──→ force_body, moment_body ──→ RigidBody6DOF ──→ pos/vel/quat/LLA
                                                  ↑
重力模型 ──→ g_ned ────────────────────────────────┘（需在外部合并到合力中）
```

`RigidBody6DOF` 本身不包含重力项。重力由外部 Block 输出后，与气动力/推力在外部合并为 `force_body` 再输入。

## 相关页面

- [Wind](/guide/blocks/wind/)
- [Modeling Conventions](/guide/conventions)
