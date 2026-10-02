# fly_ruler_core.targets

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`numpy`](#numpy)                         | 属性 | 本页     |
| [`jax`](#jax)                             | 属性 | 本页     |
| [`casadi`](#casadi)                       | 属性 | 本页     |
| [`PythonTarget`](#pythontarget)           | 类   | 本页     |
| [`NativeTarget`](#nativetarget)           | 类   | 本页     |
| [`NativeBatchTarget`](#nativebatchtarget) | 类   | 本页     |
| [`CppTarget`](#cpptarget)                 | 类   | 本页     |
| [`Px4Target`](#px4target)                 | 类   | 本页     |

## 定义

<a id="numpy"></a>

### `numpy`

```python
numpy: _BuiltinTarget[Literal['numpy']] = _BuiltinTarget('numpy')
```

<a id="numpy-name"></a>

#### `name`

```python
name: NameT
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:16`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:59`

<a id="jax"></a>

### `jax`

```python
jax: _BuiltinTarget[Literal['jax']] = _BuiltinTarget('jax')
```

<a id="jax-name"></a>

#### `name`

```python
name: NameT
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:16`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:60`

<a id="casadi"></a>

### `casadi`

```python
casadi: _BuiltinTarget[Literal['casadi']] = _BuiltinTarget('casadi')
```

<a id="casadi-name"></a>

#### `name`

```python
name: NameT
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:16`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:61`

<a id="pythontarget"></a>

### `PythonTarget`

```python
class PythonTarget(backend: Backend[ArrayT])
```

<a id="pythontarget-backend"></a>

#### `backend`

```python
backend: Backend[ArrayT]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:21`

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

<a id="nativetarget-build_type"></a>

#### `build_type`

```python
build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release'
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:26`

<a id="nativetarget-__init__"></a>

#### `__init__`

```python
def __init__(build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:24`

<a id="nativebatchtarget"></a>

### `NativeBatchTarget`

```python
class NativeBatchTarget(batch_size: int, num_threads: int | None = None, build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release')
```

<a id="nativebatchtarget-batch_size"></a>

#### `batch_size`

```python
batch_size: int
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:35`

<a id="nativebatchtarget-num_threads"></a>

#### `num_threads`

```python
num_threads: int | None = None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:36`

<a id="nativebatchtarget-build_type"></a>

#### `build_type`

```python
build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release'
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:37`

<a id="nativebatchtarget-__init__"></a>

#### `__init__`

```python
def __init__(batch_size: int, num_threads: int | None = None, build_type: Literal['Debug', 'Release', 'RelWithDebInfo', 'MinSizeRel'] = 'Release') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:33`

<a id="cpptarget"></a>

### `CppTarget`

```python
class CppTarget(project_name: str = 'flyruler_model')
```

<a id="cpptarget-project_name"></a>

#### `project_name`

```python
project_name: str = 'flyruler_model'
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:50`

<a id="cpptarget-__init__"></a>

#### `__init__`

```python
def __init__(project_name: str = 'flyruler_model') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:48`

<a id="px4target"></a>

### `Px4Target`

```python
class Px4Target(project_name: str = 'flyruler_model', module_name: str = 'flyruler_model')
```

<a id="px4target-project_name"></a>

#### `project_name`

```python
project_name: str = 'flyruler_model'
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:55`

<a id="px4target-module_name"></a>

#### `module_name`

```python
module_name: str = 'flyruler_model'
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:56`

<a id="px4target-__init__"></a>

#### `__init__`

```python
def __init__(project_name: str = 'flyruler_model', module_name: str = 'flyruler_model') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/targets.py:53`
