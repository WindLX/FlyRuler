# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目定位

FlyRuler 是一个面向飞行器建模与仿真的工程化工作区，采用 **Rust 内核 + Python 标准库 + Node 工具链** 的多语言架构。当前主线由以下组件构成：

- `packages/fly_ruler_core` — Rust 内核，负责拓扑存储、编译分析（路由/调度/布局）、Python 绑定（PyO3）。
- `packages/fly_ruler_std` — Python 标准库，提供标准 Block、数学后端（NumPy/CasADi/JAX）、ODE 积分器、运行时工具（配平/线性化/录制）与 C++ 代码生成。
- `packages/fly_ruler_env` — Python 仿真环境集成包，聚合 core + std + JAX，用于运行完整模型。
- `toolkit/fly_ruler_plot` — Node + Vue 本地数据检查工具，读取 Parquet 仿真结果并可视化分析。
- `toolkit/fly_ruler_graph` — Node + Vue 可视化建模工具，基于 Vue Flow 的块图编辑器。
- `fly_ruler_docs` — VitePress 文档站。
- `models/` — 飞行器模型子模块（fr_quad、fr_gtm、fr_f16）。

## 仓库结构

这是一个 **super-repo**，所有 `packages/`、`toolkit/`、`models/` 和 `fly_ruler_docs` 均为独立的 git 子模块。克隆后需运行：

```bash
bash scripts/bootstrap-submodules.sh  # git submodule update --init --recursive
```

```text
FlyRuler/
├── packages/
│   ├── fly_ruler_core/    # Rust 内核 + Python 绑定（子模块）
│   ├── fly_ruler_std/     # Python 标准库（子模块）
│   └── fly_ruler_env/     # 仿真环境集成（子模块）
├── toolkit/
│   ├── fly_ruler_plot/    # 数据可视化工具（子模块）
│   └── fly_ruler_graph/   # 可视化建模工具（子模块）
├── models/
│   ├── fr_quad/           # 四旋翼模型（子模块）
│   ├── fr_gtm/            # 通用运输机模型（子模块）
│   └── fr_f16/            # F-16 模型（子模块）
├── fly_ruler_docs/        # 文档站（子模块）
├── scripts/
└── pyproject.toml         # 顶层 super-repo 集成配置
```

## 已废弃组件

以下对象不应被重新引入或作为主路径参考：

- `packages/fly_ruler`、`fly_ruler_link`、`fly_ruler_link_backend`
- 旧的 Python Web 服务式 `fly_ruler_plot`

## 核心架构

### 层次关系

```
fly_ruler_core (Rust 内核 + PyO3 绑定)
    │  提供: Topology, Compiler, Block/System/Port 基类, MathBackend, Integrator
    │
    ├── fly_ruler_std (Python 标准库)
    │   │  实现: 标准 Block 库, NumPy/CasADi/JAX 后端, ODE 积分器,
    │   │        配平/线性化/录制运行时工具, C++ 代码生成
    │   │
    │   └── fly_ruler_env (仿真环境)
    │       聚合 core + std + JAX，运行完整飞机模型
    │
    └── toolkit/
        ├── fly_ruler_plot (Deno + Vue + DuckDB + ECharts)
        │   读取 Parquet 结果文件，提供交互式时间序列图表
        └── fly_ruler_graph (Deno + Vue + Vue Flow)
            可视化块图编辑器，构建系统拓扑
```

### 关键设计概念

**两层编译架构：**
1. **Rust 层** (`src/model/` → `src/analysis/`)：Topology 存储实体（System/Block/Port），analysis 执行路由解析、拓扑排序（Tarjan SCC 检测代数环）、扁平向量内存布局计算。
2. **Python 层** (`python/fly_ruler_core/compiler.py`)：Compiler 协调 Rust 分析管线，将分析结果打包为 `CompiledModel`，生成 Python 闭包形式的 `continuous_fn` / `discrete_fn`。

**两级执行模型（Phase 1 + Phase 2）：**
- Phase 1：计算 state-dependent outputs（无依赖顺序约束，可并行）。
- Phase 2：按拓扑序计算 input-dependent outputs（input 来自上游 output）。
- 只有 input-dependent output 之间产生调度边，state-dependent output 不参与调度（避免虚假依赖）。这是 `analysis/schedule.rs` 的核心逻辑。

**代理端口（Proxy Port）系统：**
System 是纯层级容器，不包含计算逻辑。子系统对外暴露端口通过 InputProxy/OutputProxy 实现，它们在编译时被解析为指向实际物理端口的链。`routing.rs` 的 RoutingTable 负责遍历代理链找到最终的物理源端口。

**Flat Vector 内存布局：**
所有信号（x, xdot, xd, p, u, y）在编译时被映射到连续的扁平向量。`VectorLayout` 包含每种信号的 `SignalMapping`（PortId → 起始偏移 + 维度），运行时通过 slice 读写。

**SO3 流形上的 RKMK 积分：**
四元数状态（SO3 流形）不能直接用加性 Runge-Kutta。`fly_ruler_std/integrator.py` 实现了 Runge-Kutta-Munthe-Kaas (RKMK) 方法：欧氏状态用标准 RK 更新，SO3 状态通过 `q_next = q * Exp(phi)` 在李群上演进，阶段速度通过 `dexp^{-1}` 拉回切空间。

**后端无关设计：**
所有 Block 和 libs 通过 `MathBackend[T]` 协议操作数学对象，不直接调用 numpy/casadi/jax。一个 Block 可以用任意后端实例化运行。

### 实体类型体系

- **PortKind (7 种变体)**：`Input`, `Output(OutputSpec)`, `State(StateSpec)`, `DiscreteState`, `Parameter`, `InputProxy`, `OutputProxy`。
- **ID 类型**：`BlockId`, `SystemId`, `PortId` — 均为 slotmap 的世代索引（generational index），支持 O(1) 访问。
- **数据类型**：`DType` (Float/Bool)、`Dimension` (Scalar/Vector/Matrix)、`Manifold` (Euclidean/SO3)。

## 常用命令

### fly_ruler_core

| 命令 | 说明 |
|------|------|
| `cd packages/fly_ruler_core && just setup` | 创建 venv 并安装依赖（uv sync） |
| `just develop` | maturin develop --release（构建 Rust 扩展并安装到 venv） |
| `just test` | 运行全部测试（Rust + Python） |
| `just test-rs` | 仅 Rust 单元测试 |
| `just test-py` | 仅 Python 单元测试 |
| `just test-rs-single <TEST>` | 运行单个 Rust 测试 |
| `just test-py-single <TEST>` | 运行单个 Python 测试 |
| `just check` | 全部检查（clippy + ruff + mypy） |
| `just check-rust` | cargo fmt --check + cargo clippy |
| `just check-python` | ruff check + ruff format --check + mypy |
| `just fmt` | 格式化 Rust + Python |
| `just fix` | 自动修复 lint 问题 |
| `just dev` | 快速开发流程：fmt + test-rs + check-python |
| `just pre-commit` | 完整预提交检查：check + test |
| `just wheel` | 构建 Python wheel（maturin build） |
| `just repl` | 打开带编译扩展的 Python REPL |

### fly_ruler_std

| 命令 | 说明 |
|------|------|
| `cd packages/fly_ruler_std && just setup` | 创建 venv 并安装依赖 |
| `just test` | 运行全部 pytest 测试 |
| `just test-single <TEST>` | 运行单个测试文件 |
| `just test-blocks` | 仅运行 blocks/ 测试 |
| `just test-backends` | 仅运行 backends/ 测试 |
| `just test-libs` | 仅运行 libs/ 测试 |
| `just test-runtime` | 仅运行 runtime/ 测试 |
| `just test-codegen` | 仅运行 codegen/ 测试 |
| `just check` | lint + typecheck (ruff + mypy) |
| `just lint` | ruff check + ruff format --check |
| `just typecheck` | mypy 类型检查 |
| `just fmt` | ruff format |
| `just fix` | ruff check --fix |

### fly_ruler_plot

开发模式（两个终端）：

```bash
# 终端 1：Deno API 后端（端口 18000）
cd toolkit/fly_ruler_plot
deno task dev -- --data-dir ../../results_batch

# 终端 2：Vite 前端（端口 5173，自动代理 /api → 127.0.0.1:18000）
cd toolkit/fly_ruler_plot
pnpm install
pnpm dev
```

生产构建：

```bash
cd toolkit/fly_ruler_plot
pnpm build              # vue-tsc + vite build → dist/
deno task compile       # deno compile → bin/fly-ruler-plot（自解压单文件）
./bin/fly-ruler-plot --data-dir /path/to/results
```

| 命令 | 说明 |
|------|------|
| `pnpm lint` | ESLint 检查 |
| `pnpm lint:fix` | ESLint 自动修复 |
| `pnpm format` | Prettier 格式化 |
| `pnpm format:check` | Prettier 格式检查 |

### fly_ruler_graph

与 fly_ruler_plot 相同的开发模式（Deno 后端 + Vite 前端）。

```bash
cd toolkit/fly_ruler_graph
pnpm install
pnpm dev

# 后端开发
deno task dev -- --data-dir test_data

# 运行测试
deno task test

# 编译 CLI
pnpm build && deno task compile

# 安装到系统
bash scripts/install.sh
```

## 跨组件数据流

**建模 → 仿真 → 可视化：**

1. 用户用 Python 定义 System + Block 拓扑。
2. `Compiler(spec).compile(system)` 调用 Rust PyCompiler.analyze() 完成路由/调度/布局分析。
3. 获得 `CompiledModel`，包含 Python 闭包形式的 `continuous_fn` / `discrete_fn` 以及 pre-computed layout/plan。
4. 运行时调用 `discrete_fn`（含积分器）推进仿真，`Recorder` 将结果写入 Parquet 文件。
5. `fly_ruler_plot` 通过 DuckDB 查询 Parquet，前端用 ECharts 渲染时间序列。

**仿真数据格式：**
Parquet 列遵循 `category:name` 命名约定（如 `x:plant.x`、`u:actuator.0[0]`），系统列 `batch`/`step`/`time` 被可视化工具排除在外。

## Toolkit 开发规范

所有 `toolkit/` 下的 Node 工具链项目遵循统一的技术栈和目录约定。

### 技术栈

| 层 | 技术 | 说明 |
|----|------|------|
| 后端 | Deno + Hono + TypeScript | HTTP API + SSE 实时推送 |
| CLI | Cliffy (`@cliffy/command`) | 子命令结构，类型安全选项 |
| 前端 | Vue 3 (Composition API + `<script setup>` + TypeScript) + Pinia | 交互式 UI |
| 样式 | Tailwind CSS 4 | 暗色/亮色主题 |
| 构建 | Vite | 前端开发/生产构建 |
| 打包 | `deno compile --self-extracting` | 单文件 CLI 二进制，无需运行时 |
| 包管理 | pnpm (前端) + deno (后端) | 通过 deno.jsonc imports 管理 Deno 依赖 |

### 目录结构

```
toolkit/<name>/
├── server/            # Deno 后端
│   ├── cli.ts         # Cliffy CLI 入口（Command 定义 + 信号处理）
│   ├── app.ts         # Hono HTTP 应用（路由、静态文件、SPA fallback）
│   ├── data.ts        # 数据访问层
│   ├── cache.ts       # XDG 缓存目录管理（getCacheDir、clearCache）
│   └── workspace.ts   # 工作区持久化（Zod schema + SHA-1 workspace ID）
├── tests/server/      # 服务端测试（Deno test + @std/assert）
├── scripts/           # 安装与工具脚本
│   └── install.sh     # 一键安装/卸载
├── src/               # Vue 前端源码
│   ├── api/           # HTTP 请求封装
│   ├── components/    # UI 组件
│   ├── composables/   # 组合式 API hooks
│   ├── stores/        # Pinia 状态管理
│   ├── types/         # TypeScript 类型定义
│   ├── i18n/          # vue-i18n 国际化
│   └── utils/         # 工具函数
├── dist/              # Vite 构建产物（pnpm build）
├── bin/               # deno compile 输出（git ignored）
├── deno.jsonc         # Deno 配置（imports、tasks、lint）
├── package.json       # Node 前端依赖（pnpm）
└── vite.config.ts     # Vite 配置（含 /api 代理）
```

### CLI 约定

- 使用 Cliffy `Command` 定义命令树
- `serve` 为默认子命令（`.default("serve")`），启动 HTTP 服务
- 提供 `cache clear` 子命令清理缓存目录
- `--data-dir` 参数的 fallback 链：CLI 参数 → `DATA_DIR` 环境变量 → 项目默认值（如 `"systems"`）
- 二进制命名为简短形式：`fr-<name>`（如 `fr-plot`、`fr-graph`）
- 示例 CLI 结构：

```typescript
new Command()
  .name("fr-<name>")
  .version(version)
  .description("...")
  .default("serve")
  .command("serve", serveCommand)
  .command("cache", cacheCommand)
  .parse(Deno.args);
```

### 缓存与持久化

- 缓存目录使用 XDG 标准路径：
  - Linux: `~/.cache/fr-<name>/`
  - macOS: `~/Library/Caches/fr-<name>/`
  - Windows: `%LOCALAPPDATA%/fr-<name>/Cache/`
- workspace 持久化使用 Zod schema 校验 + SHA-1(dataDir 绝对路径).slice(0,12) 作为 workspace ID
- 提供 `DELETE /api/cache` 端点用于程序化清理
- 通过 `GET /api/workspace` 和 `PUT /api/workspace` 读写 workspace 快照
- 向后兼容：首次访问时自动从旧 `.runtime/workspaces/` 位置迁移文件

### 测试

- 测试放在 `tests/server/` 目录，与源码分离
- 使用 Deno 内置 test runner (`Deno.test`) + `@std/assert`
- `deno.jsonc` 中配置 `test` task，并设 `lint.exclude: ["tests/"]` 排除测试文件
- 测试依赖（`@std/assert`）与生产依赖分离在 `deno.jsonc` imports 中

### 分发部署

- `deno compile --self-extracting` 输出到 `bin/fr-<name>`
- `scripts/install.sh` 支持 `--uninstall`，安装到 `~/.local/bin`（优先）或 `/usr/local/bin`
- 安装脚本使用 `printf` 实现跨平台 ANSI 颜色输出
- README 应覆盖：功能概览、快速安装（含编译前置步骤）、CLI 命令、API 文档、开发指南

## 工作原则

- 优先围绕活跃组件工作，不为废弃模块补新能力。
- 修改前先确认仓库真实结构（子模块可能在不同分支），不沿用旧文档中的历史路径。
- `toolkit/` 表示辅助工具链目录，不再使用 `frontend/` 这一旧命名。
- `fly_ruler_plot` 为 Deno + Vue 单进程工具，不依赖 Python Web 服务。
- 文档优先描述当前真实状态，避免保留模板文案或历史设计草稿。
- fly_ruler_std 的所有库函数都应以后端无关方式编写（接受 backend 作为第一参数），不应直接导入 numpy/casadi/jax。
- 新增 Block 必须通过 `@register(category="...")` 装饰器注册到 BlockRegistry。
