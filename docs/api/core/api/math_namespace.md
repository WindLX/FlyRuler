# fly_ruler_core.api.math_namespace

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

`fr.math` 数学运算命名空间。

通过 `fr.math` 访问的符号数学操作集合。所有操作接受 `PySignal` 或 Python 字面量（int / float / list / ndarray），返回表达式 `PySignal`，在 CodeGen 阶段 lower 为对应后端的 Python 源码（`np.*` / `ca.*` / `jnp.*`）。

操作按用途分组：创建、形状、三角、双曲、指数与对数、正则化、取整、比较、线性代数、矩阵分解、逻辑、归约、索引、高阶函数与角度转换。

## 公开成员

| 名称                              | 类型 | 定义位置 |
| --------------------------------- | ---- | -------- |
| [`MathNamespace`](#mathnamespace) | 类   | 本页     |
| [`math`](#math)                   | 属性 | 本页     |

## 定义

<a id="mathnamespace"></a>

### `MathNamespace`

```python
class MathNamespace
```

数学运算命名空间，通过 `fr.math` 访问。

方法在构图阶段生成 lazy 表达式，不立即求值；具体数值语义由各后端 CodeGen 决定。

<a id="mathnamespace-vector"></a>

#### `vector`

```python
def vector(data: _ArrayConstructorInput) -> PySignal
```

把 Python 一维数组转换为后端向量信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>_ArrayConstructorInput</code> | <code>—</code> | 一维数组或符号信号序列。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:71`

<a id="mathnamespace-matrix"></a>

#### `matrix`

```python
def matrix(data: _ArrayConstructorInput) -> PySignal
```

把 Python 二维数组转换为后端矩阵信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>data</code> | <code>_ArrayConstructorInput</code> | <code>—</code> | 二维数组或按行组织的符号信号序列。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:83`

<a id="mathnamespace-scalar"></a>

#### `scalar`

```python
def scalar(value: float) -> PySignal
```

把 Python 浮点数转换为后端标量信号。

**参数**

| 名称               | 类型               | 默认值         | 说明       |
| ------------------ | ------------------ | -------------- | ---------- |
| <code>value</code> | <code>float</code> | <code>—</code> | 标量数值。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:95`

<a id="mathnamespace-zeros"></a>

#### `zeros`

```python
def zeros(shape: Dimension) -> PySignal
```

创建指定形状的全零张量信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>Dimension</code> | <code>—</code> | 张量形状，单 int 或 int 的 list/tuple。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:106`

<a id="mathnamespace-zeros_like"></a>

#### `zeros_like`

```python
def zeros_like(x: _MathOperand) -> PySignal
```

创建与输入同形状的全零张量信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:118`

<a id="mathnamespace-ones"></a>

#### `ones`

```python
def ones(shape: Dimension) -> PySignal
```

创建指定形状的全一张量信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>Dimension</code> | <code>—</code> | 张量形状，单 int 或 int 的 list/tuple。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:129`

<a id="mathnamespace-ones_like"></a>

#### `ones_like`

```python
def ones_like(x: _MathOperand) -> PySignal
```

创建与输入同形状的全一张量信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:141`

<a id="mathnamespace-eye"></a>

#### `eye`

```python
def eye(n: int) -> PySignal
```

创建 n×n 单位矩阵信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>n</code> | <code>int</code> | <code>—</code> | 矩阵阶数，必须为正整数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:152`

<a id="mathnamespace-reshape"></a>

#### `reshape`

```python
def reshape(x: _MathOperand, shape: Dimension) -> PySignal
```

把输入重塑为指定形状。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>shape</code> | <code>Dimension</code> | <code>—</code> | 目标形状，单 int 或 int 的 list/tuple。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:165`

<a id="mathnamespace-concatenate"></a>

#### `concatenate`

```python
def concatenate(arrays: list[_MathOperand], axis: int = 0) -> PySignal
```

沿已有轴连接一组数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>arrays</code> | <code>list[_MathOperand]</code> | <code>—</code> | 待连接的数组序列。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 连接轴，默认 0。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:178`

<a id="mathnamespace-stack"></a>

#### `stack`

```python
def stack(arrays: list[_MathOperand], axis: int = 0) -> PySignal
```

沿新轴堆叠一组数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>arrays</code> | <code>list[_MathOperand]</code> | <code>—</code> | 待堆叠的数组序列。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 新轴位置，默认 0。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:190`

<a id="mathnamespace-flatten"></a>

#### `flatten`

```python
def flatten(x: _MathOperand) -> PySignal
```

把输入展平为一维数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:202`

<a id="mathnamespace-split"></a>

#### `split`

```python
def split(x: _MathOperand, indices_or_sections: int | list[int], axis: int = 0) -> tuple[PySignal, ...]
```

沿静态边界把向量或矩阵拆成多个信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 待拆分的向量或矩阵操作数。 |
| <code>indices_or_sections</code> | <code>int \| list[int]</code> | <code>—</code> | 分片数或分界索引列表。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 拆分轴，默认 0。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[PySignal, ...]</code> | tuple[PySignal, ...]: 拆分得到的信号元组。 |

**异常**

| 类型                    | 说明                                               |
| ----------------------- | -------------------------------------------------- |
| <code>ValueError</code> | 存储秩不是一维或二维、分片无法整除或轴越界时抛出。 |
| <code>TypeError</code>  | 轴、分片数或分界索引类型不合法时抛出。             |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:213`

<a id="mathnamespace-squeeze"></a>

#### `squeeze`

```python
def squeeze(x: _MathOperand, axis: int | None = None) -> PySignal
```

删除长度为 1 的维度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 要删除的轴；省略时删除所有长度为 1 的轴，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:289`

<a id="mathnamespace-unsqueeze"></a>

#### `unsqueeze`

```python
def unsqueeze(x: _MathOperand, axis: int) -> PySignal
```

在指定位置插入一个长度为 1 的维度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int</code> | <code>—</code> | 插入位置。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:301`

<a id="mathnamespace-expand_dims"></a>

#### `expand_dims`

```python
def expand_dims(x: _MathOperand, axis: int) -> PySignal
```

在指定位置扩展一个维度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int</code> | <code>—</code> | 扩展位置。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:313`

<a id="mathnamespace-sin"></a>

#### `sin`

```python
def sin(x: _MathOperand) -> PySignal
```

计算逐元素正弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:327`

<a id="mathnamespace-cos"></a>

#### `cos`

```python
def cos(x: _MathOperand) -> PySignal
```

计算逐元素余弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:338`

<a id="mathnamespace-tan"></a>

#### `tan`

```python
def tan(x: _MathOperand) -> PySignal
```

计算逐元素正切。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:349`

<a id="mathnamespace-asin"></a>

#### `asin`

```python
def asin(x: _MathOperand) -> PySignal
```

计算逐元素反正弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:360`

<a id="mathnamespace-acos"></a>

#### `acos`

```python
def acos(x: _MathOperand) -> PySignal
```

计算逐元素反余弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:371`

<a id="mathnamespace-atan"></a>

#### `atan`

```python
def atan(x: _MathOperand) -> PySignal
```

计算逐元素反正切。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:382`

<a id="mathnamespace-atan2"></a>

#### `atan2`

```python
def atan2(x: _MathOperand, y: _MathOperand) -> PySignal
```

计算逐元素两参数反正切。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:393`

<a id="mathnamespace-sinh"></a>

#### `sinh`

```python
def sinh(x: _MathOperand) -> PySignal
```

计算逐元素双曲正弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:407`

<a id="mathnamespace-cosh"></a>

#### `cosh`

```python
def cosh(x: _MathOperand) -> PySignal
```

计算逐元素双曲余弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:418`

<a id="mathnamespace-tanh"></a>

#### `tanh`

```python
def tanh(x: _MathOperand) -> PySignal
```

计算逐元素双曲正切。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:429`

<a id="mathnamespace-asinh"></a>

#### `asinh`

```python
def asinh(x: _MathOperand) -> PySignal
```

计算逐元素反双曲正弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:440`

<a id="mathnamespace-acosh"></a>

#### `acosh`

```python
def acosh(x: _MathOperand) -> PySignal
```

计算逐元素反双曲余弦。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:451`

<a id="mathnamespace-atanh"></a>

#### `atanh`

```python
def atanh(x: _MathOperand) -> PySignal
```

计算逐元素反双曲正切。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:462`

<a id="mathnamespace-exp"></a>

#### `exp`

```python
def exp(x: _MathOperand) -> PySignal
```

计算逐元素自然指数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:475`

<a id="mathnamespace-log"></a>

#### `log`

```python
def log(x: _MathOperand) -> PySignal
```

计算逐元素自然对数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:486`

<a id="mathnamespace-log10"></a>

#### `log10`

```python
def log10(x: _MathOperand) -> PySignal
```

计算逐元素常用对数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:497`

<a id="mathnamespace-sqrt"></a>

#### `sqrt`

```python
def sqrt(x: _MathOperand) -> PySignal
```

计算逐元素平方根。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:508`

<a id="mathnamespace-smooth_abs"></a>

#### `smooth_abs`

```python
def smooth_abs(x: _MathOperand, *, epsilon: float) -> PySignal
```

计算光滑近似的绝对值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>epsilon</code> | <code>float</code> | <code>—</code> | 正则化尺度，必须为正的有限数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:519`

<a id="mathnamespace-smooth_norm"></a>

#### `smooth_norm`

```python
def smooth_norm(x: _MathOperand, *, epsilon: float) -> PySignal
```

计算光滑近似的欧几里得范数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>epsilon</code> | <code>float</code> | <code>—</code> | 正则化尺度，必须为正的有限数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:531`

<a id="mathnamespace-smooth_positive"></a>

#### `smooth_positive`

```python
def smooth_positive(x: _MathOperand, *, epsilon: float) -> PySignal
```

计算光滑近似的 `max(x, 0)`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>epsilon</code> | <code>float</code> | <code>—</code> | 正则化尺度，必须为正的有限数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:543`

<a id="mathnamespace-smooth_clip"></a>

#### `smooth_clip`

```python
def smooth_clip(x: _MathOperand, lower: _MathOperand, upper: _MathOperand, *, epsilon: float) -> PySignal
```

计算光滑近似的区间截断。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>lower</code> | <code>_MathOperand</code> | <code>—</code> | 下界。 |
| <code>upper</code> | <code>_MathOperand</code> | <code>—</code> | 上界。 |
| <code>epsilon</code> | <code>float</code> | <code>—</code> | 正则化尺度，必须为正的有限数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:555`

<a id="mathnamespace-regularized_divide"></a>

#### `regularized_divide`

```python
def regularized_divide(numerator: _MathOperand, denominator: _MathOperand, *, epsilon: float) -> PySignal
```

在分母接近零时使用正则化除法。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>numerator</code> | <code>_MathOperand</code> | <code>—</code> | 分子。 |
| <code>denominator</code> | <code>_MathOperand</code> | <code>—</code> | 分母。 |
| <code>epsilon</code> | <code>float</code> | <code>—</code> | 正则化尺度，必须为正的有限数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:578`

<a id="mathnamespace-smooth_sqrt"></a>

#### `smooth_sqrt`

```python
def smooth_sqrt(x: _MathOperand, *, epsilon: float) -> PySignal
```

计算被开方数经光滑正化后的平方根。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>epsilon</code> | <code>float</code> | <code>—</code> | 正则化尺度，必须为正的有限数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:602`

<a id="mathnamespace-power"></a>

#### `power`

```python
def power(x: _MathOperand, y: _MathOperand) -> PySignal
```

计算逐元素幂。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:614`

<a id="mathnamespace-abs"></a>

#### `abs`

```python
def abs(x: _MathOperand) -> PySignal
```

计算逐元素绝对值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:628`

<a id="mathnamespace-sign"></a>

#### `sign`

```python
def sign(x: _MathOperand) -> PySignal
```

计算逐元素符号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:639`

<a id="mathnamespace-ceil"></a>

#### `ceil`

```python
def ceil(x: _MathOperand) -> PySignal
```

计算逐元素向上取整。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:650`

<a id="mathnamespace-floor"></a>

#### `floor`

```python
def floor(x: _MathOperand) -> PySignal
```

计算逐元素向下取整。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:661`

<a id="mathnamespace-round"></a>

#### `round`

```python
def round(x: _MathOperand) -> PySignal
```

计算逐元素四舍五入。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:672`

<a id="mathnamespace-max"></a>

#### `max`

```python
def max(x: _MathOperand, y: _MathOperand) -> PySignal
```

计算逐元素较大值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:685`

<a id="mathnamespace-min"></a>

#### `min`

```python
def min(x: _MathOperand, y: _MathOperand) -> PySignal
```

计算逐元素较小值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:697`

<a id="mathnamespace-clip"></a>

#### `clip`

```python
def clip(x: _MathOperand, lower: _MathOperand, upper: _MathOperand) -> PySignal
```

把逐元素取值截断到 `[lower, upper]`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>lower</code> | <code>_MathOperand</code> | <code>—</code> | 下界。 |
| <code>upper</code> | <code>_MathOperand</code> | <code>—</code> | 上界。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:709`

<a id="mathnamespace-matmul"></a>

#### `matmul`

```python
def matmul(a: _MathOperand, b: _MathOperand) -> PySignal
```

计算矩阵乘法。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>a</code> | <code>_MathOperand</code> | <code>—</code> | 左操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>b</code> | <code>_MathOperand</code> | <code>—</code> | 右操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:726`

<a id="mathnamespace-transpose"></a>

#### `transpose`

```python
def transpose(x: _MathOperand) -> PySignal
```

计算矩阵转置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:738`

<a id="mathnamespace-dot"></a>

#### `dot`

```python
def dot(a: _MathOperand, b: _MathOperand) -> PySignal
```

计算向量点积。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>a</code> | <code>_MathOperand</code> | <code>—</code> | 左操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>b</code> | <code>_MathOperand</code> | <code>—</code> | 右操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:749`

<a id="mathnamespace-cross"></a>

#### `cross`

```python
def cross(a: _MathOperand, b: _MathOperand) -> PySignal
```

计算三维向量叉积。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>a</code> | <code>_MathOperand</code> | <code>—</code> | 左操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>b</code> | <code>_MathOperand</code> | <code>—</code> | 右操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:761`

<a id="mathnamespace-hadamard"></a>

#### `hadamard`

```python
def hadamard(a: _MathOperand, b: _MathOperand) -> PySignal
```

计算逐元素乘积。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>a</code> | <code>_MathOperand</code> | <code>—</code> | 左操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>b</code> | <code>_MathOperand</code> | <code>—</code> | 右操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:773`

<a id="mathnamespace-norm"></a>

#### `norm`

```python
def norm(x: _MathOperand, ord: float = 2) -> PySignal
```

计算向量范数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>ord</code> | <code>float</code> | <code>2</code> | 范数阶数，默认 2。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:785`

<a id="mathnamespace-det"></a>

#### `det`

```python
def det(x: _MathOperand) -> PySignal
```

计算矩阵行列式。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:802`

<a id="mathnamespace-inv"></a>

#### `inv`

```python
def inv(x: _MathOperand) -> PySignal
```

计算矩阵逆。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:813`

<a id="mathnamespace-solve"></a>

#### `solve`

```python
def solve(a: _MathOperand, b: _MathOperand) -> PySignal
```

求解线性方程组 `a @ x = b`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>a</code> | <code>_MathOperand</code> | <code>—</code> | 左操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>b</code> | <code>_MathOperand</code> | <code>—</code> | 右操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:824`

<a id="mathnamespace-where"></a>

#### `where`

```python
def where(cond: _MathOperand, x: _MathOperand, y: _MathOperand) -> PySignal
```

按条件在两个操作数间逐元素选择。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cond</code> | <code>_MathOperand</code> | <code>—</code> | 条件操作数。 |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:838`

<a id="mathnamespace-if_else"></a>

#### `if_else`

```python
def if_else(cond: _MathOperand, if_true: _MathOperand, if_false: _MathOperand) -> PySignal
```

按条件在真值与假值间逐元素选择。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cond</code> | <code>_MathOperand</code> | <code>—</code> | 条件操作数。 |
| <code>if_true</code> | <code>_MathOperand</code> | <code>—</code> | 条件成立时的取值。 |
| <code>if_false</code> | <code>_MathOperand</code> | <code>—</code> | 条件不成立时的取值。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:851`

<a id="mathnamespace-logic_and"></a>

#### `logic_and`

```python
def logic_and(x: _MathOperand, y: _MathOperand) -> PySignal
```

计算逐元素逻辑与。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:866`

<a id="mathnamespace-logic_or"></a>

#### `logic_or`

```python
def logic_or(x: _MathOperand, y: _MathOperand) -> PySignal
```

计算逐元素逻辑或。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:878`

<a id="mathnamespace-logic_not"></a>

#### `logic_not`

```python
def logic_not(x: _MathOperand) -> PySignal
```

计算逐元素逻辑非。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:890`

<a id="mathnamespace-greater_than"></a>

#### `greater_than`

```python
def greater_than(x: _MathOperand, y: _MathOperand) -> PySignal
```

逐元素比较 `x > y`，返回布尔信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 布尔结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:903`

<a id="mathnamespace-less_than"></a>

#### `less_than`

```python
def less_than(x: _MathOperand, y: _MathOperand) -> PySignal
```

逐元素比较 `x < y`，返回布尔信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 布尔结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:915`

<a id="mathnamespace-greater_equal"></a>

#### `greater_equal`

```python
def greater_equal(x: _MathOperand, y: _MathOperand) -> PySignal
```

逐元素比较 `x >= y`，返回布尔信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 布尔结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:927`

<a id="mathnamespace-less_equal"></a>

#### `less_equal`

```python
def less_equal(x: _MathOperand, y: _MathOperand) -> PySignal
```

逐元素比较 `x <= y`，返回布尔信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>y</code> | <code>_MathOperand</code> | <code>—</code> | 第二个操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 布尔结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:939`

<a id="mathnamespace-sum"></a>

#### `sum`

```python
def sum(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求和。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:953`

<a id="mathnamespace-mean"></a>

#### `mean`

```python
def mean(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求平均。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:965`

<a id="mathnamespace-prod"></a>

#### `prod`

```python
def prod(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求乘积。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:977`

<a id="mathnamespace-max_reduce"></a>

#### `max_reduce`

```python
def max_reduce(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求最大值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:989`

<a id="mathnamespace-min_reduce"></a>

#### `min_reduce`

```python
def min_reduce(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求最小值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1001`

<a id="mathnamespace-argmax"></a>

#### `argmax`

```python
def argmax(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求最大值索引。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1013`

<a id="mathnamespace-argmin"></a>

#### `argmin`

```python
def argmin(x: _MathOperand, axis: int | None = None) -> PySignal
```

沿轴求最小值索引。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>axis</code> | <code>int \| None</code> | <code>None</code> | 归约轴；省略时对所有元素归约，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1025`

<a id="mathnamespace-get_at"></a>

#### `get_at`

```python
def get_at(x: _MathOperand, indices: _MathOperand) -> PySignal
```

按索引从输入中取值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>indices</code> | <code>_MathOperand</code> | <code>—</code> | 索引操作数。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1039`

<a id="mathnamespace-update_at"></a>

#### `update_at`

```python
def update_at(x: _MathOperand, indices: _MathOperand, values: _MathOperand) -> PySignal
```

按索引把值写入输入的副本。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>indices</code> | <code>_MathOperand</code> | <code>—</code> | 索引操作数。 |
| <code>values</code> | <code>_MathOperand</code> | <code>—</code> | 待写入的值。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1051`

<a id="mathnamespace-add_at"></a>

#### `add_at`

```python
def add_at(x: _MathOperand, indices: _MathOperand, values: _MathOperand) -> PySignal
```

按索引把值累加到输入的副本。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |
| <code>indices</code> | <code>_MathOperand</code> | <code>—</code> | 索引操作数。 |
| <code>values</code> | <code>_MathOperand</code> | <code>—</code> | 待累加的值。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1066`

<a id="mathnamespace-polyval"></a>

#### `polyval`

```python
def polyval(coeffs: _MathOperand, x: _MathOperand) -> PySignal
```

按系数序列计算多项式取值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>coeffs</code> | <code>_MathOperand</code> | <code>—</code> | 多项式系数，按最高次到常数项排列。 |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1083`

<a id="mathnamespace-stop_gradient"></a>

#### `stop_gradient`

```python
def stop_gradient(x: _MathOperand) -> PySignal
```

阻断反向传播中的梯度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1095`

<a id="mathnamespace-ste"></a>

#### `ste`

```python
def ste(forward_value: _MathOperand, backward_value: _MathOperand) -> PySignal
```

构造前向取真值、反向取梯度的直通估计。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>forward_value</code> | <code>_MathOperand</code> | <code>—</code> | 前向取值。 |
| <code>backward_value</code> | <code>_MathOperand</code> | <code>—</code> | 反向梯度取值。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1106`

<a id="mathnamespace-custom_call"></a>

#### `custom_call`

```python
def custom_call(func: object, args: object, kwargs: object | None = None, name: str | None = None) -> PySignal
```

在声明阶段拒绝自定义 Python 调用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>func</code> | <code>object</code> | <code>—</code> | 被调用的 Python 函数对象。 |
| <code>args</code> | <code>object</code> | <code>—</code> | 位置参数。 |
| <code>kwargs</code> | <code>object \| None</code> | <code>None</code> | 关键字参数，默认 <code>None</code>。 |
| <code>name</code> | <code>str \| None</code> | <code>None</code> | 调用名称，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

**异常**

| 类型                                | 说明                                   |
| ----------------------------------- | -------------------------------------- |
| <code>BackendCapabilityError</code> | 函数对象无法持久化进 SystemIR 时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1120`

<a id="mathnamespace-radians"></a>

#### `radians`

```python
def radians(x: _MathOperand) -> PySignal
```

把角度转换为弧度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1152`

<a id="mathnamespace-degrees"></a>

#### `degrees`

```python
def degrees(x: _MathOperand) -> PySignal
```

把弧度转换为角度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>x</code> | <code>_MathOperand</code> | <code>—</code> | 输入操作数，<code>PySignal</code> 或 Python 字面量。 |

**返回**

| 类型                  | 说明           |
| --------------------- | -------------- |
| <code>PySignal</code> | 计算结果信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1163`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:40`

<a id="math"></a>

### `math`

```python
math = MathNamespace()
```

`fr.math` 暴露的数学运算命名空间单例。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py:1176`
