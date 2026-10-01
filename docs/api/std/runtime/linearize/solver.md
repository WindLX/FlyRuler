# fly_ruler_std.runtime.linearize.solver

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

线性化求解器核心逻辑。

在指定操作点处对 CasADi 编译模型求 Jacobian，得到线性状态空间 (A, B, C, D)，并支持状态变换。

## 公开成员

| 名称                                          | 类型 | 定义位置 |
| --------------------------------------------- | ---- | -------- |
| [`LinearizationSolver`](#linearizationsolver) | 类   | 本页     |

## 定义

<a id="linearizationsolver"></a>

### `LinearizationSolver`

```python
class LinearizationSolver(model: CompiledModel[CasadiArray], spec: LinearizationSpec)
```

在操作点求 Jacobian 得到线性状态空间模型的求解器。

支持按 `x_keys`、`u_keys`、`y_keys` 选取变量子集，并可通过状态映射做相似变换。

```python
solver = LinearizationSolver(compiled_model, linearize_spec)
result = solver.solve()
```

<a id="linearizationsolver-__init__"></a>

#### `__init__`

```python
def __init__(model: CompiledModel[CasadiArray], spec: LinearizationSpec)
```

保存模型与规格并校验后端、键名与变量尺寸。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[CasadiArray]</code> | <code>—</code> | 以 <code>fr.backends.casadi</code> 后端编译的模型。 |
| <code>spec</code> | <code>LinearizationSpec</code> | <code>—</code> | 线性化规格，定义操作点、变量子集与可选状态映射。 |

**异常**

| 类型                   | 说明                                   |
| ---------------------- | -------------------------------------- |
| <code>TypeError</code> | 模型不是用 CasADi 后端编译的。         |
| <code>KeyError</code>  | 规格中的键不在模型对应的变量键集合中。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/solver.py:36`

<a id="linearizationsolver-model"></a>

#### `model`

```python
model = model
```

以 CasADi 后端编译的模型。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/solver.py:47`

<a id="linearizationsolver-spec"></a>

#### `spec`

```python
spec = spec
```

线性化规格。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/solver.py:49`

<a id="linearizationsolver-solve"></a>

#### `solve`

```python
def solve() -> LinearizationResult
```

在当前操作点线性化模型得到状态空间矩阵。

计算动态与输出对状态、输入的 Jacobian 得到 A、B、C、D，并按需应用状态映射的相似变换。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>LinearizationResult</code> | 线性化结果，含操作点状态、输入、输出、状态导数、A、B、C、D 与元数据。 |

**异常**

| 类型                    | 说明                                              |
| ----------------------- | ------------------------------------------------- |
| <code>ValueError</code> | 操作点处 A、B、C、D、输出或状态导数出现非有限值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/solver.py:134`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/linearize/solver.py:23`
