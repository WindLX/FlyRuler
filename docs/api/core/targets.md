# fly_ruler_core.targets

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

目标请求：选择生成形态、资源部署和本机构建设置，不持有运行实例。

## 公开成员

| 名称                                        | 类型     | 定义位置 |
| ------------------------------------------- | -------- | -------- |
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

<a id="numpy"></a>

### `numpy`

```python
targets.numpy
```

使用 NumPy 后端编译 Python 模型的目标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:209`

<a id="jax"></a>

### `jax`

```python
targets.jax
```

使用 JAX 后端编译 Python 模型的目标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:211`

<a id="casadi"></a>

### `casadi`

```python
targets.casadi
```

使用 CasADi 后端编译 Python 模型的目标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:213`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:48`

<a id="pythontarget-__init__"></a>

#### `__init__`

```python
def __init__(backend: Backend[ArrayT]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:40`

<a id="nativebuildoptions"></a>

### `NativeBuildOptions`

```python
class NativeBuildOptions(cmake_args: tuple[str, ...] = ())
```

Native的有序CMake configure参数；调度与输出由OperationContext控制。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cmake_args</code> | <code>tuple[str, ...]</code> | <code>()</code> | 不经shell分词的argv序列，支持-G/-A/-T、-D、-C及普通configure选项。 顺序参与缓存身份；含空格的flags或路径放在单个元素中。 源/构建目录、Python解释器、输出目录和build_type由库管理，不能直接覆盖。 -C与toolchain是可信的可执行脚本，工具链探测及实际配置均可执行它们。 |

**异常**

| 类型                    | 说明                      |
| ----------------------- | ------------------------- |
| <code>TypeError</code>  | 参数不是tuple[str, ...]。 |
| <code>ValueError</code> | 参数含NUL字符。           |

<a id="nativebuildoptions-cmake_args"></a>

#### `cmake_args`

```python
cmake_args: tuple[str, ...] = ()
```

CMake configure的用户argv；完整序列及显式脚本内容参与目标身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:67`

<a id="nativebuildoptions-__init__"></a>

#### `__init__`

```python
def __init__(cmake_args: tuple[str, ...] = ()) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:52`

<a id="denormalmode"></a>

### `DenormalMode`

```python
type DenormalMode = Literal['inherit', 'flush_to_zero']
```

subnormal执行策略：继承线程环境，或在支持的目标上作用域内清零。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:23`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:91`

<a id="nativetarget-build"></a>

#### `build`

```python
build: NativeBuildOptions = field(default_factory=NativeBuildOptions)
```

CMake 配置与构建选项。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:93`

<a id="nativetarget-resource_mode"></a>

#### `resource_mode`

```python
resource_mode: Literal['external_npz', 'embedded'] = 'external_npz'
```

固定只读资源的部署方式。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:95`

<a id="nativetarget-denormal_mode"></a>

#### `denormal_mode`

```python
denormal_mode: DenormalMode = 'inherit'
```

subnormal算术策略；不改变模型表达式，不影响其他backend。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:98`

<a id="nativetarget-__init__"></a>

#### `__init__`

```python
def __init__(build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release', build: NativeBuildOptions = NativeBuildOptions(), resource_mode: Literal['external_npz', 'embedded'] = 'external_npz', denormal_mode: DenormalMode = 'inherit') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:80`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:125`

<a id="nativebatchtarget-num_threads"></a>

#### `num_threads`

```python
num_threads: int | None = None
```

OpenMP 工作线程数；`None` 使用构建器的默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:127`

<a id="nativebatchtarget-build_type"></a>

#### `build_type`

```python
build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release'
```

CMake 构建类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:129`

<a id="nativebatchtarget-build"></a>

#### `build`

```python
build: NativeBuildOptions = field(default_factory=NativeBuildOptions)
```

CMake 配置与构建选项。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:131`

<a id="nativebatchtarget-resource_mode"></a>

#### `resource_mode`

```python
resource_mode: Literal['external_npz', 'embedded'] = 'external_npz'
```

固定只读资源的部署方式；batch共享不可变资源。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:133`

<a id="nativebatchtarget-denormal_mode"></a>

#### `denormal_mode`

```python
denormal_mode: DenormalMode = 'inherit'
```

subnormal算术策略；不改变模型表达式，不影响其他backend。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:136`

<a id="nativebatchtarget-__init__"></a>

#### `__init__`

```python
def __init__(batch_size: int, num_threads: int | None = None, build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release', build: NativeBuildOptions = NativeBuildOptions(), resource_mode: Literal['external_npz', 'embedded'] = 'external_npz', denormal_mode: DenormalMode = 'inherit') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:112`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:164`

<a id="cpptarget-resource_mode"></a>

#### `resource_mode`

```python
resource_mode: Literal['external_npz', 'embedded'] = 'external_npz'
```

固定只读资源的部署方式。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:166`

<a id="cpptarget-denormal_mode"></a>

#### `denormal_mode`

```python
denormal_mode: DenormalMode = 'inherit'
```

subnormal算术策略；不改变模型表达式，不影响其他backend。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:169`

<a id="cpptarget-__init__"></a>

#### `__init__`

```python
def __init__(project_name: str = 'flyruler_model', resource_mode: Literal['external_npz', 'embedded'] = 'external_npz', denormal_mode: DenormalMode = 'inherit') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:154`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:190`

<a id="px4target-module_name"></a>

#### `module_name`

```python
module_name: str = 'flyruler_model'
```

PX4 模块标识。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:192`

<a id="px4target-resource_mode"></a>

#### `resource_mode`

```python
resource_mode: Literal['external_npz', 'embedded'] = 'embedded'
```

默认直接链接固定资源；外置模式需目标文件系统支持。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:194`

<a id="px4target-denormal_mode"></a>

#### `denormal_mode`

```python
denormal_mode: DenormalMode = 'inherit'
```

PX4当前只接受inherit，不修改执行线程的浮点环境。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:197`

<a id="px4target-__init__"></a>

#### `__init__`

```python
def __init__(project_name: str = 'flyruler_model', module_name: str = 'flyruler_model', resource_mode: Literal['external_npz', 'embedded'] = 'embedded', denormal_mode: DenormalMode = 'inherit') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:179`
