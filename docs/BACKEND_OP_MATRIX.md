# Backend Op Matrix

本文档列出所有 FlyRuler op 在 NumPy、JAX、CasADi 三个 CodeGen 后端中的降低行为。

最后更新：2026-06-08　|　Op 数量：81

## 图例

| 符号 | 含义 |
|------|------|
| ✅ | 完全支持，通过通用分派 `np.*` / `jnp.*` / `ca.*` |
| 🔧 | 通过显式分派/特殊处理（见备注） |
| ⚠️ | 有限支持或有已知限制 |
| ❌ | 不支持（编译器 gap 或后端无此函数） |
| 🚫 | 已删除（后端 API 不兼容） |

---

## 1. Builtin Ops（11 个）

内联 Python 语法，不产生后端函数调用。

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `add` | ✅ `a + b` | ✅ `a + b` | ✅ `a + b` | Python 运算符 |
| `sub` | ✅ `a - b` | ✅ `a - b` | ✅ `a - b` | Python 运算符 |
| `mul` | ✅ `a * b` | ✅ `a * b` | ✅ `a * b` | Python 运算符 |
| `truediv` | ✅ `a / b` | ✅ `a / b` | ✅ `a / b` | Python 运算符 |
| `matmul` | ✅ `a @ b` | ✅ `a @ b` | ✅ `ca.mtimes(a, b)` | CasADi 不支持 `@` |
| `neg` | ✅ `-a` | ✅ `-a` | ✅ `-a` | Python 运算符 |
| `pow` | ✅ `np.power(a, b)` | ✅ `jnp.power(a, b)` | ✅ `ca.power(a, b)` | Rust Alias: pow→power |
| `getitem` | ✅ `a[idx]` | ✅ `a[idx]` | ✅ `a[idx]` | 整型索引，切片 |
| `transpose` | ✅ `a.T` | ✅ `a.T` | ✅ `a.T` | |
| `const` | ✅ 字面量 | ✅ 字面量 | ✅ `ca.SX(val)` | |
| `resource_call` | ✅ `_RESOURCES[...](args)` | ✅ `_RESOURCES[...](args)` | ✅ `_RESOURCES[...](args)` | 资源插值 |

---

## 2. Creation Ops（8 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `vector` | ✅ `.flatten()` | ✅ `.flatten()` | 🔧 `ca.vec(ca.vertcat(...))` | 显式分派 |
| `matrix` | ✅ `np.asarray(...)` | ✅ `jnp.asarray(...)` | 🔧 `ca.reshape(ca.vertcat(...), r, -1)` | 显式分派 |
| `scalar` | ✅ 裸值透传 | ✅ 裸值透传 | 🔧 `ca.SX(...)` | 显式分派 |
| `zeros` | ✅ `np.zeros(shape)` | ✅ `jnp.zeros(shape)` | 🔧 `ca.DM.zeros(n)` 或 `ca.DM.zeros(r, c)` | 通过 `_zeros` hook |
| `ones` | ✅ `np.ones(shape)` | ✅ `jnp.ones(shape)` | 🔧 `ca.DM.ones(n)` 或 `ca.DM.ones(r, c)` | 通过 `_ones` hook |
| `zeros_like` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.*` | |
| `ones_like` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.*` | |
| `eye` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.*` | |

---

## 3. Shape Ops（8 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `reshape` | ✅ 通用分派 | ✅ 通用分派 | 🔧 `ca.reshape(x, r, c)` | CasADi 需要解包参数（不用元组） |
| `flatten` | 🔧 `.flatten()` | 🔧 `.flatten()` | 🔧 `ca.vec(x)` | 显式分派（方法调用，非函数） |
| `concatenate` | ✅ `np.concatenate(...)` | ✅ `jnp.concatenate(...)` | 🔧 `ca.vertcat(*parts)` | CasADi axis 0 用 vertcat，axis 1 用 horzcat |
| `stack` | ✅ `np.stack(...)` | ✅ `jnp.stack(...)` | ✅ 通用分派 | |
| `split` | ⚠️ 编译器 gap | ⚠️ 编译器 gap | ⚠️ 编译器 gap | `infer_op_meta` 未处理 |
| `squeeze` | ⚠️ 编译器 gap | ⚠️ 编译器 gap | ⚠️ 编译器 gap | `infer_op_meta` 未处理 |
| `unsqueeze` | ⚠️ 编译器 gap | ⚠️ 编译器 gap | ⚠️ 编译器 gap | `infer_op_meta` 未处理 |
| `expand_dims` | ⚠️ 编译器 gap | ⚠️ 编译器 gap | ⚠️ 编译器 gap | `infer_op_meta` 未处理 |

---

## 4. Trig Ops（7 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `sin` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.sin` | |
| `cos` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.cos` | |
| `tan` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.tan` | |
| `asin` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.asin` | |
| `acos` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.acos` | |
| `atan` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.atan` | |
| `atan2` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.atan2` | |

---

## 5. Hyperbolic Ops（6 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `sinh` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.sinh` | |
| `cosh` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.cosh` | |
| `tanh` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.tanh` | |
| `asinh` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.asinh` | |
| `acosh` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.acosh` | |
| `atanh` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.atanh` | |

---

## 6. Exp/Log Ops（5 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `exp` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.exp` | |
| `log` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.log` | |
| `log10` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.log10` | |
| `sqrt` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.sqrt` | |
| `power` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.power` | 通用分派（`pow` 是 Builtin alias） |

---

## 7. Rounding / Abs Ops（5 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `abs` | ✅ 通用分派 `np.abs` | ✅ 通用分派 `jnp.abs` | ✅ `ca.fabs` | `_CASADI_NAME_MAP`: abs→fabs |
| `sign` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.sign` | |
| `ceil` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.ceil` | |
| `floor` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.floor` | |
| `round` | ✅ 通用分派 `np.round` | ✅ 通用分派 `jnp.round` | 🔧 `ca.floor(x + 0.5)` | CasADi 无 `round`，显式分派 |

---

## 8. Comparison Ops（3 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `max` | ✅ `np.maximum(a, b)` | ✅ `jnp.maximum(a, b)` | ✅ `ca.fmax(a, b)` | Rust backend_name: `maximum`; CasADi: `maximum`→`fmax` |
| `min` | ✅ `np.minimum(a, b)` | ✅ `jnp.minimum(a, b)` | ✅ `ca.fmin(a, b)` | Rust backend_name: `minimum`; CasADi: `minimum`→`fmin` |
| `clip` | ✅ `np.clip(x, lo, hi)` | ✅ `jnp.clip(x, lo, hi)` | 🔧 `ca.fmax(ca.fmin(x, hi), lo)` | CasADi 无 `clip`，显式分派 |

---

## 9. Linear Algebra Ops（5 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `dot` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.dot` | |
| `cross` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.cross` | |
| `hadamard` | ✅ 通用分派 `np.hadamard` | ✅ 通用分派 `jnp.hadamard` | ✅ `ca.times` | `_CASADI_NAME_MAP`: hadamard→times |
| `norm` | 🔧 `np.linalg.norm(x)` | 🔧 `jnp.linalg.norm(x)` | 🔧 `ca.norm_2(x)` / `ca.norm_1(x)` / `ca.norm_fro(x)` | CasADi 根据 `ord` kwarg 显式分派 |
| `matmul` | → 见 Builtin 表 | | | |

---

## 10. Matrix Decomposition Ops（3 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `det` | 🔧 `np.linalg.det(A)` | 🔧 `jnp.linalg.det(A)` | ✅ 通用分派 `ca.det` | NumPy/JAX 需要 `linalg.` 前缀 |
| `inv` | 🔧 `np.linalg.inv(A)` | 🔧 `jnp.linalg.inv(A)` | ✅ 通用分派 `ca.inv` | NumPy/JAX 需要 `linalg.` 前缀 |
| `solve` | 🔧 `np.linalg.solve(A, b)` | 🔧 `jnp.linalg.solve(A, b)` | ✅ 通用分派 `ca.solve` | NumPy/JAX 需要 `linalg.` 前缀 |
| `eig` | 🚫 | 🚫 | 🚫 | 已删除 — CasADi API 不兼容 |
| `svd` | 🚫 | 🚫 | 🚫 | 已删除 — CasADi 3.7.2 无 `svd` |
| `pinv` | 🚫 | 🚫 | 🚫 | 已删除 — CasADi MX-only |
| `lu` | 🚫 | 🚫 | 🚫 | 已删除 — CasADi 3.7.2 无 LU 分解 |
| `cholesky` | 🚫 | 🚫 | 🚫 | 已删除 — `ca.chol` API 与 NumPy 不同 |
| `qr` | 🚫 | 🚫 | 🚫 | 已删除 — `ca.qr` 返回 (Q, R) 元组，与 NumPy 不兼容 |

---

## 11. Logic Ops（5 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `if_else` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.if_else` | |
| `where` | ✅ → `if_else` | ✅ → `if_else` | ✅ → `ca.if_else` | Rust Alias: where→if_else |
| `logic_and` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.logic_and` | |
| `logic_or` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.logic_or` | |
| `logic_not` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.logic_not` | |

---

## 12. Reduction Ops（7 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `sum` | ✅ `np.sum(x, axis=...)` | ✅ `jnp.sum(x, axis=...)` | 🔧 `ca.sum1(x)` / `ca.sum2(x)` / `ca.sum(x, dim)` | CasADi 根据 `axis` 值显式分派 |
| `mean` | ✅ `np.mean(x, axis=...)` | ✅ `jnp.mean(x, axis=...)` | 🔧 `(ca.sum1(x) / ca.numel(x))` 等 | CasADi 无 `mean`，用 sum/n 实现 |
| `max_reduce` | ✅ `np.max(x, axis=...)` | ✅ `jnp.max(x, axis=...)` | ⚠️ `ca.mmax(x)`（仅 `axis=None`） | CasADi 无逐轴 `mmax`; `axis≠None` 抛出 `NotImplementedError` |
| `min_reduce` | ✅ `np.min(x, axis=...)` | ✅ `jnp.min(x, axis=...)` | ⚠️ `ca.mmin(x)`（仅 `axis=None`） | 同上 |
| `prod` | ✅ `np.prod(x, axis=...)` | ✅ `jnp.prod(x, axis=...)` | ❌ 抛出 `NotImplementedError` | CasADi 无 `prod` |
| `argmax` | ✅ `np.argmax(x, axis=...)` | ✅ `jnp.argmax(x, axis=...)` | ❌ 抛出 `NotImplementedError` | CasADi 无 `argmax` |
| `argmin` | ✅ `np.argmin(x, axis=...)` | ✅ `jnp.argmin(x, axis=...)` | ❌ 抛出 `NotImplementedError` | CasADi 无 `argmin` |

---

## 13. Indexing Ops（3 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `get_at` | ⚠️ 编译器 gap | ⚠️ 编译器 gap | ⚠️ 编译器 gap | `infer_op_meta` 未处理 |
| `update_at` | ⚠️ 编译器 gap | ⚠️ 编译器 gap | ⚠️ 编译器 gap | `infer_op_meta` 未处理 |
| `add_at` | ⚠️ 编译器 gap | ⚠️ 编译器 gap | ⚠️ 编译器 gap | `infer_op_meta` 未处理 |

---

## 14. Advanced Ops（4 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `polyval` | ✅ 通用分派 | ✅ 通用分派 | ✅ 通用分派 `ca.polyval` | |
| `stop_gradient` | ✅ 通用分派 | ✅ 通用分派 | ⚠️ 恒等透传 | `ca.stop_diff` 仅 MX（非 SX）；CasADi 后端直通 |
| `ste` | ⚠️ 编译器 gap | ⚠️ 编译器 gap | ⚠️ 编译器 gap | `infer_op_meta` 未处理 |
| `custom_call` | ⚠️ 编译器 gap | ⚠️ 编译器 gap | ⚠️ 编译器 gap | 需要运行时函数注入 |

---

## 15. Angle Conversion Ops（2 个）

| Op | NumPy | JAX | CasADi | 备注 |
|----|-------|-----|--------|------|
| `radians` | ✅ `np.radians(x)` | ✅ `jnp.radians(x)` | 🔧 `x * ca.pi / 180.0` | CasADi 无 `radians`，显式分派 |
| `degrees` | ✅ `np.degrees(x)` | ✅ `jnp.degrees(x)` | 🔧 `x * 180.0 / ca.pi` | CasADi 无 `degrees`，显式分派 |

---

## CasADi 名称映射表（`_CASADI_NAME_MAP`）

| 规范名称 | CasADi 函数 | 原因 |
|---------|-----------|------|
| `abs` | `ca.fabs` | CasADi 没有 `abs`，使用 `fabs` |
| `maximum` | `ca.fmax` | CasADi 没有 `maximum`，逐元素 max 用 `fmax` |
| `minimum` | `ca.fmin` | CasADi 没有 `minimum`，逐元素 min 用 `fmin` |
| `max_reduce` | `ca.mmax` | CasADi 归约 max 函数名不同 |
| `min_reduce` | `ca.mmin` | CasADi 归约 min 函数名不同 |
| `hadamard` | `ca.times` | CasADi 逐元素乘法函数名不同 |

## NumPy/JAX 名称映射表（`linalg.*` 前缀）

| 规范名称 | 实际函数 | 原因 |
|---------|---------|------|
| `norm` | `np.linalg.norm` / `jnp.linalg.norm` | NumPy 没有顶层 `norm` |
| `det` | `np.linalg.det` / `jnp.linalg.det` | 同上 |
| `inv` | `np.linalg.inv` / `jnp.linalg.inv` | 同上 |
| `solve` | `np.linalg.solve` / `jnp.linalg.solve` | 同上 |

## 已知编译器 Gap（10 个 op）

以下 op 在 Rust 注册表中存在，但编译器 `infer_op_meta` 不处理它们，导致无法完成 CodeGen：

| Op | 类别 | 原因 |
|----|------|------|
| `split` | Shape | `infer_op_meta` 无 shape/dtype 推断 |
| `squeeze` | Shape | 同上 |
| `unsqueeze` | Shape | 同上 |
| `expand_dims` | Shape | 同上 |
| `ste` | Advanced | 同上 |
| `get_at` | Indexing | 同上 |
| `update_at` | Indexing | 同上 |
| `add_at` | Indexing | 同上 |
| `custom_call` | Advanced | 需要运行时函数注入 |
| `prod` | Reduction | CasADi 抛出 `NotImplementedError` |
| `argmax` | Reduction | CasADi 抛出 `NotImplementedError` |
| `argmin` | Reduction | CasADi 抛出 `NotImplementedError` |

## 各后端显式分派汇总

### CasADi 显式分派（16 个 op）
`matmul`, `pow`, `vector`, `matrix`, `scalar`, `flatten`, `concatenate`, `clip`, `norm`, `sum`, `mean`, `max_reduce`, `min_reduce`, `radians`, `degrees`, `round`

### NumPy/JAX 显式分派（8 个 op）
`matmul`, `pow`, `vector`, `matrix`, `scalar`, `flatten` — 其余通过通用分派
