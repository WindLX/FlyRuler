# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 仓库定位

`fly_ruler_docs` 是 FlyRuler 的 VitePress 文档站，为 Rust 内核（`fly_ruler_core`）、Python 标准库（`fly_ruler_std`）、仿真环境（`fly_ruler_env`）以及 Deno 工具链（`fly_ruler_plot`、`fly_ruler_graph`）提供统一文档入口。文档源码全部位于 `docs/`，构建产物输出到 `docs/.vitepress/dist/`。

## 常用命令

该仓库是纯 Node 文档项目，没有测试套件，日常命令如下：

```bash
# 安装依赖（必需）
pnpm install

# 启动本地开发服务器（VitePress dev）
pnpm docs:dev

# 构建静态站点
pnpm docs:build

# 预览已构建的站点
pnpm docs:preview
```

构建产物路径：`docs/.vitepress/dist/`。开发服务器启动后默认监听 `5173` 端口（VitePress 默认行为），热更新对 `docs/` 下的 Markdown 和 `.vitepress/config.mts` 生效。

## 文档架构与组织规则

### 站点配置

站点入口配置集中在 `docs/.vitepress/config.mts`：

- **语言**：`zh-CN`
- **数学公式**：通过 `markdown-it-texmath` + `katex` 渲染，并在 `head` 中注入 `/katex.min.css`。编写公式时使用 `$$...$$`（块级）和 `$...$`（行内）。
- **本地搜索**：`search.provider: "local"`，VitePress 自动索引所有 Markdown 内容。
- **导航**：顶部导航分三栏——用户手册 `/guide/`、开发者手册 `/dev/`、API 参考 `/api/`。
- **侧边栏**：按前缀路由分别配置，每个分区独立维护 `sidebar["/guide/"]`、`sidebar["/dev/"]`、`sidebar["/api/"]`。

### 内容目录

```
docs/
├── index.md                    # 首页（快速开始示例代码）
├── .vitepress/config.mts       # 站点、导航、侧边栏配置
├── public/                     # 静态资源（logo、KaTeX CSS 等）
├── guide/                      # 用户手册
│   ├── blocks/                 # 标准 Block 参考（Physics / Wind / Continuous / Actuators / Discrete）
│   ├── libs/                   # 函数库参考（atmosphere、coordinates、rotation、linear_system、units）
│   ├── runtime/                # Recorder、TrimSolver、LinearizationSolver
│   └── ...                     # 快速开始、安装、工作流、系统搭建、约定
├── dev/                        # 开发者手册
│   ├── core/                   # Rust 内核（model / analysis / ffi / compiler）
│   ├── std/                    # Python 标准库（backend / block-dev / integrator / registry）
│   ├── plot-dev.md             # fly_ruler_plot 开发指南
│   ├── graph-dev.md            # fly_ruler_graph 开发指南
│   ├── architecture.md         # 系统架构总览
│   └── deployment.md           # 各组件部署说明
└── api/                        # API 参考
    ├── core-api.md
    ├── std-api.md
    ├── env-api.md
    ├── plot-api.md
    └── graph-api.md
```

### 新增文档的约定

1. **路由与文件路径一致**：侧边栏 `link` 使用 `/guide/foo/bar` 时，对应文件应为 `docs/guide/foo/bar.md`。多级目录在 `sidebar` 中用嵌套 `items` 表达。
2. **Block 文档模板**：每个 Block 文档通常包含——数学模型、配置项（`Config`）、端口说明、参数默认值、使用示例。新增 Block 时，需要在 `sidebar["/guide/"]` 的对应分类下注册链接。
3. **数学公式**：行内使用 `$...$`，块级使用 `$$...$$`。确保依赖包 `katex` 和 `markdown-it-texmath` 已安装；公式报错通常表现为构建失败或页面白屏。
4. **代码块语言**：Python 示例标注 `python`，Bash 命令标注 `bash`，Rust 代码标注 `rust`，TypeScript 标注 `ts`。

### 与其他子模块的关系

- 文档中引用的架构、API 和部署说明，必须与 `packages/fly_ruler_core`、`packages/fly_ruler_std`、`packages/fly_ruler_env`、`toolkit/fly_ruler_plot`、`toolkit/fly_ruler_graph` 的当前实现保持一致。
- 若在其他子模块中修改了公共 API、Block 签名、CLI 命令或部署方式，应同步更新本站对应页面，避免文档漂移。
- `docs/dev/architecture.md` 和 `docs/dev/deployment.md` 是跨组件信息的聚合点；新增组件时通常需要在这里补充一栏。
