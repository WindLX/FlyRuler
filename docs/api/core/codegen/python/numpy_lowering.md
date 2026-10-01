# fly_ruler_core.codegen.python.numpy_lowering

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

为高度一致的 NumPy 与 JAX 方言降低表达式。

NumPy 与 JAX 共享绝大部分降低逻辑，本模块把两者少量语义差异写成显式别名判断。这里没有后端子类协议，一个算子的完整源码拼法都能在这一个文件里读完。

CasADi 的降低刻意不放在这里，因为它的 API 差异较大：用 `ca.mtimes` 代替 `@`、用 `ca.vertcat` 代替 `concatenate`、用 `ca.DM`/`ca.SX` 构造字面量等。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`NumPyLikeExpressionLowerer`](#numpylikeexpressionlowerer) | 类 | 本页 |

## 定义

<a id="numpylikeexpressionlowerer"></a>

### `NumPyLikeExpressionLowerer`

```python
class NumPyLikeExpressionLowerer(alias: str)
```

把类型化表达式节点降低为 NumPy 或 JAX 源码。

<a id="numpylikeexpressionlowerer-alias"></a>

#### `alias`

```python
alias: str = alias
```

生成源码里使用的后端别名，取值 `"np"` 或 `"jnp"`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:75`

<a id="numpylikeexpressionlowerer-imports"></a>

#### `imports`

```python
imports: str = 'import jax\nimport jax.numpy as jnp' if alias == 'jnp' else 'import numpy as np'
```

生成模块需要的导入行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:76`

<a id="numpylikeexpressionlowerer-norm_function"></a>

#### `norm_function`

```python
norm_function = 'linalg.norm'
```

默认范数函数名，位于 `linalg` 子模块下。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:35`

<a id="numpylikeexpressionlowerer-array_function"></a>

#### `array_function`

```python
array_function = 'array'
```

由 Python 序列构造数组的函数名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:38`

<a id="numpylikeexpressionlowerer-concatenate_function"></a>

#### `concatenate_function`

```python
concatenate_function = 'concatenate'
```

沿指定轴拼接数组的函数名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:40`

<a id="numpylikeexpressionlowerer-where_function"></a>

#### `where_function`

```python
where_function = 'where'
```

按条件逐元素选择的函数名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:42`

<a id="numpylikeexpressionlowerer-__init__"></a>

#### `__init__`

```python
def __init__(alias: str) -> None
```

按后端别名配置该降低器。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>alias</code> | <code>str</code> | <code>—</code> | 后端别名，<code>"jnp"</code> 选择 JAX，其余取值选择 NumPy。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:68`

<a id="numpylikeexpressionlowerer-literal"></a>

#### `literal`

```python
def literal(value: object) -> str
```

把 Python 字面量降为后端源码，编译期不导入后端。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>object</code> | <code>—</code> | 布尔、整数、字符串、浮点、数组或其它 <code>array</code> 接受的值。 |

**返回**

| 类型             | 说明                     |
| ---------------- | ------------------------ |
| <code>str</code> | 构造该字面量的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:82`

<a id="numpylikeexpressionlowerer-parameter_value"></a>

#### `parameter_value`

```python
def parameter_value(value: object) -> str
```

降低内联参数或外部 payload 引用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>object</code> | <code>—</code> | 内联参数值，或指向外部数组的 payload 引用。 |

**返回**

| 类型             | 说明                                     |
| ---------------- | ---------------------------------------- |
| <code>str</code> | 字面量源码，或读取外部数组的加载表达式。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:99`

<a id="numpylikeexpressionlowerer-resource_array"></a>

#### `resource_array`

```python
def resource_array(value: object, *, reshape: str | None = None, inline_value: object | None = None) -> str
```

为 NumPy/JAX 插值模板降低数值资源数据。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>object</code> | <code>—</code> | 资源数组值，或指向外部数组的 payload 引用。 |
| <code>reshape</code> | <code>str \| None</code> | <code>None</code> | 外部数组读取后应用的形状源码，默认 <code>None</code> 表示不重塑。 |
| <code>inline_value</code> | <code>object \| None</code> | <code>None</code> | 内联资源值，默认 <code>None</code> 表示从 <code>value</code> 解析。 |

**返回**

| 类型             | 说明                   |
| ---------------- | ---------------------- |
| <code>str</code> | 资源数组的源码表达式。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:113`

<a id="numpylikeexpressionlowerer-array_from_scalars"></a>

#### `array_from_scalars`

```python
def array_from_scalars(items: list[str]) -> str
```

把标量源码表达式拼成一维后端数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>items</code> | <code>list[str]</code> | <code>—</code> | 各分量的源码表达式。 |

**返回**

| 类型             | 说明                     |
| ---------------- | ------------------------ |
| <code>str</code> | 构造一维数组的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:141`

<a id="numpylikeexpressionlowerer-zeros"></a>

#### `zeros`

```python
def zeros(shape: str) -> str
```

创建零数组，其形状已由 plan 校验。

**参数**

| 名称               | 类型             | 默认值         | 说明       |
| ------------------ | ---------------- | -------------- | ---------- |
| <code>shape</code> | <code>str</code> | <code>—</code> | 形状源码。 |

**返回**

| 类型             | 说明               |
| ---------------- | ------------------ |
| <code>str</code> | 零数组的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:152`

<a id="numpylikeexpressionlowerer-flatten_storage"></a>

#### `flatten_storage`

```python
def flatten_storage(expression: str) -> str
```

把值转成 FlyRuler 的扁平行主序存储 ABI。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>expression</code> | <code>str</code> | <code>—</code> | 待展平的源码表达式。 |

**返回**

| 类型             | 说明               |
| ---------------- | ------------------ |
| <code>str</code> | 展平后的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:163`

<a id="numpylikeexpressionlowerer-flatten_output"></a>

#### `flatten_output`

```python
def flatten_output(expression: str, _size: int, _shape: list[int]) -> str
```

把单个路由输出打包进公开的扁平行主序向量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>expression</code> | <code>str</code> | <code>—</code> | 待打包的输出表达式。 |
| <code>_size</code> | <code>int</code> | <code>—</code> | 该方言不使用的元素个数。 |
| <code>_shape</code> | <code>list[int]</code> | <code>—</code> | 该方言不使用的逻辑形状。 |

**返回**

| 类型             | 说明                   |
| ---------------- | ---------------------- |
| <code>str</code> | 展平后的输出源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:174`

<a id="numpylikeexpressionlowerer-reshape_storage"></a>

#### `reshape_storage`

```python
def reshape_storage(expression: str, shape: str) -> str
```

把扁平行主序值还原成声明的存储形状。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>expression</code> | <code>str</code> | <code>—</code> | 待重塑的源码表达式。 |
| <code>shape</code> | <code>str</code> | <code>—</code> | 目标形状源码。 |

**返回**

| 类型             | 说明               |
| ---------------- | ------------------ |
| <code>str</code> | 重塑后的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:187`

<a id="numpylikeexpressionlowerer-concatenate"></a>

#### `concatenate`

```python
def concatenate(parts: str, axis: int = 0) -> str
```

沿已知轴拼接结构性存储片段。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>parts</code> | <code>str</code> | <code>—</code> | 已写好的参数列表源码。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 拼接轴，默认 0。 |

**返回**

| 类型             | 说明                 |
| ---------------- | -------------------- |
| <code>str</code> | 拼接调用的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:199`

<a id="numpylikeexpressionlowerer-lower_program"></a>

#### `lower_program`

```python
def lower_program(roots: Sequence[tuple[str, PyExprNode]], var_env: dict[str, str]) -> LoweredExpressionProgram
```

把一个 Block phase 的全部根表达式降低为共享 SSA 程序。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>roots</code> | <code>Sequence[tuple[str, PyExprNode]]</code> | <code>—</code> | 目标名与根表达式节点的二元组序列。 |
| <code>var_env</code> | <code>dict[str, str]</code> | <code>—</code> | 变量路径到源码表达式的映射。 |

**返回**

| 类型                                  | 说明                               |
| ------------------------------------- | ---------------------------------- |
| <code>LoweredExpressionProgram</code> | 含赋值序列与结果序列的降低后程序。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:211`

<a id="numpylikeexpressionlowerer-lower_expr"></a>

#### `lower_expr`

```python
def lower_expr(node: PyExprNode, var_env: dict[str, str], references: Mapping[str, str] | None = None, *, expand_expr_id: str | None = None) -> str
```

递归降低单个类型化 IR 节点。

节点类型分发在 CasADi lowerer 里刻意重复了一份：把它留在本地可以避免引入控制流被拆到三个文件的虚基类，同时每个分支依然短小直接。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>node</code> | <code>PyExprNode</code> | <code>—</code> | 待降低的表达式节点。 |
| <code>var_env</code> | <code>dict[str, str]</code> | <code>—</code> | 变量路径到源码表达式的映射。 |
| <code>references</code> | <code>Mapping[str, str] \| None</code> | <code>None</code> | 已降低公共子表达式的缓存，默认 <code>None</code> 表示不使用。 |
| <code>expand_expr_id</code> | <code>str \| None</code> | <code>None</code> | 需要强制展开而不是引用缓存的表达式 id，默认 <code>None</code>。 |

**返回**

| 类型             | 说明                     |
| ---------------- | ------------------------ |
| <code>str</code> | 该节点的后端源码表达式。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>KeyError</code> | 信号节点在 <code>var_env</code> 中找不到映射。 |
| <code>ValueError</code> | 整数索引缺值、节点类型未知、表达式缺少算子、 <code>resource_call</code> 没有资源声明，或形状不是静态整数。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:253`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/numpy_lowering.py:27`
