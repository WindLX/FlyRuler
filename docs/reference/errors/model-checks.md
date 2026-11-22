---
prev: false
next: false
---

# 模型检查诊断

`compiler.prepare` 在生成目标代码前会运行 Rust 图检查器，校验端口连接、信号引用、表达式、资源与状态更新规则。所有错误诊断在 Python 入口汇总为 `ValueError`（形式如 `error[1]: <消息>`），警告则不会阻断准备流程。

## 1. 连接与信号

实现路径均相对于 `packages/fly_ruler/rust/src/compiler/check/`：

| 诊断标识 | 常见报错特征与触发条件 | 修复方向 | 实现文件 |
| --- | --- | --- | --- |
| `flyruler::check::unknown_signal` | 连接源或目标路径不在信号索引中 | 核对根名、实例名与块端口声明 | `connections.rs` |
| `flyruler::check::dim_mismatch` | `Dim mismatch`：连接两端维度不兼容 | 统一两端 shape 或用 `reshape` 转换后连接 | `connections.rs` |
| `flyruler::check::dtype_mismatch` | 连接两端逻辑数据类型（`Float` / `Bool`）不同 | 显式对齐数据类型，不可隐式转换 | `connections.rs` |
| `flyruler::check::duplicate_signal_path` | 同一路径被重复声明 | 为同层实例或端口改用唯一名称 | `ports.rs` |
| `flyruler::check::unknown_signal_ref` | 表达式引用了不属于当前模型的信号 | 检查跨声明引用并核对完整路径 | `expr_refs.rs` |

## 2. 表达式与资源

| 诊断标识 | 常见报错特征与触发条件 | 修复方向 | 实现文件 |
| --- | --- | --- | --- |
| `flyruler::check::unknown_op` | 表达式操作名未登记 | 使用公开 `fr.math` 算子或已注册的用户算子 | `ops.rs` |
| `flyruler::check::wrong_arity` | 算子参数个数不在允许区间 | 对照 API 签名补齐或删减参数 | `ops.rs` |
| `flyruler::check::matmul_dim` | 矩阵乘法内维或点积形状不匹配 | 核对左右操作数 shape，区分 `*` 与 `@` | `op_dims.rs` |
| `flyruler::check::broadcast_dim` | 广播、`stack` 或 `concatenate` 维度约束不满足 | 对齐参与运算的轴长度 | `op_dims.rs` |
| `flyruler::check::invalid_expression_metadata` | 表达式元数据推断失败 | 按消息中的 `operation` / `reason` 修复形状或属性 | `expr_helpers.rs` |
| `flyruler::check::uninferrable_dim` | **警告**：非 `resource_call` 操作缺少可推断维度 | 检查相关算子或显式声明输出 `dim` | `expr_helpers.rs` |
| `flyruler::check::unknown_resource` | 表达式引用了未登记的资源 | 在同一声明作用域内创建资源并使用对应句柄 | `expr_refs.rs` |
| `flyruler::check::resource_kind_mismatch` | 引用的资源类型与声明类型不一致 | 使用匹配的 `interpolator` / `matrix_table` 句柄 | `expr_refs.rs` |
| `flyruler::check::invalid_resource_call` | `resource_call` 缺少合法资源参数 | 通过公开资源入口构造调用 | `expr_refs.rs` |

## 3. 输出与状态规则

| 诊断标识 | 常见报错特征与触发条件 | 修复方向 | 实现文件 |
| --- | --- | --- | --- |
| `flyruler::check::unknown_output_target` | 块输出表达式指向未声明的输出 | 检查 `fr.output` 名称与声明 | `outputs.rs` |
| `flyruler::check::output_dim` | 块输出表达式与声明维度不符 | 修复表达式或调整 `fr.output(..., dim=...)` | `outputs.rs` |
| `flyruler::check::system_output_dim` | 系统导出表达式与系统端口维度不符 | 核对 `fr.export` 表达式形状 | `outputs.rs` |
| `flyruler::check::invalid_tangent` | 状态流形（如 `SO3`）与状态维度不兼容 | 按流形表示要求声明状态维度 | `state_updates.rs` |
| `flyruler::check::dynamics_dim` | 导数表达式与状态切空间维度不符 | 对齐 `fr.dynamics` 右端维度（`SO3` 按切空间 3 维给导数） | `state_updates.rs` |
| `flyruler::check::next_step_dim` | 离散更新表达式与离散状态维度不符 | 统一 `fr.next_step` 右端与 `fr.dstate` shape | `state_updates.rs` |
| `flyruler::check::constraint_dim` | 投影约束表达式与连续状态维度不同 | `fr.constrain` 必须返回与原状态相同的完整维度 | `state_updates.rs` |
| `flyruler::check::unknown_dynamics_target` | `fr.dynamics` 键不是已声明的连续状态 | 传入对应的 `fr.state` 句柄 | `state_updates.rs` |
| `flyruler::check::unknown_next_step_target` | `fr.next_step` 键不是已声明的离散状态 | 传入对应的 `fr.dstate` 句柄 | `state_updates.rs` |
| `flyruler::check::unknown_constraint_target` | `fr.constrain` 键不是已声明的连续状态 | 检查约束目标句柄 | `state_updates.rs` |
| `flyruler::check::foreign_state_target` | 动力学或约束试图更新其他块的状态 | 将更新留在状态所属块内，通过端口传递外部信号 | `state_updates.rs` |
| `flyruler::check::foreign_dstate_target` | 离散更新试图修改其他块的离散状态 | 将 `fr.next_step` 留在状态所属块内 | `state_updates.rs` |

::: tip 声明期提前拦截说明部分非法输入会在 `System.build()` 阶段提前由 Python / FFI 入口直接拒绝，不会等到 `compiler.prepare` 检查器才报错。排查时优先精简公开声明代码，避免手工修改序列化 IR。:::

## 复现与修复连接维度错误 {#复现与修复连接维度错误}

下面示例故意将 3 维根输入接到 2 维块输入以触发 `Dim mismatch`，再重新构建为匹配的 2 维输入并成功准备：

```python
import fly_ruler_core as fr
from fly_ruler_core import compiler
from pydantic import BaseModel
```

<<< @/../packages/fly_ruler/examples/core/error_contracts.py#connection

运行后预期先打印 `Dim mismatch` 的 `ValueError`，随后打印“连接维度已修复”。

## 相关阅读

- [声明式建模](/guide/concepts/modeling) · [信号数学与形状](/guide/modeling/signal-math)
- [模型准备 API](/api/core/compiler/#prepare) · [系统架构](/dev/components/core/19-system-architecture)
- 返回[按现象查错](/reference/errors/)
