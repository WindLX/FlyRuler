# fly_ruler_core.model.numeric

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

有类型的标量算术与普通数值序列适配。

只把纯数值 Sequence 转成 float64 NumPy 数组；Signal 与后端原生对象通过算术 Protocol 保持原有计算、设备与微分语义，不进行宿主转换。

## 公开成员

| 名称                                    | 类型     | 定义位置 |
| --------------------------------------- | -------- | -------- |
| [`RealSequence`](#realsequence)         | 类型别名 | 本页     |
| [`SupportsMultiply`](#supportsmultiply) | 类       | 本页     |
| [`SupportsDivide`](#supportsdivide)     | 类       | 本页     |
| [`SupportsAdd`](#supportsadd)           | 类       | 本页     |
| [`SupportsSubtract`](#supportssubtract) | 类       | 本页     |
| [`multiply`](#multiply)                 | 函数     | 本页     |
| [`divide`](#divide)                     | 函数     | 本页     |
| [`add`](#add)                           | 函数     | 本页     |
| [`subtract`](#subtract)                 | 函数     | 本页     |

## 定义

<a id="realsequence"></a>

### `RealSequence`

```python
type RealSequence = Sequence[float | RealSequence]
```

由实数或嵌套实数序列组成的规则序列；字符串不属于数值序列。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/numeric.py:28`

<a id="supportsmultiply"></a>

### `SupportsMultiply`

```python
class SupportsMultiply(Protocol)
```

与浮点常量进行运算并返回 R 的对象。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>*</code> | <code>&#95;&#95;mul&#95;&#95;</code> | 返回算术结果，不要求结果类型等于输入类型。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/numeric.py:32`

<a id="supportsdivide"></a>

### `SupportsDivide`

```python
class SupportsDivide(Protocol)
```

与浮点常量进行运算并返回 R 的对象。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>/</code> | <code>&#95;&#95;truediv&#95;&#95;</code> | 返回算术结果，不要求结果类型等于输入类型。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/numeric.py:40`

<a id="supportsadd"></a>

### `SupportsAdd`

```python
class SupportsAdd(Protocol)
```

与浮点常量进行运算并返回 R 的对象。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>+</code> | <code>&#95;&#95;add&#95;&#95;</code> | 返回算术结果，不要求结果类型等于输入类型。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/numeric.py:48`

<a id="supportssubtract"></a>

### `SupportsSubtract`

```python
class SupportsSubtract(Protocol)
```

与浮点常量进行运算并返回 R 的对象。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>-</code> | <code>&#95;&#95;sub&#95;&#95;</code> | 返回算术结果，不要求结果类型等于输入类型。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/numeric.py:56`

<a id="multiply"></a>

### `multiply`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>multiply(value: float, constant: float)</code> | <code>float</code> |
| <code>multiply(value: RealSequence, constant: float)</code> | <code>NDArray[np.float64]</code> |
| <code>multiply(value: SupportsMultiply[R], constant: float)</code> | <code>R</code> |

执行逐元素算术，只对普通数值序列进行数组化。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | Python 实数、规则实数序列或支持相应运算的原生对象。 |
| <code>constant</code> | <code>float</code> | <code>—</code> | 运算右侧的浮点常量。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>float \| NDArray[np.float64] \| R</code> | 标量返回 float，序列返回 float64 数组；其他输入返回其原生算术结果。 |

**异常**

| 类型                    | 说明                                   |
| ----------------------- | -------------------------------------- |
| <code>TypeError</code>  | 序列包含字符串、符号或其他非实数元素。 |
| <code>ValueError</code> | 嵌套序列形状不规则。                   |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/numeric.py:93`

<a id="divide"></a>

### `divide`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>divide(value: float, constant: float)</code> | <code>float</code> |
| <code>divide(value: RealSequence, constant: float)</code> | <code>NDArray[np.float64]</code> |
| <code>divide(value: SupportsDivide[R], constant: float)</code> | <code>R</code> |

执行逐元素算术，只对普通数值序列进行数组化。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | Python 实数、规则实数序列或支持相应运算的原生对象。 |
| <code>constant</code> | <code>float</code> | <code>—</code> | 运算右侧的浮点常量。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>float \| NDArray[np.float64] \| R</code> | 标量返回 float，序列返回 float64 数组；其他输入返回其原生算术结果。 |

**异常**

| 类型                    | 说明                                   |
| ----------------------- | -------------------------------------- |
| <code>TypeError</code>  | 序列包含字符串、符号或其他非实数元素。 |
| <code>ValueError</code> | 嵌套序列形状不规则。                   |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/numeric.py:128`

<a id="add"></a>

### `add`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>add(value: float, constant: float)</code> | <code>float</code> |
| <code>add(value: RealSequence, constant: float)</code> | <code>NDArray[np.float64]</code> |
| <code>add(value: SupportsAdd[R], constant: float)</code> | <code>R</code> |

执行逐元素算术，只对普通数值序列进行数组化。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>float \| RealSequence \| SupportsAdd[R]</code> | <code>—</code> | Python 实数、规则实数序列或支持相应运算的原生对象。 |
| <code>constant</code> | <code>float</code> | <code>—</code> | 运算右侧的浮点常量。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>float \| NDArray[np.float64] \| R</code> | 标量返回 float，序列返回 float64 数组；其他输入返回其原生算术结果。 |

**异常**

| 类型                    | 说明                                   |
| ----------------------- | -------------------------------------- |
| <code>TypeError</code>  | 序列包含字符串、符号或其他非实数元素。 |
| <code>ValueError</code> | 嵌套序列形状不规则。                   |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/numeric.py:163`

<a id="subtract"></a>

### `subtract`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>subtract(value: float, constant: float)</code> | <code>float</code> |
| <code>subtract(value: RealSequence, constant: float)</code> | <code>NDArray[np.float64]</code> |
| <code>subtract(value: SupportsSubtract[R], constant: float)</code> | <code>R</code> |

执行逐元素算术，只对普通数值序列进行数组化。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>float \| RealSequence \| SupportsSubtract[R]</code> | <code>—</code> | Python 实数、规则实数序列或支持相应运算的原生对象。 |
| <code>constant</code> | <code>float</code> | <code>—</code> | 运算右侧的浮点常量。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>float \| NDArray[np.float64] \| R</code> | 标量返回 float，序列返回 float64 数组；其他输入返回其原生算术结果。 |

**异常**

| 类型                    | 说明                                   |
| ----------------------- | -------------------------------------- |
| <code>TypeError</code>  | 序列包含字符串、符号或其他非实数元素。 |
| <code>ValueError</code> | 嵌套序列形状不规则。                   |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/numeric.py:198`
