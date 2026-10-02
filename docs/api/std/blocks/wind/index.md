# fly_ruler_std.blocks.wind

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

风模型 Block：风切变、稳定风与 Dryden 湍流。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`DrydenConfig`](#drydenconfig)         | 类   | 本页     |
| [`DrydenTurbulence`](#drydenturbulence) | 函数 | 本页     |
| [`SteadyWind`](#steadywind)             | 函数 | 本页     |
| [`SteadyWindConfig`](#steadywindconfig) | 类   | 本页     |
| [`WindShear`](#windshear)               | 函数 | 本页     |
| [`WindShearConfig`](#windshearconfig)   | 类   | 本页     |

## 定义

<a id="drydenconfig"></a>

### `DrydenConfig`

```python
class DrydenConfig(BaseModel)
```

Dryden 湍流模型的编译期配置。

<a id="drydenconfig-wind_speed_low"></a>

#### `wind_speed_low`

```python
wind_speed_low: float | None = None
```

低空风速，单位 m/s，为 `None` 时取 15.0。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:13`

<a id="drydenconfig-scale_length_high"></a>

#### `scale_length_high`

```python
scale_length_high: float | None = None
```

高空尺度长度，单位 m，为 `None` 时取 533.4。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:17`

<a id="drydenconfig-wing_span"></a>

#### `wing_span`

```python
wing_span: float | None = None
```

翼展，单位 m，为 `None` 时取 10.0。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:21`

<a id="drydenconfig-expose_wind_speed_low"></a>

#### `expose_wind_speed_low`

```python
expose_wind_speed_low: bool = True
```

是否把低空风速声明为运行时参数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:23`

<a id="drydenconfig-expose_scale_length_high"></a>

#### `expose_scale_length_high`

```python
expose_scale_length_high: bool = True
```

是否把高空尺度长度声明为运行时参数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:27`

<a id="drydenconfig-expose_wing_span"></a>

#### `expose_wing_span`

```python
expose_wing_span: bool = True
```

是否把翼展声明为运行时参数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:31`

<a id="drydenconfig-minimum_airspeed"></a>

#### `minimum_airspeed`

```python
minimum_airspeed: float = 0.1
```

空速正则化下限，必须为正数，单位 m/s，默认 0.1。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:35`

<a id="drydenconfig-minimum_scale_length"></a>

#### `minimum_scale_length`

```python
minimum_scale_length: float = 0.1
```

尺度长度正则化下限，必须为正数，单位 m，默认 0.1。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:39`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:10`

<a id="drydenturbulence"></a>

### `DrydenTurbulence`

```python
def DrydenTurbulence(cfg: DrydenConfig = _DEFAULT_DRYDEN)
```

构造低空与高空混合的 Dryden 湍流 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>DrydenConfig</code> | <code>_DEFAULT_DRYDEN</code> | 湍流配置，给出低空风速、高空尺度长度、翼展与正则化下限。 |

> [!NOTE]
>
> 输入为带限白噪声 `noise`、真空速 `airspeed`、海拔 `altitude`、风向 `wind_direction`、湍流强度 `turb_prob` 与体到 NED 的 `DCM`。状态 `u_gw`、`v_gw`、`w_gw`、`p_gw`、`q_gw`、`r_gw` 为成形滤波器状态。低空按高度计算尺度长度与强度，高空经 `sigma_interp` 插值表取值，两者在 1000 至 2000 ft 之间按混合因子加权。输出 `gust_vel_body` 与 `gust_omega_body` 为机体系阵风速度与角速度，单位 m/s 与 rad/s。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:90`

<a id="steadywind"></a>

### `SteadyWind`

```python
def SteadyWind(cfg: SteadyWindConfig = _DEFAULT_STEADY_CONFIG)
```

把参考高度风速与风向投影为机体系稳定风。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>SteadyWindConfig</code> | <code>_DEFAULT_STEADY_CONFIG</code> | 稳定风配置，<code>enable_wind_shear</code> 决定是否接收切变因子。 |

> [!NOTE]
>
> 输入 `DCM` 为体 FRD 到 NED 的方向余弦矩阵，`wind_speed` 与 `wind_direction` 为参考高度风速与风向；启用切变时另有输入 `wind_shear_factor`。风矢量在水平面内按风向分解并乘切变因子，再左乘 `DCM.T` 得机体系风速。输出 `steady_wind` 为机体系风速，单位 m/s。

```python
@fr.system
def Sys():
    dcm = fr.input("DCM", (3, 3))
    speed = fr.input("wind_speed", (1,))
    direction = fr.input("wind_direction", (1,))
    wind = SteadyWind(SteadyWindConfig(), name="wind")
    dcm >> wind.DCM
    speed >> wind.wind_speed
    direction >> wind.wind_direction
    fr.export(steady=wind.steady_wind)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:91`

<a id="steadywindconfig"></a>

### `SteadyWindConfig`

```python
class SteadyWindConfig(BaseModel)
```

稳定风模型的编译期配置。

<a id="steadywindconfig-enable_wind_shear"></a>

#### `enable_wind_shear`

```python
enable_wind_shear: bool = False
```

是否接收风切变因子输入，为 `False` 时因子取 1。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:82`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:79`

<a id="windshear"></a>

### `WindShear`

```python
def WindShear(cfg: WindShearConfig = _DEFAULT_SHEAR_CONFIG)
```

按 MIL-F-8785C 对数风廓线计算风切变因子。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>WindShearConfig</code> | <code>_DEFAULT_SHEAR_CONFIG</code> | 风切变配置，<code>runway_altitude</code> 为跑道高度，<code>expose_params</code> 决定跑道高度是参数还是常量。 |

> [!NOTE]
>
> 输入 `altitude` 为离地高度，单位 m。计算先把高度换算成英尺并把参考高度截断到 `[1, 1000]` ft，再按 `1 / 1.8 * ln(h / 0.15) / ln(20 / 0.15)` 取剪切因子。输出 `shear_factor` 为无量纲因子。

```python
@fr.system
def Sys():
    altitude = fr.input("altitude", (1,))
    shear = WindShear(WindShearConfig(expose_params=False), name="shear")
    altitude >> shear.altitude
    fr.export(factor=shear.shear_factor)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:24`

<a id="windshearconfig"></a>

### `WindShearConfig`

```python
class WindShearConfig(BaseModel)
```

风切变模型的编译期配置。

<a id="windshearconfig-runway_altitude"></a>

#### `runway_altitude`

```python
runway_altitude: float = 0.0
```

跑道高度，单位 m，用于计算离地高度。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:13`

<a id="windshearconfig-expose_params"></a>

#### `expose_params`

```python
expose_params: bool = True
```

是否把跑道高度声明为运行时参数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:15`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:10`
