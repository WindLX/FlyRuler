# fly_ruler_ros2.client

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

不依赖 ROS/core 的同步只读 HTTP client。

## 公开成员

| 名称                                            | 类型     | 定义位置 |
| ----------------------------------------------- | -------- | -------- |
| [`NodeClient`](#nodeclient)                     | 类       | 本页     |
| [`NodeDescription`](#nodedescription)           | 类       | 本页     |
| [`LifecycleState`](#lifecyclestate)             | 类       | 本页     |
| [`NodeDiagnostics`](#nodediagnostics)           | 类       | 本页     |
| [`NodeClientError`](#nodeclienterror)           | 类       | 本页     |
| [`NodeUnavailableError`](#nodeunavailableerror) | 类       | 本页     |
| [`NodeProtocolError`](#nodeprotocolerror)       | 类       | 本页     |
| [`JsonValue`](#jsonvalue)                       | 类型别名 | 本页     |

## 定义

<a id="nodeclient"></a>

### `NodeClient`

```python
class NodeClient(base_url: str, *, timeout: float = 5.0)
```

查询节点已经发布的快照；不重试、不发送写请求。

**属性**

| 名称                  | 类型 | 说明                         |
| --------------------- | ---- | ---------------------------- |
| <code>base_url</code> | —    | 只读 HTTP(S) 根地址。        |
| <code>timeout</code>  | —    | 每次网络操作的超时，单位秒。 |

<a id="nodeclient-__init__"></a>

#### `__init__`

```python
def __init__(base_url: str, *, timeout: float = 5.0) -> None
```

校验并保存连接设置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>base_url</code> | <code>str</code> | <code>—</code> | HTTP(S) 根地址，可含路径前缀。 |
| <code>timeout</code> | <code>float</code> | <code>5.0</code> | 每次网络操作的有限正超时，单位秒。 |

**异常**

| 类型                    | 说明                                           |
| ----------------------- | ---------------------------------------------- |
| <code>ValueError</code> | 地址包含凭据、查询、片段，或超时不是有限正数。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:97`

<a id="nodeclient-base_url"></a>

#### `base_url`

```python
base_url = base_url.rstrip('/')
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:119`

<a id="nodeclient-timeout"></a>

#### `timeout`

```python
timeout = timeout
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:120`

<a id="nodeclient-describe"></a>

#### `describe`

```python
def describe() -> NodeDescription
```

GET /v1/model，保留未知的合法 metadata 字段。

**返回**

| 类型                         | 说明                       |
| ---------------------------- | -------------------------- |
| <code>NodeDescription</code> | 本次请求校验后的只读快照。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:159`

<a id="nodeclient-state"></a>

#### `state`

```python
def state() -> LifecycleState
```

GET /v1/state，返回 ROS 状态而非私有运行状态。

**返回**

| 类型                        | 说明                       |
| --------------------------- | -------------------------- |
| <code>LifecycleState</code> | 本次请求校验后的只读快照。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:167`

<a id="nodeclient-parameters"></a>

#### `parameters`

```python
def parameters() -> dict[str, JsonValue]
```

GET /v1/parameters，返回节点参数的 JSON 快照。

**返回**

| 类型                              | 说明                       |
| --------------------------------- | -------------------------- |
| <code>dict[str, JsonValue]</code> | 本次请求校验后的只读快照。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:175`

<a id="nodeclient-diagnostics"></a>

#### `diagnostics`

```python
def diagnostics() -> NodeDiagnostics
```

GET /v1/diagnostics，时间以秒表示，计数不得为负。

**返回**

| 类型                         | 说明                       |
| ---------------------------- | -------------------------- |
| <code>NodeDiagnostics</code> | 本次请求校验后的只读快照。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:183`

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:89`

<a id="nodedescription"></a>

### `NodeDescription`

```python
class NodeDescription(name: Annotated[str, Field(min_length=1)], namespace: Annotated[str, Field(min_length=1)], metadata: dict[str, JsonValue])
```

ROS 节点身份和未经重定义的 core/ROS2 元数据。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>name</code> | <code>Annotated[str, Field(min_length=1)]</code> | ROS 节点名称。 |
| <code>namespace</code> | <code>Annotated[str, Field(min_length=1)]</code> | ROS 命名空间。 |
| <code>metadata</code> | <code>dict[str, JsonValue]</code> | 原样保留的模型和 ROS 元数据。 |

<a id="nodedescription-name"></a>

#### `name`

```python
name: Annotated[str, Field(min_length=1)]
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:36`

<a id="nodedescription-namespace"></a>

#### `namespace`

```python
namespace: Annotated[str, Field(min_length=1)]
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:37`

<a id="nodedescription-metadata"></a>

#### `metadata`

```python
metadata: dict[str, JsonValue]
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:38`

<a id="nodedescription-__init__"></a>

#### `__init__`

```python
def __init__(name: Annotated[str, Field(min_length=1)], namespace: Annotated[str, Field(min_length=1)], metadata: dict[str, JsonValue]) -> None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py`

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:26`

<a id="lifecyclestate"></a>

### `LifecycleState`

```python
class LifecycleState(id: Annotated[int, Field(ge=0)], label: Annotated[str, Field(min_length=1)])
```

ROS 标准生命周期状态，允许标准过渡态。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>id</code> | <code>Annotated[int, Field(ge=0)]</code> | ROS 生命周期状态编号。 |
| <code>label</code> | <code>Annotated[str, Field(min_length=1)]</code> | ROS 生命周期状态名称。 |

<a id="lifecyclestate-id"></a>

#### `id`

```python
id: Annotated[int, Field(ge=0)]
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:50`

<a id="lifecyclestate-label"></a>

#### `label`

```python
label: Annotated[str, Field(min_length=1)]
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:51`

<a id="lifecyclestate-__init__"></a>

#### `__init__`

```python
def __init__(id: Annotated[int, Field(ge=0)], label: Annotated[str, Field(min_length=1)]) -> None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py`

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:41`

<a id="nodediagnostics"></a>

### `NodeDiagnostics`

```python
class NodeDiagnostics(tick_count: Annotated[int, Field(ge=0)], simulation_time: Annotated[FiniteFloat, Field(ge=0)], late_ticks: Annotated[int, Field(ge=0)], last_error: str | None)
```

最后发布的步计数、模型时间（秒）、超期次数和错误。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>tick_count</code> | <code>Annotated[int, Field(ge=0)]</code> | 已完成的模型步数。 |
| <code>simulation_time</code> | <code>Annotated[FiniteFloat, Field(ge=0)]</code> | 模型时间，单位秒。 |
| <code>late_ticks</code> | <code>Annotated[int, Field(ge=0)]</code> | 逾期步数。 |
| <code>last_error</code> | <code>str \| None</code> | 最近一次错误，没有错误时为 None。 |

<a id="nodediagnostics-tick_count"></a>

#### `tick_count`

```python
tick_count: Annotated[int, Field(ge=0)]
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:65`

<a id="nodediagnostics-simulation_time"></a>

#### `simulation_time`

```python
simulation_time: Annotated[FiniteFloat, Field(ge=0)]
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:66`

<a id="nodediagnostics-late_ticks"></a>

#### `late_ticks`

```python
late_ticks: Annotated[int, Field(ge=0)]
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:67`

<a id="nodediagnostics-last_error"></a>

#### `last_error`

```python
last_error: str | None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:68`

<a id="nodediagnostics-__init__"></a>

#### `__init__`

```python
def __init__(tick_count: Annotated[int, Field(ge=0)], simulation_time: Annotated[FiniteFloat, Field(ge=0)], late_ticks: Annotated[int, Field(ge=0)], last_error: str | None) -> None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py`

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:54`

<a id="nodeclienterror"></a>

### `NodeClientError`

```python
class NodeClientError(RuntimeError)
```

只读 HTTP 查询未成功。

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:71`

<a id="nodeunavailableerror"></a>

### `NodeUnavailableError`

```python
class NodeUnavailableError(NodeClientError)
```

连接失败、超时或 HTTP 503。

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:75`

<a id="nodeprotocolerror"></a>

### `NodeProtocolError`

```python
class NodeProtocolError(NodeClientError)
```

响应 JSON/字段不合法或其他 HTTP 错误。

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/client.py:79`

<a id="jsonvalue"></a>

### `JsonValue`

```python
type JsonValue = None | bool | int | FiniteFloat | str | list[JsonValue] | dict[str, JsonValue]
```

可公开传输的 JSON 值，包括任意深度的有限数值。

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/_json_types.py:5`
