# fly_ruler_core.codegen.casadi.spec

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

CasADi 第二阶段编译的按目标划分的配置。

三个规格刻意不继承同一个 dataclass：native Python、独立 C++ 与 PX4 模块的有效选项各不相同，拆成独立类型可以让非法组合无法构造，也不必存放用不到的可选字段。

## 公开成员

| 名称                                              | 类型     | 定义位置 |
| ------------------------------------------------- | -------- | -------- |
| [`NativeBuildType`](#nativebuildtype)             | 类型别名 | 本页     |
| [`NativeCodegenSpec`](#nativecodegenspec)         | 类       | 本页     |
| [`CppProjectCodegenSpec`](#cppprojectcodegenspec) | 类       | 本页     |
| [`Px4ModuleCodegenSpec`](#px4modulecodegenspec)   | 类       | 本页     |
| [`CodegenSpec`](#codegenspec)                     | 类型别名 | 本页     |

## 定义

<a id="nativebuildtype"></a>

### `NativeBuildType`

```python
type NativeBuildType = Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel']
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:16`

<a id="nativecodegenspec"></a>

### `NativeCodegenSpec`

```python
class NativeCodegenSpec(batch_size: int = 1, num_threads: int | None = None, build_type: NativeBuildType = 'Release', cache_policy: ArtifactCachePolicy = 'reuse', verbosity: CompilationVerbosity = 'quiet', color: bool = True)
```

影响编译出的 pybind11 模块内容及其缓存键的选项。

<a id="nativecodegenspec-target"></a>

#### `target`

```python
target: Literal['native_python'] = field(default='native_python', init=False)
```

固定目标标识，由类本身决定，不作为构造参数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:23`

<a id="nativecodegenspec-batch_size"></a>

#### `batch_size`

```python
batch_size: int = 1
```

批处理规模，决定标量还是批处理 wrapper ABI。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:25`

<a id="nativecodegenspec-num_threads"></a>

#### `num_threads`

```python
num_threads: int | None = None
```

批处理循环的线程数；`None` 表示单线程。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:27`

<a id="nativecodegenspec-build_type"></a>

#### `build_type`

```python
build_type: NativeBuildType = 'Release'
```

CMake 构建类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:29`

<a id="nativecodegenspec-cache_policy"></a>

#### `cache_policy`

```python
cache_policy: ArtifactCachePolicy = 'reuse'
```

本阶段的 artifact 缓存策略。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:31`

<a id="nativecodegenspec-verbosity"></a>

#### `verbosity`

```python
verbosity: CompilationVerbosity = 'quiet'
```

编译报告的详细程度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:33`

<a id="nativecodegenspec-color"></a>

#### `color`

```python
color: bool = True
```

是否在编译报告里输出颜色。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:35`

<a id="nativecodegenspec-__init__"></a>

#### `__init__`

```python
def __init__(batch_size: int = 1, num_threads: int | None = None, build_type: NativeBuildType = 'Release', cache_policy: ArtifactCachePolicy = 'reuse', verbosity: CompilationVerbosity = 'quiet', color: bool = True) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:19`

<a id="cppprojectcodegenspec"></a>

### `CppProjectCodegenSpec`

```python
class CppProjectCodegenSpec(output_dir: Path, project_name: str = 'flyruler_model', verbosity: CompilationVerbosity = 'quiet', color: bool = True)
```

把模型导出为可移植、可编辑的 CMake 源码工程的配置。

<a id="cppprojectcodegenspec-target"></a>

#### `target`

```python
target: Literal['cpp_project'] = field(default='cpp_project', init=False)
```

固定目标标识，由类本身决定，不作为构造参数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:66`

<a id="cppprojectcodegenspec-output_dir"></a>

#### `output_dir`

```python
output_dir: Path
```

用户可编辑工程副本的落地目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:68`

<a id="cppprojectcodegenspec-project_name"></a>

#### `project_name`

```python
project_name: str = 'flyruler_model'
```

CMake 工程名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:70`

<a id="cppprojectcodegenspec-verbosity"></a>

#### `verbosity`

```python
verbosity: CompilationVerbosity = 'quiet'
```

生成报告的详细程度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:72`

<a id="cppprojectcodegenspec-color"></a>

#### `color`

```python
color: bool = True
```

是否在报告里输出颜色。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:74`

<a id="cppprojectcodegenspec-__init__"></a>

#### `__init__`

```python
def __init__(output_dir: Path, project_name: str = 'flyruler_model', verbosity: CompilationVerbosity = 'quiet', color: bool = True) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:62`

<a id="px4modulecodegenspec"></a>

### `Px4ModuleCodegenSpec`

```python
class Px4ModuleCodegenSpec(output_dir: Path, project_name: str = 'flyruler_model', module_name: str = 'flyruler_model', verbosity: CompilationVerbosity = 'quiet', color: bool = True)
```

把模型导出为 PX4 树外外部模块源码工程的配置。

<a id="px4modulecodegenspec-target"></a>

#### `target`

```python
target: Literal['px4_module'] = field(default='px4_module', init=False)
```

固定目标标识，由类本身决定，不作为构造参数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:82`

<a id="px4modulecodegenspec-output_dir"></a>

#### `output_dir`

```python
output_dir: Path
```

用户可编辑工程副本的落地目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:84`

<a id="px4modulecodegenspec-project_name"></a>

#### `project_name`

```python
project_name: str = 'flyruler_model'
```

CMake 工程名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:86`

<a id="px4modulecodegenspec-module_name"></a>

#### `module_name`

```python
module_name: str = 'flyruler_model'
```

PX4 模块名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:88`

<a id="px4modulecodegenspec-verbosity"></a>

#### `verbosity`

```python
verbosity: CompilationVerbosity = 'quiet'
```

生成报告的详细程度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:90`

<a id="px4modulecodegenspec-color"></a>

#### `color`

```python
color: bool = True
```

是否在报告里输出颜色。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:92`

<a id="px4modulecodegenspec-__init__"></a>

#### `__init__`

```python
def __init__(output_dir: Path, project_name: str = 'flyruler_model', module_name: str = 'flyruler_model', verbosity: CompilationVerbosity = 'quiet', color: bool = True) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:78`

<a id="codegenspec"></a>

### `CodegenSpec`

```python
type CodegenSpec = NativeCodegenSpec | CppProjectCodegenSpec | Px4ModuleCodegenSpec
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/spec.py:96`
