# fly_ruler_core.runtime.protocols

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

执行提供者及其数组操作协议，不持有生成器。

## 公开成员

| 名称                                | 类型 | 定义位置 |
| ----------------------------------- | ---- | -------- |
| [`BackendRuntime`](#backendruntime) | 类   | 本页     |
| [`RuntimeOps`](#runtimeops)         | 类   | 本页     |

## 定义

<a id="backendruntime"></a>

### `BackendRuntime`

```python
class BackendRuntime(name: str, runtime_factory: Callable[[], type[RuntimeOps[_ArrayT]]], bind: Callable[[TargetProgram[object]], BoundProgram[_ArrayT]], options: Mapping[str, str] = dict())
```

绑定已有目标文件并提供运行期数组操作。

<a id="backendruntime-name"></a>

#### `name`

```python
name: str
```

参与目标身份的稳定后端名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:138`

<a id="backendruntime-runtime_factory"></a>

#### `runtime_factory`

```python
runtime_factory: Callable[[], type[RuntimeOps[_ArrayT]]]
```

取得用于数组构造与转换的操作类。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:140`

<a id="backendruntime-bind"></a>

#### `bind`

```python
bind: Callable[[TargetProgram[object]], BoundProgram[_ArrayT]]
```

将保存文件绑定为本实例拥有的执行函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:142`

<a id="backendruntime-options"></a>

#### `options`

```python
options: Mapping[str, str] = field(default_factory=dict)
```

后端数值选项；绑定时须与保存目标一致。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:144`

<a id="backendruntime-runtime"></a>

#### `runtime`

```python
runtime: RuntimeOps[_ArrayT]
```

返回运行时操作实例，首次访问时构造并缓存。

**返回**

| 类型                             | 说明             |
| -------------------------------- | ---------------- |
| <code>RuntimeOps[_ArrayT]</code> | 运行时操作实例。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:153`

<a id="backendruntime-array"></a>

#### `array`

```python
def array(data: BuildValue[_ArrayT], shape: tuple[int, ...]) -> _ArrayT
```

按给定形状构造后端数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[_ArrayT]</code> | <code>—</code> | 数组初值。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状。 |

**返回**

| 类型                 | 说明           |
| -------------------- | -------------- |
| <code>_ArrayT</code> | 后端原生数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:165`

<a id="backendruntime-zeros"></a>

#### `zeros`

```python
def zeros(shape: tuple[int, ...]) -> _ArrayT
```

构造全零后端数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 数组形状。 |

**返回**

| 类型                 | 说明       |
| -------------------- | ---------- |
| <code>_ArrayT</code> | 全零数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:177`

<a id="backendruntime-flatten"></a>

#### `flatten`

```python
def flatten(x: _ArrayT) -> _ArrayT
```

把数组展平成一维。

**参数**

| 名称           | 类型                 | 默认值         | 说明       |
| -------------- | -------------------- | -------------- | ---------- |
| <code>x</code> | <code>_ArrayT</code> | <code>—</code> | 输入数组。 |

**返回**

| 类型                 | 说明       |
| -------------------- | ---------- |
| <code>_ArrayT</code> | 一维数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:188`

<a id="backendruntime-reshape"></a>

#### `reshape`

```python
def reshape(x: _ArrayT, shape: tuple[int, ...]) -> _ArrayT
```

在不复制数据的前提下重排数组形状。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_ArrayT</code> | <code>—</code> | 输入数组。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状。 |

**返回**

| 类型                 | 说明           |
| -------------------- | -------------- |
| <code>_ArrayT</code> | 重排后的数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:199`

<a id="backendruntime-slice"></a>

#### `slice`

```python
def slice(x: _ArrayT, start: int, stop: int) -> _ArrayT
```

取数组的半开区间切片。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_ArrayT</code> | <code>—</code> | 输入数组。 |
| <code>start</code> | <code>int</code> | <code>—</code> | 起始下标（含）。 |
| <code>stop</code> | <code>int</code> | <code>—</code> | 结束下标（不含）。 |

**返回**

| 类型                 | 说明       |
| -------------------- | ---------- |
| <code>_ArrayT</code> | 切片结果。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:211`

<a id="backendruntime-size"></a>

#### `size`

```python
def size(x: _ArrayT) -> int
```

返回数组的元素总数。

**参数**

| 名称           | 类型                 | 默认值         | 说明       |
| -------------- | -------------------- | -------------- | ---------- |
| <code>x</code> | <code>_ArrayT</code> | <code>—</code> | 输入数组。 |

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 元素个数。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:224`

<a id="backendruntime-concatenate"></a>

#### `concatenate`

```python
def concatenate(arrays: list[_ArrayT], axis: int = 0) -> _ArrayT
```

沿指定轴拼接多个数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>arrays</code> | <code>list[_ArrayT]</code> | <code>—</code> | 待拼接的数组列表。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 拼接轴，默认 0。 |

**返回**

| 类型                 | 说明       |
| -------------------- | ---------- |
| <code>_ArrayT</code> | 拼接结果。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:235`

<a id="backendruntime-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(data: BuildValue[_ArrayT], *, copy: bool = True) -> NumpyArray
```

把后端数组转换成宿主侧 NumPy 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[_ArrayT]</code> | <code>—</code> | 待转换的值。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否返回可写副本，默认 True。 |

**返回**

| 类型                    | 说明         |
| ----------------------- | ------------ |
| <code>NumpyArray</code> | NumPy 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:247`

<a id="backendruntime-__init__"></a>

#### `__init__`

```python
def __init__(name: str, runtime_factory: Callable[[], type[RuntimeOps[_ArrayT]]], bind: Callable[[TargetProgram[object]], BoundProgram[_ArrayT]], options: Mapping[str, str] = dict()) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:134`

<a id="runtimeops"></a>

### `RuntimeOps`

```python
class RuntimeOps(Protocol[_ArrayT])
```

编译模型运行时边界所需的数组操作。

> [!NOTE]
>
> 多数方法保持后端原生数值；`to_numpy` 是宿主侧求解器、记录器与用户代码使用的所有权边界，CasADi 与 JAX 在此定义符号值拒绝与可写拷贝语义。

<a id="runtimeops-array"></a>

#### `array`

```python
def array(data: BuildValue[_ArrayT], shape: tuple[int, ...]) -> _ArrayT
```

按给定形状构造后端数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[_ArrayT]</code> | <code>—</code> | 数组初值，可为嵌套序列。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状。 |

**返回**

| 类型                 | 说明           |
| -------------------- | -------------- |
| <code>_ArrayT</code> | 后端原生数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:31`

<a id="runtimeops-zeros"></a>

#### `zeros`

```python
def zeros(shape: tuple[int, ...]) -> _ArrayT
```

构造全零后端数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 数组形状。 |

**返回**

| 类型                 | 说明       |
| -------------------- | ---------- |
| <code>_ArrayT</code> | 全零数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:44`

<a id="runtimeops-flatten"></a>

#### `flatten`

```python
def flatten(x: _ArrayT) -> _ArrayT
```

把数组展平成一维。

**参数**

| 名称           | 类型                 | 默认值         | 说明       |
| -------------- | -------------------- | -------------- | ---------- |
| <code>x</code> | <code>_ArrayT</code> | <code>—</code> | 输入数组。 |

**返回**

| 类型                 | 说明       |
| -------------------- | ---------- |
| <code>_ArrayT</code> | 一维数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:56`

<a id="runtimeops-reshape"></a>

#### `reshape`

```python
def reshape(x: _ArrayT, shape: tuple[int, ...]) -> _ArrayT
```

在不复制数据的前提下重排数组形状。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_ArrayT</code> | <code>—</code> | 输入数组。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状。 |

**返回**

| 类型                 | 说明           |
| -------------------- | -------------- |
| <code>_ArrayT</code> | 重排后的数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:68`

<a id="runtimeops-slice"></a>

#### `slice`

```python
def slice(x: _ArrayT, start: int, stop: int) -> _ArrayT
```

取数组的半开区间切片。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_ArrayT</code> | <code>—</code> | 输入数组。 |
| <code>start</code> | <code>int</code> | <code>—</code> | 起始下标（含）。 |
| <code>stop</code> | <code>int</code> | <code>—</code> | 结束下标（不含）。 |

**返回**

| 类型                 | 说明       |
| -------------------- | ---------- |
| <code>_ArrayT</code> | 切片结果。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:81`

<a id="runtimeops-size"></a>

#### `size`

```python
def size(x: _ArrayT) -> int
```

返回数组的元素总数。

**参数**

| 名称           | 类型                 | 默认值         | 说明       |
| -------------- | -------------------- | -------------- | ---------- |
| <code>x</code> | <code>_ArrayT</code> | <code>—</code> | 输入数组。 |

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 元素个数。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:95`

<a id="runtimeops-concatenate"></a>

#### `concatenate`

```python
def concatenate(arrays: list[_ArrayT], axis: int = 0) -> _ArrayT
```

沿指定轴拼接多个数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>arrays</code> | <code>list[_ArrayT]</code> | <code>—</code> | 待拼接的数组列表。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 拼接轴，默认 0。 |

**返回**

| 类型                 | 说明       |
| -------------------- | ---------- |
| <code>_ArrayT</code> | 拼接结果。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:107`

<a id="runtimeops-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(data: BuildValue[_ArrayT], *, copy: bool = True) -> NumpyArray
```

把后端数组转换成宿主侧 NumPy 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[_ArrayT]</code> | <code>—</code> | 待转换的值。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否返回可写副本，默认 True。 |

**返回**

| 类型                    | 说明         |
| ----------------------- | ------------ |
| <code>NumpyArray</code> | NumPy 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:120`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/protocols.py:22`
