# fly_ruler_core

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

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
| [`BuildBudgetError`](#buildbudgeterror) | 类 | 本页 |
| [`BuildLimits`](compilation.md#buildlimits) | 类 | [fly_ruler_core.compilation](compilation.md) |
| [`PayloadPolicy`](payloads.md#payloadpolicy) | 类 | [fly_ruler_core.payloads](payloads.md) |
| [`payload_policy`](payloads.md#payload_policy) | 函数 | [fly_ruler_core.payloads](payloads.md) |
| [`build_limits`](compilation.md#build_limits) | 函数 | [fly_ruler_core.compilation](compilation.md) |
| [`CompilerSpec`](#compilerspec) | 类 | 本页 |
| [`CasadiOptions`](casadi_options.md#casadioptions) | 类 | [fly_ruler_core.casadi_options](casadi_options.md) |
| [`Compiler`](#compiler) | 类 | 本页 |
| [`CompiledModel`](#compiledmodel) | 类 | 本页 |
| [`FlowFn`](#flowfn) | 类 | 本页 |
| [`CasadiModel`](#casadimodel) | 类 | 本页 |
| [`NativeModel`](#nativemodel) | 类 | 本页 |
| [`TorchModel`](#torchmodel) | 类 | 本页 |
| [`BatchModel`](#batchmodel) | 类 | 本页 |
| [`BatchVariableView`](#batchvariableview) | 类 | 本页 |
| [`Backend`](backend_spec.md#backend) | 类 | [fly_ruler_core.backend_spec](backend_spec.md) |
| [`Artifact`](artifacts/index.md#artifact) | 类 | [fly_ruler_core.artifacts](artifacts/index.md) |
| [`ArtifactFile`](artifacts/index.md#artifactfile) | 类 | [fly_ruler_core.artifacts](artifacts/index.md) |
| [`ArtifactCachePolicy`](artifacts/index.md#artifactcachepolicy) | 类型别名 | [fly_ruler_core.artifacts](artifacts/index.md) |
| [`CompilationEvent`](progress.md#compilationevent) | 类 | [fly_ruler_core.progress](progress.md) |
| [`CompilationReport`](progress.md#compilationreport) | 类 | [fly_ruler_core.progress](progress.md) |
| [`CompilationVerbosity`](progress.md#compilationverbosity) | 类型别名 | [fly_ruler_core.progress](progress.md) |
| [`JaxRuntimePolicy`](jax_runtime.md#jaxruntimepolicy) | 类 | [fly_ruler_core.jax_runtime](jax_runtime.md) |
| [`configure_jax_runtime`](jax_runtime.md#configure_jax_runtime) | 函数 | [fly_ruler_core.jax_runtime](jax_runtime.md) |
| [`backends`](backends.md) | 模块 | [fly_ruler_core.backends](backends.md) |
| [`targets`](targets.md) | 模块 | [fly_ruler_core.targets](targets.md) |
| [`ops`](ops.md) | 模块 | [fly_ruler_core.ops](ops.md) |
| [`PyIrBuilder`](#pyirbuilder) | 类 | 本页 |
| [`Signal`](#signal) | 类 | 本页 |
| [`BlockHandle`](#blockhandle) | 类 | 本页 |
| [`BlockDefinition`](#blockdefinition) | 类 | 本页 |
| [`SubsystemHandle`](#subsystemhandle) | 类 | 本页 |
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
| [`NumpyArray`](#numpyarray) | 类型别名 | 本页 |
| [`TorchArray`](#torcharray) | 类型别名 | 本页 |
| [`JaxArray`](#jaxarray) | 类型别名 | 本页 |
| [`CasadiArray`](#casadiarray) | 类型别名 | 本页 |
| [`BuildValue`](#buildvalue) | 类型别名 | 本页 |
| [`RuntimeInput`](#runtimeinput) | 类型别名 | 本页 |
| [`VariableInfo`](#variableinfo) | 类 | 本页 |
| [`VariableView`](#variableview) | 类 | 本页 |

## 定义

<a id="buildbudgeterror"></a>

### `BuildBudgetError`

```python
class BuildBudgetError(ValueError)
```

声明表达式的实际 DAG 节点数或依赖深度超过配置预算。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:14`

<a id="compilerspec"></a>

### `CompilerSpec`

```python
class CompilerSpec(integrator: str = 'euler', so3_integrator: SO3Integrator = 'rkmk', dt: float = 0.01, artifact_dir: Path = Path('build/flyruler'), cache_policy: ArtifactCachePolicy = 'reuse', verbosity: CompilationVerbosity = 'quiet', color: bool = True, casadi: CasadiOptions = CasadiOptions(), prune_unused: bool = True)
```

控制数值积分、artifact 目录、缓存与编译报告的设置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>integrator</code> | <code>str</code> | <code>'euler'</code> | 连续状态的积分方法名称，默认为 <code>"euler"</code>。 |
| <code>so3_integrator</code> | <code>SO3Integrator</code> | <code>'rkmk'</code> | SO(3) 状态的积分方法，默认为 <code>"rkmk"</code>。 |
| <code>dt</code> | <code>float</code> | <code>0.01</code> | 离散化步长，单位为秒，默认为 <code>0.01</code>。 |
| <code>artifact_dir</code> | <code>Path</code> | <code>Path('build/flyruler')</code> | 持久化产物的根目录，默认为 <code>build/flyruler</code>。 |
| <code>cache_policy</code> | <code>ArtifactCachePolicy</code> | <code>'reuse'</code> | 产物缓存策略，默认为 <code>"reuse"</code>。 |
| <code>verbosity</code> | <code>CompilationVerbosity</code> | <code>'quiet'</code> | 编译报告级别，默认为 <code>"quiet"</code>。 |
| <code>color</code> | <code>bool</code> | <code>True</code> | 编译报告是否使用颜色，默认为 <code>True</code>。 |
| <code>prune_unused</code> | <code>bool</code> | <code>True</code> | 是否裁切不参与执行结果的依赖，默认为 <code>True</code>。 |
| <code>casadi</code> | <code>CasadiOptions</code> | <code>CasadiOptions()</code> | CasADi Block 的 auto/mx/sx 策略与精确路径覆盖。 |

<a id="compilerspec-integrator"></a>

#### `integrator`

```python
integrator: str = 'euler'
```

连续状态的积分方法名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:114`

<a id="compilerspec-so3_integrator"></a>

#### `so3_integrator`

```python
so3_integrator: SO3Integrator = 'rkmk'
```

SO(3) 状态的积分方法。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:116`

<a id="compilerspec-dt"></a>

#### `dt`

```python
dt: float = 0.01
```

离散化步长，单位为秒。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:118`

<a id="compilerspec-artifact_dir"></a>

#### `artifact_dir`

```python
artifact_dir: Path = field(default_factory=lambda: Path('build/flyruler'))
```

持久化产物的根目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:120`

<a id="compilerspec-cache_policy"></a>

#### `cache_policy`

```python
cache_policy: ArtifactCachePolicy = 'reuse'
```

产物缓存策略：复用、重建、只读或关闭。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:122`

<a id="compilerspec-verbosity"></a>

#### `verbosity`

```python
verbosity: CompilationVerbosity = 'quiet'
```

编译报告级别。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:124`

<a id="compilerspec-color"></a>

#### `color`

```python
color: bool = True
```

编译报告是否使用颜色。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:126`

<a id="compilerspec-casadi"></a>

#### `casadi`

```python
casadi: CasadiOptions = field(default_factory=CasadiOptions)
```

CasADi Block 表示策略；只影响 CasADi 及其派生 C/native。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:129`

<a id="compilerspec-prune_unused"></a>

#### `prune_unused`

```python
prune_unused: bool = True
```

启用依赖可达性裁切；关闭时保留全部 FlyRuler 计算。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:132`

<a id="compilerspec-__init__"></a>

#### `__init__`

```python
def __init__(integrator: str = 'euler', so3_integrator: SO3Integrator = 'rkmk', dt: float = 0.01, artifact_dir: Path = Path('build/flyruler'), cache_policy: ArtifactCachePolicy = 'reuse', verbosity: CompilationVerbosity = 'quiet', color: bool = True, casadi: CasadiOptions = CasadiOptions(), prune_unused: bool = True) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:98`

<a id="compiler"></a>

### `Compiler`

```python
class Compiler(spec: CompilerSpec | None = None)
```

将已构建的系统 IR 编译、转换、导出或重新加载为运行模型。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>spec</code> | <code>CompilerSpec \| None</code> | <code>None</code> | 编译、缓存和报告设置；省略时使用 <code>CompilerSpec()</code>。 |

<a id="compiler-__init__"></a>

#### `__init__`

```python
def __init__(spec: CompilerSpec | None = None)
```

创建编译器。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>spec</code> | <code>CompilerSpec \| None</code> | <code>None</code> | 编译、缓存和报告设置；省略时使用默认 <code>CompilerSpec</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:159`

<a id="compiler-spec"></a>

#### `spec`

```python
spec = spec or CompilerSpec()
```

该编译器使用的不可变设置。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:165`

<a id="compiler-compile"></a>

#### `compile`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>compile(source: PyIrBuilder, *, target=fr.targets.numpy)</code> | <code>CompiledModel[NumpyArray]</code> |
| <code>compile(source: PyIrBuilder, *, target=fr.targets.jax)</code> | <code>CompiledModel[JaxArray]</code> |
| <code>compile(source: PyIrBuilder, *, target=fr.targets.casadi)</code> | <code>CasadiModel</code> |
| <code>compile(source: PyIrBuilder, *, target: PythonTarget[ArrayT])</code> | <code>CompiledModel[ArrayT]</code> |
| <code>compile(source: PyIrBuilder, *, target: TorchTarget)</code> | <code>TorchModel</code> |
| <code>compile(source: PyIrBuilder, *, target: NativeTarget)</code> | <code>NativeModel</code> |
| <code>compile(source: PyIrBuilder, *, target: NativeBatchTarget)</code> | <code>BatchModel[NumpyArray]</code> |

按指定目标编译系统 IR。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source</code> | <code>PyIrBuilder</code> | <code>—</code> | <code>SystemDefinition.build()</code> 返回的已封口 IR builder。 |
| <code>target</code> | <code>fr.targets.numpy \| fr.targets.jax \| fr.targets.casadi \| PythonTarget[ArrayT] \| TorchTarget \| NativeTarget \| NativeBatchTarget</code> | <code>见上方重载表</code> | <code>fr.targets.numpy</code>、<code>jax</code>、<code>casadi</code>、<code>torch</code>、自定义 Python 后端，或 native/native batch 目标；省略时使用 CasADi。PyTorch 的设备和精度 用 <code>TorchTarget(device="cuda", dtype="float64")</code> 指定。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>CompiledModel[NumpyArray] \| CompiledModel[JaxArray] \| CasadiModel \| CompiledModel[ArrayT] \| TorchModel \| NativeModel \| BatchModel[NumpyArray]</code> | 与目标对应的 <code>CompiledModel</code>、<code>CasadiModel</code>、<code>TorchModel</code>、<code>NativeModel</code> 或 <code>BatchModel</code>。 |

> [!NOTE]
>
> 内置 Python 目标用 `fr.targets.numpy`、`fr.targets.jax` 或 `fr.targets.casadi`；自定义 `Backend` 必须包装为 `PythonTarget(backend)`。`Backend` 本身不是编译目标。

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | 目标类型不受支持时抛出。 |
| <code>ValueError</code> | Rust 编译诊断或后端不支持的模型特性阻止编译时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:199`

<a id="compiler-convert"></a>

#### `convert`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>convert(model: CasadiModel, *, target: NativeTarget)</code> | <code>NativeModel</code> |
| <code>convert(model: CasadiModel, *, target: NativeBatchTarget)</code> | <code>BatchModel[NumpyArray]</code> |

把 CasADi 模型编译为 native 标量或批量运行模型。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CasadiModel</code> | <code>—</code> | 由 CasADi 目标编译得到的模型。 |
| <code>target</code> | <code>NativeTarget \| NativeBatchTarget</code> | <code>—</code> | native 标量或固定批量大小的 native 目标。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NativeModel \| BatchModel[NumpyArray]</code> | <code>NativeTarget</code> 对应 <code>NativeModel</code>；<code>NativeBatchTarget</code> 对应 <code>BatchModel</code>。 |

> [!NOTE]
>
> 转换使用输入 CasADi 模型保存的积分器和 `dt`，不会改用此 `Compiler` 当前 `spec` 中的数值设置。

**异常**

| 类型                      | 说明                                          |
| ------------------------- | --------------------------------------------- |
| <code>RuntimeError</code> | native 代码生成或本机编译失败时抛出。         |
| <code>ValueError</code>   | 模型包含不支持 native lowering 的资源时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:628`

<a id="compiler-export"></a>

#### `export`

```python
def export(source: PyIrBuilder | CasadiModel, *, target: CppTarget | Px4Target, output_dir: Path, overwrite: bool = False) -> CodegenProject
```

从 IR 或 CasADi 模型生成独立 C++ 或 PX4 工程。

相同模型、工程名与目标选项可复用同一工程缓存；`output_dir` 是交付位置，不参与内容键。PX4 的 README 与返回的构建提示会按本次输出位置生成。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source</code> | <code>PyIrBuilder \| CasadiModel</code> | <code>—</code> | 已构建系统 IR，或先前编译的 CasADi 模型。 |
| <code>target</code> | <code>CppTarget \| Px4Target</code> | <code>—</code> | <code>CppTarget</code> 或 <code>Px4Target</code>。 |
| <code>output_dir</code> | <code>Path</code> | <code>—</code> | 工程输出目录。 |
| <code>overwrite</code> | <code>bool</code> | <code>False</code> | 是否替换已存在的输出目录，默认为 <code>False</code>。 |

**返回**

| 类型                        | 说明                                |
| --------------------------- | ----------------------------------- |
| <code>CodegenProject</code> | 工程目录、artifact 来源与构建提示。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>FileExistsError</code> | 目标目录非空且 <code>overwrite=False</code> 时抛出；不存在或空目录可 直接使用。 |
| <code>FileNotFoundError</code> | 只读缓存策略下项目缓存缺失时抛出。 |
| <code>RuntimeError</code> | CasADi lowering 或工程生成失败时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:1048`

<a id="compiler-save"></a>

#### `save`

```python
def save(model: CompiledModel[ArrayT] | BatchModel[ArrayT], *, output_dir: str | Path, overwrite: bool = False) -> Artifact
```

将已编译模型及其依赖保存为可重新加载的 artifact。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[ArrayT] \| BatchModel[ArrayT]</code> | <code>—</code> | Python、CasADi、native 标量或 native batch 编译模型。 |
| <code>output_dir</code> | <code>str \| Path</code> | <code>—</code> | artifact 输出目录。 |
| <code>overwrite</code> | <code>bool</code> | <code>False</code> | 是否替换非空输出目录，默认为 <code>False</code>；不存在或空目录可以使用。 |

**返回**

| 类型                  | 说明                    |
| --------------------- | ----------------------- |
| <code>Artifact</code> | 已验证的模型 artifact。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>FileExistsError</code> | 输出目录非空且 <code>overwrite=False</code> 时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:1117`

<a id="compiler-inspect"></a>

#### `inspect`

```python
def inspect(path: str | Path) -> ArtifactInfo
```

读取 artifact 清单并返回其公开索引信息。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | artifact 目录或清单文件路径。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>ArtifactInfo</code> | artifact kind、key、目标、后端和数值设置等索引信息。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>FileNotFoundError</code> | 清单不存在时抛出。 |
| <code>ValueError</code> | 清单格式、schema、数值设置或校验和无效时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:1141`

<a id="compiler-load"></a>

#### `load`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>load(path: str \| Path, *, target=fr.targets.numpy)</code> | <code>CompiledModel[NumpyArray]</code> |
| <code>load(path: str \| Path, *, target=fr.targets.jax)</code> | <code>CompiledModel[JaxArray]</code> |
| <code>load(path: str \| Path, *, target=fr.targets.casadi)</code> | <code>CasadiModel</code> |
| <code>load(path: str \| Path, *, target: PythonTarget[ArrayT])</code> | <code>CompiledModel[ArrayT]</code> |
| <code>load(path: str \| Path, *, target: TorchTarget)</code> | <code>TorchModel \| BatchModel[TorchArray]</code> |
| <code>load(path: str \| Path, *, target: NativeTarget)</code> | <code>NativeModel</code> |
| <code>load(path: str \| Path, *, target: NativeBatchTarget)</code> | <code>BatchModel[NumpyArray]</code> |

按指定后端从已保存模型 artifact 恢复运行模型。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | 模型 artifact 目录或清单路径。 |
| <code>target</code> | <code>fr.targets.numpy \| fr.targets.jax \| fr.targets.casadi \| PythonTarget[ArrayT] \| TorchTarget \| NativeTarget \| NativeBatchTarget</code> | <code>—</code> | Python 数值后端、<code>TorchTarget</code>、native 标量或批量目标。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>CompiledModel[NumpyArray] \| CompiledModel[JaxArray] \| CasadiModel \| CompiledModel[ArrayT] \| TorchModel \| BatchModel[TorchArray] \| NativeModel \| BatchModel[NumpyArray]</code> | 与目标对应的 <code>CompiledModel</code>、<code>CasadiModel</code>、<code>TorchModel</code>、<code>NativeModel</code> 或 <code>BatchModel</code>。 |

> [!NOTE]
>
> `target` 必须显式指定。模型设置从 artifact 读取，当前 `CompilerSpec` 不覆盖保存的积分器或步长；此方法恢复保存的运行产物，不重新编译声明。PyTorch 目标的设备和精度须与保存时一致；保存的批量视图会恢复原批大小。

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>FileNotFoundError</code> | artifact 清单或其引用文件缺失时抛出。 |
| <code>ValueError</code> | artifact schema、内容、保存目标或当前请求目标不匹配时抛出。 |
| <code>TypeError</code> | <code>target</code> 不是受支持的目标类型时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:1192`

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:152`

<a id="compiledmodel"></a>

### `CompiledModel`

```python
class CompiledModel
```

某个编译后端的可执行函数，以及覆盖全部扁平 ABI 向量的路径视图。

初始化时参数 payload 引用被解析一次并作为 `p` 的默认值。`x/xd/u/p.build` 把命名值转换为后端原生的扁平向量，`x/xd/y/effects.read` 执行反向映射；生成的数值函数本身只接受扁平向量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>functions</code> | <code>RuntimeFunctions[ArrayT]</code> | <code>—</code> | 后端运行函数集合。 |
| <code>description</code> | <code>ModelDescription</code> | <code>—</code> | Rust 编译计划提取的变量空间与执行顺序。 |
| <code>inspect</code> | <code>ModelInspection</code> | <code>—</code> | 编译计划、系统 IR、源码、资源与运行文件检查视图。 |
| <code>provenance</code> | <code>TargetProvenance</code> | <code>—</code> | 编译目标、后端和 artifact 内容键。 |
| <code>settings</code> | <code>NumericalSettings</code> | <code>—</code> | 积分方法与时间设置。 |
| <code>backend</code> | <code>Backend[ArrayT]</code> | <code>—</code> | 负责数组构造与宿主转换的后端实现。 |
| <code>artifact</code> | <code>Artifact \| None</code> | <code>None</code> | 编译产物的来源信息，没有持久化产物时为 <code>None</code>。 |
| <code>compilation_report</code> | <code>CompilationReport \| None</code> | <code>None</code> | 编译过程报告，未收集时为 <code>None</code>。 |

<a id="compiledmodel-optimization"></a>

#### `optimization`

```python
optimization: OptimizationReport
```

返回只读依赖裁切报告；统计按表达式根计数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:277`

<a id="compiledmodel-functions"></a>

#### `functions`

```python
functions: RuntimeFunctions[ArrayT]
```

当前 backend 上的连续、离散、约束与默认参数函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:283`

<a id="compiledmodel-description"></a>

#### `description`

```python
description: ModelDescription
```

模型路径、执行顺序与向量布局描述。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:286`

<a id="compiledmodel-inspect"></a>

#### `inspect`

```python
inspect: ModelInspection
```

IR、生成源码、资源与运行文件的检查视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:289`

<a id="compiledmodel-provenance"></a>

#### `provenance`

```python
provenance: TargetProvenance
```

目标类别、backend 与缓存身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:292`

<a id="compiledmodel-settings"></a>

#### `settings`

```python
settings: NumericalSettings
```

积分器、步长与 SO(3) 积分设置。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:295`

<a id="compiledmodel-backend"></a>

#### `backend`

```python
backend: Backend[ArrayT]
```

负责数组构造、扁平化与宿主转换的后端实现。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:298`

<a id="compiledmodel-artifact"></a>

#### `artifact`

```python
artifact: Artifact | None = None
```

编译产物的来源信息，没有持久化产物时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:301`

<a id="compiledmodel-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport | None = None
```

编译过程报告，未收集时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:304`

<a id="compiledmodel-x"></a>

#### `x`

```python
x: VariableView[ArrayT] = field(init=False)
```

状态空间视图，按计划顺序暴露全部状态切片。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:307`

<a id="compiledmodel-xdot"></a>

#### `xdot`

```python
xdot: VariableView[ArrayT] = field(init=False)
```

状态导数空间视图，坐标由动力学声明而非由 `x` 长度推断。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:310`

<a id="compiledmodel-xd"></a>

#### `xd`

```python
xd: VariableView[ArrayT] = field(init=False)
```

离散状态空间视图，用于逐步更新的状态量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:313`

<a id="compiledmodel-u"></a>

#### `u`

```python
u: VariableView[ArrayT] = field(init=False)
```

输入空间视图，覆盖全部外部输入切片。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:316`

<a id="compiledmodel-p"></a>

#### `p`

```python
p: VariableView[ArrayT] = field(init=False)
```

参数空间视图，缺失取值由 `param_defaults` 提供默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:319`

<a id="compiledmodel-y"></a>

#### `y`

```python
y: VariableView[ArrayT] = field(init=False)
```

输出空间视图，只读，不参与 `build` 打包。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:322`

<a id="compiledmodel-effects"></a>

#### `effects`

```python
effects: VariableView[ArrayT] = field(init=False)
```

效应空间视图，只读，汇总非状态、非输出的副作用量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:325`

<a id="compiledmodel-observe_fn"></a>

#### `observe_fn`

```python
observe_fn: ObserveFn[ArrayT]
```

只求当前输出；不推进状态或求无关动力学和效应。

输入沿用 t/x/xd/u/p，返回值沿用 y 的布局。旧产物缺少此入口时需重新编译。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:363`

<a id="compiledmodel-continuous_fn"></a>

#### `continuous_fn`

```python
continuous_fn: StepFn[ArrayT]
```

连续动力学与输出函数，签名为 `(t0, x0, xd0, u, p)`。

**返回**

| 类型                        | 说明                     |
| --------------------------- | ------------------------ |
| <code>StepFn[ArrayT]</code> | 生成模块暴露的连续函数。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:373`

<a id="compiledmodel-discrete_fn"></a>

#### `discrete_fn`

```python
discrete_fn: DiscreteFn[ArrayT]
```

内联积分器的一步更新函数。

**返回**

| 类型                            | 说明                     |
| ------------------------------- | ------------------------ |
| <code>DiscreteFn[ArrayT]</code> | 生成模块暴露的离散函数。 |

**异常**

| 类型                      | 说明                           |
| ------------------------- | ------------------------------ |
| <code>RuntimeError</code> | 当生成模块没有离散函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:382`

<a id="compiledmodel-flow_fn"></a>

#### `flow_fn`

```python
flow_fn: FlowFn[ArrayT]
```

返回可变时长连续流函数。

**异常**

| 类型                      | 说明                                   |
| ------------------------- | -------------------------------------- |
| <code>RuntimeError</code> | 生成模块没有可变时长连续流函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:396`

<a id="compiledmodel-constrain_fn"></a>

#### `constrain_fn`

```python
constrain_fn: ConstrainFn[ArrayT]
```

状态约束函数，把状态投影回声明的约束集合。

**返回**

| 类型                             | 说明                     |
| -------------------------------- | ------------------------ |
| <code>ConstrainFn[ArrayT]</code> | 生成模块暴露的约束函数。 |

**异常**

| 类型                      | 说明                           |
| ------------------------- | ------------------------------ |
| <code>RuntimeError</code> | 当生成模块没有约束函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:407`

<a id="compiledmodel-n_x"></a>

#### `n_x`

```python
n_x: int
```

状态向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 状态维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:421`

<a id="compiledmodel-n_xdot"></a>

#### `n_xdot`

```python
n_xdot: int
```

状态导数向量的标量总数。

**返回**

| 类型             | 说明           |
| ---------------- | -------------- |
| <code>int</code> | 状态导数维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:430`

<a id="compiledmodel-n_xd"></a>

#### `n_xd`

```python
n_xd: int
```

离散状态向量的标量总数。

**返回**

| 类型             | 说明           |
| ---------------- | -------------- |
| <code>int</code> | 离散状态维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:439`

<a id="compiledmodel-n_p"></a>

#### `n_p`

```python
n_p: int
```

参数向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 参数维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:448`

<a id="compiledmodel-n_u"></a>

#### `n_u`

```python
n_u: int
```

输入向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 输入维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:457`

<a id="compiledmodel-n_y"></a>

#### `n_y`

```python
n_y: int
```

输出向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 输出维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:466`

<a id="compiledmodel-n_e"></a>

#### `n_e`

```python
n_e: int
```

效应向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 效应维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:475`

<a id="compiledmodel-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

返回按完整路径配对的存储状态与切空间导数元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:484`

<a id="compiledmodel-param_defaults"></a>

#### `param_defaults`

```python
param_defaults: dict[str, object]
```

解析后的参数默认值。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, object]</code> | 完整参数路径到默认值的字典，payload 引用已解析为具体对象。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:489`

<a id="compiledmodel-dt"></a>

#### `dt`

```python
dt: float
```

返回离散化步长，单位为秒。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:506`

<a id="compiledmodel-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(value: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray
```

把后端值转换为可预期的宿主 NumPy 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>BuildValue[ArrayT]</code> | <code>—</code> | 待转换的后端值或宿主值。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否强制复制，默认为 <code>True</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NumpyArray</code> | 类型为 <code>float64</code>、按 C 顺序存储的 NumPy 数组。 |

> [!NOTE]
>
> 默认 `copy=True` 时结果总是可写；`copy=False` 可能返回只读或由后端持有的视图，只适合立即检查。含自由变量的符号 CasADi 值必须先求值才能跨越这条数值宿主边界。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:510`

<a id="compiledmodel-dump"></a>

#### `dump`

```python
def dump() -> dict[str, object]
```

返回模型的可序列化摘要。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, object]</code> | 含后端名、步长、各空间维度、执行顺序与 artifact 键的字典。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:560`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:257`

<a id="flowfn"></a>

### `FlowFn`

```python
class FlowFn(Protocol[ArrayT])
```

按运行时给定时长推进连续状态并保持离散状态的函数协议。

**运算符**

| 运算符          | 方法                                  | 说明 |
| --------------- | ------------------------------------- | ---- |
| <code>()</code> | <code>&#95;&#95;call&#95;&#95;</code> | —    |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/functions.py:68`

<a id="casadimodel"></a>

### `CasadiModel`

```python
class CasadiModel
```

数值执行使用 CasADi DM，另提供 SX 与 MX 符号函数视图。

<a id="casadimodel-function_set"></a>

#### `function_set`

```python
function_set: CasadiFunctionSet = field(kw_only=True)
```

同一 CasADi 编译生成的 DM、SX、MX 函数组集合。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:741`

<a id="casadimodel-sx"></a>

#### `sx`

```python
sx: CasadiFunctionView[CasadiSXArray]
```

返回基于 CasADi SX 表达式的函数与变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:757`

<a id="casadimodel-mx"></a>

#### `mx`

```python
mx: CasadiFunctionView[CasadiMXArray]
```

返回基于 CasADi MX 图的函数与变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:772`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:737`

<a id="nativemodel"></a>

### `NativeModel`

```python
class NativeModel
```

由本机 native 扩展执行的 NumPy ABI 模型。

> [!NOTE]
>
> 新编译产物每次编译/加载模型均拥有独立执行上下文，代码和只读资源共享。不同实例可在线程中并行计算，同一实例的全部 native 入口内部串行。计算期间释放 GIL；调用者不得同时修改输入数组。仿真状态仍显式传入。旧产物维持原有模块级工作区行为；重新编译后获得实例并发能力。自定义原生算子及其依赖需自行保证跨实例可重入。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:600`

<a id="torchmodel"></a>

### `TorchModel`

```python
class TorchModel
```

使用模型级设备与精度执行的可微 PyTorch 模型。

<a id="torchmodel-batched"></a>

#### `batched`

```python
def batched(*, batch_size: int) -> BatchModel[TorchArray]
```

创建固定批大小的轻量视图，复用已有编译函数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>batch_size</code> | <code>int</code> | <code>—</code> | 每次调用的样本数，必须大于零。 |

**返回**

| 类型                                | 说明                             |
| ----------------------------------- | -------------------------------- |
| <code>BatchModel[TorchArray]</code> | 保持自动微分依赖的批量模型视图。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:586`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:580`

<a id="batchmodel"></a>

### `BatchModel`

```python
class BatchModel
```

由固定批量大小的后端函数执行的模型视图。

每次函数调用都接收批量矩阵，首维必须等于 `batch_size`；`x`、`xd` 逐行， `u`、`p` 可共享或逐行，`t0` 与流时长可共享标量或逐行 `(B, 1)`。native 目标保持逐行 C ABI，PyTorch 目标在逐行张量上保留自动微分依赖。

<a id="batchmodel-functions"></a>

#### `functions`

```python
functions: RuntimeFunctions[ArrayT]
```

批量模块的运行函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:762`

<a id="batchmodel-description"></a>

#### `description`

```python
description: ModelDescription
```

模型路径、执行顺序与变量空间描述。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:764`

<a id="batchmodel-inspect"></a>

#### `inspect`

```python
inspect: ModelInspection
```

IR、生成源码、资源与运行文件的检查视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:766`

<a id="batchmodel-provenance"></a>

#### `provenance`

```python
provenance: TargetProvenance
```

批量目标和批量大小来源。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:768`

<a id="batchmodel-settings"></a>

#### `settings`

```python
settings: NumericalSettings
```

积分方法与时间步长。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:770`

<a id="batchmodel-backend"></a>

#### `backend`

```python
backend: Backend[ArrayT]
```

批量视图使用的数组运行时。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:772`

<a id="batchmodel-batch_size"></a>

#### `batch_size`

```python
batch_size: int
```

每次函数调用中的模型实例数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:774`

<a id="batchmodel-artifact"></a>

#### `artifact`

```python
artifact: Artifact | None = None
```

批量 artifact 来源；关闭缓存时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:776`

<a id="batchmodel-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport | None = None
```

编译过程报告；未收集时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:778`

<a id="batchmodel-x"></a>

#### `x`

```python
x: BatchVariableView[ArrayT] = field(init=False)
```

连续状态的批量变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:781`

<a id="batchmodel-xdot"></a>

#### `xdot`

```python
xdot: BatchVariableView[ArrayT] = field(init=False)
```

状态导数的批量变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:783`

<a id="batchmodel-xd"></a>

#### `xd`

```python
xd: BatchVariableView[ArrayT] = field(init=False)
```

离散状态的批量变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:785`

<a id="batchmodel-u"></a>

#### `u`

```python
u: BatchVariableView[ArrayT] = field(init=False)
```

输入的批量变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:787`

<a id="batchmodel-p"></a>

#### `p`

```python
p: BatchVariableView[ArrayT] = field(init=False)
```

参数的批量变量视图，缺失值由参数默认值填充。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:789`

<a id="batchmodel-y"></a>

#### `y`

```python
y: BatchVariableView[ArrayT] = field(init=False)
```

输出的批量变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:791`

<a id="batchmodel-effects"></a>

#### `effects`

```python
effects: BatchVariableView[ArrayT] = field(init=False)
```

效应量的批量变量视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:793`

<a id="batchmodel-optimization"></a>

#### `optimization`

```python
optimization: OptimizationReport
```

返回与单样本布局相同的只读依赖裁切报告。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:854`

<a id="batchmodel-dt"></a>

#### `dt`

```python
dt: float
```

返回离散化步长，单位为秒。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:861`

<a id="batchmodel-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

返回按完整路径配对的状态存储与切空间导数元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:866`

<a id="batchmodel-n_x"></a>

#### `n_x`

```python
n_x: int
```

返回单个模型实例的状态向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:871`

<a id="batchmodel-n_xdot"></a>

#### `n_xdot`

```python
n_xdot: int
```

返回单个模型实例的状态导数向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:876`

<a id="batchmodel-n_xd"></a>

#### `n_xd`

```python
n_xd: int
```

返回单个模型实例的离散状态向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:881`

<a id="batchmodel-n_u"></a>

#### `n_u`

```python
n_u: int
```

返回单个模型实例的输入向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:886`

<a id="batchmodel-n_p"></a>

#### `n_p`

```python
n_p: int
```

返回单个模型实例的参数向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:891`

<a id="batchmodel-n_y"></a>

#### `n_y`

```python
n_y: int
```

返回单个模型实例的输出向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:896`

<a id="batchmodel-n_e"></a>

#### `n_e`

```python
n_e: int
```

返回单个模型实例的效应向量标量数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:901`

<a id="batchmodel-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(value: BatchValue[ArrayT], *, copy: bool = True) -> NumpyArray
```

把批量后端值转换为宿主 NumPy 数组，保留其形状。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>BatchValue[ArrayT]</code> | <code>—</code> | 后端数组、宿主序列或数值标量。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否复制数据，默认 <code>True</code>。 |

**返回**

| 类型                    | 说明                                |
| ----------------------- | ----------------------------------- |
| <code>NumpyArray</code> | 可用于记录或数值检查的 NumPy 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:905`

<a id="batchmodel-dump"></a>

#### `dump`

```python
def dump() -> dict[str, object]
```

返回模型的可序列化摘要。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, object]</code> | 含后端、目标、步长、单实例维度、执行顺序、artifact 键与批大小的字典。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:917`

<a id="batchmodel-continuous_fn"></a>

#### `continuous_fn`

```python
continuous_fn: StepFn[ArrayT]
```

返回检查 batch 输入形状后的连续动力学与输出函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:950`

<a id="batchmodel-discrete_fn"></a>

#### `discrete_fn`

```python
discrete_fn: DiscreteFn[ArrayT]
```

返回检查 batch 输入形状后执行一步更新的函数。

**异常**

| 类型                      | 说明                         |
| ------------------------- | ---------------------------- |
| <code>RuntimeError</code> | 批量模块没有离散函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:963`

<a id="batchmodel-observe_fn"></a>

#### `observe_fn`

```python
observe_fn: ObserveFn[ArrayT]
```

返回检查 batch 输入形状后执行纯观测的函数。

**异常**

| 类型                      | 说明                           |
| ------------------------- | ------------------------------ |
| <code>RuntimeError</code> | 批量模块没有纯观测函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:983`

<a id="batchmodel-constrain_fn"></a>

#### `constrain_fn`

```python
constrain_fn: ConstrainFn[ArrayT]
```

返回检查 batch 输入形状后执行状态约束的函数。

**异常**

| 类型                      | 说明                         |
| ------------------------- | ---------------------------- |
| <code>RuntimeError</code> | 批量模块没有约束函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:1005`

<a id="batchmodel-flow_fn"></a>

#### `flow_fn`

```python
flow_fn: FlowFn[ArrayT]
```

返回检查 batch 形状后推进可变时长物理流的函数。

**异常**

| 类型                      | 说明                       |
| ------------------------- | -------------------------- |
| <code>RuntimeError</code> | 批量模块没有流函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:1027`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:753`

<a id="batchvariableview"></a>

### `BatchVariableView`

```python
class BatchVariableView
```

定长 batch 扁平向量空间的路径索引与打包视图。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>[]</code> | <code>&#95;&#95;getitem&#95;&#95;</code> | 按路径或短名称查找变量元数据，等价于 <code>info()</code>。 |

<a id="batchvariableview-infos"></a>

#### `infos`

```python
infos: tuple[VariableInfo, ...]
```

按向量存储顺序排列的变量元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:215`

<a id="batchvariableview-total_size"></a>

#### `total_size`

```python
total_size: int
```

单个模型实例的空间标量总数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:217`

<a id="batchvariableview-batch_size"></a>

#### `batch_size`

```python
batch_size: int
```

每批模型实例数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:219`

<a id="batchvariableview-kind"></a>

#### `kind`

```python
kind: str
```

空间名称，例如 `x`、`u` 或 `p`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:221`

<a id="batchvariableview-backend"></a>

#### `backend`

```python
backend: type[RuntimeOps[ArrayT]] | None = None
```

负责构造、切片与拼接的后端操作；`None` 表示 NumPy 默认实现。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:225`

<a id="batchvariableview-keys"></a>

#### `keys`

```python
keys: tuple[str, ...]
```

按存储顺序返回变量完整路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:240`

<a id="batchvariableview-names"></a>

#### `names`

```python
names: tuple[str, ...]
```

按存储顺序返回变量短名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:245`

<a id="batchvariableview-info"></a>

#### `info`

```python
def info(key_or_name: str) -> VariableInfo
```

按完整路径或短名称查找变量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>key_or_name</code> | <code>str</code> | <code>—</code> | 完整路径或短名称。 |

**返回**

| 类型                      | 说明               |
| ------------------------- | ------------------ |
| <code>VariableInfo</code> | 匹配变量的元数据。 |

**异常**

| 类型                  | 说明               |
| --------------------- | ------------------ |
| <code>KeyError</code> | 未找到变量时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:249`

<a id="batchvariableview-resolve"></a>

#### `resolve`

```python
def resolve(key_or_name: str) -> list[str]
```

把完整路径或短名称解析为规范完整路径。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>key_or_name</code> | <code>str</code> | <code>—</code> | 变量的完整路径或短名称。 |

**返回**

| 类型                   | 说明                               |
| ---------------------- | ---------------------------------- |
| <code>list[str]</code> | 只含匹配变量完整路径的单元素列表。 |

**异常**

| 类型                  | 说明               |
| --------------------- | ------------------ |
| <code>KeyError</code> | 未找到变量时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:268`

<a id="batchvariableview-slice_for"></a>

#### `slice_for`

```python
def slice_for(key_or_name: str) -> slice
```

返回变量在单模型扁平向量中的半开区间。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>key_or_name</code> | <code>str</code> | <code>—</code> | 完整路径或短名称。 |

**返回**

| 类型               | 说明                                  |
| ------------------ | ------------------------------------- |
| <code>slice</code> | 覆盖该变量元素的 <code>slice</code>。 |

**异常**

| 类型                  | 说明               |
| --------------------- | ------------------ |
| <code>KeyError</code> | 未找到变量时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:286`

<a id="batchvariableview-build"></a>

#### `build`

```python
def build(values: Mapping[BatchKey, BatchValue[ArrayT]] | None = None) -> ArrayT
```

把各变量值打包为形状 `(batch_size, total_size)` 的矩阵。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>values</code> | <code>Mapping[BatchKey, BatchValue[ArrayT]] \| None</code> | <code>None</code> | 以完整路径、短名称或 <code>VariableInfo</code> 为键的批量值映射； 缺失值使用参数默认值或零。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>ArrayT</code> | 后端原生 <code>(batch_size, total_size)</code> 矩阵，每行对应一个模型实例。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>KeyError</code> | 出现未知变量时抛出。 |
| <code>ValueError</code> | 某变量值不符合 <code>(batch_size, *dim)</code> 形状时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:300`

<a id="batchvariableview-read"></a>

#### `read`

```python
def read(flat: BatchValue[ArrayT], *, by: str = 'name') -> dict[str, ArrayT]
```

把批量扁平矩阵拆成按路径或短名称索引的变量数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>flat</code> | <code>BatchValue[ArrayT]</code> | <code>—</code> | 形状为 <code>(batch_size, total_size)</code> 的矩阵。 |
| <code>by</code> | <code>str</code> | <code>'name'</code> | 返回键类型，<code>"name"</code> 或 <code>"path"</code>，默认为 <code>"name"</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, ArrayT]</code> | 键到形状 <code>(batch_size, *dim)</code> 的后端数组映射。 |

**异常**

| 类型                    | 说明                                   |
| ----------------------- | -------------------------------------- |
| <code>ValueError</code> | 键类型无效或输入矩阵形状不匹配时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:361`

<a id="batchvariableview-default"></a>

#### `default`

```python
def default() -> ArrayT
```

返回参数空间默认值，按行复制到整个 batch。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>ArrayT</code> | 形状为 <code>(batch_size, total_size)</code> 的默认参数矩阵。 |

**异常**

| 类型                   | 说明                                       |
| ---------------------- | ------------------------------------------ |
| <code>TypeError</code> | 该视图不是参数空间 <code>p</code> 时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:395`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/batch.py:211`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:272`

<a id="pyirbuilder-set_build_limits"></a>

#### `set_build_limits`

```python
def set_build_limits(max_expression_nodes: int, max_expression_depth: int, max_total_nodes: int) -> None
```

在 begin_system 前设置正整数声明预算。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>max_expression_nodes</code> | <code>int</code> | <code>—</code> | 单个已登记表达式根可达的去重节点上限。 |
| <code>max_expression_depth</code> | <code>int</code> | <code>—</code> | 最大表达式深度。 |
| <code>max_total_nodes</code> | <code>int</code> | <code>—</code> | 一次声明的累计新建节点上限，包含丢弃的临时节点。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:276`

<a id="pyirbuilder-build_stats"></a>

#### `build_stats`

```python
build_stats: dict[str, int]
```

累计新建节点、最大根节点数、依赖深度与 IR 保留节点数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:289`

<a id="pyirbuilder-begin_system"></a>

#### `begin_system`

```python
def begin_system(name: str, *, description: str = '') -> None
```

进入顶层系统作用域并登记为当前构建器。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 系统名。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 系统说明，随 IR 导出。 |

**异常**

| 类型                    | 说明                 |
| ----------------------- | -------------------- |
| <code>ValueError</code> | 已经在某个作用域内。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:293`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:305`

<a id="pyirbuilder-begin_subsystem"></a>

#### `begin_subsystem`

```python
def begin_subsystem(name: str, *, description: str = '') -> str
```

进入嵌套子系统作用域，后续声明写入子系统 IR。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 子系统名。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 子系统说明，随 IR 导出。 |

**返回**

| 类型             | 说明               |
| ---------------- | ------------------ |
| <code>str</code> | 子系统的稳定路径。 |

**异常**

| 类型                    | 说明                       |
| ----------------------- | -------------------------- |
| <code>ValueError</code> | 不在系统或子系统作用域内。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:317`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:332`

<a id="pyirbuilder-begin_block"></a>

#### `begin_block`

```python
def begin_block(name: str, type_id: str, *, description: str = '') -> str
```

进入块作用域并登记块类型。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 块名。 |
| <code>type_id</code> | <code>str</code> | <code>—</code> | 块类型标识。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 块说明，随 IR 导出。 |

**返回**

| 类型             | 说明           |
| ---------------- | -------------- |
| <code>str</code> | 块的稳定路径。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:343`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:356`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:367`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:396`

<a id="pyirbuilder-name"></a>

#### `name`

```python
name: str
```

当前系统名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:405`

<a id="pyirbuilder-block_count"></a>

#### `block_count`

```python
block_count: int
```

当前 IR 中的块数量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:410`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:415`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:424`

<a id="pyirbuilder-resource_paths"></a>

#### `resource_paths`

```python
resource_paths: list[str]
```

已声明资源的路径列表。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:433`

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:269`

<a id="signal"></a>

### `Signal`

```python
class Signal
```

声明期的符号信号句柄，公开名称为 `fr.Signal`。

端口与数学表达式都用此类型表示；运算构造表达式，不立即求值。完整运算符、内建算子与形状示例见 [PySignal 与数学算子指南](/guide/components/core/09-signal-math)。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>repr()</code> | <code>&#95;&#95;repr&#95;&#95;</code> | 显示 Signal(完整路径) 或 Signal(<expr 算子名>)，用于声明期调试。 |
| <code>hash()</code> | <code>&#95;&#95;hash&#95;&#95;</code> | 按端口路径或表达式 ID 取哈希，使信号可作为 dynamics 等映射的键。 |
| <code>布尔求值</code> | <code>&#95;&#95;bool&#95;&#95;</code> | 信号不能用作布尔值；调用即抛 TypeError。 |
| <code>+</code> | <code>&#95;&#95;add&#95;&#95;</code> | <code>a + b</code>：逐元素加法；支持标量与向量或矩阵混算。 |
| <code>+（右操作数）</code> | <code>&#95;&#95;radd&#95;&#95;</code> | <code>常量 + a</code>：反向逐元素加法，常量在左、信号在右。 |
| <code>-</code> | <code>&#95;&#95;sub&#95;&#95;</code> | <code>a - b</code>：逐元素减法，保留左右操作数顺序。 |
| <code>-（右操作数）</code> | <code>&#95;&#95;rsub&#95;&#95;</code> | <code>常量 - a</code>：从左侧常量逐元素减去信号。 |
| <code>*</code> | <code>&#95;&#95;mul&#95;&#95;</code> | <code>a * b</code>：逐元素乘法，不是矩阵乘法；矩阵乘法用 <code>@</code>。 |
| <code>*（右操作数）</code> | <code>&#95;&#95;rmul&#95;&#95;</code> | <code>常量 * a</code>：反向逐元素乘法，可用标量缩放信号。 |
| <code>/</code> | <code>&#95;&#95;truediv&#95;&#95;</code> | <code>a / b</code>：逐元素真除法；不会自动保护零分母。 |
| <code>/（右操作数）</code> | <code>&#95;&#95;rtruediv&#95;&#95;</code> | <code>常量 / a</code>：逐元素用左侧常量除以信号。 |
| <code>@</code> | <code>&#95;&#95;matmul&#95;&#95;</code> | <code>a @ b</code>：矩阵乘法或向量内积，等价于 <code>fr.math.matmul(a, b)</code>。 |
| <code>@（右操作数）</code> | <code>&#95;&#95;rmatmul&#95;&#95;</code> | <code>常量 @ a</code>：常量在左、信号在右的矩阵乘法。 |
| <code>**</code> | <code>&#95;&#95;pow&#95;&#95;</code> | <code>a ** b</code>：逐元素幂；三参数 pow 的 modulo 当前被忽略。 |
| <code>**（右操作数）</code> | <code>&#95;&#95;rpow&#95;&#95;</code> | <code>常量 ** a</code>：逐元素以左侧常量为底、信号为指数；modulo 被忽略。 |
| <code>取负</code> | <code>&#95;&#95;neg&#95;&#95;</code> | <code>-a</code>：逐元素取负，返回新的表达式信号。 |
| <code>[]</code> | <code>&#95;&#95;getitem&#95;&#95;</code> | 静态索引支持整数/切片与矩阵元组；符号索引用 <code>fr.math.get_at</code>。 |
| <code>&gt;&gt;</code> | <code>&#95;&#95;rshift&#95;&#95;</code> | <code>a &gt;&gt; b</code> 等价于 <code>fr.connect(a, b)</code>，返回 b 以便链式书写。 |
| <code>&gt;</code> | <code>&#95;&#95;gt&#95;&#95;</code> | <code>a &gt; b</code>：逐元素大于比较，返回 Bool 信号而非 Python bool。 |
| <code>&lt;</code> | <code>&#95;&#95;lt&#95;&#95;</code> | <code>a &lt; b</code>：逐元素小于比较，返回 Bool 信号而非 Python bool。 |
| <code>&gt;=</code> | <code>&#95;&#95;ge&#95;&#95;</code> | <code>a &gt;= b</code>：逐元素大于等于比较，返回 Bool 信号而非 Python bool。 |
| <code>&lt;=</code> | <code>&#95;&#95;le&#95;&#95;</code> | <code>a &lt;= b</code>：逐元素小于等于比较，返回 Bool 信号而非 Python bool。 |

<a id="signal-name"></a>

#### `name`

```python
name: str
```

信号名；表达式信号取算子名，端口信号取局部端口名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:25`

<a id="signal-path"></a>

#### `path`

```python
path: str
```

稳定路径，如 `Root.plant::mass`；表达式信号为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:30`

<a id="signal-kind"></a>

#### `kind`

```python
kind: str
```

信号种类名。

取值为 input、state、dstate、param、output、system_input、system_output、expr 或 const。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:35`

<a id="signal-dim"></a>

#### `dim`

```python
dim: list[int]
```

形状的各维长度；标量为空列表。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:44`

<a id="signal-dtype"></a>

#### `dtype`

```python
dtype: str
```

数据类型名，如 Float。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:49`

<a id="signal-unit"></a>

#### `unit`

```python
unit: str
```

单位字符串；未声明时为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:54`

<a id="signal-description"></a>

#### `description`

```python
description: str
```

端口描述；未声明时为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:59`

<a id="signal-default_value"></a>

#### `default_value`

```python
default_value: str | None
```

参数默认值的 JSON 文本；无默认值或其他信号为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:64`

<a id="signal-manifold"></a>

#### `manifold`

```python
manifold: str | None
```

流形名，如 Euclidean 或 SO3；未声明时为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:69`

<a id="signal-t"></a>

#### `T`

```python
T: PySignal
```

该信号的转置表达式信号（transpose 算子）。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:74`

<a id="signal-to_expr_dict"></a>

#### `to_expr_dict`

```python
def to_expr_dict() -> dict[str, Any]
```

把信号导出为带局部引用的紧凑 DAG 文档。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, Any]</code> | 含 kind="dag"、version、root 与 nodes 的表达式文档。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:78`

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:17`

<a id="blockhandle"></a>

### `BlockHandle`

```python
class BlockHandle
```

`end_block()` 返回的块句柄，按端口名访问该块的信号。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>[]</code> | <code>&#95;&#95;getitem&#95;&#95;</code> | 按端口名取出该块的信号。 |

<a id="blockhandle-path"></a>

#### `path`

```python
path: str
```

块的稳定路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:189`

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:185`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:65`

<a id="blockdefinition-fn"></a>

#### `fn`

```python
fn = fn
```

在组件实例化时执行的声明回调。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:71`

<a id="blockdefinition-type_id"></a>

#### `type_id`

```python
type_id = fn.__name__
```

用于诊断与 IR 标识的组件类型名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:73`

<a id="blockdefinition-description"></a>

#### `description`

```python
description = inspect.cleandoc(fn.__doc__ or '')
```

去除声明缩进的组件说明，随实例写入 IR 与编译产物。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:77`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:53`

<a id="subsystemhandle"></a>

### `SubsystemHandle`

```python
class SubsystemHandle
```

`end_subsystem()` 返回的子系统句柄，暴露其公开输入与输出端口。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>[]</code> | <code>&#95;&#95;getitem&#95;&#95;</code> | 按端口名取出子系统暴露的信号。 |

<a id="subsystemhandle-path"></a>

#### `path`

```python
path: str
```

子系统的稳定路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:215`

<a id="subsystemhandle-name"></a>

#### `name`

```python
name: str
```

子系统名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:220`

实现位置：`packages/fly_ruler/python/fly_ruler_core/_core.pyi:211`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:144`

<a id="systemdefinition-fn"></a>

#### `fn`

```python
fn = fn
```

构建系统 IR 或子系统实例时执行的声明回调。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:150`

<a id="systemdefinition-description"></a>

#### `description`

```python
description = inspect.cleandoc(fn.__doc__ or '')
```

去除声明缩进的组件说明，随实例写入 IR 与编译产物。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:154`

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
| <code>PyIrBuilder</code> | 已封口的 Rust <code>PyIrBuilder</code>，可交给 <code>Compiler.compile()</code>。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>RuntimeError</code> | 调用时已有活动建模作用域。 |
| <code>ValueError</code> | 根实例名非法，或被捕获的子构造失败使根模型无法封口。 |

> [!NOTE]
>
> 声明回调抛出的异常原样传播，建模作用域仍会释放。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:159`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:134`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:264`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:296`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:428`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:43`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:286`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:68`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:119`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:167`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:225`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:268`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:308`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:322`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:344`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:365`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:409`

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
> 多维 `linear` 使用多线性插值。内部节点选择右侧胞，表外沿端胞外推。CasADi、JAX 与 PyTorch 保留胞内的混合导数；同一轴的二阶导数在胞内为零，跨轴混合导数可以非零。节点处的 AD 对应所选胞，不表示跨节点光滑。Native 生成代码沿用 CasADi 的表值与导数图，NumPy 只提供数值求值。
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

<a id="numpyarray"></a>

### `NumpyArray`

```python
type NumpyArray = NDArray[np.float64]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:24`

<a id="torcharray"></a>

### `TorchArray`

```python
type TorchArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:48`

<a id="jaxarray"></a>

### `JaxArray`

```python
type JaxArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:49`

<a id="casadiarray"></a>

### `CasadiArray`

```python
type CasadiArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:50`

<a id="buildvalue"></a>

### `BuildValue`

```python
type BuildValue = ArrayT | ArrayLike
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:32`

<a id="runtimeinput"></a>

### `RuntimeInput`

```python
type RuntimeInput = ArrayT | NumpyArray
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:33`

<a id="variableinfo"></a>

### `VariableInfo`

```python
class VariableInfo
```

一个已编译变量的用户可见元数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 变量短名称，重名时由所属路径限定。 |
| <code>path</code> | <code>str</code> | <code>—</code> | 变量完整路径，是唯一身份。 |
| <code>kind</code> | <code>str</code> | <code>—</code> | 变量空间类别，取自编译计划。 |
| <code>dim</code> | <code>tuple[int, ...]</code> | <code>—</code> | 声明维度，标量为单元素元组。 |
| <code>unit</code> | <code>str</code> | <code>—</code> | 物理单位，未知时为空字符串。 |
| <code>description</code> | <code>str</code> | <code>—</code> | 变量用途说明。 |
| <code>has_default</code> | <code>bool</code> | <code>—</code> | 是否声明了默认值。数值默认值由参数视图的 <code>default()</code> 提供。 |
| <code>manifold</code> | <code>ManifoldType \| None</code> | <code>None</code> | 流形类型，非流形变量为 <code>None</code>。 |
| <code>representation</code> | <code>SO3Representation \| None</code> | <code>None</code> | SO3 状态的表示方式，非 SO3 变量为 <code>None</code>。 |

<a id="variableinfo-name"></a>

#### `name`

```python
name: str
```

变量短名称，重名时由所属路径限定。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:48`

<a id="variableinfo-path"></a>

#### `path`

```python
path: str
```

变量完整路径，是唯一身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:51`

<a id="variableinfo-kind"></a>

#### `kind`

```python
kind: str
```

变量空间类别，取自编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:54`

<a id="variableinfo-dim"></a>

#### `dim`

```python
dim: tuple[int, ...]
```

声明维度，标量为单元素元组。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:57`

<a id="variableinfo-unit"></a>

#### `unit`

```python
unit: str
```

物理单位，未知时为空字符串。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:60`

<a id="variableinfo-description"></a>

#### `description`

```python
description: str
```

变量用途说明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:63`

<a id="variableinfo-start"></a>

#### `start`

```python
start: int
```

在所属扁平向量中的起始下标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:66`

<a id="variableinfo-size"></a>

#### `size`

```python
size: int
```

占用的标量个数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:69`

<a id="variableinfo-has_default"></a>

#### `has_default`

```python
has_default: bool
```

是否声明了默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:72`

<a id="variableinfo-manifold"></a>

#### `manifold`

```python
manifold: ManifoldType | None = None
```

流形类型，非流形变量为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:75`

<a id="variableinfo-representation"></a>

#### `representation`

```python
representation: SO3Representation | None = None
```

SO3 状态的表示方式，非 SO3 变量为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:78`

<a id="variableinfo-stop"></a>

#### `stop`

```python
stop: int
```

扁平向量切片的结束下标（不含）。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:82`

<a id="variableinfo-slice"></a>

#### `slice`

```python
slice: slice
```

变量在所属扁平向量中的半开区间。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:87`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:32`

<a id="variableview"></a>

### `VariableView`

```python
class VariableView
```

某个已编译扁平向量空间上的命名、后端感知视图。

`build` 用默认值或零填充缺失的切片并按计划顺序打包；`read` 切分扁平结果并通过后端的行主序 ABI 转换恢复声明的形状。除所选后端操作本身要求外，本类不复制后端数组。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>[]</code> | <code>&#95;&#95;getitem&#95;&#95;</code> | 按路径或短名称取变量元数据，等价于 <code>info</code>。 |

<a id="variableview-kind"></a>

#### `kind`

```python
kind = kind
```

变量空间类别，取自编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:163`

<a id="variableview-total_size"></a>

#### `total_size`

```python
total_size = total_size
```

该空间的标量总数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:165`

<a id="variableview-keys"></a>

#### `keys`

```python
keys: list[str]
```

按存储顺序返回全部变量的完整路径。

**返回**

| 类型                   | 说明                               |
| ---------------------- | ---------------------------------- |
| <code>list[str]</code> | 完整路径列表，顺序与扁平向量一致。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:179`

<a id="variableview-names"></a>

#### `names`

```python
names: list[str]
```

按存储顺序返回全部变量的短名称。

**返回**

| 类型                   | 说明                                 |
| ---------------------- | ------------------------------------ |
| <code>list[str]</code> | 短名称列表，重名时已被所属路径限定。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:188`

<a id="variableview-infos"></a>

#### `infos`

```python
infos: tuple[VariableInfo, ...]
```

按存储顺序返回全部变量的元数据。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[VariableInfo, ...]</code> | <code>VariableInfo</code> 元组，顺序与扁平向量一致。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:197`

<a id="variableview-layout_rows"></a>

#### `layout_rows`

```python
def layout_rows() -> tuple[VariableInfo, ...]
```

返回带扁平切片信息的布局行，供文档表格使用。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>VariableInfo</code> | 按存储顺序排列的 <code>VariableInfo</code> 元组；每项含名称、路径、维度、单位、 |
| <code>...</code> | 描述、默认值标记、流形、表示方式与 <code>start</code>、<code>stop</code>、<code>size</code> 切片字段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:205`

<a id="variableview-info"></a>

#### `info`

```python
def info(key_or_name: str) -> VariableInfo
```

按完整路径或短名称查询单个变量的元数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>key_or_name</code> | <code>str</code> | <code>—</code> | 变量的完整路径或短名称。 |

**返回**

| 类型                      | 说明                                 |
| ------------------------- | ------------------------------------ |
| <code>VariableInfo</code> | 该变量的 <code>VariableInfo</code>。 |

**异常**

| 类型                  | 说明                                 |
| --------------------- | ------------------------------------ |
| <code>KeyError</code> | 当路径与短名称都匹配不到变量时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:214`

<a id="variableview-resolve"></a>

#### `resolve`

```python
def resolve(key_or_name: str) -> list[str]
```

把完整路径或短名称解析为规范完整路径。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>key_or_name</code> | <code>str</code> | <code>—</code> | 变量的完整路径或短名称。 |

**返回**

| 类型                   | 说明                             |
| ---------------------- | -------------------------------- |
| <code>list[str]</code> | 只含该变量完整路径的单元素列表。 |

**异常**

| 类型                  | 说明                                 |
| --------------------- | ------------------------------------ |
| <code>KeyError</code> | 当路径与短名称都匹配不到变量时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:228`

<a id="variableview-build"></a>

#### `build`

```python
def build(values: Mapping[str | VariableInfo, BuildValue[ArrayT]] | None = None) -> ArrayT
```

按计划顺序打包全部变量，缺失切片用默认值或零填充。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>values</code> | <code>Mapping[str \| VariableInfo, BuildValue[ArrayT]] \| None</code> | <code>None</code> | 变量路径、短名称或 <code>VariableInfo</code> 到值的映射；缺省为 <code>None</code>， 表示全部使用默认值或零。 |

**返回**

| 类型                | 说明                           |
| ------------------- | ------------------------------ |
| <code>ArrayT</code> | 按计划顺序排列的扁平后端向量。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | 当该空间不允许 <code>build</code> 时抛出。 |
| <code>KeyError</code> | 映射中出现未知路径、短名称或不属于当前视图的 <code>VariableInfo</code> 时抛出。 |
| <code>ValueError</code> | 当某个值无法转换为该变量的声明形状时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:246`

<a id="variableview-read"></a>

#### `read`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>read(flat: NDArray[NumpyDTypeT], *, by: Literal['name', 'path'] = 'name')</code> | <code>dict[str, NDArray[NumpyDTypeT]]</code> |
| <code>read(flat: ArrayT, *, by: Literal['name', 'path'] = 'name')</code> | <code>dict[str, ArrayT]</code> |

把扁平向量切分为变量字典，并恢复声明的维度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>flat</code> | <code>NDArray[NumpyDTypeT] \| ArrayT</code> | <code>—</code> | 按计划顺序排列的扁平向量。 |
| <code>by</code> | <code>Literal['name', 'path']</code> | <code>'name'</code> | 返回字典的键类型，<code>"name"</code> 用短名称，<code>"path"</code> 用完整路径， 默认为 <code>"name"</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, NDArray[NumpyDTypeT]] \| dict[str, ArrayT]</code> | 短名称或完整路径到切片值的字典，多维变量已重塑回声明维度。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | 当该空间不允许 <code>read</code> 时抛出。 |
| <code>ValueError</code> | 当 <code>by</code> 不是 <code>"name"</code> 或 <code>"path"</code>，或扁平向量长度不符时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:311`

<a id="variableview-default"></a>

#### `default`

```python
def default() -> ArrayT
```

返回参数空间默认值的扁平向量。

**返回**

| 类型                | 说明                           |
| ------------------- | ------------------------------ |
| <code>ArrayT</code> | 按计划顺序排列的默认参数向量。 |

**异常**

| 类型                   | 说明                                         |
| ---------------------- | -------------------------------------------- |
| <code>TypeError</code> | 当该空间不是参数空间 <code>p</code> 时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:369`

<a id="variableview-slice_for"></a>

#### `slice_for`

```python
def slice_for(key_or_name: str) -> slice
```

返回指定变量在扁平向量中的切片。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>key_or_name</code> | <code>str</code> | <code>—</code> | 变量的完整路径或短名称。 |

**返回**

| 类型               | 说明                                       |
| ------------------ | ------------------------------------------ |
| <code>slice</code> | 覆盖该变量元素的 <code>slice</code> 对象。 |

**异常**

| 类型                  | 说明                                 |
| --------------------- | ------------------------------------ |
| <code>KeyError</code> | 当路径与短名称都匹配不到变量时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:382`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/variable.py:133`
