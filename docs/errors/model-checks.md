# 模型检查诊断

`compiler.prepare` 在生成目标前检查连接、信号引用、表达式、资源与状态更新。以下标识来自 Rust 检查器；公开 Python 入口将错误汇总为 `ValueError` 消息，参见[错误入口](index.md#rust-模型检查诊断)。警告不会单独让模型准备失败。

## 连接与信号

表内实现文件相对于 `packages/fly_ruler/rust/src/compiler/check/`，每条标识对应源文件中的诊断分支。

| 诊断标识 | 触发条件与处理 | 实现 |
| --- | --- | --- |
| `flyruler::check::unknown_signal` | 连接源或目标路径不在信号索引中；检查根名、实例名和端口声明 | `connections.rs` |
| `flyruler::check::dim_mismatch` | 连接两端维度不兼容；统一 shape 或显式转换后连接 | `connections.rs` |
| `flyruler::check::dtype_mismatch` | 连接两端逻辑数据类型不同；核对 dtype，不能靠连接隐式转换 | `connections.rs` |
| `flyruler::check::duplicate_signal_path` | 同一信号路径重复声明；为同层实例或端口选择唯一名称 | `ports.rs` |
| `flyruler::check::unknown_signal_ref` | 表达式引用了不在模型内的物理信号；检查跨声明引用和完整路径 | `expr_refs.rs` |

## 表达式与资源

| 诊断标识 | 触发条件与处理 | 实现 |
| --- | --- | --- |
| `flyruler::check::unknown_op` | 表达式的操作名未登记；使用公开 `fr.math` 或已声明的用户算子 | `ops.rs` |
| `flyruler::check::wrong_arity` | 算子的参数个数不在允许区间；按 API 签名传参 | `ops.rs` |
| `flyruler::check::matmul_dim` | 矩阵乘法内维或标量/向量点积形状不满足要求；核对左右 shape | `op_dims.rs` |
| `flyruler::check::broadcast_dim` | 广播、stack 或 concatenate 的维度约束不满足；按该操作的规则整理输入 | `op_dims.rs` |
| `flyruler::check::invalid_expression_metadata` | 表达式元数据推断失败；按消息中的 operation/reason 修复形状或属性 | `expr_helpers.rs` |
| `flyruler::check::uninferrable_dim` | **警告**：非 resource_call 操作缺少可推断的维度，相关维度检查被跳过；检查算子规则 | `expr_helpers.rs` |
| `flyruler::check::unknown_resource` | 表达式引用了未登记资源；在同一声明内创建资源并使用对应句柄 | `expr_refs.rs` |
| `flyruler::check::resource_kind_mismatch` | 引用的资源类型与声明不一致；使用正确类型的资源句柄 | `expr_refs.rs` |
| `flyruler::check::invalid_resource_call` | resource_call 缺少合法 resource 关键参数；通过公开资源入口构造调用 | `expr_refs.rs` |

## 输出与状态规则

| 诊断标识 | 触发条件与处理 | 实现 |
| --- | --- | --- |
| `flyruler::check::unknown_output_target` | 块输出表达式指向未声明输出；检查输出名与声明 | `outputs.rs` |
| `flyruler::check::output_dim` | 块输出表达式与声明维度不符；修复表达式或输出 shape | `outputs.rs` |
| `flyruler::check::system_output_dim` | 系统输出表达式与系统端口维度不符；核对导出形状 | `outputs.rs` |
| `flyruler::check::invalid_tangent` | 状态流形与状态维度不兼容；按流形表示选择维度 | `state_updates.rs` |
| `flyruler::check::dynamics_dim` | 导数表达式与状态切空间维度不符；SO(3) 导数维度不能按存储维度猜测 | `state_updates.rs` |
| `flyruler::check::next_step_dim` | 下一步表达式与离散状态维度不符；统一 shape | `state_updates.rs` |
| `flyruler::check::constraint_dim` | 投影表达式与连续状态维度不同；投影必须返回完整状态 | `state_updates.rs` |
| `flyruler::check::unknown_dynamics_target` | 动力学赋给未声明连续状态；使用对应的 state 句柄 | `state_updates.rs` |
| `flyruler::check::unknown_next_step_target` | 离散更新赋给未声明离散状态；使用 dstate 句柄 | `state_updates.rs` |
| `flyruler::check::unknown_constraint_target` | 约束赋给未声明连续状态；检查约束目标 | `state_updates.rs` |
| `flyruler::check::foreign_state_target` | 动力学或约束更新了其他块的状态；由状态所属块定义更新，通过端口传递外部量 | `state_updates.rs` |
| `flyruler::check::foreign_dstate_target` | 离散更新指向其他块的状态；将更新留在状态所属块 | `state_updates.rs` |

公开声明入口会提前拒绝部分非法输入，因此同一类错误可能在 `System.build` 阶段就以普通异常报告，而没有到达上述检查分支。手工修改 IR 容易同时破坏多项不变量；排查时优先缩减公开声明代码。

## 复现与修复连接维度错误

下面故意将三维根输入接到二维块输入，然后重新声明为匹配的二维输入。将导入和片段存为 `connection_error.py`，末尾调用 `_connection()`：

```python
from fly_ruler_core import api as fr
from fly_ruler_core import compiler
from pydantic import BaseModel
```

<<< @/../packages/fly_ruler/examples/core/error_contracts.py#connection

运行 `python connection_error.py`，先得到 `Dim mismatch` 的 `ValueError`，再打印“连接维度已修复”。第一个失败模型不会交付可执行实例；修复使用新的 `System.build` 声明。

## 继续查阅

- [声明与完整路径](../guide/concepts/modeling.md)
- [Signal 数学与维度规则](../guide/components/core/09-signal-math.md)
- [模型准备 API](../api/core/compiler/index.md#prepare)
- [模型阶段契约](../dev/components/core/19-system-architecture.md)
- [错误参照入口](index.md)
