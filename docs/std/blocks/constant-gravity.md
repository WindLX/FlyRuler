# ConstantGravity

## Purpose

提供常值重力向量 `g_ned = [0, 0, g0]`。

## Description

`ConstantGravity` 适合局部、低空、短时飞行动力学仿真。它假设重力大小恒定，且在 `NED` 坐标系中始终沿 `Down` 正方向作用。

## Ports

| 名称 | 类型 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- | --- |
| `g_ned` | Output | `(3,)` | `m/s^2` | NED 系重力向量 |

## States

无状态。

## Parameters

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `g0` | `(1,)` | `m/s^2` | 重力常数，默认取 `9.80665` |

## Configuration

无配置字段。

## Mathematical Model / Governing Equations

```text
g_ned = [0, 0, g0]
```

## Units and Frames

- 输出位于 `NED` 坐标系。
- `Down` 为正，因此重力向量第三分量为正值。

## Behavior Notes

- 直接馈通。
- 若未提供参数 `g0`，源码使用默认常数 `9.80665 m/s^2`。

## Typical Use

- 战术飞行控制律开发
- 局部动力学与线性化验证

## Example

```python
g = system.add_block(ConstantGravity, name="g", parent=system)
```

## See Also

- [WGS84Gravity](/std/blocks/wgs84-gravity)
- [RigidBody6DOF](/std/blocks/rigid-body-6dof)
