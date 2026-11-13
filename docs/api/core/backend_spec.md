# fly_ruler_core.backend_spec

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

定义相互独立的生成协议与执行提供者协议。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`Backend`](#backend)                   | 类   | 本页     |
| [`BackendGenerator`](#backendgenerator) | 类   | 本页     |
| [`BackendRuntime`](#backendruntime)     | 类   | 本页     |
| [`RuntimeOps`](#runtimeops)             | 类   | 本页     |

## 定义

<a id="backend"></a>

### `Backend`

```python
class Backend(name: str, codegen_factory: Callable[[], BackendGenerator], runtime_factory: Callable[[], BackendRuntime[ArrayT]], options: Mapping[str, str] = dict())
```

将生成器工厂与同名的执行提供者工厂配对。

<a id="backend-name"></a>

#### `name`

```python
name: str
```

参与目标身份的稳定后端名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:277`

<a id="backend-codegen_factory"></a>

#### `codegen_factory`

```python
codegen_factory: Callable[[], BackendGenerator]
```

创建只写生成文件的新生成器。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:279`

<a id="backend-runtime_factory"></a>

#### `runtime_factory`

```python
runtime_factory: Callable[[], BackendRuntime[ArrayT]]
```

取得可独立使用的执行提供者。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:281`

<a id="backend-options"></a>

#### `options`

```python
options: Mapping[str, str] = field(default_factory=dict)
```

后端数值选项；绑定时须与保存目标一致。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:283`

<a id="backend-create_codegen"></a>

#### `create_codegen`

```python
def create_codegen() -> BackendGenerator
```

创建新的文件生成器。

**返回**

| 类型                          | 说明                           |
| ----------------------------- | ------------------------------ |
| <code>BackendGenerator</code> | 实现文件生成协议的后端生成器。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:286`

<a id="backend-__init__"></a>

#### `__init__`

```python
def __init__(name: str, codegen_factory: Callable[[], BackendGenerator], runtime_factory: Callable[[], BackendRuntime[ArrayT]], options: Mapping[str, str] = dict()) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:273`

<a id="backendgenerator"></a>

### `BackendGenerator`

```python
class BackendGenerator(Protocol)
```

从模型事实生成尚未提交的文件草稿。

<a id="backendgenerator-emit"></a>

#### `emit`

```python
def emit(program: ModelProgram, stage: Path, *, options: CompileOptions) -> ArtifactDraft
```

在指定暂存目录中生成目标文件。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>program</code> | <code>ModelProgram</code> | <code>—</code> | 已准备的模型事实、program.resources及其统一只读资产。 |
| <code>stage</code> | <code>Path</code> | <code>—</code> | 由产物发布层提供的暂存目录。 |
| <code>options</code> | <code>CompileOptions</code> | <code>—</code> | 生成选项，包含依赖裁切策略。 |

**返回**

| 类型                       | 说明                                       |
| -------------------------- | ------------------------------------------ |
| <code>ArtifactDraft</code> | 文件角色、生成元数据和可选诊断组成的草稿。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:23`

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:20`

<a id="backendruntime"></a>

### `BackendRuntime`

```python
class BackendRuntime(name: str, runtime_factory: Callable[[], type[RuntimeOps[ArrayT]]], bind: Callable[[TargetProgram[object]], BoundProgram[ArrayT]], options: Mapping[str, str] = dict())
```

绑定已有目标文件并提供运行期数组操作。

<a id="backendruntime-name"></a>

#### `name`

```python
name: str
```

参与目标身份的稳定后端名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:155`

<a id="backendruntime-runtime_factory"></a>

#### `runtime_factory`

```python
runtime_factory: Callable[[], type[RuntimeOps[ArrayT]]]
```

取得用于数组构造与转换的操作类。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:157`

<a id="backendruntime-bind"></a>

#### `bind`

```python
bind: Callable[[TargetProgram[object]], BoundProgram[ArrayT]]
```

将保存文件绑定为本实例拥有的执行函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:159`

<a id="backendruntime-options"></a>

#### `options`

```python
options: Mapping[str, str] = field(default_factory=dict)
```

后端数值选项；绑定时须与保存目标一致。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:161`

<a id="backendruntime-runtime"></a>

#### `runtime`

```python
runtime: RuntimeOps[ArrayT]
```

返回运行时操作实例，首次访问时构造并缓存。

**返回**

| 类型                            | 说明             |
| ------------------------------- | ---------------- |
| <code>RuntimeOps[ArrayT]</code> | 运行时操作实例。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:166`

<a id="backendruntime-array"></a>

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:178`

<a id="backendruntime-zeros"></a>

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:190`

<a id="backendruntime-flatten"></a>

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:201`

<a id="backendruntime-reshape"></a>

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:212`

<a id="backendruntime-slice"></a>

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:224`

<a id="backendruntime-size"></a>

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:237`

<a id="backendruntime-concatenate"></a>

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:248`

<a id="backendruntime-to_numpy"></a>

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:260`

<a id="backendruntime-__init__"></a>

#### `__init__`

```python
def __init__(name: str, runtime_factory: Callable[[], type[RuntimeOps[ArrayT]]], bind: Callable[[TargetProgram[object]], BoundProgram[ArrayT]], options: Mapping[str, str] = dict()) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:151`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:48`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:61`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:73`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:85`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:98`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:112`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:124`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:137`

实现位置：`packages/fly_ruler/python/fly_ruler_core/backend_spec.py:39`
