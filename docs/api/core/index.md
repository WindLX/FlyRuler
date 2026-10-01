# fly_ruler_core

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler Core：飞行器建模与仿真的 Rust 内核与 Python 绑定。

Signal-first 公共 API：`@fr.block` / `@fr.system` 加表达式 IR，经 `PyIrBuilder` 由 `Compiler.compile()` 编译为后端模型。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`Dimension`](basic.md#dimension) | 类型别名 | [fly_ruler_core.basic](basic.md) |
| [`DType`](basic.md#dtype) | 类型别名 | [fly_ruler_core.basic](basic.md) |
| [`ManifoldType`](basic.md#manifoldtype) | 类型别名 | [fly_ruler_core.basic](basic.md) |
| [`SO3Representation`](basic.md#so3representation) | 类型别名 | [fly_ruler_core.basic](basic.md) |
| [`SO3Integrator`](basic.md#so3integrator) | 类型别名 | [fly_ruler_core.basic](basic.md) |
| [`CompilerSpec`](compiler.md#compilerspec) | 类 | [fly_ruler_core.compiler](compiler.md) |
| [`Compiler`](compiler.md#compiler) | 类 | [fly_ruler_core.compiler](compiler.md) |
| [`CompiledModel`](runtime/model.md#compiledmodel) | 类 | [fly_ruler_core.runtime.model](runtime/model.md) |
| [`Backend`](backend_spec.md#backend) | 类 | [fly_ruler_core.backend_spec](backend_spec.md) |
| [`Artifact`](artifacts.md#artifact) | 类 | [fly_ruler_core.artifacts](artifacts.md) |
| [`ArtifactFile`](artifacts.md#artifactfile) | 类 | [fly_ruler_core.artifacts](artifacts.md) |
| [`ArtifactCachePolicy`](artifacts.md#artifactcachepolicy) | 类型别名 | [fly_ruler_core.artifacts](artifacts.md) |
| [`CompilationEvent`](progress.md#compilationevent) | 类 | [fly_ruler_core.progress](progress.md) |
| [`CompilationReport`](progress.md#compilationreport) | 类 | [fly_ruler_core.progress](progress.md) |
| [`CompilationVerbosity`](progress.md#compilationverbosity) | 类型别名 | [fly_ruler_core.progress](progress.md) |
| [`JaxRuntimePolicy`](jax_runtime.md#jaxruntimepolicy) | 类 | [fly_ruler_core.jax_runtime](jax_runtime.md) |
| [`configure_jax_runtime`](jax_runtime.md#configure_jax_runtime) | 函数 | [fly_ruler_core.jax_runtime](jax_runtime.md) |
| [`backends`](backends.md) | 模块 | [fly_ruler_core.backends](backends.md) |
| [`PyIrBuilder`](#pyirbuilder) | 类 | 本页 |
| [`Signal`](#signal) | 类 | 本页 |
| [`BlockHandle`](#blockhandle) | 类 | 本页 |
| [`BlockDefinition`](api/definitions.md#blockdefinition) | 类 | [fly_ruler_core.api.definitions](api/definitions.md) |
| [`SubsystemHandle`](#subsystemhandle) | 类 | 本页 |
| [`SystemDefinition`](api/definitions.md#systemdefinition) | 类 | [fly_ruler_core.api.definitions](api/definitions.md) |
| [`block`](api/definitions.md#block) | 函数 | [fly_ruler_core.api.definitions](api/definitions.md) |
| [`system`](api/definitions.md#system) | 函数 | [fly_ruler_core.api.definitions](api/definitions.md) |
| [`input`](api/declarations.md#input) | 函数 | [fly_ruler_core.api.declarations](api/declarations.md) |
| [`jacobian`](api/declarations.md#jacobian) | 函数 | [fly_ruler_core.api.declarations](api/declarations.md) |
| [`state`](api/declarations.md#state) | 函数 | [fly_ruler_core.api.declarations](api/declarations.md) |
| [`dstate`](api/declarations.md#dstate) | 函数 | [fly_ruler_core.api.declarations](api/declarations.md) |
| [`param`](api/declarations.md#param) | 函数 | [fly_ruler_core.api.declarations](api/declarations.md) |
| [`output`](api/declarations.md#output) | 函数 | [fly_ruler_core.api.declarations](api/declarations.md) |
| [`effects`](api/declarations.md#effects) | 函数 | [fly_ruler_core.api.declarations](api/declarations.md) |
| [`dynamics`](api/declarations.md#dynamics) | 函数 | [fly_ruler_core.api.declarations](api/declarations.md) |
| [`next_step`](api/declarations.md#next_step) | 函数 | [fly_ruler_core.api.declarations](api/declarations.md) |
| [`constrain`](api/declarations.md#constrain) | 函数 | [fly_ruler_core.api.declarations](api/declarations.md) |
| [`export`](api/declarations.md#export) | 函数 | [fly_ruler_core.api.declarations](api/declarations.md) |
| [`connect`](api/declarations.md#connect) | 函数 | [fly_ruler_core.api.declarations](api/declarations.md) |
| [`math`](api/math_namespace.md#math) | 属性 | [fly_ruler_core.api.math_namespace](api/math_namespace.md) |
| [`resource`](api/resource_namespace.md#resource) | 属性 | [fly_ruler_core.api.resource_namespace](api/resource_namespace.md) |
| [`MathNamespace`](api/math_namespace.md#mathnamespace) | 类 | [fly_ruler_core.api.math_namespace](api/math_namespace.md) |
| [`ResourceNamespace`](api/resource_namespace.md#resourcenamespace) | 类 | [fly_ruler_core.api.resource_namespace](api/resource_namespace.md) |
| [`NumpyArray`](runtime/backend.md#numpyarray) | 类型别名 | [fly_ruler_core.runtime.backend](runtime/backend.md) |
| [`JaxArray`](runtime/backend.md#jaxarray) | 类型别名 | [fly_ruler_core.runtime.backend](runtime/backend.md) |
| [`CasadiArray`](runtime/backend.md#casadiarray) | 类型别名 | [fly_ruler_core.runtime.backend](runtime/backend.md) |
| [`BuildValue`](runtime/backend.md#buildvalue) | 类型别名 | [fly_ruler_core.runtime.backend](runtime/backend.md) |
| [`RuntimeInput`](runtime/backend.md#runtimeinput) | 类型别名 | [fly_ruler_core.runtime.backend](runtime/backend.md) |
| [`VariableInfo`](runtime/variable.md#variableinfo) | 类 | [fly_ruler_core.runtime.variable](runtime/variable.md) |
| [`VariableView`](runtime/variable.md#variableview) | 类 | [fly_ruler_core.runtime.variable](runtime/variable.md) |

## 定义

<a id="pyirbuilder"></a>

### `PyIrBuilder`

```python
class PyIrBuilder()
```

供 Python 声明流程逐步写入的 Rust 系统 IR 构建器。

<a id="pyirbuilder-__init__"></a>

#### `__init__`

```python
def __init__() -> None
```

创建一个空构建器，系统与块由后续方法逐步写入。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:223`

<a id="pyirbuilder-begin_system"></a>

#### `begin_system`

```python
def begin_system(name: str) -> None
```

进入顶层系统作用域并登记为当前构建器。

**参数**

| 名称              | 类型             | 默认值         | 说明     |
| ----------------- | ---------------- | -------------- | -------- |
| <code>name</code> | <code>str</code> | <code>—</code> | 系统名。 |

**异常**

| 类型                    | 说明                 |
| ----------------------- | -------------------- |
| <code>ValueError</code> | 已经在某个作用域内。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:225`

<a id="pyirbuilder-end_system"></a>

#### `end_system`

```python
def end_system() -> None
```

退出顶层系统作用域并注销当前构建器。

**异常**

| 类型                    | 说明                 |
| ----------------------- | -------------------- |
| <code>ValueError</code> | 当前不在系统作用域。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:236`

<a id="pyirbuilder-begin_subsystem"></a>

#### `begin_subsystem`

```python
def begin_subsystem(name: str) -> str
```

进入嵌套子系统作用域，后续声明写入子系统 IR。

**参数**

| 名称              | 类型             | 默认值         | 说明       |
| ----------------- | ---------------- | -------------- | ---------- |
| <code>name</code> | <code>str</code> | <code>—</code> | 子系统名。 |

**返回**

| 类型             | 说明               |
| ---------------- | ------------------ |
| <code>str</code> | 子系统的稳定路径。 |

**异常**

| 类型                    | 说明                       |
| ----------------------- | -------------------------- |
| <code>ValueError</code> | 不在系统或子系统作用域内。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:244`

<a id="pyirbuilder-end_subsystem"></a>

#### `end_subsystem`

```python
def end_subsystem() -> PySubsystemHandle
```

退出子系统作用域并把子系统 IR 挂到父 IR 上。

**返回**

| 类型                           | 说明                         |
| ------------------------------ | ---------------------------- |
| <code>PySubsystemHandle</code> | 填充了子系统公开端口的句柄。 |

**异常**

| 类型                    | 说明                   |
| ----------------------- | ---------------------- |
| <code>ValueError</code> | 当前不在子系统作用域。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:258`

<a id="pyirbuilder-begin_block"></a>

#### `begin_block`

```python
def begin_block(name: str, type_id: str) -> str
```

进入块作用域并登记块类型。

**参数**

| 名称                 | 类型             | 默认值         | 说明         |
| -------------------- | ---------------- | -------------- | ------------ |
| <code>name</code>    | <code>str</code> | <code>—</code> | 块名。       |
| <code>type_id</code> | <code>str</code> | <code>—</code> | 块类型标识。 |

**返回**

| 类型             | 说明           |
| ---------------- | -------------- |
| <code>str</code> | 块的稳定路径。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:269`

<a id="pyirbuilder-end_block"></a>

#### `end_block`

```python
def end_block() -> PyBlockHandle
```

退出块作用域，返回携带该块信号的句柄。

**返回**

| 类型                       | 说明                       |
| -------------------------- | -------------------------- |
| <code>PyBlockHandle</code> | 按端口名索引信号的块句柄。 |

**异常**

| 类型                    | 说明               |
| ----------------------- | ------------------ |
| <code>ValueError</code> | 当前不在块作用域。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:281`

<a id="pyirbuilder-finalize"></a>

#### `finalize`

```python
def finalize() -> PySystemIr
```

在作用域栈为空时返回构建完成的系统 IR。

**返回**

| 类型                    | 说明                             |
| ----------------------- | -------------------------------- |
| <code>PySystemIr</code> | 可序列化、可编译的系统 IR 句柄。 |

**异常**

| 类型                    | 说明               |
| ----------------------- | ------------------ |
| <code>ValueError</code> | 作用域栈尚未清空。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:292`

<a id="pyirbuilder-iter_blocks"></a>

#### `iter_blocks`

```python
def iter_blocks() -> list[tuple[str, str, str]]
```

按路径排序枚举已登记的块。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[tuple[str, str, str]]</code> | (块路径, 块名, 类型 ID) 三元组列表。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:314`

<a id="pyirbuilder-name"></a>

#### `name`

```python
name: str
```

当前系统名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:323`

<a id="pyirbuilder-block_count"></a>

#### `block_count`

```python
block_count: int
```

当前 IR 中的块数量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:328`

<a id="pyirbuilder-scope_kind"></a>

#### `scope_kind`

```python
scope_kind: str
```

当前作用域种类：system、subsystem 或 block。

**异常**

| 类型                    | 说明                 |
| ----------------------- | -------------------- |
| <code>ValueError</code> | 当前没有活动作用域。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:333`

<a id="pyirbuilder-scope_path"></a>

#### `scope_path`

```python
scope_path: str
```

当前作用域的稳定路径。

**异常**

| 类型                    | 说明                 |
| ----------------------- | -------------------- |
| <code>ValueError</code> | 当前没有活动作用域。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:342`

<a id="pyirbuilder-resource_paths"></a>

#### `resource_paths`

```python
resource_paths: list[str]
```

已声明资源的路径列表。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:351`

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:220`

<a id="signal"></a>

### `Signal`

```python
class Signal
```

声明期的符号信号句柄：端口信号或由算子构成的表达式。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>hash()</code> | <code>**hash**</code> | — |
| <code>布尔求值</code> | <code>**bool**</code> | 信号不能用作布尔值；调用即抛 TypeError。 |
| <code>+</code> | <code>**add**</code> | — |
| <code>+（右操作数）</code> | <code>**radd**</code> | — |
| <code>-</code> | <code>**sub**</code> | — |
| <code>-（右操作数）</code> | <code>**rsub**</code> | — |
| <code>*</code> | <code>**mul**</code> | — |
| <code>*（右操作数）</code> | <code>**rmul**</code> | — |
| <code>/</code> | <code>**truediv**</code> | — |
| <code>/（右操作数）</code> | <code>**rtruediv**</code> | — |
| <code>@</code> | <code>**matmul**</code> | — |
| <code>@（右操作数）</code> | <code>**rmatmul**</code> | — |
| <code>**</code> | <code>**pow**</code> | — |
| <code>**（右操作数）</code> | <code>**rpow**</code> | — |
| <code>取负</code> | <code>**neg**</code> | — |
| <code>[]</code> | <code>**getitem**</code> | 按整数或切片取元素，返回新的表达式信号。 |
| <code>&gt;&gt;</code> | <code>**rshift**</code> | <code>a &gt;&gt; b</code> 等价于 <code>fr.connect(a, b)</code>，返回 b 以便链式书写。 |
| <code>&gt;</code> | <code>**gt**</code> | — |
| <code>&lt;</code> | <code>**lt**</code> | — |
| <code>&gt;=</code> | <code>**ge**</code> | — |
| <code>&lt;=</code> | <code>**le**</code> | — |

<a id="signal-name"></a>

#### `name`

```python
name: str
```

信号名；表达式信号取算子名，端口信号取局部端口名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:18`

<a id="signal-path"></a>

#### `path`

```python
path: str
```

稳定路径，如 `Root.plant::mass`；表达式信号为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:23`

<a id="signal-kind"></a>

#### `kind`

```python
kind: str
```

信号种类名。

取值为 input、state、dstate、param、output、system_input、system_output、expr 或 const。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:28`

<a id="signal-dim"></a>

#### `dim`

```python
dim: list[int]
```

形状的各维长度；标量为空列表。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:37`

<a id="signal-dtype"></a>

#### `dtype`

```python
dtype: str
```

数据类型名，如 Float。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:42`

<a id="signal-unit"></a>

#### `unit`

```python
unit: str
```

单位字符串；未声明时为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:47`

<a id="signal-description"></a>

#### `description`

```python
description: str
```

端口描述；未声明时为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:52`

<a id="signal-default_value"></a>

#### `default_value`

```python
default_value: str | None
```

参数默认值的 JSON 文本；无默认值或其他信号为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:57`

<a id="signal-manifold"></a>

#### `manifold`

```python
manifold: str | None
```

流形名，如 Euclidean 或 SO3；未声明时为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:62`

<a id="signal-t"></a>

#### `T`

```python
T: PySignal
```

该信号的转置表达式信号（transpose 算子）。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:67`

<a id="signal-to_expr_dict"></a>

#### `to_expr_dict`

```python
def to_expr_dict() -> dict[str, Any]
```

把信号的表达式树导出为嵌套字典。

**返回**

| 类型                        | 说明                                 |
| --------------------------- | ------------------------------------ |
| <code>dict[str, Any]</code> | 含 kind、op、args 等键的表达式字典。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:71`

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:14`

<a id="blockhandle"></a>

### `BlockHandle`

```python
class BlockHandle
```

`end_block()` 返回的块句柄，按端口名访问该块的信号。

**运算符**

| 运算符          | 方法                     | 说明                     |
| --------------- | ------------------------ | ------------------------ |
| <code>[]</code> | <code>**getitem**</code> | 按端口名取出该块的信号。 |

<a id="blockhandle-path"></a>

#### `path`

```python
path: str
```

块的稳定路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:143`

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:139`

<a id="subsystemhandle"></a>

### `SubsystemHandle`

```python
class SubsystemHandle
```

`end_subsystem()` 返回的子系统句柄，暴露其公开输入与输出端口。

**运算符**

| 运算符          | 方法                     | 说明                           |
| --------------- | ------------------------ | ------------------------------ |
| <code>[]</code> | <code>**getitem**</code> | 按端口名取出子系统暴露的信号。 |

<a id="subsystemhandle-path"></a>

#### `path`

```python
path: str
```

子系统的稳定路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:169`

<a id="subsystemhandle-name"></a>

#### `name`

```python
name: str
```

子系统名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:174`

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:165`
