# fr_gtm.components.wind

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

由标准风 Block 组合而成的 GTM 风子系统。

## 公开成员

| 名称                        | 类型 | 定义位置 |
| --------------------------- | ---- | -------- |
| [`WindConfig`](#windconfig) | 类   | 本页     |
| [`WindParams`](#windparams) | 函数 | 本页     |
| [`Wind`](#wind)             | 函数 | 本页     |

## 定义

<a id="windconfig"></a>

### `WindConfig`

```python
class WindConfig(BaseModel)
```

编译期风切变与 Dryden 标定值。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>runway_altitude</code> | <code>float</code> | 风切变使用的跑道高度，单位 m。 |
| <code>wind_speed_low</code> | <code>float</code> | 低空风强度，单位 m/s，必须为正。 |
| <code>scale_length_high</code> | <code>float</code> | 高空尺度长度，单位 m，必须为正。 |
| <code>noise_sample_time</code> | <code>float</code> | 噪声采样时间，单位 s，必须为正。 |
| <code>wing_span</code> | <code>float</code> | Dryden 使用的翼展，单位 m，必须为正。 |

> [!NOTE]
>
> 平均风速、风向与湍流强度仍是运行时参数；风向在公开模型中统一使用弧度。

<a id="windconfig-runway_altitude"></a>

#### `runway_altitude`

```python
runway_altitude: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/wind.py:30`

<a id="windconfig-wind_speed_low"></a>

#### `wind_speed_low`

```python
wind_speed_low: float = 15.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/wind.py:31`

<a id="windconfig-scale_length_high"></a>

#### `scale_length_high`

```python
scale_length_high: float = 533.4
```

实现位置：`models/fr_gtm/src/fr_gtm/components/wind.py:32`

<a id="windconfig-noise_sample_time"></a>

#### `noise_sample_time`

```python
noise_sample_time: float = 0.1
```

实现位置：`models/fr_gtm/src/fr_gtm/components/wind.py:33`

<a id="windconfig-wing_span"></a>

#### `wing_span`

```python
wing_span: float = 10.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/wind.py:34`

实现位置：`models/fr_gtm/src/fr_gtm/components/wind.py:15`

<a id="windparams"></a>

### `WindParams`

```python
def WindParams() -> None
```

稳态风与湍流 Block 共享的运行时风参数。

> [!NOTE]
>
> 风向为从 NED 北向顺时针的弧度。`SteadyWind` 与 `DrydenTurbulence` 现在消费同一套 SI 角度单位，因此无需模型侧换算或兼容分支。

实现位置：`models/fr_gtm/src/fr_gtm/components/wind.py:37`

<a id="wind"></a>

### `Wind`

```python
def Wind(cfg: WindConfig) -> None
```

组合经风切变修正的稳态风与带门控的 Dryden 湍流。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>WindConfig</code> | <code>—</code> | GTM 配置，提供跑道高度、低空风强度、高空尺度长度与翼展。 |

> [!NOTE]
>
> Dryden 滤波器时间常数由机体系速度模值驱动，刻意不使用经风修正的真空速，否则会经气动模型形成 Block 级代数环。湍流参数为零时同时门控激励与输出，但保留标准 Dryden 状态布局不变。

实现位置：`models/fr_gtm/src/fr_gtm/components/wind.py:93`
