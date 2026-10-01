# fly_ruler_core.runtime.backend

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

后端原生的扁平向量打包操作，供 `VariableView` 使用。

本模块不负责表达式求值，生成的模块内部自带 `np`/`ca`/`jnp` 表达式。运行时后端只在用户调用 `build` 或 `read` 时，把按路径索引的值与 FlyRuler 的扁平公开 ABI 相互转换：映射到后端数组，再到行主序扁平向量，最后交给生成函数。

NumPy 与 JAX 本身使用行主序语义；CasADi 矩阵按列主序存储，因此 `flatten` 采用 `vec(x.T)`，`reshape` 执行其精确逆运算。单独改动任意一侧都会静默转置矩阵参数与输出，所以转换约定显式记录在这个边界上。

CasADi 与 JAX 的导入保持惰性，基础 NumPy 安装无需可选依赖即可导入本模块。JAX 数组不可变，`np.asarray(jax_array)` 可能是只读的零拷贝视图； `CompiledModel.to_numpy(copy=True)` 是需要可写宿主存储时的所有权边界。

## 公开成员

| 名称                              | 类型     | 定义位置 |
| --------------------------------- | -------- | -------- |
| [`NumpyArray`](#numpyarray)       | 类型别名 | 本页     |
| [`BuildValue`](#buildvalue)       | 类型别名 | 本页     |
| [`RuntimeInput`](#runtimeinput)   | 类型别名 | 本页     |
| [`JaxArray`](#jaxarray)           | 类型别名 | 本页     |
| [`CasadiArray`](#casadiarray)     | 类型别名 | 本页     |
| [`NumPyRuntime`](#numpyruntime)   | 类       | 本页     |
| [`CasADiRuntime`](#casadiruntime) | 类       | 本页     |
| [`JAXRuntime`](#jaxruntime)       | 类       | 本页     |

## 定义

<a id="numpyarray"></a>

### `NumpyArray`

```python
type NumpyArray = NDArray[np.float64]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:24`

<a id="buildvalue"></a>

### `BuildValue`

```python
type BuildValue = ArrayT | ArrayLike
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:32`

<a id="runtimeinput"></a>

### `RuntimeInput`

```python
type RuntimeInput = ArrayT | NumpyArray
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:33`

<a id="jaxarray"></a>

### `JaxArray`

```python
type JaxArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:42`

<a id="casadiarray"></a>

### `CasadiArray`

```python
type CasadiArray = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:43`

<a id="numpyruntime"></a>

### `NumPyRuntime`

```python
class NumPyRuntime
```

NumPy 后端的扁平向量操作实现。

所有方法都是静态方法，直接以 `numpy` 数组完成构造、重塑与拼接，不保存任何后端状态。

<a id="numpyruntime-array"></a>

#### `array`

```python
def array(data: BuildValue[NumpyArray], shape: tuple[int, ...]) -> NumpyArray
```

把标量、序列或数组值构造为指定形状的 NumPy 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[NumpyArray]</code> | <code>—</code> | 待转换的标量、序列或数组，元素总数必须等于形状的元素总数。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状，元素按行主序填充。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NumpyArray</code> | 形状为 <code>shape</code>、类型为 <code>float64</code> 的 NumPy 数组。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 当 <code>data</code> 的元素总数与 <code>shape</code> 的元素总数不一致时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:53`

<a id="numpyruntime-zeros"></a>

#### `zeros`

```python
def zeros(shape: tuple[int, ...]) -> NumpyArray
```

构造指定形状的全零 NumPy 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NumpyArray</code> | 形状为 <code>shape</code>、类型为 <code>float64</code> 的全零数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:75`

<a id="numpyruntime-flatten"></a>

#### `flatten`

```python
def flatten(x: NumpyArray) -> NumpyArray
```

把数组展平为行主序一维向量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>NumpyArray</code> | <code>—</code> | 待展平的 NumPy 数组。 |

**返回**

| 类型                    | 说明                                |
| ----------------------- | ----------------------------------- |
| <code>NumpyArray</code> | 元素顺序为行主序的一维 NumPy 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:87`

<a id="numpyruntime-reshape"></a>

#### `reshape`

```python
def reshape(x: NumpyArray, shape: tuple[int, ...]) -> NumpyArray
```

按行主序把数组重塑为指定形状。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>NumpyArray</code> | <code>—</code> | 待重塑的 NumPy 数组。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状，元素总数必须与 <code>x</code> 一致。 |

**返回**

| 类型                    | 说明                                      |
| ----------------------- | ----------------------------------------- |
| <code>NumpyArray</code> | 形状为 <code>shape</code> 的 NumPy 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:99`

<a id="numpyruntime-slice"></a>

#### `slice`

```python
def slice(x: NumpyArray, start: int, stop: int) -> NumpyArray
```

取数组在 `[start, stop)` 区间上的一维切片。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>NumpyArray</code> | <code>—</code> | 待切片的 NumPy 数组。 |
| <code>start</code> | <code>int</code> | <code>—</code> | 起始下标，包含该位置。 |
| <code>stop</code> | <code>int</code> | <code>—</code> | 结束下标，不包含该位置。 |

**返回**

| 类型                    | 说明                        |
| ----------------------- | --------------------------- |
| <code>NumpyArray</code> | 切片得到的 NumPy 数组视图。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:112`

<a id="numpyruntime-size"></a>

#### `size`

```python
def size(x: NumpyArray) -> int
```

返回数组的元素总数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>NumpyArray</code> | <code>—</code> | 待统计的 NumPy 数组。 |

**返回**

| 类型             | 说明                                        |
| ---------------- | ------------------------------------------- |
| <code>int</code> | 元素总数，以 Python <code>int</code> 返回。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:126`

<a id="numpyruntime-concatenate"></a>

#### `concatenate`

```python
def concatenate(arrays: list[NumpyArray], axis: int = 0) -> NumpyArray
```

沿指定轴拼接多个 NumPy 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>arrays</code> | <code>list[NumpyArray]</code> | <code>—</code> | 待拼接的数组列表，除拼接轴外形状必须一致。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 拼接轴，默认为 0。 |

**返回**

| 类型                    | 说明                  |
| ----------------------- | --------------------- |
| <code>NumpyArray</code> | 拼接后的 NumPy 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:138`

<a id="numpyruntime-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(data: BuildValue[NumpyArray], *, copy: bool = True) -> NumpyArray
```

把值转换为 C 连续的行主序 NumPy 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[NumpyArray]</code> | <code>—</code> | 待转换的标量、序列或数组。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否强制复制，默认为 <code>True</code>；为 <code>False</code> 时可能返回只读或 与原对象共享存储的视图。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NumpyArray</code> | 类型为 <code>float64</code>、按 C 顺序存储的 NumPy 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:151`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:46`

<a id="casadiruntime"></a>

### `CasADiRuntime`

```python
class CasADiRuntime
```

CasADi 后端的扁平向量操作实现。

FlyRuler 的公开 ABI 使用行主序，CasADi 矩阵使用列主序，因此扁平化与重塑必须成对进行。若未安装 CasADi，任何方法在首次使用时会抛出 `ImportError`。

<a id="casadiruntime-array"></a>

#### `array`

```python
def array(data: BuildValue[CasadiArray], shape: tuple[int, ...]) -> CasadiArray
```

把值构造为指定形状的 CasADi 矩阵，保持符号对象原样。

Symbolic `SX`/`MX` 值直接透传，宿主值先转换为 `DM`；随后按 FlyRuler 的行主序 ABI 规范化，不改变物理布局。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[CasadiArray]</code> | <code>—</code> | 宿主标量、序列、数组，或已有的 <code>SX</code>/<code>DM</code>/<code>MX</code> 值。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状，元素按行主序解释。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>CasadiArray</code> | 形状为 <code>shape</code> 的 CasADi 矩阵，符号输入保持其符号类型。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 当值的元素总数与 <code>shape</code> 的元素总数不一致时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:187`

<a id="casadiruntime-zeros"></a>

#### `zeros`

```python
def zeros(shape: tuple[int, ...]) -> CasadiArray
```

构造指定形状的全零 CasADi 矩阵。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状，支持一维与二维。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>CasadiArray</code> | 形状为 <code>shape</code>、元素全为 0 的 <code>DM</code> 矩阵。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:229`

<a id="casadiruntime-flatten"></a>

#### `flatten`

```python
def flatten(x: CasadiArray) -> CasadiArray
```

把 CasADi 矩阵展平为行主序列向量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>CasadiArray</code> | <code>—</code> | 待展平的 CasADi 矩阵。 |

**返回**

| 类型                     | 说明                   |
| ------------------------ | ---------------------- |
| <code>CasadiArray</code> | 按行主序排列的列向量。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:246`

<a id="casadiruntime-reshape"></a>

#### `reshape`

```python
def reshape(x: CasadiArray, shape: tuple[int, ...]) -> CasadiArray
```

把 `vec(x.T)` 的结果还原为指定形状。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>CasadiArray</code> | <code>—</code> | 由 <code>flatten</code> 产生的行主序列向量。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状，支持一维与二维。 |

**返回**

| 类型                     | 说明                                       |
| ------------------------ | ------------------------------------------ |
| <code>CasadiArray</code> | 形状为 <code>shape</code> 的 CasADi 矩阵。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:263`

<a id="casadiruntime-slice"></a>

#### `slice`

```python
def slice(x: CasadiArray, start: int, stop: int) -> CasadiArray
```

取 CasADi 矩阵在 `[start, stop)` 区间上的切片。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>CasadiArray</code> | <code>—</code> | 待切片的 CasADi 矩阵。 |
| <code>start</code> | <code>int</code> | <code>—</code> | 起始下标，包含该位置。 |
| <code>stop</code> | <code>int</code> | <code>—</code> | 结束下标，不包含该位置。 |

**返回**

| 类型                     | 说明                     |
| ------------------------ | ------------------------ |
| <code>CasadiArray</code> | 切片得到的 CasADi 矩阵。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:283`

<a id="casadiruntime-size"></a>

#### `size`

```python
def size(x: CasadiArray) -> int
```

返回 CasADi 矩阵的元素总数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>CasadiArray</code> | <code>—</code> | 待统计的 CasADi 矩阵。 |

**返回**

| 类型             | 说明                                        |
| ---------------- | ------------------------------------------- |
| <code>int</code> | 元素总数，以 Python <code>int</code> 返回。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:297`

<a id="casadiruntime-concatenate"></a>

#### `concatenate`

```python
def concatenate(arrays: list[CasadiArray], axis: int = 0) -> CasadiArray
```

沿指定轴拼接多个 CasADi 矩阵。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>arrays</code> | <code>list[CasadiArray]</code> | <code>—</code> | 待拼接的矩阵列表。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 拼接轴，<code>0</code> 表示纵向拼接，其余值表示横向拼接，默认为 0。 |

**返回**

| 类型                     | 说明                   |
| ------------------------ | ---------------------- |
| <code>CasadiArray</code> | 拼接后的 CasADi 矩阵。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:309`

<a id="casadiruntime-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(data: BuildValue[CasadiArray], *, copy: bool = True) -> NumpyArray
```

把 CasADi 值转换为宿主 NumPy 数组。

含自由变量的 `SX`/`MX` 无法在宿主端表示，会被显式拒绝；常量符号表达式先经 `ca.evalf` 求值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[CasadiArray]</code> | <code>—</code> | 待转换的 CasADi 值或宿主值。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否强制复制，默认为 <code>True</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NumpyArray</code> | 类型为 <code>float64</code>、按 C 顺序存储的 NumPy 数组。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | 当 <code>data</code> 是含自由变量的符号 <code>SX</code>/<code>MX</code> 时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:326`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:168`

<a id="jaxruntime"></a>

### `JAXRuntime`

```python
class JAXRuntime
```

JAX 后端的扁平向量操作实现。

JAX 数组不可变，所有返回值都可能是对设备存储的零拷贝视图； `to_numpy` 通过 `jax.device_get` 同步到宿主。若未安装 JAX，任何方法在首次使用时会抛出 `ImportError`。

<a id="jaxruntime-array"></a>

#### `array`

```python
def array(data: BuildValue[JaxArray], shape: tuple[int, ...]) -> JaxArray
```

把值构造为指定形状的 JAX 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[JaxArray]</code> | <code>—</code> | 待转换的标量、序列或数组。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状，元素按行主序填充。 |

**返回**

| 类型                  | 说明                                    |
| --------------------- | --------------------------------------- |
| <code>JaxArray</code> | 形状为 <code>shape</code> 的 JAX 数组。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 当 <code>data</code> 的元素总数与 <code>shape</code> 的元素总数不一致时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:379`

<a id="jaxruntime-zeros"></a>

#### `zeros`

```python
def zeros(shape: tuple[int, ...]) -> JaxArray
```

构造指定形状的全零 JAX 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状。 |

**返回**

| 类型                  | 说明                                        |
| --------------------- | ------------------------------------------- |
| <code>JaxArray</code> | 形状为 <code>shape</code> 的全零 JAX 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:403`

<a id="jaxruntime-flatten"></a>

#### `flatten`

```python
def flatten(x: JaxArray) -> JaxArray
```

把 JAX 数组展平为行主序一维向量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>JaxArray</code> | <code>—</code> | 待展平的 JAX 数组。 |

**返回**

| 类型                  | 说明                              |
| --------------------- | --------------------------------- |
| <code>JaxArray</code> | 元素顺序为行主序的一维 JAX 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:417`

<a id="jaxruntime-reshape"></a>

#### `reshape`

```python
def reshape(x: JaxArray, shape: tuple[int, ...]) -> JaxArray
```

按行主序把 JAX 数组重塑为指定形状。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>JaxArray</code> | <code>—</code> | 待重塑的 JAX 数组。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标形状，元素总数必须与 <code>x</code> 一致。 |

**返回**

| 类型                  | 说明                                    |
| --------------------- | --------------------------------------- |
| <code>JaxArray</code> | 形状为 <code>shape</code> 的 JAX 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:431`

<a id="jaxruntime-slice"></a>

#### `slice`

```python
def slice(x: JaxArray, start: int, stop: int) -> JaxArray
```

取 JAX 数组在 `[start, stop)` 区间上的一维切片。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>JaxArray</code> | <code>—</code> | 待切片的 JAX 数组。 |
| <code>start</code> | <code>int</code> | <code>—</code> | 起始下标，包含该位置。 |
| <code>stop</code> | <code>int</code> | <code>—</code> | 结束下标，不包含该位置。 |

**返回**

| 类型                  | 说明                  |
| --------------------- | --------------------- |
| <code>JaxArray</code> | 切片得到的 JAX 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:446`

<a id="jaxruntime-size"></a>

#### `size`

```python
def size(x: JaxArray) -> int
```

返回 JAX 数组的元素总数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>JaxArray</code> | <code>—</code> | 待统计的 JAX 数组。 |

**返回**

| 类型             | 说明                                        |
| ---------------- | ------------------------------------------- |
| <code>int</code> | 元素总数，以 Python <code>int</code> 返回。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:460`

<a id="jaxruntime-concatenate"></a>

#### `concatenate`

```python
def concatenate(arrays: list[JaxArray], axis: int = 0) -> JaxArray
```

沿指定轴拼接多个 JAX 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>arrays</code> | <code>list[JaxArray]</code> | <code>—</code> | 待拼接的数组列表，除拼接轴外形状必须一致。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 拼接轴，默认为 0。 |

**返回**

| 类型                  | 说明                |
| --------------------- | ------------------- |
| <code>JaxArray</code> | 拼接后的 JAX 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:472`

<a id="jaxruntime-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(data: BuildValue[JaxArray], *, copy: bool = True) -> NumpyArray
```

把 JAX 数组同步到宿主并转换为 NumPy 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>BuildValue[JaxArray]</code> | <code>—</code> | 待转换的 JAX 值或宿主值。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否强制复制，默认为 <code>True</code>；为 <code>False</code> 时返回值可能只读 并共享 JAX 存储。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NumpyArray</code> | 类型为 <code>float64</code>、按 C 顺序存储的 NumPy 数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:487`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/backend.py:360`
