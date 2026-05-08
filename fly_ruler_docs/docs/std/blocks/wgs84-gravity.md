# WGS84Gravity

## Purpose

提供考虑纬度与高度修正的重力模型。

## Description

`WGS84Gravity` 使用 Somigliana 椭球表面重力公式，并叠加基于反平方定律的高度修正。它适用于全球航迹、高空飞行或对重力精度更敏感的任务。

## Ports

| 名称 | 类型 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- | --- |
| `lla` | Input | `(3,)` | `deg,deg,m` | `[latitude, longitude, altitude]` |
| `g_ned` | Output | `(3,)` | `m/s^2` | 局部 `NED` 系重力向量 |

## States

无状态。

## Parameters

无参数。

## Configuration

无配置字段。

## Mathematical Model / Governing Equations

表面重力：

```text
g0 = ge * (1 + k sin^2(lat)) / sqrt(1 - e^2 sin^2(lat))
```

高度修正：

```text
g(h) = g0 * (Re / (Re + h))^2
g_ned = [0, 0, g(h)]
```

## Units and Frames

- 输入纬度和经度为 `deg`，高度为 `m`。
- 输出位于 `NED` 坐标系，重力沿 `Down` 正方向。

## Behavior Notes

- 直接馈通。
- 经度输入当前不参与重力大小计算，但保留在 `lla` 接口中以与导航坐标格式保持一致。

## Typical Use

- 高空、远程或全球范围飞行任务
- 与 `RigidBody6DOF`、导航位置变换联合使用

## Example

```python
g = system.add_block(WGS84Gravity, name="wgs84_g", parent=system)
```

## See Also

- [ConstantGravity](/std/blocks/constant-gravity)
- [coordinates](/std/libs/coordinates)
