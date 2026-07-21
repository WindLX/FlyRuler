# LinearizationSolver

`LinearizationSolver` 在操作点处调用 CasADi 自动微分，生成连续时间 Jacobian `(A, B, C, D)`。模型必须由 `CompilerSpec(backend=fr.backends.casadi)` 编译。

操作点、通道选择和状态映射都使用完整路径。`x_keys`、`u_keys`、`y_keys` 为 `None` 时选择对应向量空间的全部变量；不要传短名称或 alias。

## `LinearizationSpec`

```python
from fly_ruler_std.runtime.linearize import LinearizationSolver, LinearizationSpec

spec = LinearizationSpec(
    x_op={"Root.eom::vel_body": [100.0, 0.0, 0.0]},
    u_op={"Root::u": [0.0, 0.0, 0.0, 0.4]},
    p_override={"Root.mass::weight_unc": [0.0]},
    x_keys=["Root.eom::vel_body", "Root.eom::omega_body"],
    u_keys=["Root::u"],
    y_keys=["Root::altitude", "Root::tas"],
    state_mapping={"Root.eom::vel_body": "Root::vel_body"},
)

result = LinearizationSolver(casadi_model, spec).solve()
print(result.A, result.B, result.C, result.D)
```

| 字段 | 说明 |
| --- | --- |
| `x_op` / `u_op` | 状态和输入操作点；未指定维度以零填充 |
| `p_override` | 完整参数路径的操作点覆盖值；其余参数采用默认值 |
| `x_keys` / `u_keys` / `y_keys` | 要保留的完整状态、输入、输出路径；`None` 为全部 |
| `state_mapping` | `{完整状态路径: 完整输出路径}`，将输出作为替代状态应用相似变换 |

`LinearizationResult` 包含 `A`、`B`、`C`、`D`，操作点 `x_op` / `u_op` / `y_op` / `x_dot_op`，实际选用的路径列表以及可选的相似变换 `T`。

## 工作方式

1. 以 `continuous_fn` 构造符号状态导数与输出。
2. 依完整路径选择通道并求对应 Jacobian。
3. 如指定 `state_mapping`，对结果应用状态替换的相似变换。

求解器会检查操作点处的状态导数、输出和 `A/B/C/D`。发现 NaN 或 Inf 时抛出 `ValueError`，并用完整路径指出矩阵行列，例如 `A[Root.eom::vel_body <- Root.eom::quat]`。这通常意味着操作点落在零范数、非法函数域、Euler gimbal lock、接触切换或硬饱和边界；应修正工作点、改用 regularized 表达或选择连续坐标，而不是忽略结果。

相关页面：[TrimSolver](/guide/runtime/trim-solver)、[StateSpace](/guide/blocks/continuous-systems/state-space)、[Core 编译器](/dev/core/compiler)。
