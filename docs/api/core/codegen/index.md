# fly_ruler_core.codegen

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

## 公开成员

| 名称                                                | 类型     | 定义位置 |
| --------------------------------------------------- | -------- | -------- |
| [`BackendCapabilityError`](#backendcapabilityerror) | 类       | 本页     |
| [`BackendProgram`](#backendprogram)                 | 类       | 本页     |
| [`ResourceMap`](#resourcemap)                       | 类型别名 | 本页     |

## 定义

<a id="backendcapabilityerror"></a>

### `BackendCapabilityError`

```python
class BackendCapabilityError(*, backend: str, operation: str, path: str, reason: str)
```

所选后端无法实现某个合法 IR 算子时抛出的错误。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>backend</code> | <code>str</code> | <code>—</code> | 目标后端名。 |
| <code>operation</code> | <code>str</code> | <code>—</code> | 触发该错误的表达式算子名。 |
| <code>path</code> | <code>str</code> | <code>—</code> | 该表达式在模型中的路径。 |
| <code>reason</code> | <code>str</code> | <code>—</code> | 后端无法保持该算子语义的具体原因。 |

<a id="backendcapabilityerror-code"></a>

#### `code`

```python
code = 'flyruler.codegen.backend_capability'
```

稳定的错误码，用于按类别识别该异常。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/errors.py:16`

<a id="backendcapabilityerror-__init__"></a>

#### `__init__`

```python
def __init__(*, backend: str, operation: str, path: str, reason: str) -> None
```

记录后端、算子与表达式路径，并把它们写进错误消息。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>backend</code> | <code>str</code> | <code>—</code> | 目标后端名。 |
| <code>operation</code> | <code>str</code> | <code>—</code> | 触发该错误的表达式算子名。 |
| <code>path</code> | <code>str</code> | <code>—</code> | 该表达式在模型中的路径。 |
| <code>reason</code> | <code>str</code> | <code>—</code> | 后端无法保持该算子语义的具体原因。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/errors.py:19`

<a id="backendcapabilityerror-backend"></a>

#### `backend`

```python
backend = backend
```

目标后端名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/errors.py:35`

<a id="backendcapabilityerror-operation"></a>

#### `operation`

```python
operation = operation
```

触发该错误的表达式算子名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/errors.py:37`

<a id="backendcapabilityerror-path"></a>

#### `path`

```python
path = path
```

该表达式在模型中的路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/errors.py:39`

<a id="backendcapabilityerror-reason"></a>

#### `reason`

```python
reason = reason
```

后端无法保持该算子语义的具体原因。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/errors.py:41`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/errors.py:6`

<a id="backendprogram"></a>

### `BackendProgram`

```python
class BackendProgram(source_code: str, runtime_functions: RuntimeFunctions[ArrayT], casadi_functions: CasadiFunctionSet | None = None, flow_nonzero_fn: FlowFn[ArrayT] | None = None, _casadi_block_plan: tuple[dict[str, str | int | float | bool], ...] = (), _operator_requirements: tuple[dict[str, object], ...] = ())
```

后端生成器返回的源码与可调用函数集合。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source_code</code> | <code>str</code> | <code>—</code> | 可用于检查或恢复运行时的生成源码。 |
| <code>runtime_functions</code> | <code>RuntimeFunctions[ArrayT]</code> | <code>—</code> | 后端原生数组类型上的函数集合。 |
| <code>casadi_functions</code> | <code>CasadiFunctionSet \| None</code> | <code>None</code> | 可选的数值、SX 和 MX 函数组；非 CasADi 后端为 <code>None</code>。 |

<a id="backendprogram-source_code"></a>

#### `source_code`

```python
source_code: str
```

可用于检查或恢复运行时的生成源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/program.py:25`

<a id="backendprogram-runtime_functions"></a>

#### `runtime_functions`

```python
runtime_functions: RuntimeFunctions[ArrayT]
```

后端原生数组类型上的函数集合。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/program.py:27`

<a id="backendprogram-casadi_functions"></a>

#### `casadi_functions`

```python
casadi_functions: CasadiFunctionSet | None = None
```

可选的数值、SX 和 MX 函数组；非 CasADi 后端为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/program.py:29`

<a id="backendprogram-flow_nonzero_fn"></a>

#### `flow_nonzero_fn`

```python
flow_nonzero_fn: FlowFn[ArrayT] | None = None
```

批量执行使用的非零时长流内核；零时长由批量入口分流。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/program.py:31`

<a id="backendprogram-__init__"></a>

#### `__init__`

```python
def __init__(source_code: str, runtime_functions: RuntimeFunctions[ArrayT], casadi_functions: CasadiFunctionSet | None = None, flow_nonzero_fn: FlowFn[ArrayT] | None = None, _casadi_block_plan: tuple[dict[str, str | int | float | bool], ...] = (), _operator_requirements: tuple[dict[str, object], ...] = ()) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/program.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/program.py:15`

<a id="resourcemap"></a>

### `ResourceMap`

```python
type ResourceMap = Mapping[str, Mapping[str, object]]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/program.py:12`
