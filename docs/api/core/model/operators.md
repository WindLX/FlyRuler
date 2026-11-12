# fly_ruler_core.model.operators

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

用户纯函数算子的定义、显式注册和后端绑定。

应用用 `register` 绑定数学定义与后端实现，再用 `fr.math.call` 连接有序输入。提供者负责原始值和导数；IR 保存数据契约，程序和产物记录后端实现修订。使用流程见[用户章节](/guide/components/core/08-operators)，IR 与缓存机制见[开发者章节](/dev/components/core/14-operators)。

## 定义、工厂与调用契约

`OperatorDefinition` 用 ID 和语义版本标识数学契约，有序 `inputs` 和单个 `output` 均为静态零至二维 `TensorSpec`。逻辑 dtype 为 `Float` 或 `Bool`，浮点精度遵循 backend/target；`(1,)` 归一化为标量 `()`。

`AttributeSpec` 声明 Python 内建标量属性。`float` 接受有限浮点或整数并规范化为浮点，`int` 持久化为有符号 64 位整数，`bool` 与 `str` 只接受对应标量。 `default=None` 表示必填；数值范围是闭区间。属性不求导，可求导参数必须作为输入。

`BackendImplementation.factory` 接收只读的规范化属性映射，返回按输入顺序接收 Tensor、返回单 Tensor 的纯函数。JAX 可带后端原生自定义导数；CasADi 返回符号展开。adapter 恢复输入 shape 和逻辑 dtype；Bool 从扁平浮点 ABI 恢复为布尔数组，整数字面量按目标转成浮点 Tensor。每种调用描述在一次模块绑定中创建一个函数，执行时使用已绑定实现快照。

## 能力与导数阶数

| 能力        | 需要此能力的入口                           |
| ----------- | ------------------------------------------ |
| value       | 所有后端的原始求值，注册时必须声明         |
| jit         | JAX 生成模型的可 JIT 函数                  |
| jvp         | JAX 系统 Jacobian 的前向微分               |
| vjp         | 声明 JAX 反向微分支持                      |
| vmap        | 提供者支持的样本或方向批处理，需要分别验证 |
| symbolic_ad | CasADi 系统 Jacobian 的符号求导            |
| codegen     | CasADi 实现可生成 native/C++/PX4 所需的 C  |

最高导数阶数默认 1；0 仅求值，None 不限制。FlyRuler 在自身的导数查询中检查能力和阶数，应用直接调用 JAX 变换时由后端执行。JVP 必须对输入方向线性；只支持 custom_vjp 的提供者不能声明 jvp。能力声明不会补写缺失的导数规则。

## 生命周期、持久化与错误

注册键是 `(id, version)`。相同定义和相同实现对象可重复注册，不同定义、工厂或修订不能覆盖同身份记录。加载前由应用显式注册提供者；artifact 不自动导入模块。

数学契约变化更新语义版本；同契约下求值或导数实现变化更新对应后端 revision，使 program/native/项目缓存失效。加载核对定义、后端能力与实现修订，不匹配时报 `OperatorError`；无 call 的模型不增加注册要求。

`OperatorError` 的稳定错误码是 `flyruler.operator.contract`，携带 `operator_id`、`path`、`backend` 和 `capability`。声明的数量、shape/dtype 及属性非法时报 ValueError/TypeError；实际输出违反约定在构图、追踪或求值时失败。NumPy/JAX 检查输出 shape/dtype；CasADi 检查符号形状，布尔语义由提供者遵守。

## 公开成员

| 名称                                              | 类型     | 定义位置 |
| ------------------------------------------------- | -------- | -------- |
| [`TensorSpec`](#tensorspec)                       | 类       | 本页     |
| [`AttributeSpec`](#attributespec)                 | 类       | 本页     |
| [`OperatorDefinition`](#operatordefinition)       | 类       | 本页     |
| [`BackendImplementation`](#backendimplementation) | 类       | 本页     |
| [`OperatorFunction`](#operatorfunction)           | 类型别名 | 本页     |
| [`OperatorError`](#operatorerror)                 | 类       | 本页     |
| [`StaticValue`](#staticvalue)                     | 类型别名 | 本页     |
| [`OperatorBackend`](#operatorbackend)             | 类型别名 | 本页     |
| [`OperatorCapability`](#operatorcapability)       | 类型别名 | 本页     |
| [`register`](#register)                           | 函数     | 本页     |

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:106`

<a id="tensorspec-dtype"></a>

#### `dtype`

```python
dtype: DType = 'Float'
```

逻辑数据类型；不覆盖后端的浮点精度策略。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:108`

<a id="tensorspec-__init__"></a>

#### `__init__`

```python
def __init__(shape: tuple[int, ...] = (), dtype: DType = 'Float') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:97`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:139`

<a id="attributespec-default"></a>

#### `default`

```python
default: StaticValue | None = None
```

属性默认值；None 表示必填。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:141`

<a id="attributespec-minimum"></a>

#### `minimum`

```python
minimum: float | None = None
```

数值属性的闭区间下界。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:143`

<a id="attributespec-maximum"></a>

#### `maximum`

```python
maximum: float | None = None
```

数值属性的闭区间上界。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:145`

<a id="attributespec-__init__"></a>

#### `__init__`

```python
def __init__(kind: Literal['float', 'int', 'bool', 'str'], default: StaticValue | None = None, minimum: float | None = None, maximum: float | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:128`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:209`

<a id="operatordefinition-version"></a>

#### `version`

```python
version: str
```

数学语义版本。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:211`

<a id="operatordefinition-inputs"></a>

#### `inputs`

```python
inputs: tuple[TensorSpec, ...]
```

有序输入规格。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:213`

<a id="operatordefinition-output"></a>

#### `output`

```python
output: TensorSpec
```

唯一输出规格。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:215`

<a id="operatordefinition-contract"></a>

#### `contract`

```python
contract: str
```

数学与定义域说明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:217`

<a id="operatordefinition-attributes"></a>

#### `attributes`

```python
attributes: Mapping[str, AttributeSpec] = field(default_factory=dict)
```

静态属性 schema；不包含运行期数组。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:219`

<a id="operatordefinition-__init__"></a>

#### `__init__`

```python
def __init__(id: str, version: str, inputs: tuple[TensorSpec, ...], output: TensorSpec, contract: str, attributes: Mapping[str, AttributeSpec] = dict()) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:196`

<a id="backendimplementation"></a>

### `BackendImplementation`

```python
class BackendImplementation(factory: Callable[[Mapping[str, StaticValue]], OperatorFunction[ArrayT]], revision: str, capabilities: frozenset[OperatorCapability] = frozenset({'value'}), max_derivative_order: int | None = 1)
```

注册到单个后端的实现；工厂接收本次调用的静态属性。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>factory</code> | <code>Callable[[Mapping[str, StaticValue]], OperatorFunction[ArrayT]]</code> | <code>—</code> | 返回纯函数的工厂；JAX 函数可带后端原生自定义导数。 |
| <code>revision</code> | <code>str</code> | <code>—</code> | 实现修订；修改求值或导数实现时必须更新。 |
| <code>capabilities</code> | <code>frozenset[OperatorCapability]</code> | <code>frozenset({'value'})</code> | 已验证的能力集合，默认仅 value。 |
| <code>max_derivative_order</code> | <code>int \| None</code> | <code>1</code> | 支持的最高求导阶数，默认 1；None 表示不限阶数。 |

<a id="backendimplementation-factory"></a>

#### `factory`

```python
factory: Callable[[Mapping[str, StaticValue]], OperatorFunction[ArrayT]]
```

创建并绑定该调用的后端函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:268`

<a id="backendimplementation-revision"></a>

#### `revision`

```python
revision: str
```

求值及导数实现的修订号。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:270`

<a id="backendimplementation-capabilities"></a>

#### `capabilities`

```python
capabilities: frozenset[OperatorCapability] = frozenset({'value'})
```

明确声明且由提供者验证的后端能力。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:272`

<a id="backendimplementation-max_derivative_order"></a>

#### `max_derivative_order`

```python
max_derivative_order: int | None = 1
```

最高导数阶数；None 表示不限。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:274`

<a id="backendimplementation-__init__"></a>

#### `__init__`

```python
def __init__(factory: Callable[[Mapping[str, StaticValue]], OperatorFunction[ArrayT]], revision: str, capabilities: frozenset[OperatorCapability] = frozenset({'value'}), max_derivative_order: int | None = 1) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:257`

<a id="operatorfunction"></a>

### `OperatorFunction`

```python
type OperatorFunction = Callable[..., ArrayT]
```

接收定义中有序 Tensor 输入、返回单个 Tensor 的后端纯函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:93`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:347`

<a id="operatorerror-path"></a>

#### `path`

```python
path: str = path
```

具体模型节点路径或声明位置。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:348`

<a id="operatorerror-backend"></a>

#### `backend`

```python
backend: str = backend
```

请求的目标后端。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:349`

<a id="operatorerror-capability"></a>

#### `capability`

```python
capability: str = capability
```

缺失或不匹配的定义、能力或修订。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:350`

<a id="operatorerror-code"></a>

#### `code`

```python
code = 'flyruler.operator.contract'
```

稳定错误码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:332`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:335`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:312`

<a id="staticvalue"></a>

### `StaticValue`

```python
type StaticValue = bool | int | float | str
```

可持久化的静态标量属性值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:82`

<a id="operatorbackend"></a>

### `OperatorBackend`

```python
type OperatorBackend = Literal['numpy', 'jax', 'casadi']
```

首版用户算子支持的后端名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:84`

<a id="operatorcapability"></a>

### `OperatorCapability`

```python
type OperatorCapability = Literal['value', 'jvp', 'vjp', 'jit', 'vmap', 'symbolic_ad', 'codegen']
```

提供者明确声明的求值、变换与生成能力。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:86`

<a id="register"></a>

### `register`

```python
def register(definition: OperatorDefinition, implementations: Mapping[OperatorBackend, _Implementation]) -> None
```

显式注册提供者；同身份的不同定义或实现报冲突。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>definition</code> | <code>OperatorDefinition</code> | <code>—</code> | 算子的数学定义。 |
| <code>implementations</code> | <code>Mapping[OperatorBackend, _Implementation]</code> | <code>—</code> | 后端名称到实现的映射。 |

**异常**

| 类型                    | 说明                                  |
| ----------------------- | ------------------------------------- |
| <code>ValueError</code> | 定义/实现冲突、后端名非法或实现为空。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/operators.py:357`
