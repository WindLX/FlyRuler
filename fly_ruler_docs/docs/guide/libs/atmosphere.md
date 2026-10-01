# atmosphere

标准大气性质计算（US Standard Atmosphere 1976）。

## 可用函数

| 函数                | 说明                   |
| ------------------- | ---------------------- |
| `atmos76(altitude)` | 计算给定高度的大气状态 |

## `AtmResult` 结构

`atmos76()` 返回一个 `NamedTuple` `AtmResult`，字段包括：

| 字段                 | 单位                           | 说明            |
| -------------------- | ------------------------------ | --------------- |
| `density`            | $\mathrm{kg} / \mathrm{m}^{3}$ | 大气密度        |
| `pressure`           | $\mathrm{Pa}$                  | 大气压强        |
| `temperature`        | K                              | 大气温度        |
| `speed_of_sound`     | $\mathrm{m} / \mathrm{s }$     | 声速            |
| `pressure_ratio`     | —                              | 压强比 δ = p/p₀ |
| `density_ratio`      | —                              | 密度比 σ = ρ/ρ₀ |
| `sqrt_density_ratio` | —                              | √σ              |
| `temp_ratio`         | —                              | 温度比 θ = T/T₀ |

## `atmos76(altitude)`

| 参数       | 单位         | 说明          |
| ---------- | ------------ | ------------- |
| `altitude` | $\mathrm{m}$ | 几何/位势高度 |

返回类型为 `AtmResult`，可直接按字段访问。

## 使用说明

- 输入高度为 m，内部先转为位势高度
- 实现覆盖对流层（~11 km），更高高度裁剪处理
- 适合与 `DrydenTurbulence`、`WGS84Gravity` 等配合使用
- 支持域内温度、密度和声速根号参数严格为正，不在公式中追加无量纲 epsilon
- 0 m 与 11 km 裁剪边界是明确的分段边界，不应在边界点假设二阶光滑

## 示例

```python
from fly_ruler_std.libs.atmosphere import atmos76

atm = atmos76(altitude)
rho = atm.density
a = atm.speed_of_sound
```

## 相关页面

- [coordinates](/guide/libs/coordinates)
- [DrydenTurbulence](/guide/blocks/wind/dryden-turbulence)
