# fly_ruler_core.targets

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

## 公开成员

| 名称                                        | 类型     | 定义位置 |
| ------------------------------------------- | -------- | -------- |
| [`torch`](#torch)                           | 属性     | 本页     |
| [`TorchTarget`](#torchtarget)               | 类       | 本页     |
| [`numpy`](#numpy)                           | 属性     | 本页     |
| [`jax`](#jax)                               | 属性     | 本页     |
| [`casadi`](#casadi)                         | 属性     | 本页     |
| [`PythonTarget`](#pythontarget)             | 类       | 本页     |
| [`NativeBuildOptions`](#nativebuildoptions) | 类       | 本页     |
| [`DenormalMode`](#denormalmode)             | 类型别名 | 本页     |
| [`NativeTarget`](#nativetarget)             | 类       | 本页     |
| [`NativeBatchTarget`](#nativebatchtarget)   | 类       | 本页     |
| [`CppTarget`](#cpptarget)                   | 类       | 本页     |
| [`Px4Target`](#px4target)                   | 类       | 本页     |

## 定义

<a id="torch"></a>

### `torch`

```python
fr.targets.torch
```

使用 CPU、float32 的 PyTorch 目标；需要安装 torch extra。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:250`

<a id="torchtarget"></a>

### `TorchTarget`

```python
class TorchTarget(device: str = 'cpu', dtype: Literal['float32', 'float64'] = 'float32')
```

生成可反向传播的 PyTorch 模型，设备和精度仅作用于该模型。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>device</code> | <code>str</code> | <code>'cpu'</code> | PyTorch 设备，例如 <code>"cpu"</code>、<code>"cuda"</code> 或 <code>"cuda:1"</code>。 |
| <code>dtype</code> | <code>Literal['float32', 'float64']</code> | <code>'float32'</code> | 计算精度，默认 <code>"float32"</code>，也可使用 <code>"float64"</code>。 |

<a id="torchtarget-device"></a>

#### `device`

```python
device: str = 'cpu'
```

该模型的张量设备。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:52`

<a id="torchtarget-dtype"></a>

#### `dtype`

```python
dtype: Literal['float32', 'float64'] = 'float32'
```

该模型的计算精度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:54`

<a id="torchtarget-__init__"></a>

#### `__init__`

```python
def __init__(device: str = 'cpu', dtype: Literal['float32', 'float64'] = 'float32') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:43`

<a id="numpy"></a>

### `numpy`

```python
fr.targets.numpy
```

使用 NumPy 后端编译 Python 模型的目标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:243`

<a id="jax"></a>

### `jax`

```python
fr.targets.jax
```

使用 JAX 后端编译 Python 模型的目标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:245`

<a id="casadi"></a>

### `casadi`

```python
fr.targets.casadi
```

使用 CasADi 后端编译 Python 模型的目标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:247`

<a id="pythontarget"></a>

### `PythonTarget`

```python
class PythonTarget(backend: Backend[ArrayT])
```

使用已注册 Python backend 的编译目标。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>backend</code> | <code>Backend[ArrayT]</code> | <code>—</code> | 提供代码生成与运行时数组操作的 backend。 |

<a id="pythontarget-backend"></a>

#### `backend`

```python
backend: Backend[ArrayT]
```

提供代码生成与运行时数组操作的 backend。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:39`

<a id="pythontarget-__init__"></a>

#### `__init__`

```python
def __init__(backend: Backend[ArrayT]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:31`

<a id="nativebuildoptions"></a>

### `NativeBuildOptions`

```python
class NativeBuildOptions(parallel_jobs: int | None = None, generator: str | None = None, verbose: bool = False, cmake_defines: Mapping[str, str] = dict(), stream_output: bool = True)
```

控制 native 的 CMake 配置与构建。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>parallel_jobs</code> | <code>int \| None</code> | <code>None</code> | 构建并发数；None 沿用 CMake 环境或默认值。 |
| <code>generator</code> | <code>str \| None</code> | <code>None</code> | CMake 生成器；None 沿用环境或 CMake 默认值。 |
| <code>verbose</code> | <code>bool</code> | <code>False</code> | 是否记录实际编译和链接命令，默认 False。 |
| <code>stream_output</code> | <code>bool</code> | <code>True</code> | 是否将 CMake 合并输出逐行同步到 stdout，默认 True；仍保存日志。 |
| <code>cmake_defines</code> | <code>Mapping[str, str]</code> | <code>dict()</code> | CMake 变量名到字符串值的映射，逐项传为 <code>-D</code> 参数。 可设置编译器、flags、LTO 与 toolchain 文件；构建类型由 target 控制。 |

> [!NOTE]
>
> generator 与 cmake_defines 参与 native 缓存身份；parallel_jobs、verbose 与 stream_output 只控制构建执行，不改变产物内容身份。构建并发不作用于 Python 模型分析。

**运算符**

| 运算符              | 方法                                  | 说明 |
| ------------------- | ------------------------------------- | ---- |
| <code>hash()</code> | <code>&#95;&#95;hash&#95;&#95;</code> | —    |

<a id="nativebuildoptions-parallel_jobs"></a>

#### `parallel_jobs`

```python
parallel_jobs: int | None = None
```

CMake 构建并发数；不影响模型分析或批量运行线程数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:80`

<a id="nativebuildoptions-generator"></a>

#### `generator`

```python
generator: str | None = None
```

CMake 生成器，例如 Ninja 或 Unix Makefiles。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:82`

<a id="nativebuildoptions-verbose"></a>

#### `verbose`

```python
verbose: bool = False
```

在构建日志中记录实际编译与链接命令。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:84`

<a id="nativebuildoptions-cmake_defines"></a>

#### `cmake_defines`

```python
cmake_defines: Mapping[str, str] = field(default_factory=dict)
```

CMake 配置变量；编译器与 flags 等设置参与 native 缓存键。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:86`

<a id="nativebuildoptions-stream_output"></a>

#### `stream_output`

```python
stream_output: bool = True
```

逐行同步 CMake stdout/stderr 到 stdout，同时保存完整日志。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:88`

<a id="nativebuildoptions-__init__"></a>

#### `__init__`

```python
def __init__(parallel_jobs: int | None = None, generator: str | None = None, verbose: bool = False, cmake_defines: Mapping[str, str] = dict(), stream_output: bool = True) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:62`

<a id="denormalmode"></a>

### `DenormalMode`

```python
type DenormalMode = Literal['inherit', 'flush_to_zero']
```

subnormal执行策略：继承线程环境，或在支持的目标上作用域内清零。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:11`

<a id="nativetarget"></a>

### `NativeTarget`

```python
class NativeTarget(build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release', build: NativeBuildOptions = NativeBuildOptions(), resource_mode: Literal['external_npz', 'embedded'] = 'external_npz', denormal_mode: DenormalMode = 'inherit')
```

编译生成的标量 native Python 扩展。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>build_type</code> | <code>Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel']</code> | <code>'Release'</code> | CMake 构建类型，默认为 <code>"Release"</code>。 |
| <code>build</code> | <code>NativeBuildOptions</code> | <code>NativeBuildOptions()</code> | CMake 配置与构建选项，默认沿用本机环境。 |
| <code>denormal_mode</code> | <code>DenormalMode</code> | <code>'inherit'</code> | inherit保留执行线程环境；flush_to_zero临时启用FTZ/DAZ。 |
| <code>resource_mode</code> | <code>Literal['external_npz', 'embedded']</code> | <code>'external_npz'</code> | external_npz 由 C++ 初始化加载；embedded 只读链接。 |

<a id="nativetarget-build_type"></a>

#### `build_type`

```python
build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release'
```

CMake 构建类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:129`

<a id="nativetarget-build"></a>

#### `build`

```python
build: NativeBuildOptions = field(default_factory=NativeBuildOptions)
```

CMake 配置与构建选项。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:131`

<a id="nativetarget-resource_mode"></a>

#### `resource_mode`

```python
resource_mode: Literal['external_npz', 'embedded'] = 'external_npz'
```

固定只读资源的部署方式。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:133`

<a id="nativetarget-denormal_mode"></a>

#### `denormal_mode`

```python
denormal_mode: DenormalMode = 'inherit'
```

subnormal算术策略；不改变模型表达式，不影响其他backend。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:136`

<a id="nativetarget-__init__"></a>

#### `__init__`

```python
def __init__(build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release', build: NativeBuildOptions = NativeBuildOptions(), resource_mode: Literal['external_npz', 'embedded'] = 'external_npz', denormal_mode: DenormalMode = 'inherit') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:118`

<a id="nativebatchtarget"></a>

### `NativeBatchTarget`

```python
class NativeBatchTarget(batch_size: int, num_threads: int | None = None, build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release', build: NativeBuildOptions = NativeBuildOptions(), resource_mode: Literal['external_npz', 'embedded'] = 'external_npz', denormal_mode: DenormalMode = 'inherit')
```

编译支持固定批量维度的 native Python 扩展。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>batch_size</code> | <code>int</code> | <code>—</code> | 每次调用处理的模型实例数，必须大于零。 |
| <code>num_threads</code> | <code>int \| None</code> | <code>None</code> | OpenMP 工作线程数；<code>None</code> 使用构建器的默认值。 |
| <code>build_type</code> | <code>Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel']</code> | <code>'Release'</code> | CMake 构建类型，默认为 <code>"Release"</code>。 |
| <code>build</code> | <code>NativeBuildOptions</code> | <code>NativeBuildOptions()</code> | CMake 配置与构建选项，默认沿用本机环境。 |
| <code>denormal_mode</code> | <code>DenormalMode</code> | <code>'inherit'</code> | inherit保留执行线程环境；flush_to_zero临时启用FTZ/DAZ。 |
| <code>resource_mode</code> | <code>Literal['external_npz', 'embedded']</code> | <code>'external_npz'</code> | external_npz 由 C++ 初始化加载；embedded 只读链接。 |

<a id="nativebatchtarget-batch_size"></a>

#### `batch_size`

```python
batch_size: int
```

每次调用处理的模型实例数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:162`

<a id="nativebatchtarget-num_threads"></a>

#### `num_threads`

```python
num_threads: int | None = None
```

OpenMP 工作线程数；`None` 使用构建器的默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:164`

<a id="nativebatchtarget-build_type"></a>

#### `build_type`

```python
build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release'
```

CMake 构建类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:166`

<a id="nativebatchtarget-build"></a>

#### `build`

```python
build: NativeBuildOptions = field(default_factory=NativeBuildOptions)
```

CMake 配置与构建选项。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:168`

<a id="nativebatchtarget-resource_mode"></a>

#### `resource_mode`

```python
resource_mode: Literal['external_npz', 'embedded'] = 'external_npz'
```

固定只读资源的部署方式；batch共享不可变资源。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:170`

<a id="nativebatchtarget-denormal_mode"></a>

#### `denormal_mode`

```python
denormal_mode: DenormalMode = 'inherit'
```

subnormal算术策略；不改变模型表达式，不影响其他backend。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:173`

<a id="nativebatchtarget-__init__"></a>

#### `__init__`

```python
def __init__(batch_size: int, num_threads: int | None = None, build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release', build: NativeBuildOptions = NativeBuildOptions(), resource_mode: Literal['external_npz', 'embedded'] = 'external_npz', denormal_mode: DenormalMode = 'inherit') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:149`

<a id="cpptarget"></a>

### `CppTarget`

```python
class CppTarget(project_name: str = 'flyruler_model', resource_mode: Literal['external_npz', 'embedded'] = 'external_npz', denormal_mode: DenormalMode = 'inherit')
```

生成可独立构建的 C++ 工程。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>project_name</code> | <code>str</code> | <code>'flyruler_model'</code> | 生成工程使用的项目名，默认为 <code>"flyruler_model"</code>。 |
| <code>denormal_mode</code> | <code>DenormalMode</code> | <code>'inherit'</code> | inherit保留执行线程环境；flush_to_zero临时启用FTZ/DAZ。 |
| <code>resource_mode</code> | <code>Literal['external_npz', 'embedded']</code> | <code>'external_npz'</code> | external_npz（默认）或 embedded，数学与公开调用相同。 |

<a id="cpptarget-project_name"></a>

#### `project_name`

```python
project_name: str = 'flyruler_model'
```

生成工程使用的项目名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:200`

<a id="cpptarget-resource_mode"></a>

#### `resource_mode`

```python
resource_mode: Literal['external_npz', 'embedded'] = 'external_npz'
```

固定只读资源的部署方式。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:202`

<a id="cpptarget-denormal_mode"></a>

#### `denormal_mode`

```python
denormal_mode: DenormalMode = 'inherit'
```

subnormal算术策略；不改变模型表达式，不影响其他backend。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:205`

<a id="cpptarget-__init__"></a>

#### `__init__`

```python
def __init__(project_name: str = 'flyruler_model', resource_mode: Literal['external_npz', 'embedded'] = 'external_npz', denormal_mode: DenormalMode = 'inherit') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:190`

<a id="px4target"></a>

### `Px4Target`

```python
class Px4Target(project_name: str = 'flyruler_model', module_name: str = 'flyruler_model', resource_mode: Literal['external_npz', 'embedded'] = 'embedded', denormal_mode: DenormalMode = 'inherit')
```

生成 PX4 模块工程。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>project_name</code> | <code>str</code> | <code>'flyruler_model'</code> | 工程目录名称，默认为 <code>"flyruler_model"</code>。 |
| <code>module_name</code> | <code>str</code> | <code>'flyruler_model'</code> | PX4 模块标识，默认为 <code>"flyruler_model"</code>。 |
| <code>denormal_mode</code> | <code>DenormalMode</code> | <code>'inherit'</code> | 当前只支持inherit，保留执行线程浮点环境。 |
| <code>resource_mode</code> | <code>Literal['external_npz', 'embedded']</code> | <code>'embedded'</code> | 默认 embedded；external_npz 需要文件系统及加载依赖。 |

<a id="px4target-project_name"></a>

#### `project_name`

```python
project_name: str = 'flyruler_model'
```

工程目录名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:225`

<a id="px4target-module_name"></a>

#### `module_name`

```python
module_name: str = 'flyruler_model'
```

PX4 模块标识。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:227`

<a id="px4target-resource_mode"></a>

#### `resource_mode`

```python
resource_mode: Literal['external_npz', 'embedded'] = 'embedded'
```

默认直接链接固定资源；外置模式需目标文件系统支持。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:229`

<a id="px4target-denormal_mode"></a>

#### `denormal_mode`

```python
denormal_mode: DenormalMode = 'inherit'
```

PX4当前只接受inherit，不修改执行线程的浮点环境。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:232`

<a id="px4target-__init__"></a>

#### `__init__`

```python
def __init__(project_name: str = 'flyruler_model', module_name: str = 'flyruler_model', resource_mode: Literal['external_npz', 'embedded'] = 'embedded', denormal_mode: DenormalMode = 'inherit') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:214`
