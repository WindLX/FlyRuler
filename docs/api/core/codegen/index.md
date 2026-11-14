# fly_ruler_core.codegen

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

轻量生成契约；导入本模块不装载 lowering 或数值后端。

## 公开成员

| 名称                                                | 类型     | 定义位置 |
| --------------------------------------------------- | -------- | -------- |
| [`BackendCapabilityError`](#backendcapabilityerror) | 类       | 本页     |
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

<a id="resourcemap"></a>

### `ResourceMap`

```python
type ResourceMap = Mapping[str, Mapping[str, object]]
```

完整资源路径到目标分析所消费的资源声明或准备结果。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/_types.py:5`
