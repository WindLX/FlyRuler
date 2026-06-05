# FlyRuler Core 重构路线图

> 所有重构遵循四份设计文档的指导：
> - `API_SEMANTICS_AUDIT.md` — 建模 API 语义审计（已识别 6 处设计矛盾）
> - `IDEAL_API_DESIGN.md` — 建模层 API 理想设计（v2.0）
> - `COMPILER_BACKEND_DESIGN.md` — 编译器后端/CodeGen 设计（v1.0）
> - `RUNTIME_API_DESIGN.md` — 运行时 API 设计（v1.0）

---

## 关键设计决策（已冻结）

| # | 决策 | 说明 |
|---|------|------|
| 1 | **Resource 数据留在 Python 侧** | Rust 只接收 `{name, kind, shape, dtype}` 元数据 |
| 2 | **CodeGen 替代 eval** | Rust 编译器输出 `CompilationReport`，Python CodeGen 生成 `.py` 文件 |
| 3 | **System 无 return** | `fr.export()` 是声明动作，不是返回值 |
| 4 | **Param/Output dim 自动推断** | 从 default/value 推导，用户可覆盖 |
| 5 | **删除 identity op** | 语义已被 `override_expr_meta` 覆盖，保留造成混淆 |
| 6 | **path-keyed 设计保持不变** | FFI 继续返回字符串路径，不暴露内部 ID |

---

## 重构进度

当前处于「设计冻结」→「逐步实现」过渡期。

| 阶段 | 目标 | 依据文档 | 状态 | 说明 |
|------|------|---------|------|------|
| Phase 0 | 创建 `ir/` 和 `compiler/` 目录，消除 `model` 层命名冲突 | — | ✅ 已完成 | `StateSpec→StateKind`, `OutputSpec→OutputKind` |
| Phase 1 | `OutputSource` 迁入 `ir::kind`，FFI 层更新为新路径 | — | ✅ 已完成 | — |
| Phase 2 | `analysis/` ↔ `semantic/` 双向循环消除 | — | ✅ 已完成 | 新代码使用 `crate::ir::*` |
| Phase 3 | `analysis/` 和 `semantic/` shim 目录删除 | — | ✅ 已完成 | `src/lib.rs` 仅导出 `compiler/error/ffi/ids/ir/model` |
| Phase A | Resource 数据不传入 Rust；Rust 只收元数据 | IDEAL_API_DESIGN §10 | ✅ 已完成 | Python 侧引入 `_RESOURCE_REGISTRY`，`EvalContext` 新增 `resource_data` |
| Phase B | `fr.output()` dim 改为可选（从 value 推断） | IDEAL_API_DESIGN §4.5 | ✅ 已完成 | `dim`/`dtype` 可省略，显式传入仍覆盖推断 |
| Phase C | `fr.param()` dim 从 default 推断 | IDEAL_API_DESIGN §4.4 | ✅ 已完成 | 保留 `fr.param(name, dim, ...)`，新增 `fr.param(name, default=...)` |
| Phase D | `fr.export()` 替代 `fr.outputs()`；System 无 return | IDEAL_API_DESIGN §6.2 | ✅ 已完成 | 新增 `fr.export()` 返回 None，`outputs()` 标记 deprecated |
| Phase E | 删除 `identity` op 和 `is_simple_identity_ref` | IDEAL_API_DESIGN §13 | ✅ 已完成 | 清理 ops.rs/builder.rs/evaluator.py/analysis.rs |
| Phase F | 删除 `override_expr_meta` 冗余调用 | API_SEMANTICS_AUDIT | ✅ 已完成 | `fr_system_output` 中的冗余调用此前已删除；`fr_output` 中的调用有意保留 |
| Phase G | `SignalKind::is_physical()` 包含 SystemOutput | IDEAL_API_DESIGN §13 | ✅ 已完成 | 从排除列表移除 SystemOutput |
| Phase H | CodeGen 框架搭建（CompilationReport → Python 生成） | COMPILER_BACKEND_DESIGN | 🔄 待实现 | — |
| Phase I | `GeneratedModel` + 语义化接口 | RUNTIME_API_DESIGN | 🔄 待实现 | — |
| Phase J | 移除 eval 模式（CodeGen 稳定后） | COMPILER_BACKEND_DESIGN §10.1 | 🔮 远期 | — |

---

## 已完成阶段的详细记录

### Phase 3 — 删除 legacy shim 目录

**时间**: 2026-06-05

**核心改动**: 确认顶层 `analysis` / `semantic` shim 已从源码树移除，`src/lib.rs` 不再导出 `pub mod analysis;` / `pub mod semantic;`。当前仍存在的 `src/ir/analysis.rs` 是 canonical IR 分析模块，不属于 legacy shim。

**涉及文件**:
- Rust: `src/lib.rs`, `src/ir/analysis.rs`
- 文档: `README.md`, `docs/ROADMAP.md`

---

### Phase B/C — Param / Output dim 自动推断

**时间**: 2026-06-05

**核心改动**: Python DSL 新增声明期维度/类型推断，`fr.output(name, value)` 可从 `value` 推断 `dim`/`dtype`，`fr.param(name, default=...)` 可从 `default` 推断 `dim`。旧式显式 `dim` 调用继续可用，显式 `dim`/`dtype` 覆盖推断值。

**推断范围**:
- `PySignal` → 使用信号自身 `dim` / `dtype`
- 标量 / `bool` → `[1]`，`Float` / `Bool`
- `list` / `tuple` → 递归推断，ragged nested sequence 报错
- `numpy.ndarray` 等带 `.shape` / `.dtype` 的对象 → 使用对应 shape / dtype kind
- 常见表达式（算术、逐元素函数、`matmul`、`reshape`、`flatten` 等）→ Rust authoring 层填充表达式 `shape` / `dtype`

**涉及文件**:
- Rust: `src/ffi/authoring.rs`
- Python: `python/fly_ruler_core/core/api/declarations.py`, `python/fly_ruler_core/basic.py`, `python/fly_ruler_core/_core.pyi`
- 测试: `python/tests/test_declaration_inference.py`, `python/tests/test_signal_api.py`, `python/tests/test_compiler_param_defaults.py`, `python/tests/test_variable_space.py`, `python/tests/integration/test_serialization.py`

**限制**: 当前 `Dimension` 内核仍只支持标量/向量/矩阵（0D/1D/2D），三维及以上 shape 会报错。

---

### Phase A — Resource 数据留在 Python 侧

**时间**: 2026-06-05

**核心改动**: Rust IR 只保留 Resource 元数据，Python 侧维护 `_RESOURCE_REGISTRY`，运行时从 `EvalContext.resource_data` 读取。

**涉及文件**:
- Rust: `src/ir/expr.rs`, `src/ir/system.rs`, `src/ffi/authoring.rs`, `src/ffi/builder.rs`, `src/ffi/compiled.rs`, `src/ffi/utils.rs`, `src/compiler/check/tests.rs`
- Python: `core/api/resource_namespace.py`, `core/runtime/evaluator.py`, `compiler.py`, `_core.pyi`
- 测试: `python/tests/test_runtime_programs.py`

**验证**: Rust 179 passed, Python 20 passed

---

### Phase D/G/E/F — API 语义修复（低耦合批量）

**时间**: 2026-06-05

**Phase D**: `fr.export()` 替代 `fr.outputs()`；System 无 return
- 新增 `export(**items) -> None`，纯声明动作不返回值
- `outputs()` 保留为 deprecated 向后兼容
- 全部 19 处测试用例改为 `fr.export()`

**Phase G**: `is_physical()` 包含 SystemOutput
- 移除 `SignalKind::SystemOutput` 从排除列表（仅剩 `Expr | Const`）
- 更新测试验证 SystemOutput 路径被正确收集

**Phase E**: 删除 `identity` op 和 `is_simple_identity_ref`
- `src/ir/ops.rs`: 从注册表移除 `identity` OpSpec
- `src/ffi/builder.rs`: 删除 `is_simple_identity_ref` 中的 legacy `ExprNode::Expr` 分支
- `python/.../evaluator.py`: 删除 `identity` 运行时分支
- `src/ir/analysis.rs`: 更新测试不再使用 `identity` op

**Phase F**: 标记 `override_expr_meta` 冗余调用已解决
- `fr_system_output` 中的调用此前已删除
- `fr_output` 中保留的调用是必要的（用户显式声明覆盖表达式推断）

**涉及文件**:
- Rust: `src/ir/kind.rs`, `src/ir/ops.rs`, `src/ir/analysis.rs`, `src/ffi/builder.rs`
- Python: `python/fly_ruler_core/core/api/declarations.py`, `python/fly_ruler_core/core/api/__init__.py`, `python/fly_ruler_core/core/__init__.py`, `python/fly_ruler_core/__init__.py`, `python/fly_ruler_core/core/runtime/evaluator.py`
- 测试: 全部 25 个 Python 测试（声明语法 + 集成）
- 文档: `docs/ROADMAP.md`

---

## 下一阶段候选

**Phase H**: CodeGen 框架搭建（CompilationReport → Python 生成）
**Phase I**: `GeneratedModel` + 语义化接口
**Phase J**: 移除 eval 模式（CodeGen 稳定后）
