# fly_ruler_core.backend_spec

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

把一种代码生成方言与一种运行时数组 ABI 连接的强类型边界。

本模块刻意保持轻依赖：既不导入可选的数值库，也不导入具体的生成器实现。 `backends.py` 用两个惰性工厂构造 `Backend`，Compiler 向它索取生成器，VariableView 把扁平向量打包委托给它的运行时代理。把两个工厂放在一起可以避免 CasADi 生成的模块被错误地配上 NumPy 的矩阵转换规则。

当可选依赖缺失时，`MissingBackend` 仍保证公开命名空间可导入，但它不是回退后端：任何操作都会立刻抛出安装错误，FlyRuler 不会靠静默切换后端来改变数值语义。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`Backend`](#backend)                   | 类   | 本页     |
| [`BackendGenerator`](#backendgenerator) | 类   | 本页     |
| [`MissingBackend`](#missingbackend)     | 类   | 本页     |
| [`RuntimeOps`](#runtimeops)             | 类   | 本页     |

## 定义

<a id="backend"></a>

### `Backend`

```python
class Backend(name: str, codegen_factory: Callable[[], BackendGenerator[ArrayT]], runtime_factory: Callable[[], type[RuntimeOps[ArrayT]]])
```

配对好的代码生成后端与运行时后端。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 后端名称，如 "numpy"、"jax"、"casadi"。 |
| <code>codegen_factory</code> | <code>Callable[[], BackendGenerator[ArrayT]]</code> | <code>—</code> | 惰性返回模块生成器的工厂。 |
| <code>runtime_factory</code> | <code>Callable[[], type[RuntimeOps[ArrayT]]]</code> | <code>—</code> | 惰性返回运行时操作类的工厂。 |

<a id="backend-name"></a>

#### `name`

```python
name: str
```

后端名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:196`

<a id="backend-codegen_factory"></a>

#### `codegen_factory`

```python
codegen_factory: Callable[[], BackendGenerator[ArrayT]]
```

返回模块生成器的惰性工厂。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:198`

<a id="backend-runtime_factory"></a>

#### `runtime_factory`

```python
runtime_factory: Callable[[], type[RuntimeOps[ArrayT]]]
```

返回运行时操作类的惰性工厂。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:200`

<a id="backend-runtime"></a>

#### `runtime`

```python
runtime: RuntimeOps[ArrayT]
```

返回运行时操作实例，首次访问时构造并缓存。

**返回**

| 类型                            | 说明             |
| ------------------------------- | ---------------- |
| <code>RuntimeOps[ArrayT]</code> | 运行时操作实例。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:205`

<a id="backend-array"></a>

#### `array`

```python
def array(data: BuildValue[ArrayT], shape: tuple[int, ...]) -> ArrayT
```

按给定形状构造后端数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[ArrayT]</code> | <code>—</code> | 数组初值。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状。 |

**返回**

| 类型                | 说明           |
| ------------------- | -------------- |
| <code>ArrayT</code> | 后端原生数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:217`

<a id="backend-zeros"></a>

#### `zeros`

```python
def zeros(shape: tuple[int, ...]) -> ArrayT
```

构造全零后端数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 数组形状。 |

**返回**

| 类型                | 说明       |
| ------------------- | ---------- |
| <code>ArrayT</code> | 全零数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:229`

<a id="backend-flatten"></a>

#### `flatten`

```python
def flatten(x: ArrayT) -> ArrayT
```

把数组展平成一维。

**参数**

| 名称           | 类型                | 默认值         | 说明       |
| -------------- | ------------------- | -------------- | ---------- |
| <code>x</code> | <code>ArrayT</code> | <code>—</code> | 输入数组。 |

**返回**

| 类型                | 说明       |
| ------------------- | ---------- |
| <code>ArrayT</code> | 一维数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:240`

<a id="backend-reshape"></a>

#### `reshape`

```python
def reshape(x: ArrayT, shape: tuple[int, ...]) -> ArrayT
```

在不复制数据的前提下重排数组形状。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>ArrayT</code> | <code>—</code> | 输入数组。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状。 |

**返回**

| 类型                | 说明           |
| ------------------- | -------------- |
| <code>ArrayT</code> | 重排后的数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:251`

<a id="backend-slice"></a>

#### `slice`

```python
def slice(x: ArrayT, start: int, stop: int) -> ArrayT
```

取数组的半开区间切片。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>ArrayT</code> | <code>—</code> | 输入数组。 |
| <code>start</code> | <code>int</code> | <code>—</code> | 起始下标（含）。 |
| <code>stop</code> | <code>int</code> | <code>—</code> | 结束下标（不含）。 |

**返回**

| 类型                | 说明       |
| ------------------- | ---------- |
| <code>ArrayT</code> | 切片结果。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:263`

<a id="backend-size"></a>

#### `size`

```python
def size(x: ArrayT) -> int
```

返回数组的元素总数。

**参数**

| 名称           | 类型                | 默认值         | 说明       |
| -------------- | ------------------- | -------------- | ---------- |
| <code>x</code> | <code>ArrayT</code> | <code>—</code> | 输入数组。 |

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 元素个数。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:276`

<a id="backend-concatenate"></a>

#### `concatenate`

```python
def concatenate(arrays: list[ArrayT], axis: int = 0) -> ArrayT
```

沿指定轴拼接多个数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>arrays</code> | <code>list[ArrayT]</code> | <code>—</code> | 待拼接的数组列表。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 拼接轴，默认 0。 |

**返回**

| 类型                | 说明       |
| ------------------- | ---------- |
| <code>ArrayT</code> | 拼接结果。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:287`

<a id="backend-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(data: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray
```

把后端数组转换成宿主侧 NumPy 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[ArrayT]</code> | <code>—</code> | 待转换的值。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否返回可写副本，默认 True。 |

**返回**

| 类型                    | 说明         |
| ----------------------- | ------------ |
| <code>NumpyArray</code> | NumPy 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:299`

<a id="backend-create_codegen"></a>

#### `create_codegen`

```python
def create_codegen() -> BackendGenerator[ArrayT]
```

构造该后端的模块生成器。

**返回**

| 类型                                  | 说明                 |
| ------------------------------------- | -------------------- |
| <code>BackendGenerator[ArrayT]</code> | 新的模块生成器实例。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:311`

<a id="backend-__init__"></a>

#### `__init__`

```python
def __init__(name: str, codegen_factory: Callable[[], BackendGenerator[ArrayT]], runtime_factory: Callable[[], type[RuntimeOps[ArrayT]]]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:186`

<a id="backendgenerator"></a>

### `BackendGenerator`

```python
class BackendGenerator(Protocol[ArrayT])
```

由 Python 模块生成器实现的内部编译边界。

<a id="backendgenerator-compile"></a>

#### `compile`

```python
def compile(plan: PyCompiledPlan, resource_map: ResourceMap | None = None, dt: float = 0.01, integrator: str = 'euler', so3_integrator: SO3Integrator = 'rkmk') -> GeneratedModule[ArrayT]
```

把编译计划降级为指定后端方言的生成模块。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>plan</code> | <code>PyCompiledPlan</code> | <code>—</code> | Rust 产出的编译计划。 |
| <code>resource_map</code> | <code>ResourceMap \| None</code> | <code>None</code> | 资源名到实现的映射，默认 None。 |
| <code>dt</code> | <code>float</code> | <code>0.01</code> | 离散化步长（秒），默认 0.01。 |
| <code>integrator</code> | <code>str</code> | <code>'euler'</code> | 连续系统积分方法，默认 "euler"。 |
| <code>so3_integrator</code> | <code>SO3Integrator</code> | <code>'rkmk'</code> | SO(3) 流形积分方式，默认 "rkmk"。 |

**返回**

| 类型                                 | 说明                                 |
| ------------------------------------ | ------------------------------------ |
| <code>GeneratedModule[ArrayT]</code> | 生成的后端模块，含源码与各函数句柄。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:33`

<a id="backendgenerator-restore"></a>

#### `restore`

```python
def restore(plan: PyCompiledPlan, source_code: str, resource_map: ResourceMap | None = None) -> GeneratedModule[ArrayT]
```

用已有源码恢复生成模块，而不重新生成代码。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>plan</code> | <code>PyCompiledPlan</code> | <code>—</code> | Rust 产出的编译计划。 |
| <code>source_code</code> | <code>str</code> | <code>—</code> | 之前生成的模块源码。 |
| <code>resource_map</code> | <code>ResourceMap \| None</code> | <code>None</code> | 资源名到实现的映射，默认 None。 |

**返回**

| 类型                                 | 说明               |
| ------------------------------------ | ------------------ |
| <code>GeneratedModule[ArrayT]</code> | 恢复出的后端模块。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:55`

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:30`

<a id="missingbackend"></a>

### `MissingBackend`

```python
class MissingBackend(name: str)
```

可选后端未安装时代替它的占位对象。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 缺失的后端名称，如 "jax"、"casadi"。 |

<a id="missingbackend-name"></a>

#### `name`

```python
name: str
```

缺失的后端名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:328`

<a id="missingbackend-runtime"></a>

#### `runtime`

```python
runtime: RuntimeOps[ArrayT]
```

占位实现，访问时提示安装缺失后端。

**返回**

| 类型                            | 说明                                     |
| ------------------------------- | ---------------------------------------- |
| <code>RuntimeOps[ArrayT]</code> | 运行时操作实例，但占位实现不会正常返回。 |

**异常**

| 类型                     | 说明             |
| ------------------------ | ---------------- |
| <code>ImportError</code> | 后端依赖未安装。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:341`

<a id="missingbackend-array"></a>

#### `array`

```python
def array(data: BuildValue[ArrayT], shape: tuple[int, ...]) -> ArrayT
```

占位实现，提示安装缺失后端。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[ArrayT]</code> | <code>—</code> | 数组初值。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状。 |

**返回**

| 类型                | 说明                                   |
| ------------------- | -------------------------------------- |
| <code>ArrayT</code> | 后端原生数组，但占位实现不会正常返回。 |

**异常**

| 类型                     | 说明             |
| ------------------------ | ---------------- |
| <code>ImportError</code> | 后端依赖未安装。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:352`

<a id="missingbackend-zeros"></a>

#### `zeros`

```python
def zeros(shape: tuple[int, ...]) -> ArrayT
```

占位实现，提示安装缺失后端。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 数组形状。 |

**返回**

| 类型                | 说明                               |
| ------------------- | ---------------------------------- |
| <code>ArrayT</code> | 全零数组，但占位实现不会正常返回。 |

**异常**

| 类型                     | 说明             |
| ------------------------ | ---------------- |
| <code>ImportError</code> | 后端依赖未安装。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:367`

<a id="missingbackend-flatten"></a>

#### `flatten`

```python
def flatten(x: ArrayT) -> ArrayT
```

占位实现，提示安装缺失后端。

**参数**

| 名称           | 类型                | 默认值         | 说明       |
| -------------- | ------------------- | -------------- | ---------- |
| <code>x</code> | <code>ArrayT</code> | <code>—</code> | 输入数组。 |

**返回**

| 类型                | 说明                               |
| ------------------- | ---------------------------------- |
| <code>ArrayT</code> | 一维数组，但占位实现不会正常返回。 |

**异常**

| 类型                     | 说明             |
| ------------------------ | ---------------- |
| <code>ImportError</code> | 后端依赖未安装。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:381`

<a id="missingbackend-reshape"></a>

#### `reshape`

```python
def reshape(x: ArrayT, shape: tuple[int, ...]) -> ArrayT
```

占位实现，提示安装缺失后端。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>ArrayT</code> | <code>—</code> | 输入数组。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状。 |

**返回**

| 类型                | 说明                                   |
| ------------------- | -------------------------------------- |
| <code>ArrayT</code> | 重排后的数组，但占位实现不会正常返回。 |

**异常**

| 类型                     | 说明             |
| ------------------------ | ---------------- |
| <code>ImportError</code> | 后端依赖未安装。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:395`

<a id="missingbackend-slice"></a>

#### `slice`

```python
def slice(x: ArrayT, start: int, stop: int) -> ArrayT
```

占位实现，提示安装缺失后端。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>ArrayT</code> | <code>—</code> | 输入数组。 |
| <code>start</code> | <code>int</code> | <code>—</code> | 起始下标（含）。 |
| <code>stop</code> | <code>int</code> | <code>—</code> | 结束下标（不含）。 |

**返回**

| 类型                | 说明                               |
| ------------------- | ---------------------------------- |
| <code>ArrayT</code> | 切片结果，但占位实现不会正常返回。 |

**异常**

| 类型                     | 说明             |
| ------------------------ | ---------------- |
| <code>ImportError</code> | 后端依赖未安装。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:410`

<a id="missingbackend-size"></a>

#### `size`

```python
def size(x: ArrayT) -> int
```

占位实现，提示安装缺失后端。

**参数**

| 名称           | 类型                | 默认值         | 说明       |
| -------------- | ------------------- | -------------- | ---------- |
| <code>x</code> | <code>ArrayT</code> | <code>—</code> | 输入数组。 |

**返回**

| 类型             | 说明                               |
| ---------------- | ---------------------------------- |
| <code>int</code> | 元素个数，但占位实现不会正常返回。 |

**异常**

| 类型                     | 说明             |
| ------------------------ | ---------------- |
| <code>ImportError</code> | 后端依赖未安装。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:426`

<a id="missingbackend-concatenate"></a>

#### `concatenate`

```python
def concatenate(arrays: list[ArrayT], axis: int = 0) -> ArrayT
```

占位实现，提示安装缺失后端。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>arrays</code> | <code>list[ArrayT]</code> | <code>—</code> | 待拼接的数组列表。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 拼接轴，默认 0。 |

**返回**

| 类型                | 说明                               |
| ------------------- | ---------------------------------- |
| <code>ArrayT</code> | 拼接结果，但占位实现不会正常返回。 |

**异常**

| 类型                     | 说明             |
| ------------------------ | ---------------- |
| <code>ImportError</code> | 后端依赖未安装。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:440`

<a id="missingbackend-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(data: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray
```

占位实现，提示安装缺失后端。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[ArrayT]</code> | <code>—</code> | 待转换的值。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否返回可写副本，默认 True。 |

**返回**

| 类型                    | 说明                                 |
| ----------------------- | ------------------------------------ |
| <code>NumpyArray</code> | NumPy 数组，但占位实现不会正常返回。 |

**异常**

| 类型                     | 说明             |
| ------------------------ | ---------------- |
| <code>ImportError</code> | 后端依赖未安装。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:455`

<a id="missingbackend-create_codegen"></a>

#### `create_codegen`

```python
def create_codegen() -> BackendGenerator[ArrayT]
```

占位实现，提示安装缺失后端。

**返回**

| 类型                                  | 说明                                 |
| ------------------------------------- | ------------------------------------ |
| <code>BackendGenerator[ArrayT]</code> | 模块生成器，但占位实现不会正常返回。 |

**异常**

| 类型                     | 说明             |
| ------------------------ | ---------------- |
| <code>ImportError</code> | 后端依赖未安装。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:470`

<a id="missingbackend-__init__"></a>

#### `__init__`

```python
def __init__(name: str) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:320`

<a id="runtimeops"></a>

### `RuntimeOps`

```python
class RuntimeOps(Protocol[ArrayT])
```

编译模型运行时边界所需的数组操作。

> [!NOTE]
>
> 多数方法保持后端原生数值；`to_numpy` 是宿主侧求解器、记录器与用户代码使用的所有权边界，CasADi 与 JAX 在此定义符号值拒绝与可写拷贝语义。

<a id="runtimeops-array"></a>

#### `array`

```python
def array(data: BuildValue[ArrayT], shape: tuple[int, ...]) -> ArrayT
```

按给定形状构造后端数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[ArrayT]</code> | <code>—</code> | 数组初值，可为嵌套序列。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状。 |

**返回**

| 类型                | 说明           |
| ------------------- | -------------- |
| <code>ArrayT</code> | 后端原生数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:83`

<a id="runtimeops-zeros"></a>

#### `zeros`

```python
def zeros(shape: tuple[int, ...]) -> ArrayT
```

构造全零后端数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 数组形状。 |

**返回**

| 类型                | 说明       |
| ------------------- | ---------- |
| <code>ArrayT</code> | 全零数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:96`

<a id="runtimeops-flatten"></a>

#### `flatten`

```python
def flatten(x: ArrayT) -> ArrayT
```

把数组展平成一维。

**参数**

| 名称           | 类型                | 默认值         | 说明       |
| -------------- | ------------------- | -------------- | ---------- |
| <code>x</code> | <code>ArrayT</code> | <code>—</code> | 输入数组。 |

**返回**

| 类型                | 说明       |
| ------------------- | ---------- |
| <code>ArrayT</code> | 一维数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:108`

<a id="runtimeops-reshape"></a>

#### `reshape`

```python
def reshape(x: ArrayT, shape: tuple[int, ...]) -> ArrayT
```

在不复制数据的前提下重排数组形状。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>ArrayT</code> | <code>—</code> | 输入数组。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状。 |

**返回**

| 类型                | 说明           |
| ------------------- | -------------- |
| <code>ArrayT</code> | 重排后的数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:120`

<a id="runtimeops-slice"></a>

#### `slice`

```python
def slice(x: ArrayT, start: int, stop: int) -> ArrayT
```

取数组的半开区间切片。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>ArrayT</code> | <code>—</code> | 输入数组。 |
| <code>start</code> | <code>int</code> | <code>—</code> | 起始下标（含）。 |
| <code>stop</code> | <code>int</code> | <code>—</code> | 结束下标（不含）。 |

**返回**

| 类型                | 说明       |
| ------------------- | ---------- |
| <code>ArrayT</code> | 切片结果。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:133`

<a id="runtimeops-size"></a>

#### `size`

```python
def size(x: ArrayT) -> int
```

返回数组的元素总数。

**参数**

| 名称           | 类型                | 默认值         | 说明       |
| -------------- | ------------------- | -------------- | ---------- |
| <code>x</code> | <code>ArrayT</code> | <code>—</code> | 输入数组。 |

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 元素个数。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:147`

<a id="runtimeops-concatenate"></a>

#### `concatenate`

```python
def concatenate(arrays: list[ArrayT], axis: int = 0) -> ArrayT
```

沿指定轴拼接多个数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>arrays</code> | <code>list[ArrayT]</code> | <code>—</code> | 待拼接的数组列表。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 拼接轴，默认 0。 |

**返回**

| 类型                | 说明       |
| ------------------- | ---------- |
| <code>ArrayT</code> | 拼接结果。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:159`

<a id="runtimeops-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(data: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray
```

把后端数组转换成宿主侧 NumPy 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[ArrayT]</code> | <code>—</code> | 待转换的值。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否返回可写副本，默认 True。 |

**返回**

| 类型                    | 说明         |
| ----------------------- | ------------ |
| <code>NumpyArray</code> | NumPy 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:172`

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:74`
