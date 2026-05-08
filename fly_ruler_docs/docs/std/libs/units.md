# units

## Purpose

提供航空航天建模中常见的工程单位换算。

## Available Functions

按类别组织如下：

| 类别 | 对象 |
| --- | --- |
| 长度 | `Length` |
| 速度 | `Speed` |
| 质量 | `Mass` |
| 力 | `Force` |
| 力矩 | `Moment` |
| 转动惯量 | `Inertia` |
| 压力 | `Pressure` |
| 温度 | `Temperature` |
| 角度 | `Angle` |

## Function Reference

### Length

- `ft_to_m()`
- `m_to_ft()`
- `in_to_m()`
- `nmi_to_m()`
- `m_to_nmi()`

### Speed

- `kts_to_mps()`
- `mps_to_kts()`
- `fps_to_mps()`
- `mps_to_fps()`
- `kmh_to_mps()`

### Mass

- `slug_to_kg()`
- `kg_to_slug()`
- `lbm_to_kg()`
- `kg_to_lbm()`
- `weight_lbs_to_mass_slugs()`
- `weight_lbs_to_mass_kg()`

### Force

- `lbf_to_n()`
- `n_to_lbf()`

### Moment

- `lbf_ft_to_nm()`
- `nm_to_lbf_ft()`

### Inertia

- `slug_ft2_to_kg_m2()`
- `kg_m2_to_slug_ft2()`

### Pressure

- `psf_to_pa()`
- `pa_to_psf()`
- `inhg_to_pa()`
- `pa_to_inhg()`
- `psi_to_pa()`
- `pa_to_psi()`
- `atm_to_pa()`
- `pa_to_atm()`

### Temperature

- `celsius_to_kelvin()`
- `kelvin_to_celsius()`
- `fahrenheit_to_kelvin()`
- `kelvin_to_fahrenheit()`
- `rankine_to_kelvin()`

### Angle

- `deg_to_rad()`
- `rad_to_deg()`

## Frames / Units / Conventions

- `units.py` 主要承担 SI 与英制/航空工程常用单位之间的转换。
- 对向量化运算，若数学后端已提供 `radians()` / `degrees()`，角度换算优先使用后端原语；`Angle` 更适合常量或纯数值脚本。

## Usage Examples

```python
alt_ft = Length.m_to_ft(alt_m)
V_fps = Speed.mps_to_fps(V_mps)
mass_kg = Mass.weight_lbs_to_mass_kg(weight_lbs)
```

## Related Blocks

- [DrydenTurbulence](/std/blocks/dryden-turbulence)
- [WindShear](/std/blocks/wind-shear)
