# fr_gtm.interface.proto

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

GTM 真值状态与选定 effects 到 fly_ruler_proto 的显式转换边界。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`to_aircraft_state`](#to_aircraft_state) | 函数 | 本页     |
| [`EffectsTelemetry`](#effectstelemetry)   | 类   | 本页     |
| [`VISUAL_MODEL_ID`](#visual_model_id)     | 属性 | 本页     |

## 定义

<a id="to_aircraft_state"></a>

### `to_aircraft_state`

```python
def to_aircraft_state(model: RuntimeInstance[T], cfg: GTMConfig, *, x: T, y: T, effects: T, origin: tuple[float, float, float], paths: GTMPaths = ROOT_PATHS) -> AircraftState
```

由状态、clean_y 与 effects 构造协议真值；不读取带噪观测。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 数据所属的编译模型，后端数值在此转为主机标量。 |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | 对应飞机配置，用于襟翼构型和观测单位。 |
| <code>x</code> | <code>T</code> | <code>—</code> | 完整连续状态。 |
| <code>y</code> | <code>T</code> | <code>—</code> | 完整打包输出，始终从中选择 clean_y。 |
| <code>effects</code> | <code>T</code> | <code>—</code> | 同一时刻的完整诊断向量。 |
| <code>origin</code> | <code>tuple[float, float, float]</code> | <code>—</code> | NED 原点 (纬度deg,经度deg,海拔m)。 |
| <code>paths</code> | <code>GTMPaths</code> | <code>ROOT_PATHS</code> | 飞机实例的路径目录。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>AircraftState</code> | NED 位置、BODY-FRD 速度、scalar-first 姿态及实际操纵面的 AircraftState。 |

**异常**

| 类型                    | 说明                                           |
| ----------------------- | ---------------------------------------------- |
| <code>ValueError</code> | 原点不是有限值，或经纬度超出局部坐标换算范围。 |

> [!NOTE]
>
> 地理坐标采用与 std ned_position_to_geodetic 相同的 WGS-84 局部曲率近似，适用于原点附近飞行。高度为 origin.altitude-down，垂直速度向上为正。deg→rad 只发生在气流角、航迹角与舵面边界；x 中角速度本来就是 rad/s。

实现位置：`models/fr_gtm/src/fr_gtm/interface/proto.py:28`

<a id="effectstelemetry"></a>

### `EffectsTelemetry`

```python
class EffectsTelemetry(model: RuntimeInstance[T], *, paths: Sequence[str], stream_id: str = 'gtm.effects', nominal_rate_hz: float | None = None)
```

绑定诊断布局，保证连接前声明与逐帧取值使用完全相同的字段顺序。

<a id="effectstelemetry-schema"></a>

#### `schema`

```python
schema: TelemetryStreamSchema = TelemetryStreamSchema(stream_id, fields=fields, name='GTM diagnostics', nominal_rate_hz=nominal_rate_hz)
```

连接前向 FlyRulerClient 注册的诊断流结构。

实现位置：`models/fr_gtm/src/fr_gtm/interface/proto.py:187`

<a id="effectstelemetry-__init__"></a>

#### `__init__`

```python
def __init__(model: RuntimeInstance[T], *, paths: Sequence[str], stream_id: str = 'gtm.effects', nominal_rate_hz: float | None = None) -> None
```

按显式路径选择诊断；向量/矩阵以 C 顺序逐标量展开。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 诊断向量所属模型。 |
| <code>paths</code> | <code>Sequence[str]</code> | <code>—</code> | 有序且不重复的完整 effects 路径；不自动发送所有诊断。 |
| <code>stream_id</code> | <code>str</code> | <code>'gtm.effects'</code> | Proto 遥测流名称。 |
| <code>nominal_rate_hz</code> | <code>float \| None</code> | <code>None</code> | 标称发送频率，实际调度由调用方负责。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 路径列表为空、重复，流名为空或标称频率不是有限正数。 |
| <code>KeyError</code> | 所选 effects 不存在，例如未启用的地面诊断。 |

实现位置：`models/fr_gtm/src/fr_gtm/interface/proto.py:143`

<a id="effectstelemetry-stream_id"></a>

#### `stream_id`

```python
stream_id: str
```

发布时使用的遥测流标识。

实现位置：`models/fr_gtm/src/fr_gtm/interface/proto.py:195`

<a id="effectstelemetry-values"></a>

#### `values`

```python
def values(effects: T) -> tuple[float, ...]
```

取出与 schema 字段一一对应的主机浮点数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>effects</code> | <code>T</code> | <code>—</code> | 构造绑定时那个模型的完整 effects 向量。 |

**返回**

| 类型                           | 说明                                        |
| ------------------------------ | ------------------------------------------- |
| <code>tuple[float, ...]</code> | 路径选择顺序、各变量 C 顺序展开的标量元组。 |

实现位置：`models/fr_gtm/src/fr_gtm/interface/proto.py:199`

实现位置：`models/fr_gtm/src/fr_gtm/interface/proto.py:137`

<a id="visual_model_id"></a>

### `VISUAL_MODEL_ID`

```python
VISUAL_MODEL_ID = 'boeing_737_800'
```

实时示例使用的可视化机型，不参与动力学计算。

实现位置：`models/fr_gtm/src/fr_gtm/interface/proto.py:24`
