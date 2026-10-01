# fly_ruler_core.progress

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

后端编译与第二阶段代码生成的结构化进度事件。

FlyRuler 首先是库，因此除非调用方显式开启，编译必须保持安静。同时，大型飞行器模型的单次无差别停顿是不可接受的：用户需要知道进程是在等待 artifact 锁、编译 Rust 计划、下沉后端、重建 CasADi 函数，还是调用本地工具链。

本模块为这些阶段提供共享数据模型与终端渲染器。数值与编译模块上报有类型的事件，不直接打印。因此即使禁用终端输出，`CompilationReport` 仍然可用，并为未来的 IDE 与图集成提供稳定的耗时和缓存信息。

## 公开成员

| 名称                                            | 类型     | 定义位置 |
| ----------------------------------------------- | -------- | -------- |
| [`CompilationEvent`](#compilationevent)         | 类       | 本页     |
| [`CompilationReport`](#compilationreport)       | 类       | 本页     |
| [`CompilationVerbosity`](#compilationverbosity) | 类型别名 | 本页     |

## 定义

<a id="compilationevent"></a>

### `CompilationEvent`

```python
class CompilationEvent(stage: str, status: CompilationEventStatus, elapsed_seconds: float | None = None, message: str = '', details: dict[str, str | int | float | bool] = dict())
```

编译或代码生成操作中的一次已完成观测。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>stage</code> | <code>str</code> | <code>—</code> | 事件所属阶段。 |
| <code>status</code> | <code>CompilationEventStatus</code> | <code>—</code> | 事件状态。 |
| <code>elapsed_seconds</code> | <code>float \| None</code> | <code>None</code> | 该阶段耗时（秒），未知时为 None。 |
| <code>message</code> | <code>str</code> | <code>''</code> | 可读说明，默认空字符串。 |
| <code>details</code> | <code>dict[str, str \| int \| float \| bool]</code> | <code>dict()</code> | 附加的标量细节，默认空字典。 |

<a id="compilationevent-stage"></a>

#### `stage`

```python
stage: str
```

事件所属阶段。

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:58`

<a id="compilationevent-status"></a>

#### `status`

```python
status: CompilationEventStatus
```

事件状态。

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:60`

<a id="compilationevent-elapsed_seconds"></a>

#### `elapsed_seconds`

```python
elapsed_seconds: float | None = None
```

该阶段耗时（秒），未知时为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:62`

<a id="compilationevent-message"></a>

#### `message`

```python
message: str = ''
```

可读说明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:64`

<a id="compilationevent-details"></a>

#### `details`

```python
details: dict[str, str | int | float | bool] = field(default_factory=dict)
```

附加的标量细节。

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:66`

<a id="compilationevent-__init__"></a>

#### `__init__`

```python
def __init__(stage: str, status: CompilationEventStatus, elapsed_seconds: float | None = None, message: str = '', details: dict[str, str | int | float | bool] = dict()) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:46`

<a id="compilationreport"></a>

### `CompilationReport`

```python
class CompilationReport(operation: Literal['compile', 'codegen'], name: str, target: str, total_seconds: float, events: tuple[CompilationEvent, ...])
```

编译模型或生成工程保留的结构化结果。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>operation</code> | <code>Literal['compile', 'codegen']</code> | <code>—</code> | 操作种类，编译或代码生成。 |
| <code>name</code> | <code>str</code> | <code>—</code> | 模型名称。 |
| <code>target</code> | <code>str</code> | <code>—</code> | 目标后端或工程位置。 |
| <code>total_seconds</code> | <code>float</code> | <code>—</code> | 操作总耗时（秒）。 |
| <code>events</code> | <code>tuple[CompilationEvent, ...]</code> | <code>—</code> | 按发生顺序记录的事件元组。 |

<a id="compilationreport-operation"></a>

#### `operation`

```python
operation: Literal['compile', 'codegen']
```

操作种类。

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:82`

<a id="compilationreport-name"></a>

#### `name`

```python
name: str
```

模型名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:84`

<a id="compilationreport-target"></a>

#### `target`

```python
target: str
```

目标后端或工程位置。

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:86`

<a id="compilationreport-total_seconds"></a>

#### `total_seconds`

```python
total_seconds: float
```

操作总耗时（秒）。

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:88`

<a id="compilationreport-events"></a>

#### `events`

```python
events: tuple[CompilationEvent, ...]
```

按发生顺序记录的事件元组。

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:90`

<a id="compilationreport-__init__"></a>

#### `__init__`

```python
def __init__(operation: Literal['compile', 'codegen'], name: str, target: str, total_seconds: float, events: tuple[CompilationEvent, ...]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:70`

<a id="compilationverbosity"></a>

### `CompilationVerbosity`

```python
type CompilationVerbosity = Literal['quiet', 'summary', 'detailed', 'debug']
```

编译输出详细程度，决定哪些事件被打印。

实现位置：`packages/fly_ruler/python/fly_ruler_core/progress.py:23`
