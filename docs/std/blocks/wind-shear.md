# WindShear

## Purpose

根据高度计算稳态风修正用的风切变系数。

## Description

`WindShear` 是直接馈通 Block，依据 `MIL-F-8785C` 形式计算风切变因子。该因子通常作为 `SteadyWind` 的可选输入，用于让参考高度风速按离地高度变化。

## Ports

| 名称 | 类型 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- | --- |
| `altitude` | Input | `(1,)` | `m` | 离地高度 |
| `shear_factor` | Output | `(1,)` | `dimensionless` | 风切变系数 |

## States

无状态。

## Parameters

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `runway_altitude` | `(1,)` | `m` | 跑道标高 |

## Configuration

无配置字段。

## Mathematical Model / Governing Equations

源码实现先将高度转换为英尺，并对参考高度做 `[1, 1000] ft` 裁剪，然后计算：

```text
shear_factor = (1 / 1.8) * ln(h / 0.15) / ln(20 / 0.15)
```

其中 `h` 为相对跑道标高后的裁剪高度。

## Units and Frames

- 输入输出不涉及坐标系。
- 高度输入为 `m`，内部按英尺经验公式计算。

## Behavior Notes

- 直接馈通。
- 页面中公式与源码一致，不额外引入其他风剖面模型。

## Typical Use

- 低空进近、起飞滑跑与着陆场景
- 作为 `SteadyWind` 的 `wind_shear_factor` 上游

## Example

```python
shear = system.add_block(WindShear, name="shear", parent=system)
```

## See Also

- [SteadyWind](/std/blocks/steady-wind)
- [Wind](/std/blocks/wind)
