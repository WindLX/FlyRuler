# fly_ruler_core.model.operators

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

用户纯函数算子的数学契约。

定义只描述有序 Tensor、静态属性与数学语义，不依赖提供者注册或执行后端。用 `fr.math.call` 把契约封入声明；后端实现在 `fly_ruler_core.operators` 注册。

## 公开成员

| 名称                                        | 类型     | 定义位置 |
| ------------------------------------------- | -------- | -------- |
| [`TensorSpec`](#tensorspec)                 | 类       | 本页     |
| [`AttributeSpec`](#attributespec)           | 类       | 本页     |
| [`OperatorDefinition`](#operatordefinition) | 类       | 本页     |
| [`OperatorError`](#operatorerror)           | 类       | 本页     |
| [`StaticValue`](#staticvalue)               | 类型别名 | 本页     |

## 定义

<a id="tensorspec"></a>

### `TensorSpec`

```python
class TensorSpec(shape: tuple[int, ...] = (), dtype: DType = 'Float')
```

用户算子的静态 Tensor 元数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>()</code> | 零至二维形状；长度一的向量按 FlyRuler 标量规范化。 |
| <code>dtype</code> | <code>DType</code> | <code>'Float'</code> | Float 或 Bool；Float 精度沿用所选后端/target 的精度。 |

<a id="tensorspec-shape"></a>

#### `shape`

```python
shape: tuple[int, ...] = ()
```

静态形状；空元组表示标量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:46`

<a id="tensorspec-dtype"></a>

#### `dtype`

```python
dtype: DType = 'Float'
```

逻辑数据类型；不覆盖后端的浮点精度策略。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:48`

<a id="tensorspec-__init__"></a>

#### `__init__`

```python
def __init__(shape: tuple[int, ...] = (), dtype: DType = 'Float') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:37`

<a id="attributespec"></a>

### `AttributeSpec`

```python
class AttributeSpec(kind: Literal['float', 'int', 'bool', 'str'], default: StaticValue | None = None, minimum: float | None = None, maximum: float | None = None)
```

静态属性的标量类型、默认值与可选闭区间。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>kind</code> | <code>Literal['float', 'int', 'bool', 'str']</code> | <code>—</code> | float、int、bool 或 str。 |
| <code>default</code> | <code>StaticValue \| None</code> | <code>None</code> | 默认值；None 表示调用者必须指定。 |
| <code>minimum</code> | <code>float \| None</code> | <code>None</code> | 数值属性的下界，None 不限制。 |
| <code>maximum</code> | <code>float \| None</code> | <code>None</code> | 数值属性的上界，None 不限制。 |

<a id="attributespec-kind"></a>

#### `kind`

```python
kind: Literal['float', 'int', 'bool', 'str']
```

静态标量类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:81`

<a id="attributespec-default"></a>

#### `default`

```python
default: StaticValue | None = None
```

属性默认值；None 表示必填。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:83`

<a id="attributespec-minimum"></a>

#### `minimum`

```python
minimum: float | None = None
```

数值属性的闭区间下界。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:85`

<a id="attributespec-maximum"></a>

#### `maximum`

```python
maximum: float | None = None
```

数值属性的闭区间上界。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:87`

<a id="attributespec-__init__"></a>

#### `__init__`

```python
def __init__(kind: Literal['float', 'int', 'bool', 'str'], default: StaticValue | None = None, minimum: float | None = None, maximum: float | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:70`

<a id="operatordefinition"></a>

### `OperatorDefinition`

```python
class OperatorDefinition(id: str, version: str, inputs: tuple[TensorSpec, ...], output: TensorSpec, contract: str, attributes: Mapping[str, AttributeSpec] = dict())
```

与后端实现分开的用户数学定义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>id</code> | <code>str</code> | <code>—</code> | 应用命名空间内的稳定算子标识。 |
| <code>version</code> | <code>str</code> | <code>—</code> | 数学语义版本；改变契约时使用新版本。 |
| <code>inputs</code> | <code>tuple[TensorSpec, ...]</code> | <code>—</code> | 有序的输入 TensorSpec。 |
| <code>output</code> | <code>TensorSpec</code> | <code>—</code> | 唯一输出的 TensorSpec。 |
| <code>contract</code> | <code>str</code> | <code>—</code> | 数学含义、定义域及分支/导数约定。 |
| <code>attributes</code> | <code>Mapping[str, AttributeSpec]</code> | <code>dict()</code> | 静态属性名到 schema 的映射；不参与求导。 |

<a id="operatordefinition-id"></a>

#### `id`

```python
id: str
```

稳定的算子 ID。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:154`

<a id="operatordefinition-version"></a>

#### `version`

```python
version: str
```

数学语义版本。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:156`

<a id="operatordefinition-inputs"></a>

#### `inputs`

```python
inputs: tuple[TensorSpec, ...]
```

有序输入规格。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:158`

<a id="operatordefinition-output"></a>

#### `output`

```python
output: TensorSpec
```

唯一输出规格。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:160`

<a id="operatordefinition-contract"></a>

#### `contract`

```python
contract: str
```

数学与定义域说明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:162`

<a id="operatordefinition-attributes"></a>

#### `attributes`

```python
attributes: Mapping[str, AttributeSpec] = field(default_factory=dict)
```

静态属性 schema；不包含运行期数组。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:164`

<a id="operatordefinition-__init__"></a>

#### `__init__`

```python
def __init__(id: str, version: str, inputs: tuple[TensorSpec, ...], output: TensorSpec, contract: str, attributes: Mapping[str, AttributeSpec] = dict()) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:141`

<a id="operatorerror"></a>

### `OperatorError`

```python
class OperatorError(operator_id: str, path: str, backend: str, capability: str, reason: str)
```

用户调用缺少定义、版本、实现或能力的可定位错误。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>operator_id</code> | <code>str</code> | <code>—</code> | 涉及的算子 ID。 |
| <code>path</code> | <code>str</code> | <code>—</code> | 模型节点路径。 |
| <code>backend</code> | <code>str</code> | <code>—</code> | 请求的后端。 |
| <code>capability</code> | <code>str</code> | <code>—</code> | 缺失或不匹配的能力。 |
| <code>reason</code> | <code>str</code> | <code>—</code> | 失败原因。 |

<a id="operatorerror-operator_id"></a>

#### `operator_id`

```python
operator_id: str = operator_id
```

涉及的用户算子 ID。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:240`

<a id="operatorerror-path"></a>

#### `path`

```python
path: str = path
```

具体模型节点路径或声明位置。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:241`

<a id="operatorerror-backend"></a>

#### `backend`

```python
backend: str = backend
```

请求的目标后端。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:242`

<a id="operatorerror-capability"></a>

#### `capability`

```python
capability: str = capability
```

缺失或不匹配的定义、能力或修订。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:243`

<a id="operatorerror-code"></a>

#### `code`

```python
code = 'flyruler.operator.contract'
```

稳定错误码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:225`

<a id="operatorerror-__init__"></a>

#### `__init__`

```python
def __init__(operator_id: str, path: str, backend: str, capability: str, reason: str) -> None
```

构造包含算子身份、节点位置与目标能力的错误。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>operator_id</code> | <code>str</code> | <code>—</code> | 涉及的算子 ID。 |
| <code>path</code> | <code>str</code> | <code>—</code> | 模型节点路径。 |
| <code>backend</code> | <code>str</code> | <code>—</code> | 请求的后端。 |
| <code>capability</code> | <code>str</code> | <code>—</code> | 缺失或不匹配的能力。 |
| <code>reason</code> | <code>str</code> | <code>—</code> | 失败原因。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:228`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:205`

<a id="staticvalue"></a>

### `StaticValue`

```python
type StaticValue = bool | int | float | str
```

可持久化的静态标量属性值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:27`
