# Bug Tracker

> 由 `python/tests/test_api_compliance.py` TDD 测试套件发现并跟踪。

## Open Bugs

| ID | 标题 | xfail 测试 | 严重度 | 状态 |
|----|------|-----------|--------|------|
| — | — | — | — | — |

## Fixed Bugs

| ID | 标题 | 修复描述 | 日期 |
|----|------|---------|------|
| B1 | norm op 运行时失败 | `_NumpyMiniBackend` 补充了全部 ~55 个 MathBackend 协议方法 | 2026-06-05 |
| B2 | auto_expr_block: 合成 Expr Block 输出不在 signal_bus | `substitute_signal_refs()` 的 else 分支在 wrapper Signal (path="") 未匹配时只做了 `node.clone()`，未递归处理内部表达式树 → 信号路径未被替换为 block-local 路径 → `output_source()` 找不到匹配的 input 路径 → 输出被错误分类为 `state` | 2026-06-06 |
| B3 | subsystem 编译修复 (DSL/构建/验证 + 运行时路由) | Phase 2B 修复了 7 处 DSL/编译器层问题；Phase 2C 修复了与 B2 相同的 `substitute_signal_refs()` 递归缺失 → 解决了 subsystem 内 Expr block 的运行时路由 | 2026-06-05 / 2026-06-06 |

## 说明

- **B2/B3 共同根因**: `src/compiler/lower.rs:substitute_signal_refs()` 在处理 `ExprNode::Signal { path: "", signal_kind: Expr, expr: Some(inner) }` 这种 wrapper 节点时，`ref_map.get("")` 永远返回 `None`，触发 `else { node.clone() }` 分支——直接克隆整个节点而不递归进入 inner expression。结果：`auto_expr_block` 创建的 synthetic block 内部表达式树仍然引用原始信号路径（如 `Root::u`）而非 block-local 输入路径（如 `Root._expr_connect_1::in0`），导致 `BlockInterface::from_block_ir()` 中的 `output_source()` 无法将引用匹配到 block 的 input paths，输出被错误分类为 `state`，进而导致运行时 `signal_bus` 缺失该输出。

- **修复**: 将 `else { node.clone() }` 替换为显式构造的 `ExprNode::Signal { ..., expr: recursively_substituted }`，即使 wrapper 的 path 不匹配也递归处理内部表达式。
