# atmosphere

标准大气性质计算（US Standard Atmosphere 1976）。

## 可用函数

| 函数                                    | 说明                   |
| --------------------------------------- | ---------------------- |
| `Atmosphere.atmos76(backend, altitude)` | 计算给定高度的大气状态 |

## `Atmosphere` 结构

`atmos76()` 返回一个具名结构，字段包括：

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

## `Atmosphere.atmos76(backend, altitude)`

| 参数       | 单位         | 说明          |
| ---------- | ------------ | ------------- |
| `backend`  | —            | 数学后端      |
| `altitude` | $\mathrm{m}$ | 几何/位势高度 |

## 使用说明

- 输入高度为 m，内部先转为位势高度
- 实现覆盖对流层（~11 km），更高高度裁剪处理
- 适合与 `DrydenTurbulence`、`WGS84Gravity` 等配合使用

## 示例

```python
from fly_ruler_std.libs.atmosphere import Atmosphere

atm = Atmosphere.atmos76(NumpyBackend, 5000.0)  # 5 km
rho = atm.density         # 密度
a = atm.speed_of_sound    # 声速
```

## 相关页面

- [coordinates](/guide/libs/coordinates)
- [DrydenTurbulence](/guide/blocks/wind/dryden-turbulence)
