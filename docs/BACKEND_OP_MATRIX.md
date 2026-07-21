# Backend Operation Capability Matrix

本文档概括 FlyRuler 91 个注册 operation 在 NumPy、JAX 与 CasADi SX backend 中的语义。代码事实源是 `python/fly_ruler_core/codegen/capabilities.py`，端到端事实源是 `python/tests/test_operation_conformance.py`。

## 图例

| 标记 | 含义 |
|---|---|
| ✅ | 与对应 NumPy 语义一致 |
| 🔧 | 通过显式 lowering 保持 FlyRuler shape/layout 语义 |
| ⚠️ | 支持，但具有列出的固定限制 |
| ❌ | 在 source 生成前抛出 `BackendCapabilityError` |

## 运算组

| 运算组 | Operations | NumPy | JAX | CasADi |
|---|---|---:|---:|---:|
| 算术 | `add sub mul truediv neg pow power` | ✅ | ✅ | ✅ |
| 三角/双曲 | `sin cos tan asin acos atan atan2 sinh cosh tanh asinh acosh atanh` | ✅ | ✅ | ✅ |
| 指数/数值 | `exp log log10 sqrt abs sign ceil floor radians degrees` | ✅ | ✅ | 🔧 |
| 正则化 | `smooth_abs smooth_norm smooth_positive smooth_clip smooth_sqrt regularized_divide` | ✅ | ✅ | 🔧 |
| 比较 | `max min clip greater_than less_than greater_equal less_equal` | ✅ | ✅ | 🔧 |
| 创建 | `const scalar vector matrix zeros ones eye zeros_like ones_like` | ✅ | ✅ | 🔧 |
| shape | `reshape flatten concatenate stack squeeze unsqueeze expand_dims` | ✅ | ✅ | 🔧 |
| 线性代数 | `matmul dot cross hadamard norm det inv solve` | ✅ | ✅ | 🔧 |
| 逻辑 | `where if_else logic_and logic_or logic_not` | ✅ | ✅ | ✅ |
| reduction | `sum mean prod max_reduce min_reduce argmax argmin` | ✅ | ✅ | ⚠️ |
| indexing | `getitem get_at update_at add_at` | 🔧 | 🔧 | ⚠️ |
| AD | `stop_gradient ste` | ✅ | 🔧 | ❌ |
| 其它 | `polyval resource_call round custom_call` | ⚠️ | ⚠️ | ⚠️ |

## 关键 lowering

| Operation | NumPy | JAX | CasADi |
|---|---|---|---|
| `hadamard(a,b)` | `a * b` | `a * b` | `ca.times(a,b)` |
| `solve(A,b)` | `np.linalg.solve` | `jnp.linalg.solve` | `ca.solve` |
| `matmul(A,b)` | `A @ b` | `A @ b` | `ca.mtimes(A,b)` |
| `stack(vs, axis=0)` | `np.stack` | `jnp.stack` | column vectors `horzcat(...).T` |
| `stack(vs, axis=1)` | `np.stack` | `jnp.stack` | `horzcat(...)` |
| `M[1,2]` | scalar index | scalar index | scalar index |
| `flatten(M)` | row-major | row-major | `ca.vec(M.T)` |
| `prod(x)` | native reduction | native reduction | fixed-shape exact multiplication |
| `update_at` | generated copy + assignment | `.at[index].set` | unsupported |
| `add_at` | generated copy + `np.add.at` | `.at[index].add` | unsupported |

## CasADi 限制

- `round` 不支持。CasADi 没有与 NumPy banker rounding 一致的 SX operation，不能用 `floor(x + 0.5)` 冒充。
- `argmax`、`argmin` 不支持。
- `update_at`、`add_at` 不支持 functional scatter 语义。
- `stop_gradient`、`ste` 不支持 SX custom derivative 语义。
- `norm` 仅支持 `ord=1`、`ord=2` 和 `ord="fro"`。
- `max_reduce`、`min_reduce` 仅支持 `axis=None` 的全局 reduction。
- `prod` 根据编译期 shape 展开精确乘积，不使用会破坏零值、符号和导数的 `exp(sum(log(x)))`。

## 三 backend 共同不支持

`fr.math.split()` 是声明期静态展开：它根据已知 storage shape 返回固定 tuple，并把每个分片写成 typed `getitem` slice，因此不会在持久 IR 中出现 `split` operation。`custom_call` 携带 Python callable，无法进入可持久化 SystemIR，因此在声明期拒绝。

## Shape 与 indexing 规则

- FlyRuler storage 最高二维；`stack` 如果产生三维结果会在 metadata inference 阶段失败。
- `solve(A,b)` 要求 `A` 为方阵且 `b.shape[0] == A.shape[0]`，输出 shape 与 `b` 一致。
- Hadamard 只允许完全相同 shape 或 scalar broadcast；元素总数相同但 shape 不同不视为兼容。
- `getitem` 使用 typed integer/slice index；负整数和二维组合 index 保留 Python 语义。
- 符号运行时 gather 使用 `get_at`，普通 `__getitem__` 不接受符号 index。

## 导数语义

精确 `abs/sqrt/clip/max/min` 保留真实非光滑或奇异语义。需要有限 Jacobian/Hessian 时显式使用 `smooth_abs/smooth_norm/smooth_positive/smooth_clip/smooth_sqrt/regularized_divide` 并提供具有物理单位的正 epsilon。CasADi 与 JAX 的 regularized operation Jacobian 由端到端测试对比，不在 lowerer 中添加隐藏 epsilon。
