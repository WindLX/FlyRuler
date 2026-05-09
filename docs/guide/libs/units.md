# units

航空航天建模中常见的工程单位换算。

## 可用函数

### Length（长度）

| 函数                        | 方向    |
| --------------------------- | ------- |
| `ft_to_m()` / `m_to_ft()`   | ft ↔ m  |
| `in_to_m()`                 | in → m  |
| `nmi_to_m()` / `m_to_nmi()` | nmi ↔ m |

### Speed（速度）

| 函数                            | 方向                                                   |
| ------------------------------- | ------------------------------------------------------ |
| `kts_to_mps()` / `mps_to_kts()` | kts ↔ $\mathrm{m} / \mathrm{s}$                        |
| `fps_to_mps()` / `mps_to_fps()` | $\mathrm{ft} / \mathrm{s}$ ↔ $\mathrm{m} / \mathrm{s}$ |
| `kmh_to_mps()`                  | km/h → $\mathrm{m} / \mathrm{s}$                       |

### Mass（质量）

| 函数                            | 方向                     |
| ------------------------------- | ------------------------ |
| `slug_to_kg()` / `kg_to_slug()` | slug ↔ $\mathrm{kg}$     |
| `lbm_to_kg()` / `kg_to_lbm()`   | lbm ↔ $\mathrm{kg}$      |
| `weight_lbs_to_mass_slugs()`    | lbf (重量) → slug (质量) |
| `weight_lbs_to_mass_kg()`       | lbf (重量) → kg (质量)   |

### Force（力）

| 函数                        | 方向                          |
| --------------------------- | ----------------------------- |
| `lbf_to_n()` / `n_to_lbf()` | $\mathrm{lbf}$ ↔ $\mathrm{N}$ |

### Moment（力矩）

| 函数                                | 方向                                                             |
| ----------------------------------- | ---------------------------------------------------------------- |
| `lbf_ft_to_nm()` / `nm_to_lbf_ft()` | $\mathrm{lbf} \cdot \mathrm{ft}$ ↔ $\mathrm{N} \cdot \mathrm{m}$ |

### Inertia（惯量）

| 函数                                          | 方向                                                                       |
| --------------------------------------------- | -------------------------------------------------------------------------- |
| `slug_ft2_to_kg_m2()` / `kg_m2_to_slug_ft2()` | $\mathrm{slug} \cdot \mathrm{ft}^{2}$ ↔ $\mathrm{kg} \cdot \mathrm{m}^{2}$ |

### Pressure（压力）

| 函数                            | 方向                            |
| ------------------------------- | ------------------------------- |
| `psf_to_pa()` / `pa_to_psf()`   | $\mathrm{psf}$ ↔ $\mathrm{Pa}$  |
| `inhg_to_pa()` / `pa_to_inhg()` | $\mathrm{inHg}$ ↔ $\mathrm{Pa}$ |
| `psi_to_pa()` / `pa_to_psi()`   | $\mathrm{psi}$ ↔ $\mathrm{Pa}$  |
| `atm_to_pa()` / `pa_to_atm()`   | $\mathrm{atm}$ ↔ $\mathrm{Pa}$  |

### Temperature（温度）

| 函数                                                | 方向   |
| --------------------------------------------------- | ------ |
| `celsius_to_kelvin()` / `kelvin_to_celsius()`       | °C ↔ K |
| `fahrenheit_to_kelvin()` / `kelvin_to_fahrenheit()` | °F ↔ K |
| `rankine_to_kelvin()`                               | °R → K |

### Angle（角度）

| 函数                            | 方向    |
| ------------------------------- | ------- |
| `deg_to_rad()` / `rad_to_deg()` | ° ↔ rad |

## 使用说明

- 角度换算针对常量或纯数值脚本；若后端已提供 `radians()` / `degrees()`，优先使用后端原语
- 全部以 SI 为基准，提供英制/航空常用单位到 SI 的双向换算

## 示例

```python
from fly_ruler_std.libs.units import Length, Speed, Angle

alt_m = Length.ft_to_m(30000.0)       # 30000 ft → m
V_mps = Speed.kts_to_mps(250.0)       # 250 kts → m/s
alpha_rad = Angle.deg_to_rad(5.0)     # 5° → rad
```

## 相关页面

- [Modeling Conventions](/guide/conventions)
- [DrydenTurbulence](/guide/blocks/wind/dryden-turbulence)
