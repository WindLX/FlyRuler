# fly_ruler_core.runtime.model

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

一次编译产物的运行时所有权与公开向量空间。

`CompiledModel` 把三份不可变描述组合在一起：Rust 计划定义路径与切片，生成模块持有可执行函数，后端负责数组构造。持久化的 `Artifact` 只是来源信息；当 `cache_policy='off'` 时没有 artifact 也能正常执行。

连续 SO3 状态说明了这些视图为何由计划驱动：`x` 保存四元数或九个矩阵元素，而 `xdot` 保存动力学声明的三个切空间坐标。消费方不得按数组长度从一方推断另一方布局，`VariableView` 分别暴露每个编译空间。

## 公开成员

| 名称                                                | 类型 | 定义位置 |
| --------------------------------------------------- | ---- | -------- |
| [`ArrayT`](#arrayt)                                 | 属性 | 本页     |
| [`CompiledModel`](#compiledmodel)                   | 类   | 本页     |
| [`render_layout_markdown`](#render_layout_markdown) | 函数 | 本页     |

## 定义

<a id="arrayt"></a>

### `ArrayT`

```python
ArrayT = TypeVar('ArrayT')
```

任意后端数组类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:25`

<a id="compiledmodel"></a>

### `CompiledModel`

```python
class CompiledModel(module: GeneratedModule[ArrayT], plan: PyCompiledPlan, backend: Backend[ArrayT], dt: float = 0.0, artifact: Artifact | None = None, compilation_report: CompilationReport | None = None)
```

某个编译后端的可执行函数，以及覆盖全部扁平 ABI 向量的路径视图。

初始化时参数 payload 引用被解析一次并作为 `p` 的默认值。`x/xd/u/p.build` 把命名值转换为后端原生的扁平向量，`x/xd/y/effects.read` 执行反向映射；生成的数值函数本身只接受扁平向量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>module</code> | <code>GeneratedModule[ArrayT]</code> | <code>—</code> | 生成模块，持有连续与可选的离散、约束函数。 |
| <code>plan</code> | <code>PyCompiledPlan</code> | <code>—</code> | Rust 编译计划，定义各变量空间的路径、切片与执行顺序。 |
| <code>backend</code> | <code>Backend[ArrayT]</code> | <code>—</code> | 负责数组构造与宿主转换的后端实现。 |
| <code>dt</code> | <code>float</code> | <code>0.0</code> | 离散步长，单位为秒，<code>0.0</code> 表示未声明。 |
| <code>artifact</code> | <code>Artifact \| None</code> | <code>None</code> | 编译产物的来源信息，没有持久化产物时为 <code>None</code>。 |
| <code>compilation_report</code> | <code>CompilationReport \| None</code> | <code>None</code> | 编译过程报告，未收集时为 <code>None</code>。 |

<a id="compiledmodel-module"></a>

#### `module`

```python
module: GeneratedModule[ArrayT]
```

生成模块，持有可执行的扁平向量函数与维度常量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:46`

<a id="compiledmodel-plan"></a>

#### `plan`

```python
plan: PyCompiledPlan
```

Rust 编译计划，提供各变量空间的路径、切片与执行顺序。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:49`

<a id="compiledmodel-backend"></a>

#### `backend`

```python
backend: Backend[ArrayT]
```

负责数组构造、扁平化与宿主转换的后端实现。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:52`

<a id="compiledmodel-dt"></a>

#### `dt`

```python
dt: float = 0.0
```

离散步长，单位为秒，`0.0` 表示未声明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:55`

<a id="compiledmodel-artifact"></a>

#### `artifact`

```python
artifact: Artifact | None = None
```

编译产物的来源信息，没有持久化产物时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:58`

<a id="compiledmodel-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport | None = None
```

编译过程报告，未收集时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:61`

<a id="compiledmodel-x"></a>

#### `x`

```python
x: VariableView[ArrayT] = field(init=False)
```

状态空间视图，按计划顺序暴露全部状态切片。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:64`

<a id="compiledmodel-xdot"></a>

#### `xdot`

```python
xdot: VariableView[ArrayT] = field(init=False)
```

状态导数空间视图，坐标由动力学声明而非由 `x` 长度推断。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:67`

<a id="compiledmodel-xd"></a>

#### `xd`

```python
xd: VariableView[ArrayT] = field(init=False)
```

离散状态空间视图，用于逐步更新的状态量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:70`

<a id="compiledmodel-u"></a>

#### `u`

```python
u: VariableView[ArrayT] = field(init=False)
```

输入空间视图，覆盖全部外部输入切片。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:73`

<a id="compiledmodel-p"></a>

#### `p`

```python
p: VariableView[ArrayT] = field(init=False)
```

参数空间视图，缺失取值由 `param_defaults` 提供默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:76`

<a id="compiledmodel-y"></a>

#### `y`

```python
y: VariableView[ArrayT] = field(init=False)
```

输出空间视图，只读，不参与 `build` 打包。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:79`

<a id="compiledmodel-effects"></a>

#### `effects`

```python
effects: VariableView[ArrayT] = field(init=False)
```

效应空间视图，只读，汇总非状态、非输出的副作用量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:82`

<a id="compiledmodel-continuous_fn"></a>

#### `continuous_fn`

```python
continuous_fn: StepFn[ArrayT]
```

连续动力学与输出函数，签名为 `(t0, x0, xd0, u, p)`。

**返回**

| 类型                        | 说明                     |
| --------------------------- | ------------------------ |
| <code>StepFn[ArrayT]</code> | 生成模块暴露的连续函数。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:106`

<a id="compiledmodel-discrete_fn"></a>

#### `discrete_fn`

```python
discrete_fn: DiscreteFn[ArrayT]
```

内联积分器的一步更新函数。

**返回**

| 类型                            | 说明                     |
| ------------------------------- | ------------------------ |
| <code>DiscreteFn[ArrayT]</code> | 生成模块暴露的离散函数。 |

**异常**

| 类型                      | 说明                           |
| ------------------------- | ------------------------------ |
| <code>RuntimeError</code> | 当生成模块没有离散函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:115`

<a id="compiledmodel-constrain_fn"></a>

#### `constrain_fn`

```python
constrain_fn: ConstrainFn[ArrayT]
```

状态约束函数，把状态投影回声明的约束集合。

**返回**

| 类型                             | 说明                     |
| -------------------------------- | ------------------------ |
| <code>ConstrainFn[ArrayT]</code> | 生成模块暴露的约束函数。 |

**异常**

| 类型                      | 说明                           |
| ------------------------- | ------------------------------ |
| <code>RuntimeError</code> | 当生成模块没有约束函数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:129`

<a id="compiledmodel-n_x"></a>

#### `n_x`

```python
n_x: int
```

状态向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 状态维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:143`

<a id="compiledmodel-n_xdot"></a>

#### `n_xdot`

```python
n_xdot: int
```

状态导数向量的标量总数。

**返回**

| 类型             | 说明           |
| ---------------- | -------------- |
| <code>int</code> | 状态导数维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:152`

<a id="compiledmodel-n_xd"></a>

#### `n_xd`

```python
n_xd: int
```

离散状态向量的标量总数。

**返回**

| 类型             | 说明           |
| ---------------- | -------------- |
| <code>int</code> | 离散状态维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:161`

<a id="compiledmodel-n_p"></a>

#### `n_p`

```python
n_p: int
```

参数向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 参数维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:170`

<a id="compiledmodel-n_u"></a>

#### `n_u`

```python
n_u: int
```

输入向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 输入维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:179`

<a id="compiledmodel-n_y"></a>

#### `n_y`

```python
n_y: int
```

输出向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 输出维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:188`

<a id="compiledmodel-n_e"></a>

#### `n_e`

```python
n_e: int
```

效应向量的标量总数。

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>int</code> | 效应维度。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:197`

<a id="compiledmodel-param_defaults"></a>

#### `param_defaults`

```python
param_defaults: dict[str, object]
```

解析后的参数默认值。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, object]</code> | 完整参数路径到默认值的字典，payload 引用已解析为具体对象。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:206`

<a id="compiledmodel-to_numpy"></a>

#### `to_numpy`

```python
def to_numpy(value: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray
```

把后端值转换为可预期的宿主 NumPy 数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>BuildValue[ArrayT]</code> | <code>—</code> | 待转换的后端值或宿主值。 |
| <code>copy</code> | <code>bool</code> | <code>True</code> | 是否强制复制，默认为 <code>True</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NumpyArray</code> | 类型为 <code>float64</code>、按 C 顺序存储的 NumPy 数组。 |

> [!NOTE]
>
> 默认 `copy=True` 时结果总是可写；`copy=False` 可能返回只读或由后端持有的视图，只适合立即检查。含自由变量的符号 CasADi 值必须先求值才能跨越这条数值宿主边界。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:214`

<a id="compiledmodel-dump"></a>

#### `dump`

```python
def dump() -> dict[str, object]
```

返回模型的可序列化摘要。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, object]</code> | 含后端名、步长、各空间维度、执行顺序与 artifact 键的字典。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:261`

<a id="compiledmodel-__init__"></a>

#### `__init__`

```python
def __init__(module: GeneratedModule[ArrayT], plan: PyCompiledPlan, backend: Backend[ArrayT], dt: float = 0.0, artifact: Artifact | None = None, compilation_report: CompilationReport | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:29`

<a id="render_layout_markdown"></a>

### `render_layout_markdown`

```python
def render_layout_markdown(model: CompiledModel[Any], *, include_defaults: bool = False) -> str
```

渲染随后端产物保存的向量布局文档。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[Any]</code> | <code>—</code> | 待渲染的已编译模型。 |
| <code>include_defaults</code> | <code>bool</code> | <code>False</code> | 是否把内联默认值展开写进表格，默认为 <code>False</code>。 |

**返回**

| 类型             | 说明                        |
| ---------------- | --------------------------- |
| <code>str</code> | Markdown 文本，以换行结尾。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/model.py:279`
