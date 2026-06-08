# LinearizationSolver

在指定操作点处对模型求 Jacobian，得到线性状态空间 (A, B, C, D)。

**要求：必须使用 `CasADiBackend` 编译的模型。**

## `LinearizationSpec`

```python
from fly_ruler_std.runtime.linearize import LinearizationSolver, LinearizationSpec

spec = LinearizationSpec(
    x_op={"x": [0.1, 0.0]},              # 状态操作点
    u_op={"control_input": 0.5},          # 输入操作点
    x_keys=["x"],                         # 要包含的状态键
    u_keys=["control_input"],             # 要包含的输入键
    y_keys=["position"],                  # 要包含的输出键
    p_override={"A": A_new},              # 覆盖参数
    state_mapping={"x": "position"},      # 状态映射（相似变换）
)
```

`x_op`、`u_op`、`p_override`、`x_keys`、`u_keys`、`y_keys` 和
`state_mapping` 都支持编译后 `model.x/u/p/y` 中的顶层变量名。完整拓扑 path
仍然兼容，适合调试和工具生成代码。

## 求解

```python
solver = LinearizationSolver(model, spec)
result = solver.solve()

print(f"A = {result.A}")
print(f"B = {result.B}")
print(f"C = {result.C}")
print(f"D = {result.D}")
```

## `LinearizationSpec` 字段

| 字段            | 类型                            | 说明                                |
| --------------- | ------------------------------- | ----------------------------------- |
| `x_op`          | `dict[str, float\|list[float]]` | 状态操作点值                        |
| `u_op`          | `dict[str, float\|list[float]]` | 输入操作点值                        |
| `x_keys`        | `list[str]`                     | 保留的状态通道（`None` = 全部，子集线性化时只选取指定通道） |
| `u_keys`        | `list[str]`                     | 保留的输入通道（`None` = 全部，子集线性化时只选取指定通道） |
| `y_keys`        | `list[str]`                     | 保留的输出通道（`None` = 全部，子集线性化时只选取指定通道） |
| `p_override`    | `dict[str, float\|ndarray]`     | 覆盖参数值                          |
| `state_mapping` | `dict[str, str]`                | 将状态 x 映射到输出 y，用于状态替换 |

如果某个 alias 映射到多个底层变量，线性化器会展开到对应的完整 path；映射两侧
同时是一组变量时，二者长度必须一致。

## `LinearizationResult`

| 字段 | 说明               |
| ---- | ------------------ |
| `A`  | 状态矩阵 (nx × nx) |
| `B`  | 输入矩阵 (nx × nu) |
| `C`  | 输出矩阵 (ny × nx) |
| `D`  | 直通矩阵 (ny × nu) |
| `x_op` | 操作点状态值 |
| `u_op` | 操作点输入值 |
| `y_op` | 操作点输出值 |
| `x_dot_op` | 操作点状态导数值 |
| `T` | 相似变换矩阵（仅在使用 `state_mapping` 时非空） |
| `state_mapping` | 实际应用的 state→output 映射 |

## 工作原理

1. 在 `(x_op, u_op)` 处调用 `continuous_fn` 获取符号表达式
2. 使用 CasADi 自动微分计算 Jacobian
3. 可选：通过 `state_mapping` 进行状态替换（相似变换），使得 A/B/C/D 对应指定的状态变量

## 相关页面

- [TrimSolver](/guide/runtime/trim-solver)
- [StateSpace](/guide/blocks/continuous-systems/state-space)
- [编译器](/dev/core/compiler)
