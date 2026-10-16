# fly_ruler_core.compiler

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

## 公开成员

| 名称                            | 类型 | 定义位置 |
| ------------------------------- | ---- | -------- |
| [`Compiler`](#compiler)         | 类   | 本页     |
| [`CompilerSpec`](#compilerspec) | 类   | 本页     |

## 定义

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
