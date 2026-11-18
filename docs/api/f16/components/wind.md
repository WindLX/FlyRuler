# fr_f16.components.wind

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

由标准 FlyRuler 风块组合而成的 F-16 风子系统。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`F16WindConfig`](#f16windconfig)         | 类   | 本页     |
| [`F16Wind`](#f16wind)                     | 函数 | 本页     |
| [`F16WindParameters`](#f16windparameters) | 函数 | 本页     |

## 定义

<a id="f16windconfig"></a>

### `F16WindConfig`

```python
class F16WindConfig(BaseModel)
```

稳态风、风切变与 Dryden 默认值。

`wind_direction` 是从 NED 正北顺时针量取的弧度。运行时参数可以在不重新编译的情况下调整风速、风向和湍流强度。Dryden 成形滤波器使用局部配置中显式给出的翼展，并在此保留低/高空标定参数。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>runway_altitude</code> | <code>float</code> | NED 参考跑道高度 <code>[m]</code>。 |
| <code>wind_speed</code> | <code>float</code> | 参考稳态风速 <code>[m/s]</code>，非负。 |
| <code>wind_direction</code> | <code>float</code> | 平均风向 <code>[rad]</code>，从正北顺时针。 |
| <code>turbulence_level</code> | <code>float</code> | Dryden 湍流强度，取值范围 0~7。 |
| <code>wind_speed_low</code> | <code>float</code> | Dryden 低空风速输入 <code>[m/s]</code>，须为正。 |
| <code>scale_length_high</code> | <code>float</code> | Dryden 高空尺度长度 <code>[m]</code>，须为正。 |

<a id="f16windconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid', allow_inf_nan=False)
```

冻结风场配置并拒绝未知字段。

实现位置：`models/fr_f16/src/fr_f16/components/wind.py:34`

<a id="f16windconfig-wing_span"></a>

#### `wing_span`

```python
wing_span: float = Length.ft_to_m(30.0)
```

Dryden 翼展尺度，m，由整机工厂显式注入。

实现位置：`models/fr_f16/src/fr_f16/components/wind.py:36`

<a id="f16windconfig-runway_altitude"></a>

#### `runway_altitude`

```python
runway_altitude: float = 0.0
```

实现位置：`models/fr_f16/src/fr_f16/components/wind.py:39`

<a id="f16windconfig-wind_speed"></a>

#### `wind_speed`

```python
wind_speed: float = 0.0
```

实现位置：`models/fr_f16/src/fr_f16/components/wind.py:40`

<a id="f16windconfig-wind_direction"></a>

#### `wind_direction`

```python
wind_direction: float = 0.0
```

实现位置：`models/fr_f16/src/fr_f16/components/wind.py:41`

<a id="f16windconfig-turbulence_level"></a>

#### `turbulence_level`

```python
turbulence_level: float = 0.0
```

实现位置：`models/fr_f16/src/fr_f16/components/wind.py:42`

<a id="f16windconfig-wind_speed_low"></a>

#### `wind_speed_low`

```python
wind_speed_low: float = 15.0
```

实现位置：`models/fr_f16/src/fr_f16/components/wind.py:43`

<a id="f16windconfig-scale_length_high"></a>

#### `scale_length_high`

```python
scale_length_high: float = 533.4
```

实现位置：`models/fr_f16/src/fr_f16/components/wind.py:46`

实现位置：`models/fr_f16/src/fr_f16/components/wind.py:18`

<a id="f16wind"></a>

### `F16Wind`

```python
def F16Wind(cfg: F16WindConfig) -> None
```

组合剪切修正后的稳态风与带门控的 Dryden 湍流。

Dryden 的空速取机体系速度模长而非风修正后的 TAS，因此风子系统不会通过气动通道形成代数反馈环。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16WindConfig</code> | <code>—</code> | F-16 配置，提供风场与 Dryden 参数。 |

实现位置：`models/fr_f16/src/fr_f16/components/wind.py:67`

<a id="f16windparameters"></a>

### `F16WindParameters`

```python
def F16WindParameters(cfg: F16WindConfig) -> None
```

暴露运行时风参数，默认值来自编译期配置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16WindConfig</code> | <code>—</code> | F-16 配置，提供风速、风向和湍流强度的默认值。 |

实现位置：`models/fr_f16/src/fr_f16/components/wind.py:49`
