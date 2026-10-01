# fly_ruler_core.codegen.python.generator

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

把一份编译后的 Rust plan 渲染为可执行的 Python 后端模块。

本模块负责 _结构性_ 代码生成：向量解包、block phase 函数、系统调度、流形积分与公开模型入口。它不知道单个表达式算子由 NumPy、JAX 或 CasADi 怎么拼写，那是相邻 lowering 模块的职责。

调试生成代码时这条分工很关键：block 顺序或切片错位属于生成器与布局问题，`solve` 或 `stack` 表达式写错属于 lowering 问题。把边界写明，后端语法就不会渗进每个结构性模板。

## 公开成员

| 名称                                              | 类型 | 定义位置 |
| ------------------------------------------------- | ---- | -------- |
| [`ArrayT`](#arrayt)                               | 属性 | 本页     |
| [`PythonBackend`](#pythonbackend)                 | 类   | 本页     |
| [`PythonModuleGenerator`](#pythonmodulegenerator) | 类   | 本页     |

## 定义

<a id="arrayt"></a>

### `ArrayT`

```python
ArrayT = TypeVar('ArrayT')
```

生成模块的数组类型参数，随后端绑定到具体的数组类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py:51`

<a id="pythonbackend"></a>

### `PythonBackend`

```python
class PythonBackend(StrEnum)
```

一次后端产物所选用的 Python 执行方言。

<a id="pythonbackend-numpy"></a>

#### `NUMPY`

```python
NUMPY = 'numpy'
```

以 NumPy 数组为运行时的纯 Python 后端。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py:58`

<a id="pythonbackend-casadi"></a>

#### `CASADI`

```python
CASADI = 'casadi'
```

以 CasADi 符号为运行时的后端，支持自动微分。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py:60`

<a id="pythonbackend-jax"></a>

#### `JAX`

```python
JAX = 'jax'
```

以 JAX 数组为运行时的后端，支持 JIT 与自动微分。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py:62`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py:55`

<a id="pythonmodulegenerator"></a>

### `PythonModuleGenerator`

```python
class PythonModuleGenerator(backend: PythonBackend | str)
```

生成并恢复一个 NumPy、CasADi 或 JAX 的 Python 模块。

生成器用显式枚举配置，不采用子类钩子。支持的方言只有三种，穷尽分支比一棵把行为分散到多个 mixin 的继承树更容易审计。表达式树仍然交给专门的 lowering 器，因为源码表达式是整条流水线里唯一刻意基于字符串的部分；行主序展平、zeros、拼接与字面量构造这类结构性后端语法也归它所有，生成器不会把回调再注入回去。

<a id="pythonmodulegenerator-__init__"></a>

#### `__init__`

```python
def __init__(backend: PythonBackend | str) -> None
```

按所选方言配置生成器。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>backend</code> | <code>PythonBackend \| str</code> | <code>—</code> | 后端枚举成员或它的字符串值，取值 <code>numpy</code>、<code>casadi</code> 或 <code>jax</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py:75`

<a id="pythonmodulegenerator-backend"></a>

#### `backend`

```python
backend = PythonBackend(backend)
```

配置时选定的后端枚举成员。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py:82`

<a id="pythonmodulegenerator-lowering"></a>

#### `lowering`

```python
lowering: CasADiExpressionLowerer | NumPyLikeExpressionLowerer
```

与所选方言匹配的表达式降低器。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py:84`

<a id="pythonmodulegenerator-name"></a>

#### `name`

```python
name: str
```

返回后端名称。

**返回**

| 类型             | 说明                                         |
| ---------------- | -------------------------------------------- |
| <code>str</code> | 后端枚举成员的值，与模板里使用的后端名一致。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py:93`

<a id="pythonmodulegenerator-compile"></a>

#### `compile`

```python
def compile(plan: PyCompiledPlan, resource_map: ResourceMap | None = None, dt: float = 0.01, integrator: str = 'euler', so3_integrator: SO3Integrator = 'rkmk') -> GeneratedModule[ArrayT]
```

由 plan 生成一个完整的 Python 模块。

渲染与执行分开，ArtifactStore 才能在不再降低 Rust plan 的前提下恢复已持久化的后端。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>plan</code> | <code>PyCompiledPlan</code> | <code>—</code> | 已编译的 Rust plan，提供布局与调度信息。 |
| <code>resource_map</code> | <code>ResourceMap \| None</code> | <code>None</code> | 资源路径到载荷的映射，默认 <code>None</code> 表示从 plan 收集。 |
| <code>dt</code> | <code>float</code> | <code>0.01</code> | 离散步长，默认 0.01，写入生成模块的默认积分步长。 |
| <code>integrator</code> | <code>str</code> | <code>'euler'</code> | 离散积分器名称，默认 <code>"euler"</code>。 |
| <code>so3_integrator</code> | <code>SO3Integrator</code> | <code>'rkmk'</code> | SO3 流形积分方式，默认 <code>"rkmk"</code>。 |

**返回**

| 类型                                 | 说明                           |
| ------------------------------------ | ------------------------------ |
| <code>GeneratedModule[ArrayT]</code> | 含源码与各运行入口的生成模块。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py:300`

<a id="pythonmodulegenerator-restore"></a>

#### `restore`

```python
def restore(plan: PyCompiledPlan, source_code: str, resource_map: ResourceMap | None = None) -> GeneratedModule[ArrayT]
```

直接执行持久化的生成源码，不再降低 plan。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>plan</code> | <code>PyCompiledPlan</code> | <code>—</code> | 生成该源码时使用的已编译 plan。 |
| <code>source_code</code> | <code>str</code> | <code>—</code> | 之前生成的模块源码。 |
| <code>resource_map</code> | <code>ResourceMap \| None</code> | <code>None</code> | 资源路径到载荷的映射，默认 <code>None</code> 表示从 plan 收集。 |

**返回**

| 类型                                 | 说明                           |
| ------------------------------------ | ------------------------------ |
| <code>GeneratedModule[ArrayT]</code> | 含源码与各运行入口的生成模块。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>RuntimeError</code> | 生成代码未定义 <code>continuous_fn</code>，或 plan 缺少布局元数据。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py:333`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py:66`
