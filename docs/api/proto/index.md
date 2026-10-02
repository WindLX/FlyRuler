# fly_ruler_proto_python

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler 协议的 Python 绑定。

面向航空航天飞行仿真的高性能二进制序列化协议库。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`PROTOCOL_VERSION`](#protocol_version) | 属性 | 本页 |
| [`get_protocol_version`](#get_protocol_version) | 函数 | 本页 |
| [`Vector3`](#vector3) | 类 | 本页 |
| [`Attitude`](#attitude) | 类 | 本页 |
| [`DerivedState`](#derivedstate) | 类 | 本页 |
| [`ControlSurfaceState`](#controlsurfacestate) | 类 | 本页 |
| [`PropulsorState`](#propulsorstate) | 类 | 本页 |
| [`PropulsorKind`](#propulsorkind) | 类 | 本页 |
| [`TelemetryValueType`](#telemetryvaluetype) | 类 | 本页 |
| [`TelemetryField`](#telemetryfield) | 类 | 本页 |
| [`TelemetryStreamSchema`](#telemetrystreamschema) | 类 | 本页 |
| [`AircraftState`](#aircraftstate) | 类 | 本页 |
| [`FlyRulerClient`](client.md#flyrulerclient) | 类 | [fly_ruler_proto_python.client](client.md) |
| [`create_aircraft_state`](client.md#create_aircraft_state) | 函数 | [fly_ruler_proto_python.client](client.md) |

## 定义

<a id="protocol_version"></a>

### `PROTOCOL_VERSION`

```python
PROTOCOL_VERSION: str
```

协议版本字符串，与 Rust 核心导出的一致；握手时按严格相等比较。

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:3`

<a id="get_protocol_version"></a>

### `get_protocol_version`

```python
def get_protocol_version() -> str
```

返回当前协议版本字符串。

**返回**

| 类型             | 说明                                                      |
| ---------------- | --------------------------------------------------------- |
| <code>str</code> | 与 <code>PROTOCOL_VERSION</code> 相同的语义化版本字符串。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:6`

<a id="vector3"></a>

### `Vector3`

```python
class Vector3(x: float, y: float, z: float)
```

三维向量，使用 SI 单位。

**属性**

| 名称           | 类型               | 说明     |
| -------------- | ------------------ | -------- |
| <code>x</code> | <code>float</code> | X 分量。 |
| <code>y</code> | <code>float</code> | Y 分量。 |
| <code>z</code> | <code>float</code> | Z 分量。 |

**运算符**

| 运算符              | 方法                  | 说明                   |
| ------------------- | --------------------- | ---------------------- |
| <code>repr()</code> | <code>**repr**</code> | 返回各分量的可读表示。 |

<a id="vector3-x"></a>

#### `x`

```python
x: float
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:22`

<a id="vector3-y"></a>

#### `y`

```python
y: float
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:23`

<a id="vector3-z"></a>

#### `z`

```python
z: float
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:24`

<a id="vector3-__init__"></a>

#### `__init__`

```python
def __init__(x: float, y: float, z: float) -> None
```

初始化三维向量。

**参数**

| 名称           | 类型               | 默认值         | 说明     |
| -------------- | ------------------ | -------------- | -------- |
| <code>x</code> | <code>float</code> | <code>—</code> | X 分量。 |
| <code>y</code> | <code>float</code> | <code>—</code> | Y 分量。 |
| <code>z</code> | <code>float</code> | <code>—</code> | Z 分量。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:26`

<a id="vector3-zero"></a>

#### `zero`

```python
def zero() -> Vector3
```

返回各分量均为零的向量。

**返回**

| 类型                 | 说明             |
| -------------------- | ---------------- |
| <code>Vector3</code> | 新的零向量实例。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:34`

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:13`

<a id="attitude"></a>

### `Attitude`

```python
class Attitude
```

姿态，内部以 scalar-first 四元数存储。

提供四元数、旋转矩阵与欧拉角三种视图，角度量均为弧度。

**运算符**

| 运算符              | 方法                  | 说明                 |
| ------------------- | --------------------- | -------------------- |
| <code>repr()</code> | <code>**repr**</code> | 返回姿态的可读表示。 |

<a id="attitude-identity"></a>

#### `identity`

```python
def identity() -> Attitude
```

返回单位姿态。

**返回**

| 类型                  | 说明                         |
| --------------------- | ---------------------------- |
| <code>Attitude</code> | 对应单位四元数的新姿态实例。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:54`

<a id="attitude-from_quaternion"></a>

#### `from_quaternion`

```python
def from_quaternion(values: list[float] | tuple[float, ...]) -> Attitude
```

由四元数构造姿态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>values</code> | <code>list[float] \| tuple[float, ...]</code> | <code>—</code> | 按 scalar-first 顺序排列的分量 <code>(w, x, y, z)</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>Attitude</code> | 新的姿态实例。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:61`

<a id="attitude-from_rotation_matrix"></a>

#### `from_rotation_matrix`

```python
def from_rotation_matrix(values: list[float] | tuple[float, ...]) -> Attitude
```

由行优先旋转矩阵构造姿态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>values</code> | <code>list[float] \| tuple[float, ...]</code> | <code>—</code> | 9 个按行优先排列的旋转矩阵元素。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>Attitude</code> | 新的姿态实例。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:71`

<a id="attitude-from_euler"></a>

#### `from_euler`

```python
def from_euler(values: list[float] | tuple[float, ...]) -> Attitude
```

由欧拉角构造姿态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>values</code> | <code>list[float] \| tuple[float, ...]</code> | <code>—</code> | 欧拉角三元组，单位 <code>[rad]</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>Attitude</code> | 新的姿态实例。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:83`

<a id="attitude-quaternion"></a>

#### `quaternion`

```python
quaternion: tuple[float, float, float, float]
```

返回 scalar-first 四元数 `(w, x, y, z)`。

**返回**

| 类型                                           | 说明             |
| ---------------------------------------------- | ---------------- |
| <code>tuple[float, float, float, float]</code> | 四元数分量元组。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:94`

<a id="attitude-rotation_matrix"></a>

#### `rotation_matrix`

```python
rotation_matrix: tuple[float, float, float, float, float, float, float, float, float]
```

返回行优先旋转矩阵。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[float, float, float, float, float, float, float, float, float]</code> | 9 个按行优先排列的矩阵元素。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:101`

<a id="attitude-euler"></a>

#### `euler`

```python
euler: tuple[float, float, float]
```

返回欧拉角三元组。

**返回**

| 类型                                    | 说明                        |
| --------------------------------------- | --------------------------- |
| <code>tuple[float, float, float]</code> | 欧拉角 <code>[rad]</code>。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:110`

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:48`

<a id="derivedstate"></a>

### `DerivedState`

```python
class DerivedState(lat: float, lon: float, altitude: float, alpha: float = 0.0, beta: float = 0.0, tas: float = 0.0, eas: float = 0.0, gamma: float = 0.0, chi: float = 0.0, ias: float | None = None, cas: float | None = None, mach: float | None = None, ground_speed: float | None = None, vertical_speed: float | None = None, dynamic_pressure: float | None = None, normal_load_factor: float | None = None)
```

由位置与速度推导出的飞行状态。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>lat</code> | <code>float</code> | 纬度 <code>[deg]</code>。 |
| <code>lon</code> | <code>float</code> | 经度 <code>[deg]</code>。 |
| <code>altitude</code> | <code>float</code> | 海拔高度 <code>[m]</code>。 |
| <code>alpha</code> | <code>float</code> | 迎角 <code>[rad]</code>。 |
| <code>beta</code> | <code>float</code> | 侧滑角 <code>[rad]</code>。 |
| <code>tas</code> | <code>float</code> | 真空速 <code>[m/s]</code>。 |
| <code>eas</code> | <code>float</code> | 当量空速 <code>[m/s]</code>。 |
| <code>gamma</code> | <code>float</code> | 航迹倾角 <code>[rad]</code>。 |
| <code>chi</code> | <code>float</code> | 航迹方位角 <code>[rad]</code>。 |
| <code>ias</code> | <code>float \| None</code> | 指示空速 <code>[m/s]</code>，<code>None</code> 表示未提供。 |
| <code>cas</code> | <code>float \| None</code> | 校准空速 <code>[m/s]</code>，<code>None</code> 表示未提供。 |
| <code>mach</code> | <code>float \| None</code> | 马赫数，<code>None</code> 表示未提供。 |
| <code>ground_speed</code> | <code>float \| None</code> | 地速 <code>[m/s]</code>，<code>None</code> 表示未提供。 |
| <code>vertical_speed</code> | <code>float \| None</code> | 垂直速度 <code>[m/s]</code>，<code>None</code> 表示未提供。 |
| <code>dynamic_pressure</code> | <code>float \| None</code> | 动压 <code>[Pa]</code>，<code>None</code> 表示未提供。 |
| <code>normal_load_factor</code> | <code>float \| None</code> | 法向过载，<code>None</code> 表示未提供。 |

**运算符**

| 运算符              | 方法                  | 说明                     |
| ------------------- | --------------------- | ------------------------ |
| <code>repr()</code> | <code>**repr**</code> | 返回派生状态的可读表示。 |

<a id="derivedstate-lat"></a>

#### `lat`

```python
lat: float
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:324`

<a id="derivedstate-lon"></a>

#### `lon`

```python
lon: float
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:325`

<a id="derivedstate-altitude"></a>

#### `altitude`

```python
altitude: float
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:326`

<a id="derivedstate-alpha"></a>

#### `alpha`

```python
alpha: float
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:327`

<a id="derivedstate-beta"></a>

#### `beta`

```python
beta: float
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:328`

<a id="derivedstate-tas"></a>

#### `tas`

```python
tas: float
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:329`

<a id="derivedstate-eas"></a>

#### `eas`

```python
eas: float
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:330`

<a id="derivedstate-gamma"></a>

#### `gamma`

```python
gamma: float
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:331`

<a id="derivedstate-chi"></a>

#### `chi`

```python
chi: float
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:332`

<a id="derivedstate-ias"></a>

#### `ias`

```python
ias: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:333`

<a id="derivedstate-cas"></a>

#### `cas`

```python
cas: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:334`

<a id="derivedstate-mach"></a>

#### `mach`

```python
mach: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:335`

<a id="derivedstate-ground_speed"></a>

#### `ground_speed`

```python
ground_speed: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:336`

<a id="derivedstate-vertical_speed"></a>

#### `vertical_speed`

```python
vertical_speed: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:337`

<a id="derivedstate-dynamic_pressure"></a>

#### `dynamic_pressure`

```python
dynamic_pressure: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:338`

<a id="derivedstate-normal_load_factor"></a>

#### `normal_load_factor`

```python
normal_load_factor: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:339`

<a id="derivedstate-__init__"></a>

#### `__init__`

```python
def __init__(lat: float, lon: float, altitude: float, alpha: float = 0.0, beta: float = 0.0, tas: float = 0.0, eas: float = 0.0, gamma: float = 0.0, chi: float = 0.0, ias: float | None = None, cas: float | None = None, mach: float | None = None, ground_speed: float | None = None, vertical_speed: float | None = None, dynamic_pressure: float | None = None, normal_load_factor: float | None = None) -> None
```

初始化派生状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>lat</code> | <code>float</code> | <code>—</code> | 纬度 <code>[deg]</code>。 |
| <code>lon</code> | <code>float</code> | <code>—</code> | 经度 <code>[deg]</code>。 |
| <code>altitude</code> | <code>float</code> | <code>—</code> | 海拔高度 <code>[m]</code>。 |
| <code>alpha</code> | <code>float</code> | <code>0.0</code> | 迎角 <code>[rad]</code>，默认 <code>0.0</code>。 |
| <code>beta</code> | <code>float</code> | <code>0.0</code> | 侧滑角 <code>[rad]</code>，默认 <code>0.0</code>。 |
| <code>tas</code> | <code>float</code> | <code>0.0</code> | 真空速 <code>[m/s]</code>，默认 <code>0.0</code>。 |
| <code>eas</code> | <code>float</code> | <code>0.0</code> | 当量空速 <code>[m/s]</code>，默认 <code>0.0</code>。 |
| <code>gamma</code> | <code>float</code> | <code>0.0</code> | 航迹倾角 <code>[rad]</code>，默认 <code>0.0</code>。 |
| <code>chi</code> | <code>float</code> | <code>0.0</code> | 航迹方位角 <code>[rad]</code>，默认 <code>0.0</code>。 |
| <code>ias</code> | <code>float \| None</code> | <code>None</code> | 指示空速 <code>[m/s]</code>。 |
| <code>cas</code> | <code>float \| None</code> | <code>None</code> | 校准空速 <code>[m/s]</code>。 |
| <code>mach</code> | <code>float \| None</code> | <code>None</code> | 马赫数。 |
| <code>ground_speed</code> | <code>float \| None</code> | <code>None</code> | 地速 <code>[m/s]</code>。 |
| <code>vertical_speed</code> | <code>float \| None</code> | <code>None</code> | 垂直速度 <code>[m/s]</code>。 |
| <code>dynamic_pressure</code> | <code>float \| None</code> | <code>None</code> | 动压 <code>[Pa]</code>。 |
| <code>normal_load_factor</code> | <code>float \| None</code> | <code>None</code> | 法向过载。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:341`

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:302`

<a id="controlsurfacestate"></a>

### `ControlSurfaceState`

```python
class ControlSurfaceState(aileron_left_rad: float | None = None, aileron_right_rad: float | None = None, elevator_rad: float | None = None, rudder_rad: float | None = None, flaps_left_ratio: float | None = None, flaps_right_ratio: float | None = None, spoilers_ratio: float | None = None)
```

可选的控制面偏度与襟翼/扰流板比例。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>aileron_left_rad</code> | <code>float \| None</code> | 左副翼偏角 <code>[rad]</code>，<code>None</code> 表示未提供。 |
| <code>aileron_right_rad</code> | <code>float \| None</code> | 右副翼偏角 <code>[rad]</code>，<code>None</code> 表示未提供。 |
| <code>elevator_rad</code> | <code>float \| None</code> | 升降舵偏角 <code>[rad]</code>，<code>None</code> 表示未提供。 |
| <code>rudder_rad</code> | <code>float \| None</code> | 方向舵偏角 <code>[rad]</code>，<code>None</code> 表示未提供。 |
| <code>flaps_left_ratio</code> | <code>float \| None</code> | 左襟翼比例，<code>None</code> 表示未提供。 |
| <code>flaps_right_ratio</code> | <code>float \| None</code> | 右襟翼比例，<code>None</code> 表示未提供。 |
| <code>spoilers_ratio</code> | <code>float \| None</code> | 扰流板比例，<code>None</code> 表示未提供。 |

**运算符**

| 运算符              | 方法                  | 说明                       |
| ------------------- | --------------------- | -------------------------- |
| <code>repr()</code> | <code>**repr**</code> | 返回控制面状态的可读表示。 |

<a id="controlsurfacestate-aileron_left_rad"></a>

#### `aileron_left_rad`

```python
aileron_left_rad: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:136`

<a id="controlsurfacestate-aileron_right_rad"></a>

#### `aileron_right_rad`

```python
aileron_right_rad: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:137`

<a id="controlsurfacestate-elevator_rad"></a>

#### `elevator_rad`

```python
elevator_rad: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:138`

<a id="controlsurfacestate-rudder_rad"></a>

#### `rudder_rad`

```python
rudder_rad: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:139`

<a id="controlsurfacestate-flaps_left_ratio"></a>

#### `flaps_left_ratio`

```python
flaps_left_ratio: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:140`

<a id="controlsurfacestate-flaps_right_ratio"></a>

#### `flaps_right_ratio`

```python
flaps_right_ratio: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:141`

<a id="controlsurfacestate-spoilers_ratio"></a>

#### `spoilers_ratio`

```python
spoilers_ratio: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:142`

<a id="controlsurfacestate-__init__"></a>

#### `__init__`

```python
def __init__(aileron_left_rad: float | None = None, aileron_right_rad: float | None = None, elevator_rad: float | None = None, rudder_rad: float | None = None, flaps_left_ratio: float | None = None, flaps_right_ratio: float | None = None, spoilers_ratio: float | None = None) -> None
```

初始化控制面状态，所有字段均可省略。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>aileron_left_rad</code> | <code>float \| None</code> | <code>None</code> | 左副翼偏角 <code>[rad]</code>。 |
| <code>aileron_right_rad</code> | <code>float \| None</code> | <code>None</code> | 右副翼偏角 <code>[rad]</code>。 |
| <code>elevator_rad</code> | <code>float \| None</code> | <code>None</code> | 升降舵偏角 <code>[rad]</code>。 |
| <code>rudder_rad</code> | <code>float \| None</code> | <code>None</code> | 方向舵偏角 <code>[rad]</code>。 |
| <code>flaps_left_ratio</code> | <code>float \| None</code> | <code>None</code> | 左襟翼比例。 |
| <code>flaps_right_ratio</code> | <code>float \| None</code> | <code>None</code> | 右襟翼比例。 |
| <code>spoilers_ratio</code> | <code>float \| None</code> | <code>None</code> | 扰流板比例。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:144`

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:123`

<a id="propulsorstate"></a>

### `PropulsorState`

```python
class PropulsorState(propulsor_id: str, kind: int = 0, throttle_ratio: float | None = None, rpm: float | None = None, blade_pitch_rad: float | None = None, thrust_newton: float | None = None, torque_newton_meter: float | None = None, index: int | None = None)
```

单个推进器的状态。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>propulsor_id</code> | <code>str</code> | 推进器标识。 |
| <code>kind</code> | <code>int</code> | 推进器类别，取值对应 <code>PropulsorKind</code>。 |
| <code>throttle_ratio</code> | <code>float \| None</code> | 油门比例，<code>None</code> 表示未提供。 |
| <code>rpm</code> | <code>float \| None</code> | 转速 <code>[rpm]</code>，<code>None</code> 表示未提供。 |
| <code>blade_pitch_rad</code> | <code>float \| None</code> | 桨叶桨距角 <code>[rad]</code>，<code>None</code> 表示未提供。 |
| <code>thrust_newton</code> | <code>float \| None</code> | 推力 <code>[N]</code>，<code>None</code> 表示未提供。 |
| <code>torque_newton_meter</code> | <code>float \| None</code> | 扭矩 <code>[N*m]</code>，<code>None</code> 表示未提供。 |
| <code>index</code> | <code>int \| None</code> | 推进器索引，<code>None</code> 表示未提供。 |

<a id="propulsorstate-propulsor_id"></a>

#### `propulsor_id`

```python
propulsor_id: str
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:186`

<a id="propulsorstate-kind"></a>

#### `kind`

```python
kind: int
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:187`

<a id="propulsorstate-throttle_ratio"></a>

#### `throttle_ratio`

```python
throttle_ratio: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:188`

<a id="propulsorstate-rpm"></a>

#### `rpm`

```python
rpm: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:189`

<a id="propulsorstate-blade_pitch_rad"></a>

#### `blade_pitch_rad`

```python
blade_pitch_rad: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:190`

<a id="propulsorstate-thrust_newton"></a>

#### `thrust_newton`

```python
thrust_newton: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:191`

<a id="propulsorstate-torque_newton_meter"></a>

#### `torque_newton_meter`

```python
torque_newton_meter: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:192`

<a id="propulsorstate-index"></a>

#### `index`

```python
index: int | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:193`

<a id="propulsorstate-__init__"></a>

#### `__init__`

```python
def __init__(propulsor_id: str, kind: int = 0, throttle_ratio: float | None = None, rpm: float | None = None, blade_pitch_rad: float | None = None, thrust_newton: float | None = None, torque_newton_meter: float | None = None, index: int | None = None) -> None
```

初始化推进器状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>propulsor_id</code> | <code>str</code> | <code>—</code> | 推进器标识。 |
| <code>kind</code> | <code>int</code> | <code>0</code> | 推进器类别，默认 <code>0</code> 表示未指定。 |
| <code>throttle_ratio</code> | <code>float \| None</code> | <code>None</code> | 油门比例。 |
| <code>rpm</code> | <code>float \| None</code> | <code>None</code> | 转速 <code>[rpm]</code>。 |
| <code>blade_pitch_rad</code> | <code>float \| None</code> | <code>None</code> | 桨叶桨距角 <code>[rad]</code>。 |
| <code>thrust_newton</code> | <code>float \| None</code> | <code>None</code> | 推力 <code>[N]</code>。 |
| <code>torque_newton_meter</code> | <code>float \| None</code> | <code>None</code> | 扭矩 <code>[N*m]</code>。 |
| <code>index</code> | <code>int \| None</code> | <code>None</code> | 推进器索引。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:195`

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:172`

<a id="propulsorkind"></a>

### `PropulsorKind`

```python
class PropulsorKind(IntEnum)
```

`PropulsorState` 使用的跨机型推进器类别。

**属性**

| 名称                     | 类型 | 说明                              |
| ------------------------ | ---- | --------------------------------- |
| <code>UNSPECIFIED</code> | —    | 未指定类别，值为 <code>0</code>。 |
| <code>JET</code>         | —    | 喷气推进，值为 <code>1</code>。   |
| <code>PROPELLER</code>   | —    | 螺旋桨推进，值为 <code>2</code>。 |
| <code>ROTOR</code>       | —    | 旋翼推进，值为 <code>3</code>。   |

<a id="propulsorkind-unspecified"></a>

#### `UNSPECIFIED`

```python
UNSPECIFIED = 0
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/__init__.py:34`

<a id="propulsorkind-jet"></a>

#### `JET`

```python
JET = 1
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/__init__.py:35`

<a id="propulsorkind-propeller"></a>

#### `PROPELLER`

```python
PROPELLER = 2
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/__init__.py:36`

<a id="propulsorkind-rotor"></a>

#### `ROTOR`

```python
ROTOR = 3
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/__init__.py:37`

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/__init__.py:24`

<a id="telemetryvaluetype"></a>

### `TelemetryValueType`

```python
class TelemetryValueType
```

遥测字段的取值类型标记。

**属性**

| 名称              | 类型                            | 说明                |
| ----------------- | ------------------------------- | ------------------- |
| <code>F64</code>  | <code>TelemetryValueType</code> | 双精度浮点值。      |
| <code>I64</code>  | <code>TelemetryValueType</code> | 64 位有符号整数值。 |
| <code>Bool</code> | <code>TelemetryValueType</code> | 布尔值。            |

<a id="telemetryvaluetype-f64"></a>

#### `F64`

```python
F64: TelemetryValueType
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:228`

<a id="telemetryvaluetype-i64"></a>

#### `I64`

```python
I64: TelemetryValueType
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:229`

<a id="telemetryvaluetype-bool"></a>

#### `Bool`

```python
Bool: TelemetryValueType
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:230`

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:219`

<a id="telemetryfield"></a>

### `TelemetryField`

```python
class TelemetryField(field_id: str, label: str = '', group: str = '', unit: str = '', description: str = '', value_type: TelemetryValueType = TelemetryValueType.F64)
```

遥测流中的单个字段描述。

**属性**

| 名称                     | 类型                            | 说明           |
| ------------------------ | ------------------------------- | -------------- |
| <code>field_id</code>    | <code>str</code>                | 字段标识。     |
| <code>label</code>       | <code>str</code>                | 展示用短标签。 |
| <code>group</code>       | <code>str</code>                | 字段分组名。   |
| <code>unit</code>        | <code>str</code>                | 单位字符串。   |
| <code>description</code> | <code>str</code>                | 字段说明。     |
| <code>value_type</code>  | <code>TelemetryValueType</code> | 字段取值类型。 |

<a id="telemetryfield-field_id"></a>

#### `field_id`

```python
field_id: str
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:244`

<a id="telemetryfield-label"></a>

#### `label`

```python
label: str
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:245`

<a id="telemetryfield-group"></a>

#### `group`

```python
group: str
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:246`

<a id="telemetryfield-unit"></a>

#### `unit`

```python
unit: str
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:247`

<a id="telemetryfield-description"></a>

#### `description`

```python
description: str
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:248`

<a id="telemetryfield-value_type"></a>

#### `value_type`

```python
value_type: TelemetryValueType
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:249`

<a id="telemetryfield-__init__"></a>

#### `__init__`

```python
def __init__(field_id: str, label: str = '', group: str = '', unit: str = '', description: str = '', value_type: TelemetryValueType = TelemetryValueType.F64) -> None
```

初始化遥测字段描述。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>field_id</code> | <code>str</code> | <code>—</code> | 字段标识。 |
| <code>label</code> | <code>str</code> | <code>''</code> | 展示用短标签，默认为空串。 |
| <code>group</code> | <code>str</code> | <code>''</code> | 字段分组名，默认为空串。 |
| <code>unit</code> | <code>str</code> | <code>''</code> | 单位字符串，默认为空串。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 字段说明，默认为空串。 |
| <code>value_type</code> | <code>TelemetryValueType</code> | <code>TelemetryValueType.F64</code> | 字段取值类型，默认 <code>TelemetryValueType.F64</code>。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:251`

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:232`

<a id="telemetrystreamschema"></a>

### `TelemetryStreamSchema`

```python
class TelemetryStreamSchema(stream_id: str, fields: list[TelemetryField], name: str = '', nominal_rate_hz: float | None = None)
```

遥测流的结构声明。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>stream_id</code> | <code>str</code> | 流标识。 |
| <code>name</code> | <code>str</code> | 流名称。 |
| <code>nominal_rate_hz</code> | <code>float \| None</code> | 标称发布频率 <code>[Hz]</code>，<code>None</code> 表示未提供。 |
| <code>fields</code> | <code>list[TelemetryField]</code> | 按发布顺序排列的字段列表。 |

<a id="telemetrystreamschema-stream_id"></a>

#### `stream_id`

```python
stream_id: str
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:281`

<a id="telemetrystreamschema-name"></a>

#### `name`

```python
name: str
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:282`

<a id="telemetrystreamschema-nominal_rate_hz"></a>

#### `nominal_rate_hz`

```python
nominal_rate_hz: float | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:283`

<a id="telemetrystreamschema-fields"></a>

#### `fields`

```python
fields: list[TelemetryField]
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:284`

<a id="telemetrystreamschema-__init__"></a>

#### `__init__`

```python
def __init__(stream_id: str, fields: list[TelemetryField], name: str = '', nominal_rate_hz: float | None = None) -> None
```

初始化遥测流结构声明。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>stream_id</code> | <code>str</code> | <code>—</code> | 流标识。 |
| <code>fields</code> | <code>list[TelemetryField]</code> | <code>—</code> | 按发布顺序排列的字段列表。 |
| <code>name</code> | <code>str</code> | <code>''</code> | 流名称，默认为空串。 |
| <code>nominal_rate_hz</code> | <code>float \| None</code> | <code>None</code> | 标称发布频率 <code>[Hz]</code>。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:286`

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:271`

<a id="aircraftstate"></a>

### `AircraftState`

```python
class AircraftState(position: Vector3 | None = None, velocity: Vector3 | None = None, attitude: Attitude | None = None, angular_velocity: Vector3 | None = None, derived: DerivedState | None = None, control_surfaces: ControlSurfaceState | None = None, linear_acceleration_body: Vector3 | None = None, propulsors: list[PropulsorState] | None = None)
```

一次状态更新的完整飞机快照。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>position</code> | <code>Vector3</code> | NED 位置向量 <code>[m]</code>。 |
| <code>velocity</code> | <code>Vector3</code> | 机体系 BODY-FRD 速度向量 <code>[m/s]</code>（x 前、y 右、z 下）。 |
| <code>attitude</code> | <code>Attitude</code> | 姿态。 |
| <code>angular_velocity</code> | <code>Vector3</code> | 机体系角速度 <code>[rad/s]</code>。 |
| <code>derived</code> | <code>DerivedState \| None</code> | 可选派生状态。 |
| <code>control_surfaces</code> | <code>ControlSurfaceState \| None</code> | 可选控制面状态。 |
| <code>linear_acceleration_body</code> | <code>Vector3 \| None</code> | 可选机体系线加速度 <code>[m/s^2]</code>。 |
| <code>propulsors</code> | <code>list[PropulsorState]</code> | 推进器状态列表。 |

**运算符**

| 运算符              | 方法                  | 说明                     |
| ------------------- | --------------------- | ------------------------ |
| <code>repr()</code> | <code>**repr**</code> | 返回飞机状态的可读表示。 |

<a id="aircraftstate-position"></a>

#### `position`

```python
position: Vector3
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:401`

<a id="aircraftstate-velocity"></a>

#### `velocity`

```python
velocity: Vector3
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:402`

<a id="aircraftstate-attitude"></a>

#### `attitude`

```python
attitude: Attitude
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:403`

<a id="aircraftstate-angular_velocity"></a>

#### `angular_velocity`

```python
angular_velocity: Vector3
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:404`

<a id="aircraftstate-derived"></a>

#### `derived`

```python
derived: DerivedState | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:405`

<a id="aircraftstate-control_surfaces"></a>

#### `control_surfaces`

```python
control_surfaces: ControlSurfaceState | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:406`

<a id="aircraftstate-linear_acceleration_body"></a>

#### `linear_acceleration_body`

```python
linear_acceleration_body: Vector3 | None
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:407`

<a id="aircraftstate-propulsors"></a>

#### `propulsors`

```python
propulsors: list[PropulsorState]
```

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:408`

<a id="aircraftstate-__init__"></a>

#### `__init__`

```python
def __init__(position: Vector3 | None = None, velocity: Vector3 | None = None, attitude: Attitude | None = None, angular_velocity: Vector3 | None = None, derived: DerivedState | None = None, control_surfaces: ControlSurfaceState | None = None, linear_acceleration_body: Vector3 | None = None, propulsors: list[PropulsorState] | None = None) -> None
```

初始化飞机状态，省略的字段使用各自默认值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>position</code> | <code>Vector3 \| None</code> | <code>None</code> | NED 位置向量 <code>[m]</code>。 |
| <code>velocity</code> | <code>Vector3 \| None</code> | <code>None</code> | 机体系 BODY-FRD 速度向量 <code>[m/s]</code>（x 前、y 右、z 下）。 |
| <code>attitude</code> | <code>Attitude \| None</code> | <code>None</code> | 姿态。 |
| <code>angular_velocity</code> | <code>Vector3 \| None</code> | <code>None</code> | 机体系角速度 <code>[rad/s]</code>。 |
| <code>derived</code> | <code>DerivedState \| None</code> | <code>None</code> | 派生状态。 |
| <code>control_surfaces</code> | <code>ControlSurfaceState \| None</code> | <code>None</code> | 控制面状态。 |
| <code>linear_acceleration_body</code> | <code>Vector3 \| None</code> | <code>None</code> | 机体系线加速度 <code>[m/s^2]</code>。 |
| <code>propulsors</code> | <code>list[PropulsorState] \| None</code> | <code>None</code> | 推进器状态列表。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:410`

<a id="aircraftstate-hover"></a>

#### `hover`

```python
def hover() -> AircraftState
```

返回悬停配置的飞机状态。

**返回**

| 类型                       | 说明                                 |
| -------------------------- | ------------------------------------ |
| <code>AircraftState</code> | 位置、速度与角速度均为零的默认状态。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:433`

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/_core.pyi:387`
