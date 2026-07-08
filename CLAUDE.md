# CLAUDE.md

This file provides guidance to Claude Code when working in the FlyRuler super-repo.

## 项目定位

FlyRuler 是面向飞行器建模与仿真的工程化工作区，采用 **Rust 内核 + Python 标准库 + Node 工具链** 的多语言架构。

| 组件 | 路径 | 职责 |
|------|------|------|
| `fly_ruler_core` | `packages/fly_ruler_core` | Rust 内核：拓扑/编译/布局/调度 + PyO3 绑定 |
| `fly_ruler_std` | `packages/fly_ruler_std` | Python 标准库：标准 Block、MathBackend、ODE 积分器、配平/线性化/录制 |
| `fly_ruler_env` | `packages/fly_ruler_env` | 仿真环境集成：聚合 core + std + JAX，运行完整模型 |
| `fly_ruler_plot` | `toolkit/fly_ruler_plot` | Node + Vue 数据可视化（Parquet → DuckDB → ECharts） |
| `fly_ruler_graph` | `toolkit/fly_ruler_graph` | Node + Vue 可视化建模（Vue Flow 块图编辑器） |
| `fly_ruler_docs` | `fly_ruler_docs` | VitePress 文档站 |
| 飞行器模型 | `models/{fr_quad,fr_gtm,fr_f16}` | 独立子模块 |

所有 `packages/`、`toolkit/`、`models/`、`fly_ruler_docs` 为独立 git 子模块。克隆后需运行：

```bash
bash scripts/bootstrap-submodules.sh
```

## 已废弃组件

不应重新引入或参考：
- `packages/fly_ruler`、`fly_ruler_link`、`fly_ruler_link_backend`
- 旧的 Python Web 服务式 `fly_ruler_plot`

## 核心架构（fly_ruler_core）

```
Python 声明层 (@fr.block/@fr.system + PySignal 算术)
    │  零 JSON 往返 → 直接写入 PyIrBuilder.ir
    ▼
═══════════════════ FFI (PyO3) ════════════════════
    ▼
Rust 内核
  ├── model/    # 基础类型 + 拓扑图
  ├── ir/       # 中间表示（SystemIr, ExprNode, OpRegistry ~89 ops）
  ├── compiler/ # 7 步编译管线
  └── ffi/      # PyO3 薄封装
    ▼
═══════════════════ FFI (PyO3) ════════════════════
    │  返回 PyCompiledPlan（path-keyed 只读元数据）
    ▼
Python 运行时层
  ├── 闭包生成（continuous_fn / discrete_fn / constrain_fn）
  ├── 表达式求值器（lower_expr_node → MathBackend）
  └── 扁平向量 ↔ SymbolGroup 转换
```

**7 步编译管线**：validate → materialize → route → layout → schedule → plan → artifact

**两级执行模型**：Phase 1（state-dependent outputs，可并行）→ Phase 2（input-dependent outputs + dynamics，按拓扑序）

### 关键设计概念

- **Path-keyed**：FFI 返回字符串路径（`"Root.block::port"`），不暴露内部 `PortId`
- **Resource 数据留在 Python 侧**：Rust 只收元数据（name, kind, shape, dtype），运行时通过 `EvalContext.resource_data` 读取
- **Backend 无关**：Block 和 libs 通过 `MathBackend[T]` 协议操作，不直接导入 numpy/casadi/jax
- **SO3 RKMK 积分**：欧氏状态标准 RK，SO3 状态通过 `q_next = q * Exp(phi)` 演进

### 依赖关系（单向，无循环）

```
model/ ← ir/ ← compiler/ ← ffi/
  ↑                ↓
  └── error.rs ────┘
```

## 跨组件数据流

```
用户 Python 代码（System + Block 拓扑定义）
    │
    ├──→ fly_ruler_core.Compiler.compile()  [Rust 7 步管线]
    │          └── CompiledModel { continuous_fn, discrete_fn, layout, plan }
    │
    ├──→ discrete_fn（codegen 内联 Butcher tableau 积分器）推进仿真
    │          └── Recorder → Parquet 文件
    │
    └──→ fly_ruler_plot（DuckDB + ECharts）可视化时间序列
```

Parquet 列命名：`category:name`（如 `x:plant.x`、`u:actuator.0[0]`），系统列 `batch`/`step`/`time` 被排除。

## 各组件开发命令

### fly_ruler_core

```bash
cd packages/fly_ruler_core
just setup        # uv sync
just develop      # maturin develop --release
just test         # Rust + Python
just test-rs      # cargo test
just test-py      # pytest
just check        # clippy + ruff + mypy
just dev          # fmt + test-rs + check-python
just pre-commit   # check + test
```

详见 `packages/fly_ruler_core/CLAUDE.md`。

### fly_ruler_std

```bash
cd packages/fly_ruler_std
just setup
just test         # pytest
just check        # ruff + mypy
```

### fly_ruler_plot / fly_ruler_graph

开发模式（两个终端）：

```bash
# 终端 1：Deno API 后端
cd toolkit/fly_ruler_plot
deno task dev -- --data-dir ../../results_batch

# 终端 2：Vite 前端
cd toolkit/fly_ruler_plot
pnpm install
pnpm dev          # 端口 5173，自动代理 /api → 127.0.0.1:18000
```

生产构建：

```bash
pnpm build
deno task compile  # → bin/fly-ruler-plot
```

## Toolkit 开发规范

| 层 | 技术 |
|----|------|
| 后端 | Deno + Hono + TypeScript |
| CLI | Cliffy (`@cliffy/command`) |
| 前端 | Vue 3 (Composition API + `<script setup>` + TypeScript) + Pinia |
| 样式 | Tailwind CSS 4 |
| 构建 | Vite |
| 打包 | `deno compile --self-extracting` → 单文件 CLI |

统一目录结构：`server/`（Deno 后端）、`src/`（Vue 前端）、`tests/server/`（Deno test）。

二进制命名：`fr-plot`、`fr-graph`。CLI 默认子命令 `serve`，提供 `cache clear`。

## 工作原则

1. **优先围绕活跃组件工作**，不为废弃模块补新能力
2. **修改前确认仓库真实结构**，子模块可能在不同分支
3. **`toolkit/` 表示工具链**，不再使用 `frontend/` 旧命名
4. **文档描述当前真实状态**，不保留模板文案
5. **fly_ruler_std 后端无关** — 所有库函数接受 `backend` 为第一参数
6. **新增 Block 通过 `@register(category="...")` 注册到 BlockRegistry**

## 重构状态

重构路线图和详细设计文档位于 `packages/fly_ruler_core/docs/`：

| 文档 | 内容 |
|------|------|
| `ROADMAP.md` | 重构路线图（含进度表和已完成记录） |
| `API_SEMANTICS_AUDIT.md` | 建模 API 语义审计 |
| `IDEAL_API_DESIGN.md` | 建模层 API 理想设计（v2.0） |
| `COMPILER_BACKEND_DESIGN.md` | 编译器后端/CodeGen 设计 |
| `RUNTIME_API_DESIGN.md` | 运行时 API 设计 |

当前处于 Phase A（Resource 元数据分离）已完成 → Phase B/C（dim 自动推断）过渡期 → Phase M（积分器内联 + Jinja2 模板化）已完成。

fly_ruler_core 自身的工作规则、约束、代码风格等详见 `packages/fly_ruler_core/CLAUDE.md`。
