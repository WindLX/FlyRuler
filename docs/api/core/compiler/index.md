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

<a id="compiler-__init__"></a>

#### `__init__`

```python
def __init__(spec: CompilerSpec | None = None)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:110`

<a id="compiler-spec"></a>

#### `spec`

```python
spec = spec or CompilerSpec()
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:111`

<a id="compiler-compile"></a>

#### `compile`

```python
def compile(source: PyIrBuilder, *, target: object = numpy) -> object
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:141`

<a id="compiler-convert"></a>

#### `convert`

```python
def convert(model: CasadiModel, *, target: NativeTarget | NativeBatchTarget) -> NativeModel | BatchModel
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:539`

<a id="compiler-export"></a>

#### `export`

```python
def export(source: PyIrBuilder | CasadiModel, *, target: CppTarget | Px4Target, output_dir: Path, overwrite: bool = False) -> CodegenProject
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:820`

<a id="compiler-save"></a>

#### `save`

```python
def save(model: CompiledModel[ArrayT] | BatchModel, *, output_dir: str | Path, overwrite: bool = False) -> Artifact
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:857`

<a id="compiler-inspect"></a>

#### `inspect`

```python
def inspect(path: str | Path) -> ArtifactInfo
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:868`

<a id="compiler-load"></a>

#### `load`

```python
def load(path: str | Path, *, target: _BuiltinTarget[Literal['numpy']] | _BuiltinTarget[Literal['jax']] | _BuiltinTarget[Literal['casadi']] | PythonTarget[ArrayT] | NativeTarget | NativeBatchTarget) -> CompiledModel[NumpyArray] | CompiledModel[JaxArray] | CasadiModel | NativeModel | BatchModel | CompiledModel[ArrayT]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:900`

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:109`

<a id="compilerspec"></a>

### `CompilerSpec`

```python
class CompilerSpec(integrator: str = 'euler', so3_integrator: SO3Integrator = 'rkmk', dt: float = 0.01, artifact_dir: Path = Path('build/flyruler'), cache_policy: ArtifactCachePolicy = 'reuse', verbosity: CompilationVerbosity = 'quiet', color: bool = True)
```

<a id="compilerspec-integrator"></a>

#### `integrator`

```python
integrator: str = 'euler'
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:88`

<a id="compilerspec-so3_integrator"></a>

#### `so3_integrator`

```python
so3_integrator: SO3Integrator = 'rkmk'
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:89`

<a id="compilerspec-dt"></a>

#### `dt`

```python
dt: float = 0.01
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:90`

<a id="compilerspec-artifact_dir"></a>

#### `artifact_dir`

```python
artifact_dir: Path = field(default_factory=lambda: Path('build/flyruler'))
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:91`

<a id="compilerspec-cache_policy"></a>

#### `cache_policy`

```python
cache_policy: ArtifactCachePolicy = 'reuse'
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:92`

<a id="compilerspec-verbosity"></a>

#### `verbosity`

```python
verbosity: CompilationVerbosity = 'quiet'
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:93`

<a id="compilerspec-color"></a>

#### `color`

```python
color: bool = True
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:94`

<a id="compilerspec-__init__"></a>

#### `__init__`

```python
def __init__(integrator: str = 'euler', so3_integrator: SO3Integrator = 'rkmk', dt: float = 0.01, artifact_dir: Path = Path('build/flyruler'), cache_policy: ArtifactCachePolicy = 'reuse', verbosity: CompilationVerbosity = 'quiet', color: bool = True) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:86`
