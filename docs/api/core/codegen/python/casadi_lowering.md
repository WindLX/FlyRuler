# fly_ruler_core.codegen.python.casadi_lowering

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

把类型化 FlyRuler 表达式降低为 CasADi SX 源码表达式。

CasADi 刻意与 NumPy/JAX lowerer 分开：它的矩阵按列主序存储，拼接使用 `vertcat`/`horzcat`，归约 API 更小，符号条件也不能当作 Python 布尔值求值。本文件的每个分支只在 `capabilities.py` 接受该算子之后执行，因此不受支持的算子不会留下暗示 FlyRuler 无法保证的语义的伪降低代码。

## 公开成员

| 名称                                                  | 类型 | 定义位置 |
| ----------------------------------------------------- | ---- | -------- |
| [`CasADiExpressionLowerer`](#casadiexpressionlowerer) | 类   | 本页     |

## 定义

<a id="casadiexpressionlowerer"></a>

### `CasADiExpressionLowerer`

```python
class CasADiExpressionLowerer
```

按 CasADi 语义把表达式 IR 拼成可执行的 Python 源码片段。

<a id="casadiexpressionlowerer-alias"></a>

#### `alias`

```python
alias = 'ca'
```

生成源码里 CasADi 使用的固定别名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:30`

<a id="casadiexpressionlowerer-imports"></a>

#### `imports`

```python
imports = 'import casadi as ca'
```

生成模块需要的导入行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:32`

<a id="casadiexpressionlowerer-norm_function"></a>

#### `norm_function`

```python
norm_function = 'norm_2'
```

默认范数函数名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:34`

<a id="casadiexpressionlowerer-array_function"></a>

#### `array_function`

```python
array_function = 'vertcat'
```

把标量拼成列向量的构造函数名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:36`

<a id="casadiexpressionlowerer-concatenate_function"></a>

#### `concatenate_function`

```python
concatenate_function = 'vertcat'
```

默认拼接函数名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:38`

<a id="casadiexpressionlowerer-where_function"></a>

#### `where_function`

```python
where_function = 'if_else'
```

符号条件选择函数名，条件为 SX 表达式而非 Python 布尔值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:40`

<a id="casadiexpressionlowerer-literal"></a>

#### `literal`

```python
def literal(value: object) -> str
```

把 Python 字面量降为 CasADi 源码，不导入 CasADi。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>object</code> | <code>—</code> | 布尔、整数、字符串、浮点、数组或其它 <code>ca.DM</code> 接受的值。 |

**返回**

| 类型             | 说明                     |
| ---------------- | ------------------------ |
| <code>str</code> | 构造该字面量的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:67`

<a id="casadiexpressionlowerer-parameter_value"></a>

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:84`

<a id="casadiexpressionlowerer-resource_array"></a>

#### `resource_array`

```python
def resource_array(value: object, *, reshape: str | None = None, inline_value: object | None = None) -> str
```

为 CasADi 插值模板降低数值资源数据。

CasADi 插值构造器接收普通 Python 数值列表，不接收符号 `DM` 值，因此外部数组保留为加载表达式，内联数组在这里解析并展平。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>object</code> | <code>—</code> | 资源数组值，或指向外部数组的 payload 引用。 |
| <code>reshape</code> | <code>str \| None</code> | <code>None</code> | 外部数组读取后应用的形状源码，默认 <code>None</code> 表示不重塑。 |
| <code>inline_value</code> | <code>object \| None</code> | <code>None</code> | 内联资源值；内联数据由 <code>value</code> 解析，该参数不使用。 |

**返回**

| 类型             | 说明                   |
| ---------------- | ---------------------- |
| <code>str</code> | 资源数组的源码表达式。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:98`

<a id="casadiexpressionlowerer-array_from_scalars"></a>

#### `array_from_scalars`

```python
def array_from_scalars(items: list[str]) -> str
```

把标量源码表达式拼成 CasADi 列向量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>items</code> | <code>list[str]</code> | <code>—</code> | 各分量的源码表达式。 |

**返回**

| 类型             | 说明                   |
| ---------------- | ---------------------- |
| <code>str</code> | 构造列向量的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:126`

<a id="casadiexpressionlowerer-zeros"></a>

#### `zeros`

```python
def zeros(shape: str) -> str
```

按 CasADi 的显式矩阵维度创建零值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>shape</code> | <code>str</code> | <code>—</code> | 形状源码，例如 <code>"(3,)"</code> 或 <code>"(2, 3)"</code>。 |

**返回**

| 类型             | 说明               |
| ---------------- | ------------------ |
| <code>str</code> | 零矩阵的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:137`

<a id="casadiexpressionlowerer-flatten_storage"></a>

#### `flatten_storage`

```python
def flatten_storage(expression: str) -> str
```

把 CasADi 列主序矩阵转成 FlyRuler 的行主序存储。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>expression</code> | <code>str</code> | <code>—</code> | 待展平的 CasADi 源码表达式。 |

**返回**

| 类型             | 说明                           |
| ---------------- | ------------------------------ |
| <code>str</code> | 转置后按列优先展平的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:152`

<a id="casadiexpressionlowerer-flatten_output"></a>

#### `flatten_output`

```python
def flatten_output(expression: str, size: int, shape: list[int]) -> str
```

把单个路由输出打包进公开的扁平行主序向量。

CasADi 标量不总能提供 `.T`，矩阵则可以，因此先用 `vertcat` 归一化标量与向量输出；矩阵在 reshape 前转置，外部顺序因此保持行主序。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>expression</code> | <code>str</code> | <code>—</code> | 待打包的输出表达式。 |
| <code>size</code> | <code>int</code> | <code>—</code> | 打包后的元素个数。 |
| <code>shape</code> | <code>list[int]</code> | <code>—</code> | 输出的逻辑形状，长度大于 1 表示矩阵。 |

**返回**

| 类型             | 说明                                           |
| ---------------- | ---------------------------------------------- |
| <code>str</code> | reshape 成 <code>(size, 1)</code> 的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:163`

<a id="casadiexpressionlowerer-reshape_storage"></a>

#### `reshape_storage`

```python
def reshape_storage(expression: str, shape: str) -> str
```

把 FlyRuler 行主序存储还原成自然的 CasADi 矩阵。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>expression</code> | <code>str</code> | <code>—</code> | 待重塑的源码表达式。 |
| <code>shape</code> | <code>str</code> | <code>—</code> | 目标形状源码。 |

**返回**

| 类型             | 说明               |
| ---------------- | ------------------ |
| <code>str</code> | 重塑后的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:181`

<a id="casadiexpressionlowerer-concatenate"></a>

#### `concatenate`

```python
def concatenate(parts: str, axis: int = 0) -> str
```

用垂直或水平拼接合并 CasADi 存储片段。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>parts</code> | <code>str</code> | <code>—</code> | 已写好的参数列表源码，例如 <code>"a, b"</code>。 |
| <code>axis</code> | <code>int</code> | <code>0</code> | 拼接轴，默认 0 使用 <code>vertcat</code>，其余取值使用 <code>horzcat</code>。 |

**返回**

| 类型             | 说明                 |
| ---------------- | -------------------- |
| <code>str</code> | 拼接调用的源码片段。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:199`

<a id="casadiexpressionlowerer-lower_program"></a>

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:223`

<a id="casadiexpressionlowerer-lower_expr"></a>

#### `lower_expr`

```python
def lower_expr(node: PyExprNode, var_env: dict[str, str], references: Mapping[str, str] | None = None, *, expand_expr_id: str | None = None) -> str
```

把单个类型化 IR 节点递归降低为 CasADi 源码。

CasADi 的矩阵存储、拼接、归约与符号控制流语义与 NumPy/JAX 不同，因此这里单独维护节点分发，让这些转换直接可见，无需跟随继承钩子。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>node</code> | <code>PyExprNode</code> | <code>—</code> | 待降低的表达式节点。 |
| <code>var_env</code> | <code>dict[str, str]</code> | <code>—</code> | 变量路径到源码表达式的映射。 |
| <code>references</code> | <code>Mapping[str, str] \| None</code> | <code>None</code> | 已降低公共子表达式的缓存，默认 <code>None</code> 表示不使用。 |
| <code>expand_expr_id</code> | <code>str \| None</code> | <code>None</code> | 需要强制展开而不是引用缓存的表达式 id，默认 <code>None</code>。 |

**返回**

| 类型             | 说明                         |
| ---------------- | ---------------------------- |
| <code>str</code> | 该节点的 CasADi 源码表达式。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>KeyError</code> | 信号节点在 <code>var_env</code> 中找不到映射。 |
| <code>ValueError</code> | 整数索引缺值、节点类型未知、表达式缺少算子，或 <code>resource_call</code> 没有资源声明。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:265`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/casadi_lowering.py:27`
