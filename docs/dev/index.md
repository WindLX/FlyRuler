# 开发者手册

FlyRuler 开发者手册面向需要理解内核机制、扩展标准库或参与工具链开发的贡献者。

## 三层架构总览

```text
┌──────────────────────────────────┐
│      用户代码 / fly_ruler_std     │  ← Python 建模层
├──────────────────────────────────┤
│     Python API (PyO3 FFI)        │  ← 语言绑定层
├──────────────────────────────────┤
│            Rust Core             │  ← 拓扑·分析·编译
│  model │ analysis │ ffi │ error  │
└──────────────────────────────────┘
```

## 文档导航

| 章节                          | 内容                                                  |
| ----------------------------- | ----------------------------------------------------- |
| [系统架构](/dev/architecture) | 三层职责、数据流、分析管线、扩展原则                  |
| [内核](/dev/core/)            | Rust 内核：拓扑模型、分析管线、FFI 绑定、编译器       |
| [标准库](/dev/std/)           | Python 标准库：后端抽象、Block 开发、积分器、注册机制 |
| [Plot 开发](/dev/plot-dev)    | `fly_ruler_plot` 的架构与扩展                         |
| [部署指南](/dev/deployment)   | 各组件的构建与部署                                    |

## 开发命令速查

```bash
# 内核
cd packages/fly_ruler_core && just setup && just test

# 标准库
cd packages/fly_ruler_std && just setup && just test

# Plot 工具（前端构建 + CLI 编译）
cd toolkit/fly_ruler_plot && pnpm build && deno task compile

# Plot 前端开发（HMR）
cd toolkit/fly_ruler_plot && pnpm dev

# Plot 后端开发（Deno API）
cd toolkit/fly_ruler_plot && deno task dev -- --data-dir ../../packages/fly_ruler_std/results_batch

# Plot 服务端测试
cd toolkit/fly_ruler_plot && deno task test

# 文档站
cd fly_ruler_docs && pnpm docs:dev
```

## 相关页面

- [用户手册](/guide/) — 使用文档
- [API 参考](/api/) — 接口文档
