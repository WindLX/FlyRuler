# atmosphere

## Purpose

提供标准大气性质计算。

## Available Functions

| 函数 | 说明 |
| --- | --- |
| `Atmosphere.atmos76()` | 计算简化版 US Standard Atmosphere 1976 性质 |

## Function Reference

### `Atmosphere`

返回一个具名结构，字段包括：

- `density`
- `pressure`
- `temperature`
- `speed_of_sound`
- `pressure_ratio`
- `density_ratio`
- `sqrt_density_ratio`
- `temp_ratio`

### `Atmosphere.atmos76(backend, altitude)`

| 输入 | 含义 |
| --- | --- |
| `backend` | 数学后端 |
| `altitude` | 几何/位势高度，单位 `m` |

| 输出 | 含义 |
| --- | --- |
| `Atmosphere` | 大气状态与无量纲比值 |

## Frames / Units / Conventions

- 输入高度单位为 `m`。
- 实现中会先将几何高度转换为位势高度。
- 当前代码主要覆盖对流层到 11 km 附近的简化逻辑，并对更高高度进行裁剪以保持稳定。

## Usage Examples

```python
atm = Atmosphere.atmos76(NumpyBackend, altitude_m)
rho = atm.density
a = atm.speed_of_sound
```

## Related Blocks

- [DrydenTurbulence](/std/blocks/dryden-turbulence)
- [RigidBody6DOF](/std/blocks/rigid-body-6dof)
