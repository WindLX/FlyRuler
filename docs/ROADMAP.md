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
| 2 | **CodeGen 替代 eval** | Rust 编译器输出编译产物，Python CodeGen 生成 `.py` 文件 |
| 3 | **System 无 return** | `fr.export()` 是声明动作，不是返回值 |
| 4 | **Param/Output dim 自动推断** | 从 default/value 推导，用户可覆盖 |
| 5 | **删除 identity op** | 语义已被 `override_expr_meta` 覆盖，保留造成混淆 |
| 6 | **path-keyed 设计保持不变** | FFI 继续返回字符串路径，不暴露内部 ID |
| 7 | **Jinja2 模板化 CodeGen** | 源码生成使用 Jinja2 模板代替字符串 emit（可读性、可调试性、可测试性） |
| 8 | **Butcher tableau 内联** | 积分器在 codegen 时展开，不依赖运行时积分器类 |
| 9 | **discrete_fn = 多步轨迹** | discrete_fn 返回 `(xs, ys, effects_list)` 列表，已合并 simulate 行为 |
| 10 | **JAX lax.scan** | JAX 后端使用 `jax.lax.scan` 代替 Python for 循环，支持 jit |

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
| Phase K | API 合规性测试套件 | IDEAL_API_DESIGN | ✅ 已完成 (69/69) | 全部测试通过 (2026-06-06) |
| Phase L | Bug 修复: subsystem + norm + auto_expr_block | — | ✅ 已完成 | B1/B2/B3 全部修复 (2026-06-06) |
| Phase H | CodeGen 框架搭建（CompilationReport → Python 生成） | COMPILER_BACKEND_DESIGN | ✅ 已完成 (2026-06-06) | NumPyCodeGen + GeneratedModel 34/34 测试通过 |
| Phase H2 | CodeGen 后端架构重构（StructuralCodeGen 提取） | — | ✅ 已完成 (2026-06-06) | Template Method + 9 backend hooks，NumPyCodeGen 775→251 行 |
| Phase I | `GeneratedModel` + 语义化接口 + Hook 完善 + TDD | RUNTIME_API_DESIGN | ✅ 已完成 (2026-06-06) | Hook 9→17、ModelMixin 提取、dt/source_path、backend 选择、测试 51→66 |
| Phase J | 移除 eval 模式（CodeGen 稳定后） | COMPILER_BACKEND_DESIGN §10.1 | ✅ 已完成 (2026-06-06) | 删除 evaluator.py/test_runtime_programs.py，CompiledModel 统一为 codegen 生成 |
| Phase N | Rust 编译器维度推断增强 + 测试补全 | — | ✅ 已完成 (2026-06-07) | infer_op_dim 70+ ops、infer_expr_dim_strict 警告、concatenate/stack 维度推断修复、op 参数维度验证、消除 unwrap、Rust 179→204 tests |
| Phase O | CompilerSpec API 重构 + CasADi reshape 修复 + 下游 bug 修复 | — | ✅ 已完成 (2026-06-07) | CompilerSpec.backend 统一 codegen+runtime、恢复 Backend Protocol、CasADi reshape 2参数修复、dyn/constrain 前缀隔离、slice lowering |

---

## 已完成阶段的详细记录

### Phase M — 积分器内联 + Jinja2 模板化 + JAX lax.scan + RKMK 支持

**时间**: 2026-06-06 ~ 2026-06-07

**核心改动**: discrete_fn 合并 simulate 行为为多步轨迹返回；积分器在 CodeGen 时通过
Butcher tableau 内联展开；引入 Jinja2 模板引擎替换字符串 `w("...")` emit；JAX 后端
使用 `jax.lax.scan` 实现循环优化；删除已废弃的运行时积分器代码。

**关键设计变更**:
- `discrete_fn(t0, x0_flat, xd0_flat, u_flat, p_flat, n_steps) -> (xs, ys, effects_list)`
- `CompilerSpec.integrator: str | None` → codegen 消费（默认 "euler"）
- 7 个可用积分器: euler, midpoint, heun, rk4, bogacki-shampine, dormand-prince_5, dormand-prince_8
- Jinja2 模板位于 `codegen/templates/`:
  - `discrete_fn.jinja2` — NumPy/CasADi 标准循环
  - `discrete_fn_scan.jinja2` — JAX lax.scan 变体
  - `so3_helpers.jinja2` — SO3 数学帮助函数（backend hook 参数化）
- Backend function-name hook 属性（`_norm_fn`, `_array_fn`, `_concat_fn`, `_where_fn`, `_cross_fn`, `_sin_fn`, `_cos_fn`）解决 CasADi/NP/JAX API 差异
- Hook 扩充 17→25（8 个新 function-name hooks + 3 个 template/import hooks）

**删除文件** (8 个，844 行):
- `integrator/rk.py`, `integrator/so3.py`, `integrator/base.py`, `integrator/backend.py`, `integrator/config.py`, `integrator/factory.py`, `integrator/methods.py`, `integrator/passthrough.py`

**保留文件**: `integrator/__init__.py`（仅导出 `ButcherTableau`, `get_tableau`）, `integrator/tableau.py`

**新增文件**:
- `codegen/templates/__init__.py` — Jinja2 环境 + render() 辅助函数
- `codegen/templates/discrete_fn.jinja2` — 标准 discrete_fn 模板
- `codegen/templates/discrete_fn_scan.jinja2` — JAX lax.scan discrete_fn 模板
- `codegen/templates/so3_helpers.jinja2` — SO3 数学帮助函数模板

**修改文件**:
- `codegen/structural_codegen.py` — 新增 backend hook 属性 + Jinja2 render 调用 + `_emit_so3_helpers` 模板化
- `codegen/jax_backend.py` — `_discrete_fn_template` override + `_emit_extra_imports`
- `codegen/casadi_backend.py` — 5 个 backend function-name hook override
- `codegen/backend.py` — `generate()`/`generate_source()` 新增 `integrator` 参数
- `codegen/models.py` — 移除 `simulate` 字段，更新 `discrete_fn` 类型
- `compiler.py` — 传递 `integrator` 参数
- `__init__.py` — 更新 integrator 导出
- `tests/test_codegen_numpy.py` — 新增 integrator 测试
- `tests/test_codegen_backends.py` — 新增跨 backend discrete_fn 一致性测试
- `tests/test_api_compliance.py` — 更新 discrete_fn 调用

**验证**: 212 tests 通过 (Python), 179 tests 通过 (Rust)

---

### Phase L — Bug 修复: subsystem + norm + auto_expr_block

### Phase L — Bug 修复: subsystem + norm + auto_expr_block

**时间**: 2026-06-05 ~ 2026-06-06

**核心改动**: 修复 TDD 合规性测试套件发现的 3 个 Bug。

**B1 (norm op)**: `_NumpyMiniBackend` 补充全部 ~55 个 MathBackend 协议方法。

**B2 (auto_expr_block)**: `substitute_signal_refs()` 的 else 分支在处理 wrapper Signal (path="") 时只做 `node.clone()` 未递归进入内部表达式树 → 信号路径未被替换为 block-local 路径 → `output_source()` 错误分类为 `state` → 运行时 Phase 1/Phase 2 均跳过该输出。修复: else 分支改为显式构造并递归处理 inner expr。

**B3 (subsystem)**: 
- Phase 2B (2026-06-05): 7 处 DSL/编译器层修复 — `end_subsystem` 暴露 system_inputs；`fr_connect` 接受 system_input dst；`materialize_system`/`collect_blocks` 路径加倍修复；validate 递归收集 port；`register_synthetic_block` scope 感知
- Phase 2C (2026-06-06): 与 B2 共同根因修复 — `substitute_signal_refs()` 递归缺失导致 subsystem 内 Expr block 输出被错误分类

**涉及文件**:
- Rust: `src/compiler/lower.rs`, `src/ffi/builder.rs`, `src/compiler/materialize.rs`, `src/ir/system.rs`, `src/compiler/check.rs`, `src/ffi/utils.rs`
- Python: `python/tests/test_api_compliance.py`
- 文档: `docs/BUG_TRACKER.md`

**验证**: Python 212 passed, Rust 204 passed

---

### Phase N — Rust 编译器维度推断增强 + 测试补全

**时间**: 2026-06-07

**核心改动**: 修复下游发现的 `shape (1,)` param × `shape (3,)` vector
维度推断错误（RHS Scalar != declared Vector(3)），补全编译器维度推断空白，消除代码中的 panic/unwrap 隐患。

**A. `infer_op_dim` 补全** (`src/compiler/check/expr_helpers.rs`):
- 从仅处理 3 个 op（scalar/vector/matrix）扩展到 70+ 个 op
- 新增 `first_non_scalar_dim` 函数处理 element-wise 广播语义
- 新增 `infer_matmul_dim` 函数处理 matrix multiply 维度规则
- 新增 `concatenate`/`stack` op 的维度推断

**B. `infer_expr_dim_strict` 新增**:
- 当维度无法推断时 emit `flyruler::check::uninferrable_dim` warning（而非静默跳过）
- `resource_call` 和 `getitem` 豁免（维度由 resource/container 定义）
- 所有 check pass（outputs/state_updates）切换到 `infer_expr_dim_strict`

**C. `concatenate` op 维度推断修复** (`src/ffi/authoring.rs`):
- `infer_op_meta` 中 `concatenate` 匹配到 `_ => (None, None)` 分支，导致 shape 为 None → fallback Scalar()
- 新增 `concatenate` 和 `stack` 两个 op 的维度推断：从 List node 子元素求和/计数计算输出维度
- 这是下游 bug `RHS Scalar != declared Vector(3)` 的根因

**D. op 参数维度兼容性验证** (`src/compiler/check/op_dims.rs` 新文件):
- matmul: Matrix(M,K) @ Matrix(N,L) 且 K≠N → `flyruler::check::matmul_dim`
- broadcast: Vector(3) + Vector(5) → `flyruler::check::broadcast_dim`
- concatenate: 元素维度不一致 → `flyruler::check::broadcast_dim`

**E. 消除 panic 隐患** (`src/compiler/plan.rs`):
- `routing.resolve_source().unwrap()` → `.ok_or_else(|| FlyRulerError::Internal { .. })?`

**F. 消除错误吞没** (`src/compiler/check/state_updates.rs`):
- `try_get_tangent_dim(...).unwrap_or(state_spec.dim)` → match 分支 emit `flyruler::check::invalid_tangent` diagnostic

**G. 测试补全** (Rust 179 → 204 tests):
- `src/compiler/check/expr_helpers_tests.rs` 新文件: 22 个 `infer_op_dim` 专项测试
- `src/compiler/check/tests.rs` 扩展: 3 个维度推断 diagnostic 触发测试

**涉及文件**:
- Rust: `src/ffi/authoring.rs`, `src/compiler/check/expr_helpers.rs`, `src/compiler/check/op_dims.rs` (新), `src/compiler/check/outputs.rs`, `src/compiler/check/state_updates.rs`, `src/compiler/check.rs`, `src/compiler/check/tests.rs`, `src/compiler/check/expr_helpers_tests.rs` (新), `src/compiler/plan.rs`, `src/error.rs`
- Python: `python/fly_ruler_core/core/runtime/backend.py` (恢复 + 补充 NumPyBackend/CasADiBackend/JAXBackend), `python/fly_ruler_core/codegen/models.py` (恢复 backend 字段 + DiscreteFnType), `python/fly_ruler_core/compiler.py` (恢复 backend 参数)
- 文档: `docs/ROADMAP.md`, `docs/ARCHITECTURE.md`

**验证**: Rust 204 passed, Python 212 passed, ruff/clippy 零错误

---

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

### Phase K — API 合规性测试套件

**时间**: 2026-06-05

**核心改动**: 创建 `python/tests/test_api_compliance.py`，69 个测试覆盖 9 大类 API，对照 IDEAL_API_DESIGN.md 和 API_SEMANTICS_AUDIT.md 评估当前实现。

**测试覆盖**:
1. 端口声明（input/state/dstate/param/output）— 25 tests
2. Block 语义（dynamics/next_step/constrain/effects）— 14 tests
3. 连接（connect/>>）— 6 tests
4. System 声明（export/input/empty）— 6 tests
5. Subsystem — 3 tests（xfail，待 Phase L 修复）
6. 错误路径 — 6 tests
7. 运行时执行 — 8 tests
8. Resource — 2 tests
9. 集成测试（spring-mass/MIMO）— 3 tests

**结果**: 69 passed, 0 failed, 0 xfailed

**发现的 3 个 Bug** (全部已在 Phase L 修复):
1. **Subsystem 编译** — `PySubsystemHandle` 未暴露系统输入端口，编译器层路径加倍
2. **`fr.math.norm()` 运行时** — `_NumpyMiniBackend` 缺少 MathBackend 协议方法
3. **Auto_expr_block 路由** — Expression >> port 产生的合成 Block 输出未进入 signal_bus

**顺带修复**: `fr.input()`/`fr.state()`/`fr.dstate()` 现在支持 bare-int dim（如 `fr.input("u", 3)`），在 Python 侧通过 `_normalize_dim` 归一化。

**涉及文件**:
- Python: `python/fly_ruler_core/core/api/declarations.py`, `python/tests/test_api_compliance.py`

---

## 下一阶段候选

Phase J/M 已完成，eval 模式已彻底移除。CodeGen 有 3 个 backend (NumPy/CasADi/JAX，212 tests 全部通过（2026-06-07）。

Phase 4（当前）：文档更新 + 深度 Jinja2 模板化（continuous_fn, constrain_fn, unpack_pack, block_functions, resource_init）。

剩余字符串 emit 代码已识别：`_emit_unpack_pack`, `_emit_block_functions`, `_emit_continuous_fn`, `_emit_constrain_fn`, `_emit_resource_init`（3 backends 重复）, `_emit_so3_apply_exp`, `_emit_so3_dexp_inv_correction`。

---

### Phase M — CasADi & JAX CodeGen 后端 + Symbol/resource_namespace 审视

**时间**: 2026-06-06

**核心改动**: 实现 CasADi 和 JAX 两个 CodeGen 后端，审视并确认保留 Symbol 抽象和 resource_namespace。

**CasADi 后端** (`codegen/casadi_backend.py`, ~300 行):
- 覆盖 10 个 hook: `_zeros`(ca.DM.zeros), `_reshape`(解包参数), `_flatten`(ca.vec), `_concatenate`(ca.vertcat), `_asarray`(ca.DM), 等
- matmul → `ca.mtimes(a, b)` (不是 Python `@`)
- 字面量: 标量 `ca.SX(1.0)`, 数组 `ca.DM([[1,2],[3,4]])`
- `generate_source()` 新增方法，允许无 CasADi 安装时获取生成源码

**JAX 后端** (`codegen/jax_backend.py`, ~150 行):
- JAX 镜像 NumPy API，几乎零 hook 覆盖
- 仅改 `import`、`_alias`(jnp)、`lower_expr`(np.→jnp.)、`_literal_py`

**Symbol 审视结论: 保留，修复重复定义**
- `Symbol = TypeVar("Symbol", bound=SymbolLike)` — 1 行代码，为 8 个泛型类提供类型安全
- 修复: `core/runtime/variable.py` 中无 bound 的重复 `Symbol = TypeVar("Symbol")` 改为从 `types.py` 导入

**resource_namespace 审视结论: 保留，修复 fr 顶层暴露缺口**
- `PyResource` 与 `PySignal` 返回类型不兼容，无法合并到 `math_namespace`
- 数据留在 Python 侧是有意设计（避免大数组跨 FFI、支持运行时热换资源）
- 修复: `fly_ruler_core/__init__.py` 新增 `resource` 单例导出

**新增文件**:
- `codegen/casadi_backend.py` — CasADi CodeGen 后端
- `codegen/jax_backend.py` — JAX CodeGen 后端
- `tests/test_codegen_casadi.py` — CasADi 结构测试（无需 casadi 安装）
- `tests/test_codegen_jax.py` — JAX 结构测试（无需 jax 安装）
- `tests/test_codegen_backends.py` — 跨后端一致性测试（可选依赖）

**修改文件**:
- `codegen/__init__.py` — 导出 CasADiCodeGen/JAXCodeGen
- `codegen/backend.py` — 新增 `generate_source()` 抽象方法
- `codegen/structural_codegen.py` — 提取 `generate_source()`，`generate()` 委托之
- `compiler.py` — `_BACKENDS` 注册 3 个 backend
- `core/runtime/variable.py` — Symbol 从 types.py 导入
- `__init__.py` — 导出 `resource` 单例

**验证**: Python 203 passed, Rust 179 passed

---

### Phase H — CodeGen 框架搭建

**时间**: 2026-06-06

**核心改动**: 实现 CodeGen 框架，从 `PyCompiledPlan` 生成纯 Python 源代码（NumPy 后端），消除运行时 AST 解释开销。与现有 eval 模式并行运行。

**架构**:
- 代码生成在 **Python 侧**，表达式树已通过 `PyExprNode` 跨越 FFI
- `GeneratedModel` 暴露与 `CompiledModel` 相同的公共接口
- 生成代码：unpack/pack helpers → Block 级 phase1/phase2 → system-level `continuous_fn`/`constrain_fn`/`discrete_fn`

**ExprNode 降低**: signal → var_env 查找, literal → `np.array([val])`, expr → builtin/backend op, list → `[...]`, resource → `_RESOURCES['path']`

**新增文件**:
- `python/fly_ruler_core/codegen/` — 子包（`backend.py`, `numpy_backend.py`, `models.py`, `__init__.py`）
- `python/tests/test_codegen_numpy.py` — 34 个 TDD 测试

**修改文件**:
- `python/fly_ruler_core/compiler.py` — `mode="eval"|"codegen"` 参数
- `src/lib.rs` — 导出 `PyBlockContext`, `PySlicePlan`, `PyVariableSpacePlan` 等运行时类型

**验证**: Python 128 passed (34 codegen + 94 existing), Rust 179 passed

---

### Phase H2 — CodeGen 后端架构重构

**时间**: 2026-06-06

**核心改动**: 提取 `StructuralCodeGen` 基类，用 Template Method + Strategy 模式分离"结构代码生成"和"后端特定表达式降低"。新增 backend 只需覆盖 9 个 hook + `lower_expr()`。

**架构**:
```
CodeGenBackend (ABC)
└── StructuralCodeGen (CodeGenBackend)   ← ~930 行结构逻辑 + Jinja2 模板
    ├── Backend hooks (~25 个)：_alias, _import, _zeros(), _asarray(), ...
    │   + 8 function-name hooks (_norm_fn, _array_fn, _concat_fn, ...)
    │   + _discrete_fn_template (Jinja2 模板选择)
    ├── 结构 emitter：_emit_unpack_pack, _emit_block_functions, ...
    │   (部分已迁移到 Jinja2 模板，如 discrete_fn, so3_helpers)
    └── generate() — 模板方法

NumPyCodeGen (StructuralCodeGen)         ← ~270 行
CasADiCodeGen / JAXCodeGen               ← ~410 / ~290 行
```

**设计决策**: Phase M 引入了 Jinja2 模板引擎（`discrete_fn.jinja2`, `discrete_fn_scan.jinja2`, `so3_helpers.jinja2`），解决了字符串 emit 在可读性、可调试性和跨 backend 兼容性上的痛点。模板通过 backend hook 属性（如 `_norm_fn`, `_where_fn`）参数化，同一模板适配 NumPy/CasADi/JAX。

**新增文件**: `codegen/templates/`（`__init__.py` + 3 个 `.jinja2` 模板）
**修改文件**: `codegen/structural_codegen.py`, `codegen/numpy_backend.py`, `codegen/casadi_backend.py`, `codegen/jax_backend.py`
**验证**: 212 tests 通过 (Python), 179 tests 通过 (Rust)
