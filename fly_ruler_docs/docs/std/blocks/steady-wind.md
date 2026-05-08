# SteadyWind

## Purpose

将给定风速和风向转换为机体系稳态风向量，可选叠加风切变系数。

## Description

`SteadyWind` 是直接馈通 Block。它先在 `NED` 中构造风速向量，再依据 `quat` 将其变换到 `BODY` 坐标系。若启用了风切变，则在变换前按 `wind_shear_factor` 缩放风速。

## Ports

### Inputs

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `quat` | `(4,)` | `dimensionless` | Body 到 NED 四元数 |
| `wind_speed` | `(1,)` | `m/s` | 参考高度风速 |
| `wind_direction` | `(1,)` | `deg` | 参考高度风向 |
| `wind_shear_factor` | `(1,)` | `dimensionless` | 仅在启用风切变时存在 |

### Outputs

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `steady_wind` | `(3,)` | `m/s` | 机体系稳态风向量 |

## States

无状态。

## Parameters

无参数。

## Configuration

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `enable_wind_shear` | `bool` | `False` | 是否暴露 `wind_shear_factor` 输入 |

## Mathematical Model / Governing Equations

在 `NED` 中先构造：

```text
V_wind_ned = -wind_speed * [cos(dir), sin(dir), 0]
```

若启用风切变：

```text
V_wind_ned = V_wind_ned * wind_shear_factor
```

随后使用四元数共轭把 `NED` 风矢量旋转到 `BODY`：

```text
V_wind_body = rotate(conj(q_bn), V_wind_ned)
```

## Units and Frames

- 风向输入为 `deg`。
- 输出位于 `BODY` 坐标系。

## Behavior Notes

- 直接馈通。
- 源码中负号意味着给定风向按“风来自该方向”的工程语义解释。

## Typical Use

- 给 `RigidBody6DOF` 或气动模型叠加背景风
- 与 `WindShear`、`DrydenTurbulence` 一起构造分层风场

## Example

```python
wind = system.add_block(
    SteadyWind,
    name="steady_wind",
    config=SteadyWind.Config(enable_wind_shear=True),
)
```

## See Also

- [WindShear](/std/blocks/wind-shear)
- [DrydenTurbulence](/std/blocks/dryden-turbulence)
