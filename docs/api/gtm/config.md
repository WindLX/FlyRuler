# fr_gtm.config

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler GTM 模型的配置对象。

源 `gtm_ad` 包构建一个大型运行时配置对象；本模块保留相同的默认参数推导，但把数据暴露为 FlyRuler `BaseModel`，使每个子系统只接收自己拥有的配置。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`Mode`](#mode) | 类 | 本页 |
| [`AircraftConfig`](#aircraftconfig) | 类 | 本页 |
| [`ActuatorConfig`](#actuatorconfig) | 类 | 本页 |
| [`GTMConfig`](#gtmconfig) | 类 | 本页 |
| [`AeroConfig`](components/aero.md#aeroconfig) | 类 | [fr_gtm.components.aero](components/aero.md) |
| [`EngineConfig`](components/engine.md#engineconfig) | 类 | [fr_gtm.components.engine](components/engine.md) |
| [`EngineLoadsConfig`](components/engine.md#engineloadsconfig) | 类 | [fr_gtm.components.engine](components/engine.md) |
| [`FirstOrderThrottleLagConfig`](components/engine.md#firstorderthrottlelagconfig) | 类 | [fr_gtm.components.engine](components/engine.md) |
| [`JetCatThrottleLagConfig`](components/engine.md#jetcatthrottlelagconfig) | 类 | [fr_gtm.components.engine](components/engine.md) |
| [`SensorConfig`](components/sensor.md#sensorconfig) | 类 | [fr_gtm.components.sensor](components/sensor.md) |
| [`SensorSingleConfig`](components/sensor.md#sensorsingleconfig) | 类 | [fr_gtm.components.sensor](components/sensor.md) |
| [`WindConfig`](components/wind.md#windconfig) | 类 | [fr_gtm.components.wind](components/wind.md) |

## 定义

<a id="mode"></a>

### `Mode`

```python
class Mode(str, Enum)
```

GTM 襟翼与起落架气动构型。

**属性**

| 名称                             | 类型 | 说明                           |
| -------------------------------- | ---- | ------------------------------ |
| <code>NORMAL</code>              | —    | 光洁构型，无襟翼、起落架收起。 |
| <code>HALF_FLAP_GEAR_UP</code>   | —    | 半襟翼、起落架收起。           |
| <code>FULL_FLAP_GEAR_UP</code>   | —    | 全襟翼、起落架收起。           |
| <code>FULL_FLAP_GEAR_DOWN</code> | —    | 全襟翼、起落架放下。           |

<a id="mode-normal"></a>

#### `NORMAL`

```python
NORMAL = 'normal'
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:30`

<a id="mode-half_flap_gear_up"></a>

#### `HALF_FLAP_GEAR_UP`

```python
HALF_FLAP_GEAR_UP = '0.5_flap_gear_up'
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:31`

<a id="mode-full_flap_gear_up"></a>

#### `FULL_FLAP_GEAR_UP`

```python
FULL_FLAP_GEAR_UP = '1_flap_gear_up'
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:32`

<a id="mode-full_flap_gear_down"></a>

#### `FULL_FLAP_GEAR_DOWN`

```python
FULL_FLAP_GEAR_DOWN = '1_flap_gear_down'
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:33`

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:20`

<a id="aircraftconfig"></a>

### `AircraftConfig`

```python
class AircraftConfig(BaseModel)
```

标称飞机几何与质量特性。

默认值即全尺寸模型；`AircraftConfig.fullscale()` 等价于无参构造， `AircraftConfig.subscale()` 返回缩比模型。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>w0</code> | <code>float</code> | 标称飞机重量，单位 N。 |
| <code>inertia0</code> | <code>tuple[float, ...]</code> | <code>[Ixx, Iyy, Izz, Ixz, Iyz, Ixy]</code>，单位 kg·m²。 |
| <code>S</code> | <code>float</code> | 参考机翼面积，单位 m²。 |
| <code>Cbar</code> | <code>float</code> | 平均气动弦长，单位 m。 |
| <code>b</code> | <code>float</code> | 翼展，单位 m。 |
| <code>le_mac</code> | <code>float</code> | 平均气动弦前缘到机头的距离，单位 m。 |
| <code>cg_pos0</code> | <code>tuple[float, float, float]</code> | 重心相对机头位置，单位 m，机体三元素。 |
| <code>ref_cg</code> | <code>tuple[float, float, float]</code> | 气动参考重心相对机头位置，单位 m，机体三元素。 |

> [!NOTE]
>
> 除字段名特别说明外均为 SI 单位。

<a id="aircraftconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True)
```

飞机几何与质量配置构造后不可修改。

实现位置：`models/fr_gtm/src/fr_gtm/config.py:55`

<a id="aircraftconfig-w0"></a>

#### `w0`

```python
w0: float = Force.lbf_to_n(185000.0)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:58`

<a id="aircraftconfig-inertia0"></a>

#### `inertia0`

```python
inertia0: tuple[float, ...] = tuple(float(value) for value in Inertia.slug_ft2_to_kg_m2((1770000.0, 5680000.0, 7270000.0, 160000.0, 0.0, 0.0)))
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:59`

<a id="aircraftconfig-s"></a>

#### `S`

```python
S: float = 5.9018 * SCALE_FACTOR ** 2 * Length.ft_to_m(1.0) ** 2
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:65`

<a id="aircraftconfig-cbar"></a>

#### `Cbar`

```python
Cbar: float = Length.ft_to_m(0.9153 * SCALE_FACTOR)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:66`

<a id="aircraftconfig-b"></a>

#### `b`

```python
b: float = Length.ft_to_m(6.8488 * SCALE_FACTOR)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:67`

<a id="aircraftconfig-le_mac"></a>

#### `le_mac`

```python
le_mac: float = Length.ft_to_m(4.5462 * SCALE_FACTOR)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:68`

<a id="aircraftconfig-cg_pos0"></a>

#### `cg_pos0`

```python
cg_pos0: tuple[float, float, float] = (-(Length.ft_to_m(4.5462 * SCALE_FACTOR) + Length.ft_to_m(0.9153 * SCALE_FACTOR) * 0.2199), Length.ft_to_m(-0.1416 / 12.0 * SCALE_FACTOR), Length.ft_to_m(-0.9761 * SCALE_FACTOR))
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:69`

<a id="aircraftconfig-ref_cg"></a>

#### `ref_cg`

```python
ref_cg: tuple[float, float, float] = (-(Length.ft_to_m(4.5462 * SCALE_FACTOR) + Length.ft_to_m(0.9153 * SCALE_FACTOR) * 0.25), 0.0, Length.ft_to_m(-0.9401 * SCALE_FACTOR))
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:77`

<a id="aircraftconfig-fullscale"></a>

#### `fullscale`

```python
def fullscale() -> AircraftConfig
```

返回全尺寸模型配置（与默认值一致）。

**返回**

| 类型                        | 说明                         |
| --------------------------- | ---------------------------- |
| <code>AircraftConfig</code> | 全尺寸飞机的几何与质量配置。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:86`

<a id="aircraftconfig-subscale"></a>

#### `subscale`

```python
def subscale() -> AircraftConfig
```

返回缩比模型配置。

**返回**

| 类型                        | 说明                       |
| --------------------------- | -------------------------- |
| <code>AircraftConfig</code> | 缩比飞机的几何与质量配置。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:95`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:35`

<a id="actuatorconfig"></a>

### `ActuatorConfig`

```python
class ActuatorConfig(BaseModel)
```

`[升降舵, 副翼左右, 方向舵]` 的作动器动力学限幅。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>gain</code> | <code>list[float]</code> | 一阶作动器增益，三元素。 |
| <code>rate_limit</code> | <code>list[float]</code> | 速率上限，单位 deg/s，三元素且必须为正。 |
| <code>position_lower</code> | <code>list[float]</code> | 位置下限，单位 deg，三元素。 |
| <code>position_upper</code> | <code>list[float]</code> | 位置上限，单位 deg，三元素。 |

> [!NOTE]
>
> 三个向量的排列均为 `[elevator, aileron, rudder]`；位置下限必须严格小于上限。油门不是作动器通道，它的指令直接进入 `Engine` 的可配置滞后。

<a id="actuatorconfig-gain"></a>

#### `gain`

```python
gain: list[float] = [5.0 * 2.0 * pi / sqrt(SCALE_FACTOR), 5.0 * 2.0 * pi / sqrt(SCALE_FACTOR), 5.0 * 2.0 * pi / sqrt(SCALE_FACTOR)]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:146`

<a id="actuatorconfig-rate_limit"></a>

#### `rate_limit`

```python
rate_limit: list[float] = [300.0 / sqrt(SCALE_FACTOR), 300.0 / sqrt(SCALE_FACTOR), 300.0 / sqrt(SCALE_FACTOR)]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:153`

<a id="actuatorconfig-position_lower"></a>

#### `position_lower`

```python
position_lower: list[float] = [-30.0, -20.0, -30.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:160`

<a id="actuatorconfig-position_upper"></a>

#### `position_upper`

```python
position_upper: list[float] = [20.0, 20.0, 30.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:163`

<a id="actuatorconfig-fullscale"></a>

#### `fullscale`

```python
def fullscale() -> ActuatorConfig
```

返回全尺寸作动器增益与速率限幅。

**返回**

| 类型                        | 说明                   |
| --------------------------- | ---------------------- |
| <code>ActuatorConfig</code> | 全尺寸三通道舵面配置。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:167`

<a id="actuatorconfig-subscale"></a>

#### `subscale`

```python
def subscale() -> ActuatorConfig
```

返回缩比作动器增益与速率限幅。

**返回**

| 类型                        | 说明                 |
| --------------------------- | -------------------- |
| <code>ActuatorConfig</code> | 缩比三通道舵面配置。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:176`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:132`

<a id="gtmconfig"></a>

### `GTMConfig`

```python
class GTMConfig(BaseModel)
```

整机配置树，由 fullscale 或 subscale 一次组装各组件。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>is_fullscale</code> | <code>bool</code> | 工厂所选的尺度标识。 |
| <code>aircraft</code> | <code>AircraftConfig</code> | 标称飞机几何与质量特性。 |
| <code>wind</code> | <code>WindConfig</code> | 风切变与 Dryden 标定值。 |
| <code>ground</code> | <code>GroundContactConfig</code> | 可选的跑道接触配置。 |
| <code>engine</code> | <code>EngineConfig</code> | 独立的双发载荷与油门滞后配置。 |
| <code>actuator</code> | <code>ActuatorConfig</code> | 三通道舵面作动器配置。 |
| <code>aero</code> | <code>AeroConfig</code> | 独立的气动表、构型和几何配置。 |
| <code>sensor</code> | <code>SensorConfig</code> | 传感器误差配置。 |
| <code>output_angles</code> | <code>OutputAngles</code> | y/clean_y 的角度表示；不改变指令、作动器或传感器标定。 |

> [!NOTE]
>
> 气动构型仅存放在 aero.mode。两个工厂把标称飞机几何同步提供给风、发动机、气动与地面组件；构造后各组件拥有自己的配置。

<a id="gtmconfig-is_fullscale"></a>

#### `is_fullscale`

```python
is_fullscale: bool
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:258`

<a id="gtmconfig-aircraft"></a>

#### `aircraft`

```python
aircraft: AircraftConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:259`

<a id="gtmconfig-wind"></a>

#### `wind`

```python
wind: WindConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:260`

<a id="gtmconfig-ground"></a>

#### `ground`

```python
ground: GroundContactConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:261`

<a id="gtmconfig-engine"></a>

#### `engine`

```python
engine: EngineConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:262`

<a id="gtmconfig-actuator"></a>

#### `actuator`

```python
actuator: ActuatorConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:263`

<a id="gtmconfig-aero"></a>

#### `aero`

```python
aero: AeroConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:264`

<a id="gtmconfig-sensor"></a>

#### `sensor`

```python
sensor: SensorConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:265`

<a id="gtmconfig-output_angles"></a>

#### `output_angles`

```python
output_angles: OutputAngles = 'deg'
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:266`

<a id="gtmconfig-fullscale"></a>

#### `fullscale`

```python
def fullscale(mode: Mode | str = Mode.NORMAL, *, data_path: str | Path | None = None, enable_ground: bool = False, output_angles: OutputAngles = 'deg') -> GTMConfig
```

构造全尺寸整机配置，显式传递各组件所需的几何。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>mode</code> | <code>Mode \| str</code> | <code>Mode.NORMAL</code> | 襟翼与起落架气动构型。 |
| <code>data_path</code> | <code>str \| Path \| None</code> | <code>None</code> | 气动 NPZ 文件或其所在目录，省略时使用包内资源。 |
| <code>enable_ground</code> | <code>bool</code> | <code>False</code> | 是否挂载跑道接触子系统。 |
| <code>output_angles</code> | <code>OutputAngles</code> | <code>'deg'</code> | y/clean_y 的角度表示。 |

**返回**

| 类型                   | 说明                                               |
| ---------------------- | -------------------------------------------------- |
| <code>GTMConfig</code> | 面积、翼展、重心和各组件参数一致的全尺寸整机配置。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:268`

<a id="gtmconfig-subscale"></a>

#### `subscale`

```python
def subscale(mode: Mode | str = Mode.NORMAL, *, data_path: str | Path | None = None, enable_ground: bool = False, output_angles: OutputAngles = 'deg') -> GTMConfig
```

构造缩比整机配置，显式传递各组件所需的几何。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>mode</code> | <code>Mode \| str</code> | <code>Mode.NORMAL</code> | 襟翼与起落架气动构型。 |
| <code>data_path</code> | <code>str \| Path \| None</code> | <code>None</code> | 气动 NPZ 文件或其所在目录，省略时使用包内资源。 |
| <code>enable_ground</code> | <code>bool</code> | <code>False</code> | 是否挂载跑道接触子系统。 |
| <code>output_angles</code> | <code>OutputAngles</code> | <code>'deg'</code> | y/clean_y 的角度表示。 |

**返回**

| 类型                   | 说明                                             |
| ---------------------- | ------------------------------------------------ |
| <code>GTMConfig</code> | 面积、翼展、重心和各组件参数一致的缩比整机配置。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:311`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:239`
