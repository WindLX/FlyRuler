# fly_ruler_core.api

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

`fly_ruler_core` 公开声明 API 的汇总导出。

集中导出 block/system 装饰器、声明函数以及 `fr.math`、`fr.resource` 两个命名空间，供 `from fly_ruler_core import api as fr` 使用。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`BlockDefinition`](#blockdefinition) | 类 | 本页 |
| [`ConfiguredBlockDefinition`](#configuredblockdefinition) | 类 | 本页 |
| [`ConfiguredSystemDefinition`](#configuredsystemdefinition) | 类 | 本页 |
| [`SystemDefinition`](#systemdefinition) | 类 | 本页 |
| [`block`](#block) | 函数 | 本页 |
| [`system`](#system) | 函数 | 本页 |
| [`time`](#time) | 函数 | 本页 |
| [`input`](#input) | 函数 | 本页 |
| [`jacobian`](#jacobian) | 函数 | 本页 |
| [`state`](#state) | 函数 | 本页 |
| [`dstate`](#dstate) | 函数 | 本页 |
| [`param`](#param) | 函数 | 本页 |
| [`output`](#output) | 函数 | 本页 |
| [`effects`](#effects) | 函数 | 本页 |
| [`dynamics`](#dynamics) | 函数 | 本页 |
| [`next_step`](#next_step) | 函数 | 本页 |
| [`constrain`](#constrain) | 函数 | 本页 |
| [`export`](#export) | 函数 | 本页 |
| [`connect`](#connect) | 函数 | 本页 |
| [`math`](#math) | 属性 | 本页 |
| [`resource`](#resource) | 属性 | 本页 |

## 定义

<a id="blockdefinition"></a>

### `BlockDefinition`

```python
class BlockDefinition(fn: Callable[P, None])
```

装饰后的组件定义。

在 `@fr.system` 作用域内调用时创建子作用域并把组件声明写入 Rust `PyIrBuilder`，返回供用户引用端口的 `PyBlockHandle`。 `description` 自动取自声明函数的完整 docstring，经 `inspect.cleandoc` 去除缩进后写入每个实例的 IR 与编译产物；无 docstring 时为空串。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[P, None]</code> | <code>—</code> | 在组件实例化时执行的声明回调。 |

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>()</code> | <code>&#95;&#95;call&#95;&#95;</code> | 在 system 或 subsystem 作用域内实例化组件。 |

<a id="blockdefinition-__init__"></a>

#### `__init__`

```python
def __init__(fn: Callable[P, None]) -> None
```

包装 `@fr.block` 装饰的函数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[P, None]</code> | <code>—</code> | 在组件实例化时执行的声明回调。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:70`

<a id="blockdefinition-fn"></a>

#### `fn`

```python
fn = fn
```

在组件实例化时执行的声明回调。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:76`

<a id="blockdefinition-type_id"></a>

#### `type_id`

```python
type_id = fn.__name__
```

用于诊断与 IR 标识的组件类型名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:78`

<a id="blockdefinition-description"></a>

#### `description`

```python
description = inspect.cleandoc(fn.__doc__ or '')
```

去除声明缩进的组件说明，随实例写入 IR 与编译产物。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:82`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:58`

<a id="configuredblockdefinition"></a>

### `ConfiguredBlockDefinition`

```python
class ConfiguredBlockDefinition(fn: Callable[P, None], config: type[C])
```

带有显式 Pydantic 配置模型的组件定义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[P, None]</code> | <code>—</code> | 接收配置对象并声明组件的回调。 |
| <code>config</code> | <code>type[C]</code> | <code>—</code> | 回调首参数使用的 Pydantic 模型类型。 |

<a id="configuredblockdefinition-config"></a>

#### `Config`

```python
Config: type[C] = config
```

此定义使用的 Pydantic 配置模型类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:136`

<a id="configuredblockdefinition-__init__"></a>

#### `__init__`

```python
def __init__(fn: Callable[P, None], config: type[C]) -> None
```

验证配置类型并包装组件函数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[P, None]</code> | <code>—</code> | 接收配置对象并声明组件的回调。 |
| <code>config</code> | <code>type[C]</code> | <code>—</code> | 回调首参数使用的 Pydantic 模型类型。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | 回调没有参数或首参数注解与配置类型不完全一致时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:124`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:113`

<a id="configuredsystemdefinition"></a>

### `ConfiguredSystemDefinition`

```python
class ConfiguredSystemDefinition(fn: Callable[P, None], config: type[C])
```

带有显式 Pydantic 配置模型的系统定义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[P, None]</code> | <code>—</code> | 接收配置对象并声明系统的回调。 |
| <code>config</code> | <code>type[C]</code> | <code>—</code> | 回调首参数使用的 Pydantic 模型类型。 |

<a id="configuredsystemdefinition-config"></a>

#### `Config`

```python
Config: type[C] = config
```

此定义使用的 Pydantic 配置模型类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:256`

<a id="configuredsystemdefinition-__init__"></a>

#### `__init__`

```python
def __init__(fn: Callable[P, None], config: type[C]) -> None
```

验证配置类型并包装系统函数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[P, None]</code> | <code>—</code> | 接收配置对象并声明系统的回调。 |
| <code>config</code> | <code>type[C]</code> | <code>—</code> | 回调首参数使用的 Pydantic 模型类型。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | 回调没有参数或首参数注解与配置类型不完全一致时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:244`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:233`

<a id="systemdefinition"></a>

### `SystemDefinition`

```python
class SystemDefinition(fn: Callable[P, None])
```

装饰后的系统定义。

`description` 自动取自声明函数的完整 docstring，经 `inspect.cleandoc` 去除缩进后写入根系统或嵌套子系统的 IR 与编译产物；无 docstring 时为空串。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[P, None]</code> | <code>—</code> | 声明系统根端口和子组件的回调。 |

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>()</code> | <code>&#95;&#95;call&#95;&#95;</code> | 在父 system 或 subsystem 中创建嵌套子系统。 |

<a id="systemdefinition-__init__"></a>

#### `__init__`

```python
def __init__(fn: Callable[P, None]) -> None
```

包装 `@fr.system` 装饰的函数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[P, None]</code> | <code>—</code> | 声明系统根端口和子组件的回调。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:149`

<a id="systemdefinition-fn"></a>

#### `fn`

```python
fn = fn
```

构建系统 IR 或子系统实例时执行的声明回调。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:155`

<a id="systemdefinition-description"></a>

#### `description`

```python
description = inspect.cleandoc(fn.__doc__ or '')
```

去除声明缩进的组件说明，随实例写入 IR 与编译产物。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:159`

<a id="systemdefinition-build"></a>

#### `build`

```python
def build(instance_name: str, /, *args: P.args, **kwargs: P.kwargs) -> PyIrBuilder
```

创建新的顶层系统 IR builder。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>instance_name</code> | <code>str</code> | <code>—</code> | 系统实例名，形成完整变量路径的根。 |
| <code>args</code> | <code>P.args</code> | <code>()</code> | 传给声明回调的位置参数。 |
| <code>kwargs</code> | <code>P.kwargs</code> | <code>{}</code> | 传给声明回调的关键字参数。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>PyIrBuilder</code> | 已封口的 Rust <code>PyIrBuilder</code>，可交给 <code>compiler.prepare()</code>。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>RuntimeError</code> | 调用时已有活动建模作用域。 |
| <code>ValueError</code> | 根实例名非法，或被捕获的子构造失败使根模型无法封口。 |

> [!NOTE]
>
> 声明回调抛出的异常原样传播，建模作用域仍会释放。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:164`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:139`

<a id="block"></a>

### `block`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>block(fn: Callable[P, None], /)</code> | <code>BlockDefinition[P]</code> |
| <code>block(*, config: type[C])</code> | <code>Callable[[Callable[P, None]], ConfiguredBlockDefinition[P, C]]</code> |

把函数装饰为 FlyRuler Block 定义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[P, None]</code> | <code>—</code> | 直接传入时作为 Block 声明回调；使用 <code>config=</code> 时留空。 |
| <code>config</code> | <code>type[C]</code> | <code>—</code> | 可选的 Pydantic 配置类型，回调首参数必须精确标注为该类型。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>BlockDefinition[P] \| Callable[[Callable[P, None]], ConfiguredBlockDefinition[P, C]]</code> | 未配置时返回 <code>BlockDefinition</code>；配置时返回接收声明回调的装饰器。 |

**异常**

| 类型                   | 说明                                               |
| ---------------------- | -------------------------------------------------- |
| <code>TypeError</code> | 未提供回调或配置，或配置回调签名不符合约定时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:269`

<a id="system"></a>

### `system`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>system(fn: Callable[P, None], /)</code> | <code>SystemDefinition[P]</code> |
| <code>system(*, config: type[C])</code> | <code>Callable[[Callable[P, None]], ConfiguredSystemDefinition[P, C]]</code> |

把函数装饰为 FlyRuler 系统定义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[P, None]</code> | <code>—</code> | 直接传入时作为 System 声明回调；使用 <code>config=</code> 时留空。 |
| <code>config</code> | <code>type[C]</code> | <code>—</code> | 可选的 Pydantic 配置类型，回调首参数必须精确标注为该类型。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>SystemDefinition[P] \| Callable[[Callable[P, None]], ConfiguredSystemDefinition[P, C]]</code> | 未配置时返回 <code>SystemDefinition</code>；配置时返回接收声明回调的装饰器。 |

**异常**

| 类型                   | 说明                                               |
| ---------------------- | -------------------------------------------------- |
| <code>TypeError</code> | 未提供回调或配置，或配置回调签名不符合约定时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:301`

<a id="time"></a>

### `time`

```python
def time() -> PySignal
```

取得当前求值时刻，积分阶段使用该阶段的绝对时间。

**返回**

| 类型                  | 说明                                       |
| --------------------- | ------------------------------------------ |
| <code>PySignal</code> | 以秒为单位的标量信号，不占用外部输入布局。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:434`

<a id="input"></a>

### `input`

```python
def input(name: str, dim: Dimension, *, dtype: DType = 'Float', unit: str = '', description: str = '') -> PySignal
```

声明输入端口，作用域决定它是系统根输入还是组件输入。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 端口名称。 |
| <code>dim</code> | <code>Dimension</code> | <code>—</code> | 端口维度，单 int 或 int 的 list/tuple。 |
| <code>dtype</code> | <code>DType</code> | <code>'Float'</code> | 数据类型，默认 <code>"Float"</code>。 |
| <code>unit</code> | <code>str</code> | <code>''</code> | 单位文本，默认空字符串。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 说明文本，默认空字符串。 |

**返回**

| 类型                  | 说明                               |
| --------------------- | ---------------------------------- |
| <code>PySignal</code> | 可作为下接线源或表达式的输入信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:49`

<a id="jacobian"></a>

### `jacobian`

```python
def jacobian(*, output: PySignal, wrt: PySignal, name: str | None = None) -> PySignal
```

声明系统级 Jacobian，仅可在 `@fr.system` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>output</code> | <code>PySignal</code> | <code>—</code> | 求导的输出信号。 |
| <code>wrt</code> | <code>PySignal</code> | <code>—</code> | 输出依赖链上的物理信号，作为独立求导变量。 |
| <code>name</code> | <code>str \| None</code> | <code>None</code> | 可选的 Jacobian 名称，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明                     |
| --------------------- | ------------------------ |
| <code>PySignal</code> | 表示该 Jacobian 的信号。 |

> [!NOTE]
>
> 查询延迟到完整 SystemIR 可用时求值。Euclidean 信号使用存储坐标，SO3 信号使用与 RKMK 积分器一致的右平凡化切空间约定。output 与 wrt 必须有公开物理路径，不能直接传入切片或其他临时表达式。wrt 可以是输入、状态、参数，或被输出实际消费的物理输出及其直接导出。旁路拼接、切片或重复计算得到的导出量，即使数值相同，也不自动成为求导节点；不在依赖链上时编译器报 jacobian_no_dependency。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:292`

<a id="state"></a>

### `state`

```python
def state(name: str, dim: Dimension, *, default: DeclValue | None = None, dtype: DType = 'Float', unit: str = '', description: str = '', manifold: ManifoldType = 'Euclidean') -> PySignal
```

声明连续状态端口，仅可在 `@fr.block` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 状态名称，在同一块内唯一。 |
| <code>dim</code> | <code>Dimension</code> | <code>—</code> | 状态维度，单 int 或 int 的 list/tuple。 |
| <code>default</code> | <code>DeclValue \| None</code> | <code>None</code> | 可选数值常量初值，形状必须与 <code>dim</code> 对应。 |
| <code>dtype</code> | <code>DType</code> | <code>'Float'</code> | 数据类型，默认 <code>"Float"</code>。 |
| <code>unit</code> | <code>str</code> | <code>''</code> | 单位文本，默认空字符串。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 说明文本，默认空字符串。 |
| <code>manifold</code> | <code>ManifoldType</code> | <code>'Euclidean'</code> | 状态流形，默认 <code>"Euclidean"</code>。 |

**返回**

| 类型                  | 说明                                                 |
| --------------------- | ---------------------------------------------------- |
| <code>PySignal</code> | 作为 <code>fr.dynamics</code> 键与表达式的状态信号。 |

> [!NOTE]
>
> 矩阵状态不提供 sparse 声明或返回信号的稀疏结构设置接口。default 只定义初值，其中的零不定义结构零；载荷托管不改变此语义。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:74`

<a id="dstate"></a>

### `dstate`

```python
def dstate(name: str, dim: Dimension, *, default: DeclValue | None = None, dtype: DType = 'Float', unit: str = '', description: str = '') -> PySignal
```

声明离散状态端口，仅可在 `@fr.block` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 状态名称，在同一块内唯一。 |
| <code>dim</code> | <code>Dimension</code> | <code>—</code> | 状态维度，单 int 或 int 的 list/tuple。 |
| <code>default</code> | <code>DeclValue \| None</code> | <code>None</code> | 可选数值常量初值，形状必须与 <code>dim</code> 对应。 |
| <code>dtype</code> | <code>DType</code> | <code>'Float'</code> | 数据类型，默认 <code>"Float"</code>。 |
| <code>unit</code> | <code>str</code> | <code>''</code> | 单位文本，默认空字符串。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 说明文本，默认空字符串。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>PySignal</code> | 作为 <code>fr.next_step</code> 键与表达式的离散状态信号。 |

> [!NOTE]
>
> 矩阵状态不提供 sparse 声明或返回信号的稀疏结构设置接口。default 只定义初值，其中的零不定义结构零；载荷托管不改变此语义。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:125`

<a id="param"></a>

### `param`

```python
def param(name: str, dim: Dimension | None = None, *, default: DeclValue | None = None, dtype: DType = 'Float', unit: str = '', description: str = '') -> PySignal
```

声明参数端口，仅可在 `@fr.block` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 参数名称，在同一块内唯一。 |
| <code>dim</code> | <code>Dimension \| None</code> | <code>None</code> | 参数维度；省略时从 <code>default</code> 推断，默认 <code>None</code>。 |
| <code>default</code> | <code>DeclValue \| None</code> | <code>None</code> | 数值默认值；与 <code>dim</code> 至少提供一个，显式维度必须匹配其形状。 |
| <code>dtype</code> | <code>DType</code> | <code>'Float'</code> | 数据类型，默认 <code>"Float"</code>。 |
| <code>unit</code> | <code>str</code> | <code>''</code> | 单位文本，默认空字符串。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 说明文本，默认空字符串。 |

**返回**

| 类型                  | 说明               |
| --------------------- | ------------------ |
| <code>PySignal</code> | 引用该参数的信号。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | 缺少维度与默认值，或默认值不是规则的标量/向量/矩阵数值。 |
| <code>ValueError</code> | 默认值形状与显式 <code>dim</code> 不匹配。 |

> [!NOTE]
>
> 矩阵参数不提供 sparse 声明或返回信号的稀疏结构设置接口。default 只定义默认数值，其中的零不定义结构零；载荷托管不改变此语义。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:173`

<a id="output"></a>

### `output`

```python
def output(name: str, value: DeclValue, *, dim: Dimension | None = None, dtype: DType | None = None, unit: str = '', description: str = '') -> PySignal
```

声明组件输出值，直接写入当前块的 builder。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 输出名称。 |
| <code>value</code> | <code>DeclValue</code> | <code>—</code> | 输出表达式或字面量。 |
| <code>dim</code> | <code>Dimension \| None</code> | <code>None</code> | 输出维度；省略时从 <code>value</code> 推断，默认 <code>None</code>。 |
| <code>dtype</code> | <code>DType \| None</code> | <code>None</code> | 数据类型；省略时从 <code>value</code> 推断，默认 <code>None</code>。 |
| <code>unit</code> | <code>str</code> | <code>''</code> | 单位文本，默认空字符串。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 说明文本，默认空字符串。 |

**返回**

| 类型                  | 说明                        |
| --------------------- | --------------------------- |
| <code>PySignal</code> | 写入 builder 后的输出信号。 |

```python
fr.output("y", u)
fr.output("z", x + u, dim=(1,))
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:231`

<a id="effects"></a>

### `effects`

```python
def effects(**items: DeclValue) -> None
```

声明按仿真步求值并记录的表达式，块内与系统内均可使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>items</code> | <code>DeclValue</code> | <code>{}</code> | 关键字参数，名称到表达式值的映射。 |

> [!NOTE]
>
> 块内声明的路径为 `<block>::<name>`，系统内为 `<system>::<name>`；系统 effect 会降为 synthetic Effect Block 参与调度。

```python
fr.effects(energy=0.5 * m * v**2, speed=v)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:274`

<a id="dynamics"></a>

### `dynamics`

```python
def dynamics(items: Mapping[PySignal, DeclValue]) -> None
```

声明连续动力学映射，仅可在 `@fr.block` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>items</code> | <code>Mapping[PySignal, DeclValue]</code> | <code>—</code> | <code>{状态信号: 右侧表达式}</code> 映射，键必须是 <code>fr.state</code> 的返回值。 |

```python
fr.dynamics({x: -k * x, v: a})
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:314`

<a id="next_step"></a>

### `next_step`

```python
def next_step(items: Mapping[PySignal, DeclValue], *, sample_at: Literal['start', 'end'] = 'end') -> None
```

声明离散状态更新映射，仅可在 `@fr.block` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>items</code> | <code>Mapping[PySignal, DeclValue]</code> | <code>—</code> | <code>{离散状态信号: 下一时刻取值}</code> 映射，键必须是 <code>fr.dstate</code> 的返回值。 |
| <code>sample_at</code> | <code>Literal['start', 'end']</code> | <code>'end'</code> | 候选在步初或步末求值，默认步末。均读旧离散状态，积分后同时提交。 不改变 continuous_fn 的即时求值或 discrete_fn 的端点、提交前输出。 |

```python
fr.next_step({counter: counter + 1})  # 默认步末采样
fr.next_step({history: acceleration}, sample_at="start")
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:328`

<a id="constrain"></a>

### `constrain`

```python
def constrain(items: Mapping[PySignal, DeclValue]) -> None
```

声明状态约束映射，仅可在 `@fr.block` 函数体内使用。

约束在积分后应用，把状态值替换为约束表达式的结果。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>items</code> | <code>Mapping[PySignal, DeclValue]</code> | <code>—</code> | <code>{状态信号: 约束表达式}</code> 映射，键必须是 <code>fr.state</code> 的返回值。 |

```python
fr.constrain({q: q / fr.math.norm(q)})
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:350`

<a id="export"></a>

### `export`

```python
def export(**items: DeclValue) -> None
```

声明系统输出端口，仅可在 `@fr.system` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>items</code> | <code>DeclValue</code> | <code>{}</code> | 关键字参数，输出名称到输出表达式的映射。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>RuntimeError</code> | 不在 <code>@fr.system</code> 作用域内调用时抛出。 |

> [!NOTE]
>
> 返回 `None`，系统函数体不需要 `return` 输出字典。

```python
@fr.system
def MySystem():
    u = fr.input("u", (1,))
    plant = MyBlock(name="plant")
    fr.connect(u, plant.u)
    fr.export(y=plant.y)
    fr.export(err=ref - plant.y)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:371`

<a id="connect"></a>

### `connect`

```python
def connect(src: PySignal, dst: PySignal) -> None
```

把源信号连接到目标端口，仅可在系统作用域内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>src</code> | <code>PySignal</code> | <code>—</code> | 源信号，可以是系统输入、组件输出或表达式。 |
| <code>dst</code> | <code>PySignal</code> | <code>—</code> | 目标端口，必须是组件输入端口。 |

> [!NOTE]
>
> 也可以使用 `>>` 操作符，例如 `u >> plant.u`。

```python
fr.connect(u, plant.u)
fr.connect(plant1.y, plant2.u)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:415`

<a id="math"></a>

### `math`

```python
math = _MathNamespace()
```

`fr.math` 暴露的数学运算命名空间单例。

<a id="math-vector"></a>

#### `vector`

```python
def vector(data: _ArrayConstructorInput) -> PySignal
```

把 Python 一维数组转换为后端向量信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>_ArrayConstructorInput</code> | <code>—</code> | 一维数组或符号信号序列。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

> [!NOTE]
>
> 数值数组保存为统一资产快照，按当前 PayloadPolicy 选择内联或外置；符号序列保留依赖，作用域外创建的常量可在之后的模型中使用。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:55`

<a id="math-matrix"></a>

#### `matrix`

```python
def matrix(data: _ArrayConstructorInput, *, sparse: bool = False) -> PySignal
```

把 Python 二维数组转换为后端矩阵信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>_ArrayConstructorInput</code> | <code>—</code> | 二维数组或按行组织的符号信号序列。 |
| <code>sparse</code> | <code>bool</code> | <code>False</code> | 为静态数值矩阵提取严格非零结构，默认 False。 |

**返回**

| 类型                  | 说明                             |
| --------------------- | -------------------------------- |
| <code>PySignal</code> | 计算结果信号，保留二维矩阵形状。 |

> [!NOTE]
>
> 构建作用域内的有限实数常量统一登记为资源，大数组自动外置；sparse 只选择完整或紧凑存储，不按阈值删项。声明保留当前数值快照，之后修改原数组不会改变已声明矩阵。含 PySignal 的符号矩阵即使传入 sparse=True，也只构造普通表达式，不启用结构稀疏存储；符号矩阵应省略此标记。普通 Bool 矩阵保留原表达式和类型，不根据参数默认值判零。作用域外的 matrix(data) 仍可创建表达式常量，数值数组同样参与载荷托管。稀疏常量的资源登记要求在模型构建作用域内进行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:70`

<a id="math-scalar"></a>

#### `scalar`

```python
def scalar(value: float) -> PySignal
```

把 Python 浮点数转换为后端标量信号。

**参数**

| 名称               | 类型               | 默认值         | 说明       |
| ------------------ | ------------------ | -------------- | ---------- |
| <code>value</code> | <code>float</code> | <code>—</code> | 标量数值。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:92`

<a id="math-zeros"></a>

#### `zeros`

```python
def zeros(shape: Dimension) -> PySignal
```

创建指定形状的全零张量信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>Dimension</code> | <code>—</code> | 张量形状，单 int 或 int 的 list/tuple。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:103`

<a id="math-zeros_like"></a>

#### `zeros_like`

```python
def zeros_like(x: _MathOperand) -> PySignal
```

创建与输入同形状的全零张量信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:115`

<a id="math-ones"></a>

#### `ones`

```python
def ones(shape: Dimension) -> PySignal
```

创建指定形状的全一张量信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>Dimension</code> | <code>—</code> | 张量形状，单 int 或 int 的 list/tuple。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:126`

<a id="math-ones_like"></a>

#### `ones_like`

```python
def ones_like(x: _MathOperand) -> PySignal
```

创建与输入同形状的全一张量信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:138`

<a id="math-eye"></a>

#### `eye`

```python
def eye(n: int) -> PySignal
```

创建 n×n 单位矩阵信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>n</code> | <code>int</code> | <code>—</code> | 矩阵阶数，必须为正整数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:149`

<a id="math-reshape"></a>

#### `reshape`

```python
def reshape(x: _MathOperand, shape: Dimension) -> PySignal
```

把输入重塑为指定形状。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>shape</code> | <code>Dimension</code> | <code>—</code> | 目标形状，单 int 或 int 的 list/tuple。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:162`

<a id="math-concatenate"></a>

#### `concatenate`

```python
def concatenate(arrays: list[_MathOperand], axis: int = 0) -> PySignal
```

沿已有轴连接一组数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>arrays</code> | <code>list[_MathOperand]</code> | <code>—</code> | 待连接的数组序列。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 连接轴，默认 0。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:175`

<a id="math-stack"></a>

#### `stack`

```python
def stack(arrays: list[_MathOperand], axis: int = 0) -> PySignal
```

沿新轴堆叠一组数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>arrays</code> | <code>list[_MathOperand]</code> | <code>—</code> | 待堆叠的数组序列。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 新轴位置，默认 0。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:187`

<a id="math-flatten"></a>

#### `flatten`

```python
def flatten(x: _MathOperand) -> PySignal
```

把输入展平为一维数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:199`

<a id="math-split"></a>

#### `split`

```python
def split(x: _MathOperand, indices_or_sections: int | list[int], axis: int = 0) -> tuple[PySignal, ...]
```

沿静态边界把向量或矩阵拆成多个信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 待拆分的向量或矩阵操作数。 |
| <code>indices_or_sections</code> | <code>int \| list[int]</code> | <code>—</code> | 分片数或分界索引列表。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 拆分轴，默认 0。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[PySignal, ...]</code> | tuple[PySignal, ...]: 拆分得到的信号元组。 |

**异常**

| 类型                    | 说明                                               |
| ----------------------- | -------------------------------------------------- |
| <code>ValueError</code> | 存储秩不是一维或二维、分片无法整除或轴越界时抛出。 |
| <code>TypeError</code>  | 轴、分片数或分界索引类型不合法时抛出。             |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:210`

<a id="math-squeeze"></a>

#### `squeeze`

```python
def squeeze(x: _MathOperand, axis: int | None = None) -> PySignal
```

删除长度为 1 的维度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 要删除的轴；省略时删除所有长度为 1 的轴，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:286`

<a id="math-unsqueeze"></a>

#### `unsqueeze`

```python
def unsqueeze(x: _MathOperand, axis: int) -> PySignal
```

在指定位置插入一个长度为 1 的维度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int</code> | <code>—</code> | 插入位置。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:298`

<a id="math-expand_dims"></a>

#### `expand_dims`

```python
def expand_dims(x: _MathOperand, axis: int) -> PySignal
```

在指定位置扩展一个维度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int</code> | <code>—</code> | 扩展位置。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:310`

<a id="math-sin"></a>

#### `sin`

```python
def sin(x: _MathOperand) -> PySignal
```

计算逐元素正弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:324`

<a id="math-cos"></a>

#### `cos`

```python
def cos(x: _MathOperand) -> PySignal
```

计算逐元素余弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:335`

<a id="math-tan"></a>

#### `tan`

```python
def tan(x: _MathOperand) -> PySignal
```

计算逐元素正切。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:346`

<a id="math-asin"></a>

#### `asin`

```python
def asin(x: _MathOperand) -> PySignal
```

计算逐元素反正弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:357`

<a id="math-acos"></a>

#### `acos`

```python
def acos(x: _MathOperand) -> PySignal
```

计算逐元素反余弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:368`

<a id="math-atan"></a>

#### `atan`

```python
def atan(x: _MathOperand) -> PySignal
```

计算逐元素反正切。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:379`

<a id="math-atan2"></a>

#### `atan2`

```python
def atan2(x: _MathOperand, y: _MathOperand) -> PySignal
```

计算逐元素两参数反正切 `atan2(x, y)`。

首参是纵坐标、次参是横坐标，与标准 atan2 的参数顺序一致。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:390`

<a id="math-sinh"></a>

#### `sinh`

```python
def sinh(x: _MathOperand) -> PySignal
```

计算逐元素双曲正弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:406`

<a id="math-cosh"></a>

#### `cosh`

```python
def cosh(x: _MathOperand) -> PySignal
```

计算逐元素双曲余弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:417`

<a id="math-tanh"></a>

#### `tanh`

```python
def tanh(x: _MathOperand) -> PySignal
```

计算逐元素双曲正切。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:428`

<a id="math-asinh"></a>

#### `asinh`

```python
def asinh(x: _MathOperand) -> PySignal
```

计算逐元素反双曲正弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:439`

<a id="math-acosh"></a>

#### `acosh`

```python
def acosh(x: _MathOperand) -> PySignal
```

计算逐元素反双曲余弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:450`

<a id="math-atanh"></a>

#### `atanh`

```python
def atanh(x: _MathOperand) -> PySignal
```

计算逐元素反双曲正切。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:461`

<a id="math-exp"></a>

#### `exp`

```python
def exp(x: _MathOperand) -> PySignal
```

计算逐元素自然指数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:474`

<a id="math-log"></a>

#### `log`

```python
def log(x: _MathOperand) -> PySignal
```

计算逐元素自然对数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:485`

<a id="math-log10"></a>

#### `log10`

```python
def log10(x: _MathOperand) -> PySignal
```

计算逐元素常用对数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:496`

<a id="math-sqrt"></a>

#### `sqrt`

```python
def sqrt(x: _MathOperand) -> PySignal
```

计算逐元素平方根。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:507`

<a id="math-smooth_abs"></a>

#### `smooth_abs`

```python
def smooth_abs(x: _MathOperand, *, epsilon: float) -> PySignal
```

计算光滑近似的绝对值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>epsilon</code> | <code>float</code> | <code>—</code> | 正则化尺度，必须为正的有限数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:518`

<a id="math-smooth_norm"></a>

#### `smooth_norm`

```python
def smooth_norm(x: _MathOperand, *, epsilon: float) -> PySignal
```

计算光滑近似的欧几里得范数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>epsilon</code> | <code>float</code> | <code>—</code> | 正则化尺度，必须为正的有限数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:530`

<a id="math-smooth_positive"></a>

#### `smooth_positive`

```python
def smooth_positive(x: _MathOperand, *, epsilon: float) -> PySignal
```

计算光滑近似的 `max(x, 0)`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>epsilon</code> | <code>float</code> | <code>—</code> | 正则化尺度，必须为正的有限数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:542`

<a id="math-smooth_clip"></a>

#### `smooth_clip`

```python
def smooth_clip(x: _MathOperand, lower: _MathOperand, upper: _MathOperand, *, epsilon: float) -> PySignal
```

计算光滑近似的区间截断。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>lower</code> | <code>_MathOperand</code> | <code>—</code> | 下界。 |
| <code>upper</code> | <code>_MathOperand</code> | <code>—</code> | 上界。 |
| <code>epsilon</code> | <code>float</code> | <code>—</code> | 正则化尺度，必须为正的有限数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:554`

<a id="math-regularized_divide"></a>

#### `regularized_divide`

```python
def regularized_divide(numerator: _MathOperand, denominator: _MathOperand, *, epsilon: float) -> PySignal
```

在分母接近零时使用正则化除法。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>numerator</code> | <code>_MathOperand</code> | <code>—</code> | 分子。 |
| <code>denominator</code> | <code>_MathOperand</code> | <code>—</code> | 分母。 |
| <code>epsilon</code> | <code>float</code> | <code>—</code> | 正则化尺度，必须为正的有限数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:577`

<a id="math-smooth_sqrt"></a>

#### `smooth_sqrt`

```python
def smooth_sqrt(x: _MathOperand, *, epsilon: float) -> PySignal
```

计算被开方数经光滑正化后的平方根。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>epsilon</code> | <code>float</code> | <code>—</code> | 正则化尺度，必须为正的有限数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:601`

<a id="math-power"></a>

#### `power`

```python
def power(x: _MathOperand, y: _MathOperand) -> PySignal
```

计算逐元素幂。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:613`

<a id="math-abs"></a>

#### `abs`

```python
def abs(x: _MathOperand) -> PySignal
```

计算逐元素绝对值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:627`

<a id="math-sign"></a>

#### `sign`

```python
def sign(x: _MathOperand) -> PySignal
```

计算逐元素符号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:638`

<a id="math-ceil"></a>

#### `ceil`

```python
def ceil(x: _MathOperand) -> PySignal
```

计算逐元素向上取整。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:649`

<a id="math-floor"></a>

#### `floor`

```python
def floor(x: _MathOperand) -> PySignal
```

计算逐元素向下取整。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:660`

<a id="math-round"></a>

#### `round`

```python
def round(x: _MathOperand) -> PySignal
```

计算逐元素最近整数舍入，半整数取偶数；CasADi 不支持。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:671`

<a id="math-max"></a>

#### `max`

```python
def max(x: _MathOperand, y: _MathOperand) -> PySignal
```

计算逐元素较大值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:684`

<a id="math-min"></a>

#### `min`

```python
def min(x: _MathOperand, y: _MathOperand) -> PySignal
```

计算逐元素较小值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:696`

<a id="math-clip"></a>

#### `clip`

```python
def clip(x: _MathOperand, lower: _MathOperand, upper: _MathOperand) -> PySignal
```

把逐元素取值截断到 `[lower, upper]`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>lower</code> | <code>_MathOperand</code> | <code>—</code> | 下界。 |
| <code>upper</code> | <code>_MathOperand</code> | <code>—</code> | 上界。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:708`

<a id="math-matmul"></a>

#### `matmul`

```python
def matmul(a: _MathOperand, b: _MathOperand) -> PySignal
```

计算矩阵乘法。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>a</code> | <code>_MathOperand</code> | <code>—</code> | 左操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>b</code> | <code>_MathOperand</code> | <code>—</code> | 右操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:725`

<a id="math-transpose"></a>

#### `transpose`

```python
def transpose(x: _MathOperand) -> PySignal
```

计算矩阵转置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:737`

<a id="math-dot"></a>

#### `dot`

```python
def dot(a: _MathOperand, b: _MathOperand) -> PySignal
```

计算向量点积。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>a</code> | <code>_MathOperand</code> | <code>—</code> | 左操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>b</code> | <code>_MathOperand</code> | <code>—</code> | 右操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:748`

<a id="math-cross"></a>

#### `cross`

```python
def cross(a: _MathOperand, b: _MathOperand) -> PySignal
```

计算三维向量叉积。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>a</code> | <code>_MathOperand</code> | <code>—</code> | 左操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>b</code> | <code>_MathOperand</code> | <code>—</code> | 右操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:760`

<a id="math-hadamard"></a>

#### `hadamard`

```python
def hadamard(a: _MathOperand, b: _MathOperand) -> PySignal
```

计算逐元素乘积。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>a</code> | <code>_MathOperand</code> | <code>—</code> | 左操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>b</code> | <code>_MathOperand</code> | <code>—</code> | 右操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:772`

<a id="math-norm"></a>

#### `norm`

```python
def norm(x: _MathOperand, ord: float = 2) -> PySignal
```

计算向量范数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>ord</code> | <code>float</code> | <code>2</code> | 范数阶数，默认 2。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:784`

<a id="math-det"></a>

#### `det`

```python
def det(x: _MathOperand) -> PySignal
```

计算矩阵行列式。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:801`

<a id="math-inv"></a>

#### `inv`

```python
def inv(x: _MathOperand) -> PySignal
```

计算矩阵逆。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:812`

<a id="math-solve"></a>

#### `solve`

```python
def solve(a: _MathOperand, b: _MathOperand) -> PySignal
```

求解线性方程组 `a @ x = b`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>a</code> | <code>_MathOperand</code> | <code>—</code> | 左操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>b</code> | <code>_MathOperand</code> | <code>—</code> | 右操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:823`

<a id="math-where"></a>

#### `where`

```python
def where(cond: _MathOperand, x: _MathOperand, y: _MathOperand) -> PySignal
```

按条件在两个操作数间逐元素选择。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cond</code> | <code>_MathOperand</code> | <code>—</code> | 条件操作数。 |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:837`

<a id="math-if_else"></a>

#### `if_else`

```python
def if_else(cond: _MathOperand, if_true: _MathOperand, if_false: _MathOperand) -> PySignal
```

按条件在真值与假值间逐元素选择。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cond</code> | <code>_MathOperand</code> | <code>—</code> | 条件操作数。 |
| <code>if_true</code> | <code>_MathOperand</code> | <code>—</code> | 条件成立时的取值。 |
| <code>if_false</code> | <code>_MathOperand</code> | <code>—</code> | 条件不成立时的取值。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:850`

<a id="math-logic_and"></a>

#### `logic_and`

```python
def logic_and(x: _MathOperand, y: _MathOperand) -> PySignal
```

计算逐元素逻辑与。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:865`

<a id="math-logic_or"></a>

#### `logic_or`

```python
def logic_or(x: _MathOperand, y: _MathOperand) -> PySignal
```

计算逐元素逻辑或。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:877`

<a id="math-logic_not"></a>

#### `logic_not`

```python
def logic_not(x: _MathOperand) -> PySignal
```

计算逐元素逻辑非。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:889`

<a id="math-greater_than"></a>

#### `greater_than`

```python
def greater_than(x: _MathOperand, y: _MathOperand) -> PySignal
```

逐元素比较 `x > y`，返回布尔信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 布尔结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:902`

<a id="math-less_than"></a>

#### `less_than`

```python
def less_than(x: _MathOperand, y: _MathOperand) -> PySignal
```

逐元素比较 `x < y`，返回布尔信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 布尔结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:914`

<a id="math-greater_equal"></a>

#### `greater_equal`

```python
def greater_equal(x: _MathOperand, y: _MathOperand) -> PySignal
```

逐元素比较 `x >= y`，返回布尔信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 布尔结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:926`

<a id="math-less_equal"></a>

#### `less_equal`

```python
def less_equal(x: _MathOperand, y: _MathOperand) -> PySignal
```

逐元素比较 `x <= y`，返回布尔信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 布尔结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:938`

<a id="math-sum"></a>

#### `sum`

```python
def sum(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求和。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:952`

<a id="math-mean"></a>

#### `mean`

```python
def mean(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求平均。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:964`

<a id="math-prod"></a>

#### `prod`

```python
def prod(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求乘积。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:976`

<a id="math-max_reduce"></a>

#### `max_reduce`

```python
def max_reduce(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求最大值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:988`

<a id="math-min_reduce"></a>

#### `min_reduce`

```python
def min_reduce(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求最小值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1000`

<a id="math-argmax"></a>

#### `argmax`

```python
def argmax(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求最大值索引。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1012`

<a id="math-argmin"></a>

#### `argmin`

```python
def argmin(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求最小值索引。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1024`

<a id="math-get_at"></a>

#### `get_at`

```python
def get_at(x: _MathOperand, indices: _MathOperand) -> PySignal
```

按索引从输入中取值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>indices</code> | <code>_MathOperand</code> | <code>—</code> | 索引操作数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1038`

<a id="math-update_at"></a>

#### `update_at`

```python
def update_at(x: _MathOperand, indices: _MathOperand, values: _MathOperand) -> PySignal
```

按索引把值写入输入的副本。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>indices</code> | <code>_MathOperand</code> | <code>—</code> | 索引操作数。 |
| <code>values</code> | <code>_MathOperand</code> | <code>—</code> | 待写入的值。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1050`

<a id="math-add_at"></a>

#### `add_at`

```python
def add_at(x: _MathOperand, indices: _MathOperand, values: _MathOperand) -> PySignal
```

按索引把值累加到输入的副本。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>indices</code> | <code>_MathOperand</code> | <code>—</code> | 索引操作数。 |
| <code>values</code> | <code>_MathOperand</code> | <code>—</code> | 待累加的值。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1065`

<a id="math-polyval"></a>

#### `polyval`

```python
def polyval(coeffs: _MathOperand, x: _MathOperand) -> PySignal
```

按系数序列计算多项式取值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>coeffs</code> | <code>_MathOperand</code> | <code>—</code> | 多项式系数，按最高次到常数项排列。 |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1082`

<a id="math-stop_gradient"></a>

#### `stop_gradient`

```python
def stop_gradient(x: _MathOperand) -> PySignal
```

保留输入数值，阻断经过该节点的自动微分；CasADi 不支持。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1094`

<a id="math-ste"></a>

#### `ste`

```python
def ste(forward_value: _MathOperand, backward_value: _MathOperand) -> PySignal
```

构造前向取真值、反向取梯度的直通估计。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>forward_value</code> | <code>_MathOperand</code> | <code>—</code> | 前向取值。 |
| <code>backward_value</code> | <code>_MathOperand</code> | <code>—</code> | 反向梯度取值。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1105`

<a id="math-call"></a>

#### `call`

```python
def call(definition: OperatorDefinition, *inputs: _MathOperand, **attributes: object) -> PySignal
```

声明显式注册的用户纯函数算子调用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>definition</code> | <code>OperatorDefinition</code> | <code>—</code> | 稳定且已注册的数学定义。 |
| <code>inputs</code> | <code>_MathOperand</code> | <code>()</code> | 按定义顺序连接的可求导 Tensor 输入。 |
| <code>attributes</code> | <code>object</code> | <code>{}</code> | 经 schema 校验的静态属性；不参与求导。 |

**返回**

| 类型                  | 说明                                 |
| --------------------- | ------------------------------------ |
| <code>PySignal</code> | 单个输出信号，形状和类型由定义决定。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 提供者缺失、属性非法或输入元数据不匹配。 |
| <code>TypeError</code> | definition 不是 OperatorDefinition，或静态属性值不支持。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1119`

<a id="math-radians"></a>

#### `radians`

```python
def radians(x: _MathOperand) -> PySignal
```

把角度转换为弧度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1148`

<a id="math-degrees"></a>

#### `degrees`

```python
def degrees(x: _MathOperand) -> PySignal
```

把弧度转换为角度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1159`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1172`

<a id="resource"></a>

### `resource`

```python
resource = _ResourceNamespace()
```

`fr.resource` 暴露的资源声明命名空间单例。

<a id="resource-matrix_table"></a>

#### `matrix_table`

```python
def matrix_table(name: str, grid_points: Sequence[ArrayLike], values: ArrayLike, *, method: str = 'linear', sparse: bool = False) -> PyResource
```

声明返回二维矩阵的插值表，复用既有插值及导数规则。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 当前模型作用域内唯一的资源名。 |
| <code>grid_points</code> | <code>Sequence[ArrayLike]</code> | <code>—</code> | 每轴有限、严格递增的一维节点；linear 至少两点，cubic 至少四点。 |
| <code>values</code> | <code>ArrayLike</code> | <code>—</code> | 形状为 (*grid_shape, rows, columns) 的有限实数节点矩阵。 |
| <code>method</code> | <code>str</code> | <code>'linear'</code> | linear 或 cubic，默认 linear。 |
| <code>sparse</code> | <code>bool</code> | <code>False</code> | 仅删除所有节点均严格为零的位置，默认 False。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>PyResource</code> | 查询结果逻辑形状为 (rows, columns) 的资源；不自动 squeeze。 |

> [!NOTE]
>
> sparse=True 时内部只插值可能非零的系数，@ 和转置保留紧凑结构。查询/状态导数保持；表数据固定，不根据运行参数默认值判零。CasADi 所需通道顺序在查询前准备，不改变矩阵逻辑行列或原始表数据。每个网格轴对应一个标量坐标；向量或矩阵坐标在声明时拒绝，不将其第一项当作整个坐标。批量求值使用后端批处理接口。

**异常**

| 类型                    | 说明                                 |
| ----------------------- | ------------------------------------ |
| <code>ValueError</code> | 矩阵、网格或坐标形状不符合声明契约。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/resource_namespace.py:27`

<a id="resource-interpolator"></a>

#### `interpolator`

```python
def interpolator(name: str, grid_points: Sequence[ArrayLike], values: ArrayLike, *, method: str = 'linear', n_out: int | None = None, extrapolation: Literal['polynomial', 'linear'] = 'polynomial') -> PyResource
```

声明一个查找表/插值器资源。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 资源名称，必须在当前 SystemIR 范围内唯一。 |
| <code>grid_points</code> | <code>Sequence[ArrayLike]</code> | <code>—</code> | 每轴有限、严格递增的一维节点；linear 至少两点，cubic 至少四点。 |
| <code>values</code> | <code>ArrayLike</code> | <code>—</code> | 网格点对应的输出值数组，前导维度须与网格长度一致。 |
| <code>method</code> | <code>str</code> | <code>'linear'</code> | 插值方法，支持 <code>"linear"</code> 或 <code>"cubic"</code>，默认 <code>"linear"</code>。 |
| <code>n_out</code> | <code>int \| None</code> | <code>None</code> | 输出维度；省略时从 <code>values</code> 推断，默认 <code>None</code>。 |
| <code>extrapolation</code> | <code>Literal['polynomial', 'linear']</code> | <code>'polynomial'</code> | polynomial延续端胞；linear选择cubic的边界切线延拓。 |

**返回**

| 类型                    | 说明                         |
| ----------------------- | ---------------------------- |
| <code>PyResource</code> | 表示已声明插值器资源的对象。 |

> [!NOTE]
>
> 多维 `linear` 使用多线性插值。内部节点选择右侧胞，表外沿端胞外推。CasADi 与 JAX 保留胞内的混合导数；同一轴的二阶导数在胞内为零，跨轴混合导数可以非零。节点处的 AD 对应所选胞，不表示跨节点光滑。Native 生成代码沿用 CasADi 的表值与导数图，NumPy 只提供数值求值。
>
> 每个网格轴传一个标量坐标，不把向量的第一项当作整个坐标。多轴查询写 table(q[0], q[1])；批量求值使用后端批处理接口。
>
> CasADi 一维 linear 直接求原节点多输出表；多维仍显式组合各轴权重。这些编译准备不增加用户选项，也不冻结非线性查询表达式的高阶导数。
>
> `cubic` 是固定表的多维张量积 not-a-knot 三次样条，域内 C²。声明时按轴准备紧凑系数，各后端对同一表达式求导；查询坐标不裁切，默认表外延续首末多项式片。extrapolation="linear"保留域内原样条，每个表外轴沿端点一阶切线延拓，多轴外推保留张量积混合项，跨边界C¹。三阶导数不保证跨 knot 连续。 `values.shape = (*grid_shape, *output_shape)`，尾部输出轴按原顺序展平为 `n_out` 个通道。求导对象仅为查询坐标。

**异常**

| 类型                    | 说明                                       |
| ----------------------- | ------------------------------------------ |
| <code>ValueError</code> | 方法不受支持、网格或取值形状不合法时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/resource_namespace.py:62`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/resource_namespace.py:132`
