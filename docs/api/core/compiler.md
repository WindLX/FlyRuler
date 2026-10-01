# fly_ruler_core.compiler

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

把 SystemIR 编译为后端模型，并从 artifact 恢复后端模型。

编译分为三个持久阶段，各阶段的归属互不重叠：Rust 先把 `PyIrBuilder` 编译成 `PyCompiledPlan`，Python 再把它降级为 `GeneratedModule`。 `Compiler` 只负责这条状态机与缓存策略：它不解析清单、不计算校验和、不推断依赖路径，这些交给内部 artifact 存储并返回校验过的 Artifact；存储侧也不调用 Rust 或后端。该边界把持久化 I/O 与数值代码生成分开，让热编译能够跳过前后两个阶段。

## 公开成员

| 名称                            | 类型 | 定义位置 |
| ------------------------------- | ---- | -------- |
| [`ArrayT`](#arrayt)             | 属性 | 本页     |
| [`LoadArrayT`](#loadarrayt)     | 属性 | 本页     |
| [`CompilerSpec`](#compilerspec) | 类   | 本页     |
| [`Compiler`](#compiler)         | 类   | 本页     |

## 定义

<a id="arrayt"></a>

### `ArrayT`

```python
ArrayT = TypeVar('ArrayT')
```

编译期后端数组类型变量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:36`

<a id="loadarrayt"></a>

### `LoadArrayT`

```python
LoadArrayT = TypeVar('LoadArrayT')
```

恢复 artifact 时由后端对象推断的数组类型变量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:38`

<a id="compilerspec"></a>

### `CompilerSpec`

```python
class CompilerSpec(backend: Backend[ArrayT] = _default_backend(), integrator: str | None = None, so3_integrator: SO3Integrator = 'rkmk', dt: float = 0.01, artifact_dir: Path = Path('build/flyruler'), cache_policy: ArtifactCachePolicy = 'reuse', verbosity: CompilationVerbosity = 'quiet', color: bool = True)
```

与后端无关的 SystemIR 编译设置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>backend</code> | <code>Backend[ArrayT]</code> | <code>_default_backend()</code> | 目标后端对象，默认 <code>backends.numpy</code>。 |
| <code>integrator</code> | <code>str \| None</code> | <code>None</code> | 连续系统积分方法，默认 None 表示使用 "euler"。 |
| <code>so3_integrator</code> | <code>SO3Integrator</code> | <code>'rkmk'</code> | SO(3) 流形积分方式，默认 "rkmk"，可改 "projected"。 |
| <code>dt</code> | <code>float</code> | <code>0.01</code> | 离散化步长（秒），默认 0.01。 |
| <code>artifact_dir</code> | <code>Path</code> | <code>Path('build/flyruler')</code> | artifact 缓存根目录，默认 <code>build/flyruler</code>。 |
| <code>cache_policy</code> | <code>ArtifactCachePolicy</code> | <code>'reuse'</code> | 缓存策略，默认 "reuse"，可改 "rebuild"/"readonly"/"off"。 |
| <code>verbosity</code> | <code>CompilationVerbosity</code> | <code>'quiet'</code> | 编译报告详细程度，默认 "quiet"。 |
| <code>color</code> | <code>bool</code> | <code>True</code> | 报告是否启用彩色输出，默认 True。 |

> [!NOTE]
>
> 字段取值由 `Compiler` 在构造时校验。

<a id="compilerspec-backend"></a>

#### `backend`

```python
backend: Backend[ArrayT] = field(default_factory=_default_backend)
```

目标后端对象，默认惰性构造的 `backends.numpy`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:68`

<a id="compilerspec-integrator"></a>

#### `integrator`

```python
integrator: str | None = None
```

连续系统积分方法，默认 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:70`

<a id="compilerspec-so3_integrator"></a>

#### `so3_integrator`

```python
so3_integrator: SO3Integrator = 'rkmk'
```

SO(3) 流形积分方式，默认 "rkmk"。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:72`

<a id="compilerspec-dt"></a>

#### `dt`

```python
dt: float = 0.01
```

离散化步长（秒），默认 0.01。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:74`

<a id="compilerspec-artifact_dir"></a>

#### `artifact_dir`

```python
artifact_dir: Path = field(default_factory=lambda: Path('build/flyruler'))
```

artifact 缓存根目录，默认 `build/flyruler`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:76`

<a id="compilerspec-cache_policy"></a>

#### `cache_policy`

```python
cache_policy: ArtifactCachePolicy = 'reuse'
```

缓存策略，默认 "reuse"。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:78`

<a id="compilerspec-verbosity"></a>

#### `verbosity`

```python
verbosity: CompilationVerbosity = 'quiet'
```

编译报告详细程度，默认 "quiet"。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:80`

<a id="compilerspec-color"></a>

#### `color`

```python
color: bool = True
```

报告是否启用彩色输出，默认 True。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:82`

<a id="compilerspec-__init__"></a>

#### `__init__`

```python
def __init__(backend: Backend[ArrayT] = _default_backend(), integrator: str | None = None, so3_integrator: SO3Integrator = 'rkmk', dt: float = 0.01, artifact_dir: Path = Path('build/flyruler'), cache_policy: ArtifactCachePolicy = 'reuse', verbosity: CompilationVerbosity = 'quiet', color: bool = True) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:50`

<a id="compiler"></a>

### `Compiler`

```python
class Compiler(spec: CompilerSpec[ArrayT] | None = None)
```

把单个 Rust 构建器编译为按路径索引的运行时模型。

<a id="compiler-__init__"></a>

#### `__init__`

```python
def __init__(spec: CompilerSpec[ArrayT] | None = None)
```

创建编译器并校验配置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>spec</code> | <code>CompilerSpec[ArrayT] \| None</code> | <code>None</code> | 编译设置，默认 None 表示使用 <code>CompilerSpec()</code>。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | backend 不是 <code>Backend</code> 实例，或 color 不是 bool。 |
| <code>ValueError</code> | so3_integrator、cache_policy 或 verbosity 取值非法。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:89`

<a id="compiler-spec"></a>

#### `spec`

```python
spec: CompilerSpec[ArrayT] = spec or CompilerSpec()
```

当前编译设置。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:99`

<a id="compiler-compile"></a>

#### `compile`

```python
def compile(source: PyIrBuilder) -> CompiledModel[ArrayT]
```

编译 `source`，或恢复完全匹配的后端 artifact。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source</code> | <code>PyIrBuilder</code> | <code>—</code> | 待编译的 SystemIR 构建器。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>CompiledModel[ArrayT]</code> | 可直接求值的编译模型，其 compilation_report 记录各阶段耗时。 |

**异常**

| 类型                           | 说明                                      |
| ------------------------------ | ----------------------------------------- |
| <code>ValueError</code>        | Rust 诊断含错误，导致编译计划不可用。     |
| <code>FileNotFoundError</code> | cache_policy 为 "readonly" 且缓存未命中。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:124`

<a id="compiler-load_artifact"></a>

#### `load_artifact`

```python
def load_artifact(path: str | Path, *, backend: Backend[Any] | None = None) -> CompiledModel[Any]
```

从递归校验过的 artifact 恢复后端模型。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | artifact 清单路径。 |
| <code>backend</code> | <code>Backend[Any] \| None</code> | <code>None</code> | 用于恢复的后端对象，默认 None 表示按元数据推断。 |

**返回**

| 类型                            | 说明                                      |
| ------------------------------- | ----------------------------------------- |
| <code>CompiledModel[Any]</code> | 恢复出的编译模型，携带已打开的 artifact。 |

**异常**

| 类型                    | 说明                                           |
| ----------------------- | ---------------------------------------------- |
| <code>ValueError</code> | 元数据缺少 backend 或数值 dt，或后端名不匹配。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:429`

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler.py:86`
