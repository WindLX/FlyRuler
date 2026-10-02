# fly_ruler_proto_python.client

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

基于 Rust `PyClient` 的面向飞机生命周期的 Python 封装。

## 公开成员

| 名称                                              | 类型 | 定义位置 |
| ------------------------------------------------- | ---- | -------- |
| [`FlyRulerClient`](#flyrulerclient)               | 类   | 本页     |
| [`create_aircraft_state`](#create_aircraft_state) | 函数 | 本页     |

## 定义

<a id="flyrulerclient"></a>

### `FlyRulerClient`

```python
class FlyRulerClient(address: str, aircraft_name: str, initial_state: AircraftState | None = None, toml_config: str = '', heartbeat_interval_secs: float = 1.0, telemetry_schemas: Sequence[TelemetryStreamSchema] = (), spawn_timestamp: float | None = None)
```

绑定单个飞机生命周期的客户端。

构造函数内自动连接、握手并生成一架飞机；`close()` 或上下文退出时自动销毁飞机并关闭网络连接。

**属性**

| 名称                       | 类型             | 说明                       |
| -------------------------- | ---------------- | -------------------------- |
| <code>client_uuid</code>   | <code>str</code> | 客户端 UUID 字符串。       |
| <code>aircraft_uuid</code> | <code>str</code> | 已生成飞机的 UUID 字符串。 |

> [!NOTE]
>
> 连接、握手与生成飞机都在构造函数内完成，失败时直接抛出异常，不会返回半初始化的实例。

```python
with FlyRulerClient("127.0.0.1:18002", "F-16") as aircraft:
    state = create_aircraft_state(position=(100.0, 0.0, -1000.0))
    aircraft.update_state(state)
    aircraft.create_event("missile_launch")
```

**运算符**

| 运算符                 | 方法                   | 说明                   |
| ---------------------- | ---------------------- | ---------------------- |
| <code>with 进入</code> | <code>**enter**</code> | 进入上下文并返回自身。 |
| <code>with 退出</code> | <code>**exit**</code>  | 退出上下文并关闭连接。 |

<a id="flyrulerclient-__init__"></a>

#### `__init__`

```python
def __init__(address: str, aircraft_name: str, initial_state: AircraftState | None = None, toml_config: str = '', heartbeat_interval_secs: float = 1.0, telemetry_schemas: Sequence[TelemetryStreamSchema] = (), spawn_timestamp: float | None = None) -> None
```

初始化客户端并生成一架飞机。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>address</code> | <code>str</code> | <code>—</code> | 服务端 <code>host:port</code> 地址。 |
| <code>aircraft_name</code> | <code>str</code> | <code>—</code> | 飞机型号名称。 |
| <code>initial_state</code> | <code>AircraftState \| None</code> | <code>None</code> | 初始状态，<code>None</code> 时使用默认状态的副本。 |
| <code>toml_config</code> | <code>str</code> | <code>''</code> | 飞机 TOML 配置文本，默认空串。 |
| <code>heartbeat_interval_secs</code> | <code>float</code> | <code>1.0</code> | 心跳周期 <code>[s]</code>，默认 <code>1.0</code>。 |
| <code>telemetry_schemas</code> | <code>Sequence[TelemetryStreamSchema]</code> | <code>()</code> | 遥测流声明序列，默认空。 |
| <code>spawn_timestamp</code> | <code>float \| None</code> | <code>None</code> | 生成时刻时间戳 <code>[s]</code>，<code>None</code> 表示由核心决定。 |

**异常**

| 类型                    | 说明                                           |
| ----------------------- | ---------------------------------------------- |
| <code>ValueError</code> | 心跳周期不是有限正数，或生成时间戳不是有限值。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/client.py:99`

<a id="flyrulerclient-client_uuid"></a>

#### `client_uuid`

```python
client_uuid: str
```

返回客户端 UUID。

**返回**

| 类型             | 说明          |
| ---------------- | ------------- |
| <code>str</code> | UUID 字符串。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/client.py:140`

<a id="flyrulerclient-aircraft_uuid"></a>

#### `aircraft_uuid`

```python
aircraft_uuid: str
```

返回已生成飞机的 UUID。

**返回**

| 类型             | 说明          |
| ---------------- | ------------- |
| <code>str</code> | UUID 字符串。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/client.py:149`

<a id="flyrulerclient-update_state"></a>

#### `update_state`

```python
def update_state(state: AircraftState, timestamp: float | None = None) -> None
```

上报一次飞机状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>state</code> | <code>AircraftState</code> | <code>—</code> | 新的飞机状态快照。 |
| <code>timestamp</code> | <code>float \| None</code> | <code>None</code> | 时间戳 <code>[s]</code>，<code>None</code> 表示由核心决定。 |

**异常**

| 类型                    | 说明               |
| ----------------------- | ------------------ |
| <code>ValueError</code> | 时间戳不是有限值。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/client.py:157`

<a id="flyrulerclient-create_event"></a>

#### `create_event`

```python
def create_event(event_name: str, timestamp: float | None = None) -> None
```

创建一个命名事件。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>event_name</code> | <code>str</code> | <code>—</code> | 事件名称。 |
| <code>timestamp</code> | <code>float \| None</code> | <code>None</code> | 时间戳 <code>[s]</code>，<code>None</code> 表示由核心决定。 |

**异常**

| 类型                    | 说明               |
| ----------------------- | ------------------ |
| <code>ValueError</code> | 时间戳不是有限值。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/client.py:174`

<a id="flyrulerclient-publish_telemetry"></a>

#### `publish_telemetry`

```python
def publish_telemetry(stream_id: str, values: Sequence[float | int | bool], timestamp: float | None = None) -> None
```

按流声明的字段顺序发布一帧遥测数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>stream_id</code> | <code>str</code> | <code>—</code> | 目标遥测流标识。 |
| <code>values</code> | <code>Sequence[float \| int \| bool]</code> | <code>—</code> | 与流字段顺序一一对应的取值。 |
| <code>timestamp</code> | <code>float \| None</code> | <code>None</code> | 时间戳 <code>[s]</code>，<code>None</code> 表示由核心决定。 |

**异常**

| 类型                    | 说明               |
| ----------------------- | ------------------ |
| <code>ValueError</code> | 时间戳不是有限值。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/client.py:191`

<a id="flyrulerclient-despawn"></a>

#### `despawn`

```python
def despawn(reason: str | None = None, timestamp: float | None = None) -> None
```

销毁当前客户端持有的飞机。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>reason</code> | <code>str \| None</code> | <code>None</code> | 销毁原因，<code>None</code> 表示不附带原因。 |
| <code>timestamp</code> | <code>float \| None</code> | <code>None</code> | 时间戳 <code>[s]</code>，<code>None</code> 表示由核心决定。 |

**异常**

| 类型                    | 说明               |
| ----------------------- | ------------------ |
| <code>ValueError</code> | 时间戳不是有限值。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/client.py:210`

<a id="flyrulerclient-close"></a>

#### `close`

```python
def close() -> None
```

关闭网络连接，重复调用不会产生额外效果。

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/client.py:225`

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/client.py:76`

<a id="create_aircraft_state"></a>

### `create_aircraft_state`

```python
def create_aircraft_state(position: tuple[float, float, float] = (0.0, 0.0, 0.0), velocity: tuple[float, float, float] = (0.0, 0.0, 0.0), attitude: Attitude | None = None, angular_velocity: tuple[float, float, float] = (0.0, 0.0, 0.0), derived: DerivedState | None = None, control_surfaces: ControlSurfaceState | None = None, linear_acceleration_body: tuple[float, float, float] | None = None, propulsors: list[PropulsorState] | None = None) -> AircraftState
```

创建带默认值的 `AircraftState`，便于脚本化构造。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>position</code> | <code>tuple[float, float, float]</code> | <code>(0.0, 0.0, 0.0)</code> | NED 位置 <code>(x, y, z)</code>，单位 <code>[m]</code>。 |
| <code>velocity</code> | <code>tuple[float, float, float]</code> | <code>(0.0, 0.0, 0.0)</code> | 机体系 BODY-FRD 速度 <code>(vx, vy, vz)</code>，单位 <code>[m/s]</code>（x 前、y 右、z 下）。 |
| <code>attitude</code> | <code>Attitude \| None</code> | <code>None</code> | 姿态；<code>None</code> 时使用 <code>Attitude.identity()</code>。 |
| <code>angular_velocity</code> | <code>tuple[float, float, float]</code> | <code>(0.0, 0.0, 0.0)</code> | 机体系角速度 <code>(p, q, r)</code>，单位 <code>[rad/s]</code>。 |
| <code>derived</code> | <code>DerivedState \| None</code> | <code>None</code> | 可选的派生状态。 |
| <code>control_surfaces</code> | <code>ControlSurfaceState \| None</code> | <code>None</code> | 可选的控制面状态。 |
| <code>linear_acceleration_body</code> | <code>tuple[float, float, float] \| None</code> | <code>None</code> | 可选的机体系线加速度 <code>[m/s^2]</code>。 |
| <code>propulsors</code> | <code>list[PropulsorState] \| None</code> | <code>None</code> | 可选的推进器状态列表。 |

**返回**

| 类型                       | 说明                                         |
| -------------------------- | -------------------------------------------- |
| <code>AircraftState</code> | 构造完成的 <code>AircraftState</code> 实例。 |

实现位置：`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/client.py:35`
