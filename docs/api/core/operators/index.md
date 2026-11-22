# fly_ruler_core.operators

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

显式注册用户算子的后端实现，不参与模型数学声明。

## 公开成员

| 名称                                              | 类型     | 定义位置 |
| ------------------------------------------------- | -------- | -------- |
| [`OperatorRequirement`](#operatorrequirement)     | 类       | 本页     |
| [`BackendImplementation`](#backendimplementation) | 类       | 本页     |
| [`OperatorFunction`](#operatorfunction)           | 类型别名 | 本页     |
| [`OperatorBackend`](#operatorbackend)             | 类型别名 | 本页     |
| [`OperatorCapability`](#operatorcapability)       | 类型别名 | 本页     |
| [`register`](#register)                           | 函数     | 本页     |

## 定义

<a id="operatorrequirement"></a>

### `OperatorRequirement`

```python
class OperatorRequirement(definition: OperatorDefinition, attributes: Mapping[str, StaticValue], path: str, derivative_order: int, backend: OperatorBackend, revision: str, required: frozenset[OperatorCapability])
```

一个已生成目标实际使用的算子，不持有执行函数或生成机的注册状态。

<a id="operatorrequirement-definition"></a>

#### `definition`

```python
definition: OperatorDefinition
```

算子的数学定义与端口。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_requirements.py:30`

<a id="operatorrequirement-attributes"></a>

#### `attributes`

```python
attributes: Mapping[str, StaticValue]
```

该调用已确定的静态属性。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_requirements.py:32`

<a id="operatorrequirement-path"></a>

#### `path`

```python
path: str
```

模型中的调用位置。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_requirements.py:34`

<a id="operatorrequirement-derivative_order"></a>

#### `derivative_order`

```python
derivative_order: int
```

该位置要求的最高导数阶数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_requirements.py:36`

<a id="operatorrequirement-backend"></a>

#### `backend`

```python
backend: OperatorBackend
```

执行或生成调用使用的方言。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_requirements.py:38`

<a id="operatorrequirement-revision"></a>

#### `revision`

```python
revision: str
```

生成目标时使用的实现修订。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_requirements.py:40`

<a id="operatorrequirement-required"></a>

#### `required`

```python
required: frozenset[OperatorCapability]
```

此调用所需的最小能力集。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_requirements.py:42`

<a id="operatorrequirement-specification"></a>

#### `specification`

```python
specification: dict[str, object]
```

返回只含数学定义和规范静态属性的独立调用描述。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_requirements.py:57`

<a id="operatorrequirement-__init__"></a>

#### `__init__`

```python
def __init__(definition: OperatorDefinition, attributes: Mapping[str, StaticValue], path: str, derivative_order: int, backend: OperatorBackend, revision: str, required: frozenset[OperatorCapability]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_requirements.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_requirements.py:26`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_registry.py:44`

<a id="backendimplementation-revision"></a>

#### `revision`

```python
revision: str
```

求值及导数实现的修订号。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_registry.py:46`

<a id="backendimplementation-capabilities"></a>

#### `capabilities`

```python
capabilities: frozenset[OperatorCapability] = frozenset({'value'})
```

明确声明且由提供者验证的后端能力。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_registry.py:48`

<a id="backendimplementation-max_derivative_order"></a>

#### `max_derivative_order`

```python
max_derivative_order: int | None = 1
```

最高导数阶数；None 表示不限。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_registry.py:50`

<a id="backendimplementation-__init__"></a>

#### `__init__`

```python
def __init__(factory: Callable[[Mapping[str, StaticValue]], OperatorFunction[ArrayT]], revision: str, capabilities: frozenset[OperatorCapability] = frozenset({'value'}), max_derivative_order: int | None = 1) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_registry.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_registry.py:33`

<a id="operatorfunction"></a>

### `OperatorFunction`

```python
type OperatorFunction = Callable[..., ArrayT]
```

接收有序 Tensor、返回单个 Tensor 的纯函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_registry.py:29`

<a id="operatorbackend"></a>

### `OperatorBackend`

```python
type OperatorBackend = Literal['numpy', 'jax', 'casadi']
```

提供者支持的目标方言。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_registry.py:23`

<a id="operatorcapability"></a>

### `OperatorCapability`

```python
type OperatorCapability = Literal['value', 'jvp', 'vjp', 'jit', 'vmap', 'symbolic_ad', 'codegen']
```

提供者明确声明的求值、变换与生成能力。

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_registry.py:25`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/operators/_registry.py:91`
