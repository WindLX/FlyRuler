# fly_ruler_core.targets

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`torch`](#torch)                         | 属性 | 本页     |
| [`TorchTarget`](#torchtarget)             | 类   | 本页     |
| [`numpy`](#numpy)                         | 属性 | 本页     |
| [`jax`](#jax)                             | 属性 | 本页     |
| [`casadi`](#casadi)                       | 属性 | 本页     |
| [`PythonTarget`](#pythontarget)           | 类   | 本页     |
| [`NativeTarget`](#nativetarget)           | 类   | 本页     |
| [`NativeBatchTarget`](#nativebatchtarget) | 类   | 本页     |
| [`CppTarget`](#cpptarget)                 | 类   | 本页     |
| [`Px4Target`](#px4target)                 | 类   | 本页     |

## 定义

<a id="torch"></a>

### `torch`

```python
fr.targets.torch
```

使用 CPU、float32 的 PyTorch 目标；需要安装 torch extra。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:126`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:40`

<a id="torchtarget-dtype"></a>

#### `dtype`

```python
dtype: Literal['float32', 'float64'] = 'float32'
```

该模型的计算精度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:42`

<a id="torchtarget-__init__"></a>

#### `__init__`

```python
def __init__(device: str = 'cpu', dtype: Literal['float32', 'float64'] = 'float32') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:31`

<a id="numpy"></a>

### `numpy`

```python
fr.targets.numpy
```

使用 NumPy 后端编译 Python 模型的目标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:119`

<a id="jax"></a>

### `jax`

```python
fr.targets.jax
```

使用 JAX 后端编译 Python 模型的目标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:121`

<a id="casadi"></a>

### `casadi`

```python
fr.targets.casadi
```

使用 CasADi 后端编译 Python 模型的目标。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:123`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:27`

<a id="pythontarget-__init__"></a>

#### `__init__`

```python
def __init__(backend: Backend[ArrayT]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:19`

<a id="nativetarget"></a>

### `NativeTarget`

```python
class NativeTarget(build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release')
```

编译生成的标量 native Python 扩展。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>build_type</code> | <code>Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel']</code> | <code>'Release'</code> | CMake 构建类型，默认为 <code>"Release"</code>。 |

<a id="nativetarget-build_type"></a>

#### `build_type`

```python
build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release'
```

CMake 构建类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:58`

<a id="nativetarget-__init__"></a>

#### `__init__`

```python
def __init__(build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:50`

<a id="nativebatchtarget"></a>

### `NativeBatchTarget`

```python
class NativeBatchTarget(batch_size: int, num_threads: int | None = None, build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release')
```

编译支持固定批量维度的 native Python 扩展。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>batch_size</code> | <code>int</code> | <code>—</code> | 每次调用处理的模型实例数，必须大于零。 |
| <code>num_threads</code> | <code>int \| None</code> | <code>None</code> | OpenMP 工作线程数；<code>None</code> 使用构建器的默认值。 |
| <code>build_type</code> | <code>Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel']</code> | <code>'Release'</code> | CMake 构建类型，默认为 <code>"Release"</code>。 |

<a id="nativebatchtarget-batch_size"></a>

#### `batch_size`

```python
batch_size: int
```

每次调用处理的模型实例数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:76`

<a id="nativebatchtarget-num_threads"></a>

#### `num_threads`

```python
num_threads: int | None = None
```

OpenMP 工作线程数；`None` 使用构建器的默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:78`

<a id="nativebatchtarget-build_type"></a>

#### `build_type`

```python
build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release'
```

CMake 构建类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:80`

<a id="nativebatchtarget-__init__"></a>

#### `__init__`

```python
def __init__(batch_size: int, num_threads: int | None = None, build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:66`

<a id="cpptarget"></a>

### `CppTarget`

```python
class CppTarget(project_name: str = 'flyruler_model')
```

生成可独立构建的 C++ 工程。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>project_name</code> | <code>str</code> | <code>'flyruler_model'</code> | 生成工程使用的项目名，默认为 <code>"flyruler_model"</code>。 |

<a id="cpptarget-project_name"></a>

#### `project_name`

```python
project_name: str = 'flyruler_model'
```

生成工程使用的项目名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:100`

<a id="cpptarget-__init__"></a>

#### `__init__`

```python
def __init__(project_name: str = 'flyruler_model') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:92`

<a id="px4target"></a>

### `Px4Target`

```python
class Px4Target(project_name: str = 'flyruler_model', module_name: str = 'flyruler_model')
```

生成 PX4 模块工程。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>project_name</code> | <code>str</code> | <code>'flyruler_model'</code> | 工程目录名称，默认为 <code>"flyruler_model"</code>。 |
| <code>module_name</code> | <code>str</code> | <code>'flyruler_model'</code> | PX4 模块标识，默认为 <code>"flyruler_model"</code>。 |

<a id="px4target-project_name"></a>

#### `project_name`

```python
project_name: str = 'flyruler_model'
```

工程目录名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:113`

<a id="px4target-module_name"></a>

#### `module_name`

```python
module_name: str = 'flyruler_model'
```

PX4 模块标识。

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:115`

<a id="px4target-__init__"></a>

#### `__init__`

```python
def __init__(project_name: str = 'flyruler_model', module_name: str = 'flyruler_model') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:104`
