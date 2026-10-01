# fly_ruler_std.blocks.wind.dryden

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

基于 MIL-F-8785C 的 Dryden 大气湍流 Block。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`DrydenConfig`](#drydenconfig)         | 类   | 本页     |
| [`MAX_HEIGHT_LOW`](#max_height_low)     | 属性 | 本页     |
| [`MIN_HEIGHT_HIGH`](#min_height_high)   | 属性 | 本页     |
| [`DrydenTurbulence`](#drydenturbulence) | 函数 | 本页     |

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

<a id="drydenconfig-validate_optional_positive"></a>

#### `validate_optional_positive`

```python
def validate_optional_positive(value: float | None) -> float | None
```

校验可选尺寸参数为有限正数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>float \| None</code> | <code>—</code> | 待校验的尺寸参数，<code>None</code> 表示未设置。 |

**返回**

| 类型                       | 说明                                      |
| -------------------------- | ----------------------------------------- |
| <code>float \| None</code> | float \| None: 校验通过后原样返回的取值。 |

**异常**

| 类型                    | 说明                     |
| ----------------------- | ------------------------ |
| <code>ValueError</code> | 取值非有限或非正时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:44`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:10`

<a id="max_height_low"></a>

### `MAX_HEIGHT_LOW`

```python
MAX_HEIGHT_LOW = 1000.0
```

低空模型的适用高度上限，单位英尺。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:84`

<a id="min_height_high"></a>

### `MIN_HEIGHT_HIGH`

```python
MIN_HEIGHT_HIGH = 2000.0
```

高空模型的适用高度下限，单位英尺。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/dryden.py:86`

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
