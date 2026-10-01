# fly_ruler_std.runtime.trim.solver

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

配平求解器核心逻辑。

基于 CasADi 符号计算构建 NLP 问题，使用 IPOPT 等求解器寻找稳态配平点。

## 公开成员

| 名称                        | 类型 | 定义位置 |
| --------------------------- | ---- | -------- |
| [`TrimSolver`](#trimsolver) | 类   | 本页     |

## 定义

<a id="trimsolver"></a>

### `TrimSolver`

```python
class TrimSolver(model: CompiledModel[CasadiArray], spec: TrimSpec)
```

基于 CasADi 与 IPOPT 的配平求解器。

为 SO3 状态自动添加与表示方式对应的流形约束，未显式给出的四元数与旋转矩阵初始猜测使用单位存储。

```python
solver = TrimSolver(compiled_model, trim_spec)
result = solver.solve(verbose=True)
```

<a id="trimsolver-__init__"></a>

#### `__init__`

```python
def __init__(model: CompiledModel[CasadiArray], spec: TrimSpec)
```

保存模型与规格并校验后端、键名与变量尺寸。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[CasadiArray]</code> | <code>—</code> | 以 <code>fr.backends.casadi</code> 后端编译的模型。 |
| <code>spec</code> | <code>TrimSpec</code> | <code>—</code> | 配平规格，定义约束、边界、目标权重与求解器选项。 |

**异常**

| 类型                   | 说明                                   |
| ---------------------- | -------------------------------------- |
| <code>TypeError</code> | 模型不是用 CasADi 后端编译的。         |
| <code>KeyError</code>  | 规格中的键不在模型对应的变量键集合中。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/solver.py:34`

<a id="trimsolver-model"></a>

#### `model`

```python
model = model
```

以 CasADi 后端编译的模型。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/solver.py:45`

<a id="trimsolver-spec"></a>

#### `spec`

```python
spec = spec
```

配平规格。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/solver.py:47`

<a id="trimsolver-solve"></a>

#### `solve`

```python
def solve(verbose: bool = False) -> TrimResult
```

构建并求解配平 NLP 问题。

约束来自状态、输入与输出的取值和边界、状态导数目标以及 SO3 流形；目标函数最小化输入平方与未约束状态导数的平方和。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>verbose</code> | <code>bool</code> | <code>False</code> | 是否打印 IPOPT 求解过程与计时信息。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>TrimResult</code> | 配平结果，含最优状态、输入、数值评估得到的输出与状态导数及求解统计。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 模型缺少向量布局、SO3 表示不受支持、SO3 初始值非法， 或初始猜测在目标、约束或雅可比上产生非有限值。 |
| <code>KeyError</code> | 约束中引用了不在任何变量切片中的键。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/solver.py:114`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/trim/solver.py:21`
