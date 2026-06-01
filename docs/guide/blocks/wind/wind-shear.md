# WindShear

MIL-F-8785C 风切变系数。按离地高度计算修正因子，供 `SteadyWind` 使用。

## 端口

| 名称           | 类型   | 维度 | 单位         | 说明       |
| -------------- | ------ | ---- | ------------ | ---------- |
| `altitude`     | Input  | (1,) | $\mathrm{m}$ | 离地高度   |
| `shear_factor` | Output | (1,) | —            | 风切变系数 |

无状态。

## Config

| 字段              | 类型  | 默认值 | 说明         |
| ----------------- | ----- | ------ | ------------ |
| `runway_altitude` | float | `0.0`  | 跑道标高 (m) |

## 参数

| 名称              | 维度 | 默认值                    | 单位         | 说明     |
| ----------------- | ---- | ------------------------- | ------------ | -------- |
| `runway_altitude` | (1,) | `config.runway_altitude`  | $\mathrm{m}$ | 跑道标高 |

## 数学模型

内部先将高度转 ft，对参考高度做 [1, 1000] ft 裁剪：

$$f_{\text{shear}} = \frac{1}{1.8} \cdot \frac{\ln(h / 0.15)}{\ln(20 / 0.15)}$$

## 使用说明

- 直接馈通
- 高度输入为 m，内部按 ft 经验公式计算
- 典型场景：低空进近、起飞滑跑、着陆

## 示例

```python
from fly_ruler_std.blocks.wind import WindShear

shear = system.add_block(WindShear, name="shear")
```

## 相关页面

- [SteadyWind](/guide/blocks/wind/steady-wind)
- [DrydenTurbulence](/guide/blocks/wind/dryden-turbulence)
